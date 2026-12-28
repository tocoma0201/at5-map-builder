#!/usr/bin/env python3
"""元PNGではなく、実AT5を復号したタイルからローカルViewerを生成する。"""
import argparse
import json
import math
from pathlib import Path
import webbrowser

from PIL import Image
from at5_decoder import RADIUS, TILE, files_for, open_chart, verifier_path


def export_viewer(levels, destination, max_px=2048, *, title="AT5 Map Viewer"):
    destination.mkdir(parents=True,exist_ok=False)
    rows = []
    for level, tiles in sorted(levels.items()):
        xs,ys = zip(*tiles)
        x0,x1,y0,y1 = min(xs),max(xs),min(ys),max(ys)
        nx,ny = x1-x0+1,y1-y0+1
        if max(nx,ny) > max_px:
            raise ValueError("Chart extent too large for overview; select a smaller chart or individual AT5 files")
        tp = min(TILE,max_px//max(nx,ny))
        img = Image.new("RGBA",(nx*tp,ny*tp))
        for (x,y),tile in tiles.items():
            part = tile.image()
            if tp != TILE:
                part = part.resize((tp,tp),Image.Resampling.BOX)
            img.paste(part,((x-x0)*tp,(y1-y)*tp))
        name = f"level-{level}.png"
        img.save(destination/name)
        step = level*TILE
        rows.append(dict(level=level,src=name,tiles=len(tiles),bounds=[x0*step,y0*step,(x1+1)*step,(y1+1)*step],width=img.width,height=img.height))
    page = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AT5 Map Viewer</title><style>
*{box-sizing:border-box}body{margin:0;font:15px system-ui;background:#101923;color:#e6eef5}
header{padding:16px 22px;background:#1b2a38;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
h1{font-size:21px;margin:0}label,button,select{font:inherit}button,select{background:#253b4b;color:#fff;border:1px solid #587183;border-radius:6px;padding:8px}
#view{height:calc(100vh - 155px);overflow:auto;background:repeating-conic-gradient(#273846 0% 25%,#344653 0% 50%) 50%/24px 24px}
#map{display:block;margin:auto;image-rendering:auto;max-width:none}
footer{padding:10px 18px}small{color:#c1d2dd}
</style><header><h1>AT5 Map Viewer</h1><label>Resolution <select id="level"></select></label>
<button id="minus">−</button><button id="plus">+</button><button id="fit">Fit</button><span id="info"></span></header>
<main id="view"><img id="map" alt="Decoded AT5 raster (north up)"></main><footer><div id="coords">Move cursor over map</div>
<small>Scroll wheel: zoom / resolution. AT5 raster overview, north up. Not for navigation. Device rendering not verified.</small></footer>
<script>const levels=DATA;const R=6356752.3142;
const choice=document.querySelector('#level'),img=document.querySelector('#map'),view=document.querySelector('#view');
let scale=1;for(const row of levels){const o=new Option(row.level+' m/px',row.level);choice.add(o)}
function current(){return levels.find(r=>r.level==Number(choice.value))}
function resize(){const r=current();img.style.width=Math.max(1,Math.round(r.width*scale))+'px';img.style.height=Math.max(1,Math.round(r.height*scale))+'px'}
function fit(){scale=Math.min(1,view.clientWidth/current().width,view.clientHeight/current().height);resize()}
function loadLevel(){const r=current();img.src=r.src;document.querySelector('#info').textContent=r.tiles+' tiles / '+r.width+' × '+r.height+' overview'}
function change(){loadLevel();fit();view.scrollLeft=0;view.scrollTop=0}
// ホイールで実AT5の解像度を切り替え、可能な範囲でカーソル下の投影座標を維持する。
function wheelZoom(e){
    if(e.ctrlKey || !e.deltaY)return;
    e.preventDefault();
    const old=current(),b=img.getBoundingClientRect();
    const [w,s,E,n]=old.bounds;
    const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
    const x=w+clamp((e.clientX-b.left)/b.width,0,1)*(E-w);
    const y=n-clamp((e.clientY-b.top)/b.height,0,1)*(n-s);
    const direction=e.deltaY<0?-1:1;
    const next=clamp(choice.selectedIndex+direction,0,levels.length-1);
    if(next===choice.selectedIndex){
        // 最細・最粗、または単一解像度では同じ画像を拡大縮小する。
        scale=clamp(scale*(direction<0?1.5:1/1.5),.05,8);
    }else{
        choice.selectedIndex=next;
        const r=current();
        // 表示幅ではなく投影座標当たりの表示倍率でズームを引き継ぐ。
        const factor=old.level/r.level;
        const nextWidth=b.width*factor*(r.bounds[2]-r.bounds[0])/(E-w);
        scale=clamp(nextWidth/r.width,.05,8);
        loadLevel();
    }
    resize();
    const r=current(),a=img.getBoundingClientRect();
    const u=clamp((x-r.bounds[0])/(r.bounds[2]-r.bounds[0]),0,1);
    const v=clamp((r.bounds[3]-y)/(r.bounds[3]-r.bounds[1]),0,1);
    view.scrollLeft+=a.left+u*a.width-e.clientX;
    view.scrollTop+=a.top+v*a.height-e.clientY;
}
view.addEventListener('wheel',wheelZoom,{passive:false});
choice.onchange=change;document.querySelector('#fit').onclick=fit;document.querySelector('#plus').onclick=()=>{scale=Math.min(8,scale*1.5);resize()};document.querySelector('#minus').onclick=()=>{scale=Math.max(.05,scale/1.5);resize()};
img.onmousemove=e=>{const b=img.getBoundingClientRect(),r=current(),[w,s,E,n]=r.bounds,x=w+(e.clientX-b.left)/b.width*(E-w),y=n-(e.clientY-b.top)/b.height*(n-s);document.querySelector('#coords').textContent='Lat '+(Math.atan(Math.sinh(y/R))*180/Math.PI).toFixed(6)+'°, Lon '+(x/R*180/Math.PI).toFixed(6)+'°'};
change();</script></html>"""
    target = destination/"index.html"
    from html import escape
    if title != "AT5 Map Viewer":
        page = page.replace("AT5 Map Viewer",escape(title)).replace("Decoded AT5 raster","Decoded stage raster").replace("AT5 raster overview","Experimental stage raster overview (not an AT5 file)")
    target.write_text(page.replace("DATA",json.dumps(rows)),encoding="utf-8")
    return target


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    decoder = p.add_mutually_exclusive_group()
    decoder.add_argument("--decoder-exe",type=Path)
    decoder.add_argument("--native",action="store_true",help="Use the independent Python Atlas v12 verifier")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--no-open",action="store_true")
    a=p.parse_args()
    target=export_viewer(open_chart(files_for(a.input),(verifier_path(a.decoder_exe) if a.decoder_exe else "native")),a.out.resolve())
    print(target)
    if not a.no_open:
        webbrowser.open(target.as_uri())


if __name__=="__main__":
    main()
