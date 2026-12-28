// node --test test_at5_viewer.js
// ブラウザーを必要としないViewerの操作ロジックの回帰テスト。
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const template = fs.readFileSync(path.join(__dirname, 'at5_map_viewer.py'), 'utf8')
    .match(/<script>([\s\S]*?)<\/script>/)[1];

function viewer(rows) {
    const choice = {
        options: [], selectedIndex: 0,
        add(option) { this.options.push(option); },
        get value() { return this.options[this.selectedIndex].value; }
    };
    const view = {
        clientWidth: 800, clientHeight: 600, scrollLeft: 0, scrollTop: 0,
        addEventListener(name, fn, options) {
            assert.equal(name, 'wheel');
            assert.equal(options.passive, false);
            this.wheel = fn;
        }
    };
    const img = {
        style: {},
        getBoundingClientRect() {
            const width = parseFloat(this.style.width);
            const height = parseFloat(this.style.height);
            return {width, height, left: Math.max(0, (view.clientWidth-width)/2)-view.scrollLeft,
                top: -view.scrollTop};
        }
    };
    const elements = {'#level': choice, '#view': view, '#map': img,
        '#fit': {}, '#plus': {}, '#minus': {}, '#info': {}, '#coords': {}};
    vm.runInNewContext(template.replace('DATA', JSON.stringify(rows)), {
        document: {querySelector: selector => elements[selector]},
        Option: function(label,value) { this.label=label;this.value=value; }
    });
    function wheel(deltaY, ctrlKey=false) {
        let cancelled=false;
        view.wheel({deltaY,ctrlKey,clientX:400,clientY:300,
            preventDefault(){cancelled=true;}});
        return cancelled;
    }
    return {choice,view,img,elements,wheel,rect:()=>img.getBoundingClientRect()};
}
const row = (level, bounds=[0,0,2048,2048]) => ({
    level, src: 'level-'+level+'.png', width:1024,height:1024,tiles:16,bounds
});

test('ホイール上下で利用可能な実AT5解像度を切り替える',()=>{
    const v=viewer([row(1),row(2),row(8)]);
    assert.equal(v.choice.value,1);
    const before=v.rect().width;
    assert.equal(v.wheel(120),true);
    assert.equal(v.choice.value,2);
    assert.equal(v.img.src,'level-2.png');
    assert.equal(v.rect().width,before/2);
    v.wheel(120);
    assert.equal(v.choice.value,8);
    v.wheel(-120);
    assert.equal(v.choice.value,2);
    v.wheel(-120);
    assert.equal(v.choice.value,1);
    assert.equal(v.rect().width,before);
    assert.equal(v.wheel(120,true),false);
    assert.equal(v.choice.value,1);
    assert.equal(v.wheel(0),false);
});
test('単一解像度と両端では画像を拡大縮小し既存ボタンも動く',()=>{
    for(const rows of [[row(1)], [row(1),row(2)]]){
        const v=viewer(rows);
        const before=v.rect().width;
        v.wheel(-120);
        assert.equal(v.rect().width,before*1.5);
        assert.equal(v.choice.value,1);
        v.choice.selectedIndex=rows.length-1;
        v.choice.onchange();
        v.wheel(120);
        assert.equal(v.choice.value,rows.at(-1).level);
        assert.equal(v.rect().width,before/1.5);
        v.elements['#plus'].onclick();
        assert.equal(v.rect().width,before);
        v.elements['#minus'].onclick();
        assert.equal(v.rect().width,before/1.5);
        v.elements['#fit'].onclick();
        assert.equal(v.rect().width,before);
    }
});
test('投影範囲が異なっても表示倍率を地理座標当たりで引き継ぐ',()=>{
    const v=viewer([row(1),row(2,[-1024,-1024,3072,3072])]);
    v.wheel(-120);
    const before=v.rect().width;
    v.wheel(120);
    assert.equal(v.rect().width,before);
    assert.equal(v.choice.value,2);
    v.wheel(-120);
    assert.equal(v.rect().width,before);
    assert.equal(v.choice.value,1);
});
test('表示範囲内のカーソル位置を拡大後も維持する',()=>{
    const v=viewer([row(1)]);
    v.wheel(-120);
    const before=v.rect();
    const x=(400-before.left)/before.width;
    const y=(300-before.top)/before.height;
    v.wheel(-120);
    const after=v.rect();
    assert.ok(Math.abs((400-after.left)/after.width-x)<0.002);
    assert.ok(Math.abs((300-after.top)/after.height-y)<0.002);
});
