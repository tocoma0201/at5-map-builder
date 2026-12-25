#!/usr/bin/env python3
"""Independent raster conversion core. The .at5stage format is NOT an AT5 chart."""
import argparse
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
import tempfile
import time

from PIL import Image
from at5_decoder import RADIUS, TILE, PAYLOAD, projected
from at5_validator import compare_pixels, coverage

FORMAT = "at5-raster-stage-v1"


def levels_for(finest, coarsest):
    if not (1 <= finest <= coarsest <= 8192) or finest & (finest-1) or coarsest & (coarsest-1):
        raise ValueError("Resolution must be powers of two within 1..8192")
    return [1 << k for k in range(finest.bit_length()-1, coarsest.bit_length())]


def grid(bbox, level):
    s,w,n,e = bbox
    if not (-85 < s < n < 85 and -180 <= w < e <= 180):
        raise ValueError("Invalid bounds / antimeridian unsupported")
    l,b = projected(w,s)
    r,t = projected(e,n)
    step = level*TILE
    return math.floor(l/step), math.floor(b/step), math.ceil(r/step), math.ceil(t/step)


def encode_bc1(image):
    if image.size != (TILE,TILE) or image.mode != "RGB":
        raise ValueError("BC1 input must be opaque RGB 256x256")
    f = io.BytesIO()
    # Pillow performs DDS/BC1 compression in its native library. South-first
    # storage matches the AT5 tile convention, not the usual DDS orientation.
    image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(f, format="DDS", pixel_format="DXT1")
    data = f.getvalue()
    if len(data) != 128+PAYLOAD or data[:4] != b"DDS " or data[84:88] != b"DXT1":
        raise RuntimeError("Pillow DDS BC1 encoder unavailable; upgrade Pillow")
    return data[128:]


def decode_bc1(data):
    if len(data) != PAYLOAD:
        raise ValueError("Invalid BC1 length")
    return Image.frombytes("RGBA",(TILE,TILE),data,"bcn",(1,)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)


class Source:
    """Bounded-cache, chunk-based XYZ sampler, no full-area raster allocation."""
    def __init__(self, metadata, folder):
        if metadata.get("complete") is not True:
            raise ValueError("Incomplete source")
        self.folder = Path(folder).resolve()
        self.zoom = metadata["zoom"]
        if not isinstance(self.zoom,int) or not 0 <= self.zoom <= 24:
            raise ValueError("Invalid XYZ zoom")
        self.pixels = TILE*(1 << self.zoom)
        self.scale = self.pixels/(2*math.pi*RADIUS)
        a,b = metadata["tile_range"]["start"]
        c,d = metadata["tile_range"]["end"]
        if not (0 <= a <= c < 1 << self.zoom and 0 <= b <= d < 1 << self.zoom):
            raise ValueError("Invalid XYZ range")
        self.chunks = []
        # Reject gaps and overlap before converting. Check each file's dimensions.
        area = 0
        for chunk in metadata["chunks"]:
            x,y = chunk["start"]
            ex,ey = chunk["end"]
            if not (a <= x <= ex <= c and b <= y <= ey <= d):
                raise ValueError("Source chunk outside range")
            path = (self.folder/chunk["png"]).resolve()
            if not path.is_relative_to(self.folder):
                raise ValueError("Source path outside input folder")
            rect = (x*TILE,y*TILE,(ex+1)*TILE,(ey+1)*TILE)
            if any(rect[0]<r[2] and rect[2]>r[0] and rect[1]<r[3] and rect[3]>r[1] for r,_ in self.chunks):
                raise ValueError("Overlapping source chunks")
            with Image.open(path) as im:
                if im.size != (rect[2]-rect[0],rect[3]-rect[1]):
                    raise ValueError("Source dimensions mismatch")
                if ("A" in im.getbands() or "transparency" in im.info) and im.convert("RGBA").getchannel("A").getextrema() != (255,255):
                    raise ValueError("Native stage currently supports opaque input only")
            self.chunks.append((rect,path))
            area += (ex-x+1)*(ey-y+1)
        if area != (c-a+1)*(d-b+1) or area != metadata["tile_count"]:
            raise ValueError("Source coverage incomplete")
        self.load = lru_cache(maxsize=2)(self._load)

    @staticmethod
    def _load(path):
        with Image.open(path) as im:
            return im.convert("RGB")

    def tile(self, level, x, y):
        # Affine output pixel centers in global XYZ pixels. Both projections
        # use spherical Mercator, differing only in the radius.
        factor = level*self.scale
        left = self.pixels/2 + x*TILE*factor
        top = self.pixels/2 - (y+1)*TILE*factor
        right, bottom = left+TILE*factor, top+TILE*factor
        out = Image.new("RGB",(TILE,TILE))
        for (a,b,c,d),path in self.chunks:
            if right <= a or left >= c or bottom <= b or top >= d:
                continue
            # Restrict to output pixels whose centers lie in this chunk.
            # Half-open bounds prevent seams or duplicate ownership.
            i = max(0,math.ceil((a-left)/factor-.5))
            j = max(0,math.ceil((b-top)/factor-.5))
            k = min(TILE,math.ceil((c-left)/factor-.5))
            q = min(TILE,math.ceil((d-top)/factor-.5))
            if i >= k or j >= q:
                continue
            part = self.load(path).transform((k-i,q-j),Image.Transform.AFFINE,
                (factor,0,left+i*factor-a,0,factor,top+j*factor-b),
                resample=Image.Resampling.NEAREST)
            out.paste(part,(i,j))
        return out


@dataclass(frozen=True)
class StageTile:
    path: Path
    level: int
    x: int
    y: int
    def image(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro",uri=True)) as db:
            row = db.execute("SELECT payload FROM tiles WHERE level=? AND x=? AND y=?",
                             (self.level,self.x,self.y)).fetchone()
        if not row:
            raise ValueError("Missing stage tile")
        return decode_bc1(row[0])


def open_stage(path):
    path = Path(path).resolve()
    levels = {}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Invalid stage database")
        meta = dict(db.execute("SELECT name,value FROM metadata"))
        if meta.get("format") != FORMAT:
            raise ValueError("Not a native raster stage")
        plan = json.loads(meta["plan"])
        finest,coarsest = int(meta["finest"]),int(meta["coarsest"])
        for level,x,y,payload,digest in db.execute("SELECT level,x,y,payload,sha256 FROM tiles"):
            if len(payload) != PAYLOAD or hashlib.sha256(payload).hexdigest() != digest:
                raise ValueError("Stage payload damaged")
            levels.setdefault(level,{})[(x,y)] = StageTile(path,level,x,y)
        if set(levels) != set(levels_for(finest,coarsest)):
            raise ValueError("Missing/unexpected levels")
        for level,tiles in levels.items():
            a,b,c,d = grid(plan["requested_bbox"],level)
            if len(tiles) != (c-a)*(d-b) or any(not(a<=x<c and b<=y<d) for x,y in tiles):
                raise ValueError("Incorrect stage coverage")
            coverage(tiles,level,plan["requested_bbox"],plan)
    return levels,plan,finest


def verify_stage(path, source_dir=None, expected=None):
    levels,plan,finest = open_stage(path)
    if expected is not None and plan != expected:
        raise ValueError("Expected source metadata differs")
    report = {"status":"STAGE_PASS","format":FORMAT,"device_compatible":False,
              "levels":{str(k):len(v) for k,v in levels.items()}}
    if source_dir is not None:
        report["image_comparison"] = compare_pixels(levels[finest],finest,plan,Path(source_dir))
    return report


def convert(metadata, source_dir, destination, finest=1, coarsest=8192, *, max_tiles=100000):
    """Build validated raster payloads, atomically publish only the stage file."""
    destination = Path(destination).resolve()
    if destination.suffix != ".at5stage":
        raise ValueError("Output must end in .at5stage (not a device chart)")
    if destination.exists():
        raise FileExistsError(destination)
    resolutions = levels_for(finest,coarsest)
    bounds = {level:grid(metadata["requested_bbox"],level) for level in resolutions}
    count = sum((c-a)*(d-b) for a,b,c,d in bounds.values())
    if count > max_tiles:
        raise ValueError(f"{count} tiles exceed native-stage limit {max_tiles}")
    source = Source(metadata,source_dir)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        work = Path(tmp)/"stage.db"
        start = time.perf_counter()
        with closing(sqlite3.connect(work)) as db, db:
            db.executescript("CREATE TABLE metadata(name TEXT PRIMARY KEY,value TEXT);"
                "CREATE TABLE tiles(level INTEGER,x INTEGER,y INTEGER,payload BLOB,sha256 TEXT,"
                "PRIMARY KEY(level,x,y)) WITHOUT ROWID;")
            db.executemany("INSERT INTO metadata VALUES(?,?)",
                [("format",FORMAT),("plan",json.dumps(metadata)),("finest",str(finest)),("coarsest",str(coarsest))])
            for level,(a,b,c,d) in bounds.items():
                for y in range(b,d):
                    for x in range(a,c):
                        payload = encode_bc1(source.tile(level,x,y))
                        db.execute("INSERT INTO tiles VALUES(?,?,?,?,?)",
                                   (level,x,y,payload,hashlib.sha256(payload).hexdigest()))
        elapsed = time.perf_counter()-start
        report = verify_stage(work,source_dir,metadata)
        # Windows/Linux atomic publication without replacing an existing chart.
        import os
        os.link(work,destination)
    report.update(conversion_seconds=round(elapsed,3),tiles_per_second=round(count/max(elapsed,1e-9),2))
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="command",required=True)
    build=s.add_parser("build")
    build.add_argument("--expected",type=Path,required=True)
    build.add_argument("--source-dir",type=Path,required=True)
    build.add_argument("--out",type=Path,required=True)
    build.add_argument("--finest",type=int,default=1)
    build.add_argument("--coarsest",type=int,default=8192)
    build.add_argument("--max-tiles",type=int,default=100000)
    check=s.add_parser("verify")
    check.add_argument("--input",type=Path,required=True)
    check.add_argument("--source-dir",type=Path)
    check.add_argument("--expected",type=Path)
    view=s.add_parser("preview")
    view.add_argument("--input",type=Path,required=True)
    view.add_argument("--out",type=Path,required=True)
    export=s.add_parser("export",help="Write actual unrestricted Atlas v12 AT5 files")
    export.add_argument("--input",type=Path,required=True)
    export.add_argument("--out",type=Path,required=True)
    export.add_argument("--name",required=True)
    a=p.parse_args(argv)
    try:
        if a.command=="build":
            report=convert(json.loads(a.expected.read_text(encoding="utf-8")),a.source_dir,a.out,a.finest,a.coarsest,max_tiles=a.max_tiles)
        elif a.command=="verify":
            expected=json.loads(a.expected.read_text(encoding="utf-8")) if a.expected else None
            report=verify_stage(a.input,a.source_dir,expected)
        elif a.command=="export":
            from at5_writer import export_at5
            files=export_at5(a.input,a.out,a.name)
            report={"status":"PASS","files":[str(p) for p in files],"device_compatibility":"NOT_TESTED"}
        else:
            from at5_map_viewer import export_viewer
            levels,_,_=open_stage(a.input)
            report={"status":"STAGE_PREVIEW","path":str(export_viewer(levels,a.out,title="Native raster stage (NOT AT5)"))}
        print(json.dumps(report,ensure_ascii=False,indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"status":"FAIL","error":str(exc)},ensure_ascii=False))
        return 1


if __name__=="__main__":
    raise SystemExit(main())
