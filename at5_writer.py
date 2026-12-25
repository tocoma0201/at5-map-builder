"""Write Atlas v12 unrestricted raster maps from the native BC1 tile stage.

Independent Python serialization of wire-format facts, not a port of SeaBathy.
See AT5_NATIVE.md for provenance and limitations.
"""
from collections import defaultdict
from contextlib import closing
from datetime import date
from itertools import accumulate
from pathlib import Path
import re
import sqlite3
import struct
import tempfile

from at5_decoder import TILE, PAYLOAD
from at5_integrity import crc16, header_checksum, usage_words

GRID = 20
MAX_PART_BYTES = 450 * 1024**2


def varint(n):
    if not 0 <= n < (1 << 29):
        raise ValueError("AT5 variable integer outside representable range")
    for width, limit, flag in ((1,128,1),(2,16384,2),(3,2097152,4),(4,1<<29,0)):
        if n < limit:
            return ((n << min(width,3)) | flag).to_bytes(width,"little")
    raise AssertionError()


def string(value):
    raw = value.encode("utf-8")
    if len(raw)>65535:
        raise ValueError("AT5 string too long")
    return (bytes([len(raw)]) if len(raw)<255 else b"\xff"+struct.pack("<H",len(raw))) + raw


def priority(level):
    return 2100-10*(level.bit_length()-1)


def type_section(level, top):
    label="CoastTexture"+str(level)
    radius=0x026d0700 if top else 384*level
    return b"".join((
        struct.pack("<I5B",9+len(label),1,1,0,0,0),string(label),
        struct.pack("<IIIH",1,0,70,6),string("3D Data"),string("3D Texture"),
        struct.pack("<IIIH",radius,192*level,0,priority(level)),
        struct.pack("<IB",2,8),struct.pack("<H",0),struct.pack("<I",47),
        struct.pack("<II",0,1),struct.pack("<I",1),
        bytes([0,1,0,1]),struct.pack("<d",float(level))
    ))


def tail_section():
    # Empty catalog/auxiliary records observed in user-generated raster charts.
    result=bytearray(bytes([1])*6+bytes([3])+bytes(5)+bytes([1]))
    for n,label in enumerate(("Airports","VORs","NDBs","Intersections","Obstructions"),1):
        result.extend(bytes([n])+string("Aviation")+string(label)+bytes(12))
    result.extend(bytes(20)+bytes([1])*6)
    assert len(result)==195
    return bytes(result)


CELL_PREFIX=varint(1)+varint(0)+varint(0)+varint(PAYLOAD+4)
CELL_HEADER=CELL_PREFIX+struct.pack("<I",PAYLOAD)
CELL_BYTES=len(CELL_HEADER)+PAYLOAD


def block_plan(level, gx, gy, coords, top):
    step=TILE*level
    x0,y0=gx*GRID,gy*GRID
    keys=sorted(coords,key=lambda xy:(xy[1],xy[0]))
    cells={(y-y0)*GRID+x-x0 for x,y in keys}
    if len(cells)!=len(keys) or any(not 0<=i<GRID**2 for i in cells):
        raise ValueError("Invalid block cells")
    xs,ys=zip(*keys)
    bounds=(min(xs)*step,min(ys)*step,(max(xs)+1)*step,(max(ys)+1)*step)
    node=bytearray(struct.pack("<iiiiHH",x0*step,y0*step,step,step,GRID,GRID)+varint(GRID**2))
    offset=0
    for i in range(GRID**2):
        if i in cells:
            node.extend(varint(offset)+varint(len(CELL_PREFIX)))
            offset+=CELL_BYTES
        else:
            node.extend(varint(0)*2)
    radius=0x026d0682 if top else 384*level
    record=struct.pack("<4B4iH",16,5,2,1,*bounds,30)+string("")
    record+=varint(1)+struct.pack("<II",0,GRID)
    record+=varint(GRID)+varint(len(node))+varint(0)
    record+=struct.pack("<IIII",radius,min(radius,457022),22851,0)
    record+=varint(1)+struct.pack("<HB",0,2)
    header=record+node
    return bounds,header,keys,len(header)+len(keys)*CELL_BYTES


def atlas_bytes(name, chart, level, blocks, types, index, prefix, date_text):
    bounds=[min(b[0][0] for b in blocks),min(b[0][1] for b in blocks),
            max(b[0][2] for b in blocks),max(b[0][3] for b in blocks)]
    end=len(prefix)+len(index)+sum(b[3] for b in blocks)
    fields=[0,8,8,22+len("CoastTexture"+str(level)),8+len(types),9,
            len(prefix)+1,len(index),end,1]
    for k in range(1,6):
        fields.extend([end+k,1])
    fields.extend([end+6,6,end+12,1,priority(level),end+13,176,end+189,1,end+190,5])
    return string(name)+string(date_text)+string("M="+chart)+struct.pack("<4i31I",*bounds,*fields),end


def write_part(path, chart, level, blocks, db, top, date_text):
    types=type_section(level,top)
    prefix=struct.pack("<8B",3,128,2,224,1,1,64,0)+types+struct.pack("<IIB",9,1,0)
    offsets=[0]+list(accumulate(b[3] for b in blocks[:-1]))
    index=varint(len(blocks))+b"".join(varint(o)+varint(36) for o in offsets)
    atlas,end=atlas_bytes(path.name,chart,level,blocks,types,index,prefix,date_text)
    footer=tail_section()
    size=44+len(atlas)+end+len(footer)
    if size>=1<<29:
        raise ValueError("AT5 part exceeds safe index size")
    header=bytearray(struct.pack("<2sHHHIIIIHH16s",b"\x55\xaa",5,12,0,0,size-44,
                                  (~size)&0xffffffff,len(atlas),0,crc16(atlas),bytes(16)))
    with path.open("xb+") as stream:
        stream.write(header+atlas+prefix+index)
        for _,block_header,keys,_ in blocks:
            stream.write(block_header)
            for x,y in keys:
                row=db.execute("SELECT payload FROM tiles WHERE level=? AND x=? AND y=?",(level,x,y)).fetchone()
                if not row or len(row[0])!=PAYLOAD:
                    raise ValueError("Missing or invalid stage payload")
                stream.write(CELL_HEADER)
                stream.write(row[0])
        stream.write(footer)
        if stream.tell()!=size:
            raise RuntimeError("AT5 size accounting mismatch")
        header[28:]=usage_words(stream,atlas,44+len(atlas)+end+189,1,size)
        struct.pack_into("<H",header,24,header_checksum(header))
        stream.seek(0)
        stream.write(header)
    return path


def validate_chart_name(chart):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,24}",chart) or not re.search("[A-Za-z]",chart):
        raise ValueError("Chart name: 1–24 ASCII letters/digits/hyphens, at least one letter")
    return chart


def export_at5(stage, destination, chart, *, split_bytes=MAX_PART_BYTES, date_text=None):
    """Publish a new directory of verified AT5 files; never overwrite an existing set."""
    from at5_native import open_stage
    from at5_decoder import open_chart
    validate_chart_name(chart)
    if not 14*1024**2 <= split_bytes <= MAX_PART_BYTES:
        raise ValueError("Split size must be 14–450 MiB")
    stage=Path(stage).resolve()
    destination=Path(destination).resolve()
    if destination.exists():
        raise FileExistsError(destination)
    levels,_,_=open_stage(stage)
    today=date.today()
    date_text=date_text or f"{today:%A}, {today:%B} {today.day}, {today.year}"
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        work=Path(tmp)/"charts"
        work.mkdir()
        with closing(sqlite3.connect(stage.as_uri()+"?mode=ro",uri=True)) as db:
            for level,tiles in sorted(levels.items()):
                groups=defaultdict(list)
                for x,y in tiles:
                    groups[x//GRID,y//GRID].append((x,y))
                top=level==max(levels)
                parts=[[]]
                part_size=4096
                for (gx,gy),keys in sorted(groups.items()):
                    block=block_plan(level,gx,gy,keys,top)
                    if part_size+block[3]+16 > split_bytes and parts[-1]:
                        parts.append([])
                        part_size=4096
                    parts[-1].append(block)
                    part_size+=block[3]+16
                for n,blocks in enumerate(parts):
                    suffix=f"_{n}" if len(parts)>1 else ""
                    filename=f"_3DTexture_{chart}_{level}{suffix}.at5"
                    write_part(work/filename,chart,level,blocks,db,top,date_text)
                    if (work/filename).stat().st_size>split_bytes:
                        raise ValueError("File exceeds split limit")
        files=sorted(work.glob("*.at5"))
        decoded=open_chart(files,"native")
        if {k:set(v) for k,v in decoded.items()}!={k:set(v) for k,v in levels.items()}:
            raise ValueError("AT5 tile indices differ from stage")
        # Full payload comparison, not merely sampled image comparison.
        with closing(sqlite3.connect(stage.as_uri()+"?mode=ro",uri=True)) as db:
            for level,tiles in decoded.items():
                for (x,y),tile in tiles.items():
                    with tile.path.open("rb") as f:
                        f.seek(tile.offset)
                        if f.read(PAYLOAD)!=db.execute("SELECT payload FROM tiles WHERE level=? AND x=? AND y=?",(level,x,y)).fetchone()[0]:
                            raise ValueError("AT5 payload differs from native stage")
        if destination.exists():
            raise FileExistsError(destination)
        work.rename(destination)
    return sorted(destination.glob("*.at5"))
