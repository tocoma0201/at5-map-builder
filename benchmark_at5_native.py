#!/usr/bin/env python3
"""Repeatable local synthetic stage benchmark; not an AT5 device test."""
import json
from pathlib import Path
import tempfile
import time
from PIL import Image
from at5_native import convert
from at5_writer import export_at5
from at5_validator import validate
from map_raster_source import inverse_world_pixel


def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        z,x,y = 15,16384,16384
        Image.effect_noise((2048,2048),12).convert("RGB").save(root/"source.png")
        west,north = inverse_world_pixel(x*256,y*256,z)
        east,south = inverse_world_pixel((x+8)*256,(y+8)*256,z)
        plan = {"complete":True,"zoom":z,"requested_bbox":[south+1e-8,west+1e-8,north-1e-8,east-1e-8],
                "tile_range":{"start":[x,y],"end":[x+7,y+7]},"tile_count":64,
                "chunks":[{"start":[x,y],"end":[x+7,y+7],"png":"source.png"}]}
        start = time.perf_counter()
        output = root/"bench.at5stage"
        report = convert(plan,root,output)
        report.update(elapsed_with_validation=round(time.perf_counter()-start,3),
                      bytes=output.stat().st_size)
        start_at5=time.perf_counter()
        files=export_at5(output,root/"at5","Bench",split_bytes=14*1024**2)
        checked=validate(files,"native",plan,root,1,8192)
        report.update(at5_seconds_with_validation=round(time.perf_counter()-start_at5,3),
                      at5_files=len(files),at5_bytes=sum(p.stat().st_size for p in files),
                      at5_comparison=checked["image_comparison"])
        print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
