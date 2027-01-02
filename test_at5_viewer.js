// node --test test_at5_viewer.js
// ブラウザーを必要としないViewerの操作ロジックの回帰テスト。
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const template = fs.readFileSync(path.join(__dirname, 'at5_map_viewer.py'), 'utf8')
    .match(/<script>([\s\S]*?)<\/script>/)[1];

function viewer(rows, hash='', rejectHistory=false) {
    const choice = {
        options: [], selectedIndex: 0,
        add(option) { this.options.push(option); },
        get value() { return this.options[this.selectedIndex].value; }
    };
    const listeners={}, windowEvents={};
    const view = {
        clientWidth: 800, clientHeight: 600, img:null, replacements:0,
        addEventListener(name, fn, options) {
            if(name==='wheel')assert.equal(options.passive,false);
            listeners[name]=fn;
        },
        replaceChildren(img){this.img=img;this.replacements++},
        getBoundingClientRect(){return {left:0,top:0}},
        setPointerCapture(){}
    };
    const elements = {'#level':choice, '#view':view,
        '#fit':{}, '#redraw':{}, '#plus':{}, '#minus':{}, '#info':{}, '#coords':{}};
    const location={hash};
    vm.runInNewContext(template.replace('DATA', JSON.stringify(rows)), {
        document:{querySelector:selector=>elements[selector],createElement:()=>({style:{},dataset:{}})},
        window:{addEventListener:(name,fn)=>windowEvents[name]=fn},
        Option:function(label,value){this.label=label;this.value=value},
        URLSearchParams,location,history:{replaceState(a,b,hash){
            if(rejectHistory)throw Error('file URL');
            location.hash=hash;
        }}
    });
    function wheel(deltaY,ctrlKey=false){
        let cancelled=false;
        listeners.wheel({deltaY,ctrlKey,preventDefault(){cancelled=true}});
        return cancelled;
    }
    return {choice,view,elements,location,wheel,listeners,windowEvents,
        click:id=>elements['#'+id].onclick(),
        rect:()=>Object.fromEntries(['left','top','width','height'].map(k=>[k,parseFloat(view.img.style[k])]))};
}
function row(level,bounds=[0,0,2048,2048]){
    return {level,src:'level-'+level+'.png',width:1024,height:1024,tiles:16,bounds};
}
// 各解像度で異なる世界座標のタイル境界（アルゼンチン付近の小領域）。
const rows=Array.from({length:14},(_,i)=>{
    const l=2**i, step=l*256, w=-6470100,s=-4092000,e=w+2040,n=s+1836;
    const bounds=[Math.floor(w/step)*step,Math.floor(s/step)*step,
        Math.ceil(e/step)*step,Math.ceil(n/step)*step];
    return row(l,bounds);
});
function centerOnScreen(v,r,x,y){
    const b=v.rect(),[w,s,e,n]=r.bounds;
    return [b.left+(x-w)*b.width/(e-w),b.top+(n-y)*b.height/(n-s)];
}
test('全14解像度を繰り返しても位置・倍率が変質せず上下限で停止する',()=>{
    const v=viewer(rows), first=v.rect(), hash=v.location.hash;
    const p=new URLSearchParams(hash.slice(1)),x=Number(p.get('x')),y=Number(p.get('y'));
    for(let pass=0;pass<10;pass++){
        for(const r of rows){
            assert.equal(v.choice.value,r.level);
            const [sx,sy]=centerOnScreen(v,r,x,y);
            assert.ok(Math.abs(sx-400)<1e-7 && Math.abs(sy-300)<1e-7);
            assert.ok(Math.abs(v.rect().width/(r.bounds[2]-r.bounds[0])-
                first.width/(rows[0].bounds[2]-rows[0].bounds[0])/r.level)<1e-10);
            if(r!==rows.at(-1))v.wheel(120);
        }
        const last=v.rect(),replacements=v.view.replacements;
        for(let i=0;i<100;i++)assert.equal(v.wheel(120),true);
        assert.deepEqual(v.rect(),last);
        assert.equal(v.view.replacements,replacements);
        assert.equal(v.elements['#minus'].disabled,true);
        for(let i=13;i>0;i--)v.wheel(-120);
        for(let i=0;i<100;i++)v.wheel(-120);
        assert.deepEqual(v.rect(),first);
        assert.equal(v.location.hash,hash);
        assert.equal(v.elements['#plus'].disabled,true);
    }
    assert.equal(v.wheel(120,true),false);
    assert.equal(v.wheel(0),false);
});
test('再描画・F5で解像度と位置、倍率が保持される',()=>{
    const v=viewer(rows);
    v.wheel(120);v.wheel(120);
    v.listeners.pointerdown({button:0,pointerId:1,clientX:400,clientY:300});
    v.listeners.pointermove({pointerId:1,clientX:425,clientY:315});
    v.listeners.pointerup({pointerId:1});
    const before=v.rect(),hash=v.location.hash,img=v.view.img;
    v.click('redraw');
    assert.notEqual(v.view.img,img);
    assert.equal(v.view.img.src,img.src);
    assert.deepEqual(v.rect(),before);
    assert.equal(v.location.hash,hash);
    for(const fallback of [false,true]){
        const restored=viewer(rows,hash,fallback);
        assert.equal(restored.choice.value,4);
        assert.deepEqual(restored.rect(),before);
        assert.equal(restored.location.hash,hash);
    }
    v.view.clientWidth=1000;v.view.clientHeight=700;v.windowEvents.resize();
    v.view.clientWidth=800;v.view.clientHeight=600;v.windowEvents.resize();
    assert.deepEqual(v.rect(),before);
});
test('Fitは選択中の生タイル全体を表示し、再描画と再読み込みでも維持する',()=>{
    const v=viewer(rows);
    v.choice.selectedIndex=13;v.choice.onchange();
    v.click('fit');
    const before=v.rect();
    assert.equal(Math.max(before.width,before.height),600);
    assert.equal(v.view.img.style.imageRendering,'pixelated');
    assert.equal(v.choice.value,8192);
    v.click('redraw');assert.deepEqual(v.rect(),before);
    assert.deepEqual(viewer(rows,v.location.hash).rect(),before);
    v.wheel(120);assert.deepEqual(v.rect(),before);
    v.click('plus');assert.equal(v.choice.value,4096);
    assert.equal(v.view.img.style.imageRendering,'auto');
});
test('単一解像度・欠番でもボタンとホイールが同じ上下限を使用する',()=>{
    for(const available of [[row(4)],[row(1),row(8)]]){
        const v=viewer(available),before=v.rect();
        v.click('plus');v.wheel(-120);assert.deepEqual(v.rect(),before);
        v.click('minus');assert.equal(v.choice.value,available.at(-1).level);
        const end=v.rect();v.click('minus');v.wheel(120);assert.deepEqual(v.rect(),end);
        v.click('plus');assert.deepEqual(v.rect(),before);
    }
});
if(process.env.AT5_VIEWER_HTML){
    test('実AT5から生成された概要の全解像度を往復する',()=>{
        const html=fs.readFileSync(process.env.AT5_VIEWER_HTML,'utf8');
        const actual=JSON.parse(html.match(/const levels=(.*?);const R=/)[1]);
        assert.equal(actual.length,14);
        const v=viewer(actual),before=v.rect();
        for(let i=0;i<20;i++)v.wheel(120);
        assert.equal(v.choice.value,8192);
        const end=v.rect();
        for(let i=0;i<20;i++)v.wheel(120);
        assert.deepEqual(v.rect(),end);
        for(let i=0;i<20;i++)v.wheel(-120);
        assert.equal(v.choice.value,1);
        assert.deepEqual(v.rect(),before);
    });
}

test('タッチのピンチとドラッグで解像度・座標を操作し、指を離してもジャンプしない',()=>{
    const v=viewer(rows);
    v.click('minus');v.click('minus');
    const event=(id,x,y)=>({pointerId:id,pointerType:'touch',button:0,clientX:x,clientY:y});
    v.listeners.pointerdown(event(1,365,300));
    v.listeners.pointerdown(event(2,435,300));
    v.listeners.pointermove(event(1,315,300));
    v.listeners.pointermove(event(2,485,300));
    assert.ok(v.choice.selectedIndex<2,'pinch out must select finer resolution');
    v.listeners.pointerup(event(2,485,300));
    const before=v.rect();
    v.listeners.pointermove(event(1,315,300));
    assert.deepEqual(v.rect(),before,'lifting one finger must not jump');
    v.listeners.pointermove(event(1,310,295));
    assert.notDeepEqual(v.rect(),before,'remaining finger pans');
    v.listeners.pointercancel(event(1,310,295));
    const stopped=v.rect();
    v.listeners.pointermove(event(1,280,260));
    assert.deepEqual(v.rect(),stopped,'cancel stops gesture');
    v.listeners.pointerdown(event(3,355,300));v.listeners.pointerdown(event(4,445,300));
    const prior=v.choice.selectedIndex;
    v.listeners.pointermove(event(3,390,300));v.listeners.pointermove(event(4,410,300));
    assert.ok(v.choice.selectedIndex>prior,'pinch in selects coarser');
    v.listeners.pointerup(event(3,390,300));v.listeners.pointerup(event(4,410,300));
    assert.equal(viewer(rows,v.location.hash).choice.value,v.choice.value);
});
