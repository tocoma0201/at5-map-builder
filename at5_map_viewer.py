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
*{box-sizing:border-box}body{margin:0;font:15px system-ui;background:#101923;color:#e6eef5;display:flex;flex-direction:column;height:100vh;overflow:hidden}
header{padding:16px 22px;background:#1b2a38;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
h1{font-size:21px;margin:0}label,button,select{font:inherit}button,select{background:#253b4b;color:#fff;border:1px solid #587183;border-radius:6px;padding:8px}
button:disabled{opacity:.4;cursor:default}
#view{position:relative;flex:1;min-height:0;overflow:hidden;touch-action:none;cursor:grab;background:repeating-conic-gradient(#273846 0% 25%,#344653 0% 50%) 50%/24px 24px}
#view:active{cursor:grabbing}
.map{position:absolute;display:block;image-rendering:auto;max-width:none;pointer-events:none;user-select:none}
footer{padding:10px 18px}small{color:#c1d2dd}
.viewer-tools{display:contents}.phone-only{display:none}
@media (max-width:600px), (max-width:1100px) and (max-height:600px) and (orientation:landscape){
 body{height:100vh;height:100dvh}
 header{display:grid;grid-template-columns:minmax(0,1fr) 44px;gap:4px;padding:6px 8px;flex-shrink:0}
 h1{font-size:17px;min-width:0;overflow-wrap:anywhere}
 .phone-only{display:block}.desktop-only{display:none}
 #viewerHelp{min-height:44px;padding:6px;font-size:18px}
 .viewer-tools{grid-column:1/-1;display:grid;grid-template-columns:minmax(0,1fr) 44px 44px 44px 68px;gap:4px;align-items:end;min-width:0}
 .viewer-tools label{font-size:12px;min-width:0}
 .viewer-tools select{display:block;font-size:16px;width:100%;padding:5px;min-height:44px}
 .viewer-tools button{min-height:44px;padding:4px;font-size:14px;min-width:0}
 #plus,#minus{font-size:22px}
 #info{grid-column:1/-1;font-size:11px;line-height:1.2;overflow-wrap:anywhere}
 #view{min-height:0;min-width:0;flex:1}
 footer{flex-shrink:0;padding:5px 8px calc(5px + env(safe-area-inset-bottom,0px));font-size:12px;line-height:1.3}
 footer small{font-size:11px}
 #coords{min-height:15px}
}
#viewerHelpDialog{width:min(440px,calc(100vw - 24px));max-height:calc(100dvh - 24px);margin:12px auto auto;padding:16px;background:#1b2a38;color:#fff;border:1px solid #587183;border-radius:8px;overflow:auto}
#viewerHelpDialog::backdrop{background:#0009}
#viewerHelpDialog h2{margin:0;font-size:18px}
#viewerHelpDialog dt{font-weight:bold;margin-top:10px}#viewerHelpDialog dd{margin:4px 0 0}
#viewerHelpClose{min-height:44px;width:100%}
</style><header><h1>AT5 Map Viewer</h1><button id="viewerHelp" class="phone-only" aria-label="Viewer help" aria-haspopup="dialog">?</button><div class="viewer-tools"><label>Resolution <select id="level"></select></label>
<button id="minus" title="Coarser resolution" aria-label="Coarser resolution">−</button><button id="plus" title="Finer resolution" aria-label="Finer resolution">+</button><button id="fit" title="Fit the selected AT5 tile extent">Fit</button><button id="redraw" title="Redraw from the decoded image without changing the view">Redraw</button></div><span id="info"></span></header>
<main id="view"></main><footer><div id="coords"><span class="desktop-only">Move cursor over map</span><span class="phone-only">Tap map for coordinates</span></div>
<small class="desktop-only">Scroll wheel: resolution · Drag: pan · Fit: selected tile extent · Redraw: keep resolution and position. AT5 raster overview, north up. Not for navigation. Viewer does not verify rendering on the device.</small><small class="phone-only">Drag to pan · Pinch to change resolution. North up. Not for navigation. Viewer does not verify rendering on the device.</small></footer>
<dialog id="viewerHelpDialog" aria-labelledby="viewerHelpTitle"><h2 id="viewerHelpTitle">Viewer help</h2><dl>
<dt>Resolution / − / +</dt><dd>Select an available raster resolution. Pinch in or out to step between levels.</dd>
<dt>Map</dt><dd>Drag with one finger to pan. Tap to display the coordinates in the footer.</dd>
<dt>Fit</dt><dd>Show the full selected AT5 tile extent.</dd><dt>Redraw</dt><dd>Reload the decoded raster without changing the resolution or position.</dd>
</dl><button id="viewerHelpClose">Close</button></dialog>
<script>const levels=DATA;const R=6356752.3142;
const choice=document.querySelector('#level'),view=document.querySelector('#view');
const plus=document.querySelector('#plus'),minus=document.querySelector('#minus');
const finest=levels[0];
const midpoint=r=>[(r.bounds[0]+r.bounds[2])/2,(r.bounds[1]+r.bounds[3])/2];
let center=midpoint(finest),mode='zoom',img=null,drag=null,pinch=null;
const touches=new Map();
for(const row of levels)choice.add(new Option(row.level+' m/px',row.level));
function current(){return levels[choice.selectedIndex]}
function fitPpm(r,cap=true){
    const [w,s,E,n]=r.bounds;
    return Math.min(view.clientWidth/(E-w),view.clientHeight/(n-s),cap?r.width/(E-w):Infinity);
}
// 画面の幅や前回のCSSサイズを積算せず、最細解像度と投影座標を基準に倍率を毎回算出。
function ppm(){
    const r=current();
    return mode==='fit'?fitPpm(r,false):fitPpm(finest)*finest.level/r.level;
}
function draw(force=false){
    const r=current(),[w,s,E,n]=r.bounds,p=ppm();
    if(force || !img || img.dataset.level!==String(r.level)){
        // 切替途中に古い画像を新しい解像度の縦横比で引き伸ばさない。
        img=document.createElement('img');
        img.className='map';img.alt='Decoded AT5 raster (north up)';img.draggable=false;
        img.dataset.level=String(r.level);img.src=r.src;view.replaceChildren(img);
    }
    img.style.imageRendering=mode==='fit'?'pixelated':'auto';
    img.style.left=(view.clientWidth/2+(w-center[0])*p)+'px';
    img.style.top=(view.clientHeight/2+(center[1]-n)*p)+'px';
    img.style.width=((E-w)*p)+'px';
    img.style.height=((n-s)*p)+'px';
    plus.disabled=choice.selectedIndex===0;
    minus.disabled=choice.selectedIndex===levels.length-1;
    document.querySelector('#info').textContent=r.tiles+' tiles / '+r.width+' × '+r.height+' overview'+(mode==='fit'?' / Fit':'');
}
// file://でもF5時に解像度と表示中心を復元できるようURLのフラグメントに保存する。
function save(){
    const params=new URLSearchParams({level:String(current().level),mode,x:String(center[0]),y:String(center[1])});
    const hash='#'+params.toString();
    try{history.replaceState(null,'',hash)}catch(e){location.hash=hash}
}
function restore(){
    const p=new URLSearchParams(location.hash.slice(1));
    const index=levels.findIndex(r=>r.level===Number(p.get('level')));
    if(index<0)return;
    choice.selectedIndex=index;
    mode=p.get('mode')==='fit'?'fit':'zoom';
    const x=Number(p.get('x')),y=Number(p.get('y'));
    if(p.has('x')&&p.has('y')&&Number.isFinite(x)&&Number.isFinite(y)){
        const r=mode==='fit'?current():finest;
        center=[Math.max(r.bounds[0],Math.min(r.bounds[2],x)),Math.max(r.bounds[1],Math.min(r.bounds[3],y))];
    }else if(mode==='fit')center=midpoint(current());
}
function select(index){
    if(index<0||index>=levels.length)return;
    // Fitは現在の生タイル領域を調べるための表示。解像度切替では通常の地理座標中心へ戻す。
    if(mode==='fit')center=midpoint(finest);
    mode='zoom';choice.selectedIndex=index;drag=null;touches.clear();pinch=null;
    draw();save();
}
function step(direction){
    const index=choice.selectedIndex+direction;
    if(index<0||index>=levels.length)return;
    select(index);
}
function wheelZoom(e){
    if(e.ctrlKey||!e.deltaY)return;
    e.preventDefault();
    step(e.deltaY<0?-1:1);
}
view.addEventListener('wheel',wheelZoom,{passive:false});
choice.onchange=()=>select(choice.selectedIndex);
plus.onclick=()=>step(-1);minus.onclick=()=>step(1);
document.querySelector('#fit').onclick=()=>{
    mode='fit';center=midpoint(current());drag=null;touches.clear();pinch=null;draw();save();
};
// 再描画は元の復号画像を再配置するだけで、解像度や中心座標を変更しない。
document.querySelector('#redraw').onclick=()=>{draw(true);save()};
function coords(e){
    const b=view.getBoundingClientRect(),p=ppm();
    if(!(p>0))return;
    const x=center[0]+(e.clientX-b.left-view.clientWidth/2)/p;
    const y=center[1]-(e.clientY-b.top-view.clientHeight/2)/p;
    document.querySelector('#coords').textContent='Lat '+(Math.atan(Math.sinh(y/R))*180/Math.PI).toFixed(6)+'°, Lon '+(x/R*180/Math.PI).toFixed(6)+'°';
}
function clampCenter(x,y){
    const [w,s,E,n]=(mode==='fit'?current():finest).bounds;
    return [Math.max(w,Math.min(E,x)),Math.max(s,Math.min(n,y))];
}
function gestureMetrics(){
    const [a,b]=[...touches.values()];
    return {x:(a.x+b.x)/2,y:(a.y+b.y)/2,distance:Math.hypot(a.x-b.x,a.y-b.y)};
}
function startTouchDrag(id,point){
    drag={id,x:point.x,y:point.y,center:[...center]};pinch=null;
}
function changePinch(){
    const next=gestureMetrics(),p=ppm(),b=view.getBoundingClientRect();
    if(!pinch||!(p>0)||next.distance<8)return;
    // ピンチ中心の地理座標を基準に、離散的なAT5解像度を選ぶ。途中で指を離してもジャンプしない。
    const gx=center[0]+(pinch.x-b.left-view.clientWidth/2)/p;
    const gy=center[1]-(pinch.y-b.top-view.clientHeight/2)/p;
    const ratio=next.distance/pinch.distance;
    let target=choice.selectedIndex;
    if(ratio>=1.4)target=Math.max(0,target-1);
    else if(ratio<=1/1.4)target=Math.min(levels.length-1,target+1);
    if(ratio>=1.4||ratio<=1/1.4)pinch.distance=next.distance;
    if(target!==choice.selectedIndex){choice.selectedIndex=target;mode='zoom'}
    const q=ppm();
    center=clampCenter(gx-(next.x-b.left-view.clientWidth/2)/q,gy+(next.y-b.top-view.clientHeight/2)/q);
    pinch.x=next.x;pinch.y=next.y;draw();save();
}
view.addEventListener('pointerdown',e=>{
    if(e.button!==0||!(ppm()>0))return;
    if(e.pointerType==='touch'){
        if(touches.size>=2)return;
        touches.set(e.pointerId,{x:e.clientX,y:e.clientY});view.setPointerCapture(e.pointerId);
        if(touches.size===1){startTouchDrag(e.pointerId,touches.get(e.pointerId));coords(e)}
        else{drag=null;pinch=gestureMetrics();pinch.distance=Math.max(pinch.distance,8)}
        return;
    }
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,center:[...center]};
    view.setPointerCapture(e.pointerId);
});
view.addEventListener('pointermove',e=>{
    if(e.pointerType==='touch'){
        if(!touches.has(e.pointerId))return;
        touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
        if(touches.size===2){changePinch();return}
    }
    if(drag&&e.pointerId===drag.id){
        const p=ppm();
        center=clampCenter(drag.center[0]-(e.clientX-drag.x)/p,drag.center[1]+(e.clientY-drag.y)/p);
        draw();save();
    }
    coords(e);
});
function endDrag(e){
    if(touches.has(e.pointerId)){
        touches.delete(e.pointerId);pinch=null;drag=null;
        if(touches.size===1){const [id,point]=touches.entries().next().value;startTouchDrag(id,point)}
        return;
    }
    if(drag&&e.pointerId===drag.id)drag=null;
}
for(const name of ['pointerup','pointercancel','lostpointercapture'])view.addEventListener(name,endDrag);
const viewerHelp=document.querySelector('#viewerHelp'),viewerHelpDialog=document.querySelector('#viewerHelpDialog');
if(viewerHelp&&viewerHelpDialog){
    viewerHelp.onclick=()=>viewerHelpDialog.showModal();
    document.querySelector('#viewerHelpClose').onclick=()=>viewerHelpDialog.close();
}
window.addEventListener('resize',()=>draw());
restore();draw();save();</script></html>"""
    target = destination/"index.html"
    from html import escape
    if title != "AT5 Map Viewer":
        page = page.replace("AT5 Map Viewer",escape(title)).replace("Decoded AT5 raster","Decoded stage raster").replace("AT5 raster overview","Intermediate raster overview (not an AT5 file)")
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
