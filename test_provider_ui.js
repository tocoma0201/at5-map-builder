// 画面の提供元切替・入力検証をオフラインで確認する。実際のJSを実行し、DOM/Leaflet/通信だけ代替。
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const testMode=process.argv.includes('--test');
const html = execFileSync(process.env.PYTHON || 'python', ['-c',
    'from at5_map_builder_ui import render_html; print(render_html('+ (testMode?'True':'False') +'))'], {encoding:'utf8'});
const regions=JSON.parse(execFileSync(process.env.PYTHON || 'python',['-c',
    'import json; from map_providers import REGIONS; print(json.dumps(REGIONS))'],{encoding:'utf8'}));
if(!testMode)regions.LOCAL={ui_label:{ja:'ローカル画像（全地域）',en:'Local imagery (any region)'}};
const presets=testMode?JSON.parse(execFileSync(process.env.PYTHON || 'python',['-c',
    'import json; from map_providers import BASE_MAPS,test_preset; print(json.dumps({s:test_preset(s) for s in BASE_MAPS}))'],{encoding:'utf8'})):null;
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length, 1);
const elements = {};
function element(id) {
    return elements[id] ||= {
        value:'', textContent:'', dataset:{}, listeners:{},
        options:[], classList:{toggle(){}, contains(){return false;}},
        addEventListener(name, fn){this.listeners[name]=fn;},
        setAttribute(){}, showModal(){}, close(){}
    };
}
for (const id of ['baseMap','mapCountry','mapZoom']) {
    const options = html.match(new RegExp('<select[^>]*id="'+id+'"[^>]*>([\\s\\S]*?)</select>'))[1];
    element(id).options = Array.from(options.matchAll(/<option value="([^"]+)"/g), m=>({value:m[1]}));
}
const layers = [];
let lastFit = null, currentZoom = 12;
const zoomChanges = [];
const map = {
    on(){}, setView(){}, fitBounds(bounds, options){lastFit={bounds,options}}, invalidateSize(){}, getZoom(){return currentZoom;},
    setZoom(z, options){currentZoom=z;zoomChanges.push({z,options})}, removeLayer(layer){const i=layers.indexOf(layer);if(i>=0)layers.splice(i,1);}
};
function layer(url, options, kind) {
    return {url,options,kind,on(){return this;},addTo(){layers.push(this);return this;}};
}
const tileLayer=(u,o)=>layer(u,o,'xyz');
tileLayer.wms=(u,o)=>layer(u,o,'wms');
let localResponse=null;
let confirms=0, builds=[], approve=true;
let conflictFiles=[], conflictChecks=0;
const chartSignature="a".repeat(64);
const stateSaves=[];
let imcResponse=null, pickerResponse=null, seaResponse=null, viewerCalls=0;
const documentListeners={};
const context = vm.createContext({
    document:{getElementById:element,querySelectorAll(){return [];},documentElement:{},addEventListener(name,fn){documentListeners[name]=fn}},
    URLSearchParams,
    L:{map:()=>map,tileLayer,imageOverlay:(u,b)=>layer(u,b,"image"),rectangle:()=>({addTo(){return this;},setBounds(){}})},
    confirm(){confirms++;return approve;}, setTimeout(){},
    fetch:async (url, opts={})=>{
        if(url==='/local-imagery-preview')return {ok:!!localResponse,json:async()=>localResponse||{error:'no folder'}};
        if(url==='/version-check')throw Error('offline');
        if(url==='/imc-settings'&&imcResponse){
            if(imcResponse=== 'offline')throw Error('offline');
            return {ok:!imcResponse.error,json:async()=>imcResponse};
        }
        if(url==='/select-imc-exe'&&pickerResponse)return {ok:false,json:async()=>pickerResponse};
        if(url==='/seabathy-settings')return {ok:!seaResponse.error,json:async()=>seaResponse};
        if(url==='/open-at5-viewer'){viewerCalls++;return {ok:true,json:async()=>({opened:true})}}
        if(url==='/chart-conflicts'){conflictChecks++;return {ok:true,json:async()=>({files:conflictFiles,signature:chartSignature})}}
        if(url==='/powershell'||url==='/build')builds.push(JSON.parse(opts.body));
        if(url==='/state'&&opts.method==='POST')stateSaves.push(JSON.parse(opts.body));
        return {ok:true,json:async()=>url==='/state'&&!opts.method?{
            baseMap:'standard',bbox:[35.14,139.13,35.33,139.59],
            zoom:17, viewAt5:true, language:'en',imcValid:true, imcExe:'C:/imc.exe',
            templateSap:'C:/sample.sap', backend:'native', at5Prefix:'Production', seabathyExe:'', seabathyValid:false, copyTo:'F:/ShadedRelief',
            ...(testMode?presets.standard:{baseMap:'uy_imagery',bbox:[-34.925,-56.19,-34.91,-56.17]})
        }:url==='/log'?{running:false}:{}};
    }
});
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function select(source){
    element('baseMap').value=source;
    element('baseMap').onchange();
    const country=vm.runInContext('selectedSource().region', context);
    assert.equal(element('mapCountry').value,country);
}
function selectCountry(country){
    element('mapCountry').value=country;
    element('mapCountry').onchange();
    assert.equal(element('mapCountry').value,country);
}
function bbox(value){
    element('bbox').value=value;
    element('bbox').listeners.keydown({key:'Enter',preventDefault(){}});
}
// ARとUYの提供範囲は重複する。国を往復したときは座標も切り替え、
// 同一国内の標準地図・画像切替では任意の選択範囲を維持する。
function checkRioDeLaPlataSwitch(){
    function checkDefault(country,source){
        const a=regions[country].default_bbox;
        assert.equal(element('bbox').value,a.map(n=>n.toFixed(6)).join(', '));
        assert.equal(JSON.stringify(lastFit.bounds),JSON.stringify([[a[0],a[1]],[a[2],a[3]]]));
        assert.match(element('command').value,new RegExp("'"+source+"'"));
        for(const v of a)assert(element('command').value.includes("'"+v.toFixed(6)+"'"));
    }
    const ar='-34.606000, -58.378000, -34.591000, -58.358000';
    const uy='-34.925000, -56.190000, -34.910000, -56.170000';
    select('ar_standard');checkDefault('AR','ar_standard');
    bbox(ar);select('ar_satellite');assert.equal(element('bbox').value,ar);
    select('uy_standard');checkDefault('UY','uy_standard');
    bbox(uy);select('uy_imagery');assert.equal(element('bbox').value,uy);
    select('ar_standard');checkDefault('AR','ar_standard');
    assert.match(layers[0].url,/capabaseargenmap/);
    select('uy_standard');checkDefault('UY','uy_standard');
}
(async()=>{
    vm.runInContext(scripts[0][1],context);
    await flush();
    assert.equal(element('baseMap').options.length,testMode?12:13);
    assert.equal(element('backend').value,'native');
    assert.equal(element('viewAt5').checked,true);
    assert.match(element('command').value, /'--view-at5'/);
    assert.equal(element('imcPanel').hidden,true);
    assert.equal(element('seabathyPanel').hidden,true);
    assert.equal(element('mapNameLabel').dataset.i18n,'mapNameRequired');
    const originalOptions=element('baseMap').options.map(o=>o.value);
    const countries=['JP','CA','US','AU','AR','UY',...(!testMode?['LOCAL']:[])];
    assert.deepEqual(element('mapCountry').options.map(o=>o.value),countries);
    assert.deepEqual(element('mapCountry').options.map(o=>o.textContent),countries.map(c=>regions[c].ui_label.en));
    // 保存された地図（国の先頭以外も含む）は国メニュー導入後もそのまま復元する。
    if(!testMode){
        assert.equal(element('baseMap').value,'uy_imagery');
        assert.equal(element('mapCountry').value,'UY');
        assert.equal(element('bbox').value,'-34.925000, -56.190000, -34.910000, -56.170000');
        assert.match(layers[0].url,/ORTOFOTOS_2019/);
        select('standard');
    }else assert.equal(element('mapCountry').value,'JP');
    assert.match(layers[0].url,/gsi\.go\.jp/);
    assert.match(element('command').value, /'standard'/);
    assert.equal(element('versionNotice').hidden,true);
    // IMC設定の失敗は、Pythonの日本語ログではなくUIの選択言語で表示する。
    element('backend').value='imc';element('backend').onchange();
    element('imcSettings').onclick();
    element('imcPath').value='';
    await element('saveImc').onclick();
    assert.match(element('imcPathError').textContent,/Enter the path/);
    element('imcPath').value='F:/Cade/InsightMapCreator.exe';
    imcResponse={error:'Sample ZIPも見つかりません',errorKey:'imcSampleMissing',paths:['F:/Cade','F:/Cade/IMC']};
    await element('saveImc').onclick();
    assert.match(element('imcPathError').textContent,/Neither the Sample ZIP/);
    assert.match(element('imcPathError').textContent,/Searched locations:/);
    assert.match(element('imcPathError').textContent,/F:\/Cade\/IMC/);
    assert.doesNotMatch(element('imcPathError').textContent,/見つかりません/);
    element('language').value='ja';await element('language').onchange();
    assert.match(element('imcPathError').textContent,/確認した場所:/);
    assert.deepEqual(element('mapCountry').options.map(o=>o.textContent),countries.map(c=>regions[c].ui_label.ja));
    assert.equal(element('mapCountry').value,'JP');
    element('language').value='en';await element('language').onchange();
    assert.match(element('imcPathError').textContent,/Searched locations:/);
    for(const [key,pattern] of [['imcExecutableMissing',/InsightMapCreator.exe was not found/],['imcSampleInvalid',/no usable Raster Mode/],['unknown',/Could not configure IMC/]]){
        imcResponse={error:'日本語の詳細',errorKey:key,paths:['F:/Cade']};
        await element('saveImc').onclick();
        assert.match(element('imcPathError').textContent,pattern);
        assert.doesNotMatch(element('imcPathError').textContent,/日本語/);
        assert.equal(element('saveImc').disabled,false);
    }
    imcResponse='offline';await element('saveImc').onclick();
    assert.match(element('imcPathError').textContent,/communicate with the local server/);
    pickerResponse={error:'日本語の詳細'};await element('browseImc').onclick();
    assert.match(element('imcPathError').textContent,/Could not open the file picker/);
    imcResponse={imcExe:'C:/imc.exe',templateSap:'C:/sample.sap'};
    await element('saveImc').onclick();
    assert.equal(element('imcPathError').textContent,'');
    assert.equal(element('imcStatus').textContent,'IMC configured');
    imcResponse=null;pickerResponse=null;
    // 内製版には外部変換器のパスが不要。元に戻すと従来のIMC設定を利用する。
    const oldName=element('mapName').value;
    element('mapName').value='NativeTest';
    element('backend').value='native';element('backend').onchange();
    assert.match(element('command').value, /'--backend' 'native'/);
    assert.doesNotMatch(element('command').value, /'--(?:seabathy|decoder|imc)-exe'/);
    assert.equal(element('imcPanel').hidden,true);
    assert.equal(element('seabathyPanel').hidden,true);
    element('viewAt5').checked=true;element('viewAt5').onchange();
    assert.match(element('command').value, /'--view-at5'/);
    await flush();
    assert.equal(stateSaves.at(-1).viewAt5,true);
    element('viewAt5').checked=false;element('viewAt5').onchange();
    assert.doesNotMatch(element('command').value, /'--view-at5'/);
    await flush();
    assert.equal(stateSaves.at(-1).viewAt5,false);
    element('backend').value='seabathy';
    element('backend').onchange();
    assert.equal(element('imcPanel').hidden,true);
    assert.equal(element('seabathyPanel').hidden,false);
    assert.equal(element('command').value,'');
    element('seabathyExe').value='C:/sat2at5.exe';
    element('cancelSeabathy').onclick();
    assert.equal(element('command').value,'');
    element('seabathySettings').onclick();
    assert.equal(element('seabathyExe').value,'');
    element('seabathyExe').value='C:/sat2at5.exe';
    seaResponse={error:'missing'};await element('saveSeabathy').onclick();
    assert.equal(element('command').value,'');
    seaResponse={seabathyExe:'C:/sat2at5.exe'};await element('saveSeabathy').onclick();
    assert.match(element('command').value, /'--backend' 'seabathy'/);
    element('mapName').value=oldName;
    element('backend').value='imc';element('backend').onchange();
    assert.match(element('command').value, /'--imc-exe'/);
    assert.doesNotMatch(element('command').value, /'--(?:seabathy|decoder)-exe'/);
    assert.equal(element('imcPanel').hidden,false);
    assert.equal(element('seabathyPanel').hidden,true);
    await element('openAt5Viewer').onclick();
    assert.equal(viewerCalls,1);

    if(testMode){
        assert.match(html, /id="testModeBanner"/);
        assert.doesNotMatch(html, /id="testModeBanner"[^>]*hidden/);
        const banner=element('testModeBanner');
        banner.hidden=false; // 起動時のHTMLにhidden属性はない
        let prevented=0;
        const press=(key,extra={})=>documentListeners.keydown({key,preventDefault(){prevented++},...extra});
        const originalCommand=element('command').value;
        press('F8');
        assert.equal(banner.hidden,true);
        assert.equal(element('command').value,originalCommand);
        press('F8',{repeat:true});
        assert.equal(banner.hidden,true);
        press('F8',{isComposing:true});
        press('F8',{ctrlKey:true});
        press('F7');
        assert.equal(banner.hidden,true);
        assert.equal(prevented,2);
        press('F8');
        assert.equal(banner.hidden,false);
        press('F8');
        assert.equal(banner.hidden,true);
        // 非表示中も地図名は提供元別に変更する。その他は通常画面同様の動作。
        bbox('35.200,139.010,35.210,139.020');
        element('mapName').value='Capture';element('mapName').oninput();
        element('mapZoom').value='15';element('mapZoom').onchange();
        element('lakeContours').checked=false;element('lakeContours').onchange();
        select('aerial');
        assert.equal(element('bbox').value,'35.200000, 139.010000, 35.210000, 139.020000');
        assert.equal(element('mapName').value,presets.aerial.at5Prefix);
        assert.equal(element('mapZoom').value,'15');
        assert.equal(element('lakeContours').checked,false);
        select('cbmt');
        assert.match(element('bbox').value,/50\.214233/);
        assert.equal(element('mapName').value,presets.cbmt.at5Prefix);
        assert.equal(element('mapZoom').value,'15');
        assert.equal(element('lakeContours').checked,false);
        assert.match(element('command').value,/map-test-ui-/);
        checkRioDeLaPlataSwitch();
        // 撮影用表示でも全12提供元の出力名が固有で、コマンドに反映されること。
        const hiddenNames=new Set();
        for(const source of ['standard','aerial','cbmt','ca_satellite','usgs_topo','usgs_imagery','au_topo','au_satellite','ar_standard','ar_satellite','uy_standard','uy_imagery']){
            select(source);
            const name=element('mapName').value;
            assert.equal(name,presets[source].at5Prefix);
            assert.match(element('command').value,new RegExp("'"+name+"'"));
            assert(!hiddenNames.has(name));
            hiddenNames.add(name);
            assert.equal(element('mapZoom').value,'15');
            assert.equal(element('lakeContours').checked,false);
        }
        element('mapName').value='Capture';element('mapName').oninput();
        assert.match(element('command').value,/'Capture'/);
        const capturedCommand=element('command').value;
        press('F8');
        assert.equal(banner.hidden,false);
        assert.equal(element('command').value,capturedCommand);
        assert.equal(element('mapName').value,'Capture');
        function checkPreset(source){
            const p=presets[source];
            assert.equal(element('bbox').value,p.bbox.map(n=>n.toFixed(6)).join(', '));
            assert.equal(element('mapName').value,p.at5Prefix);
            assert.equal(element('mapZoom').value,String(p.zoom));
            assert.equal(element('lakeContours').checked,p.lakeContours);
            assert.match(element('command').value,/map-test-ui-/);
            assert.match(element('command').value,new RegExp(p.at5Prefix));
        }
        select('standard');checkPreset('standard');
        assert.equal(element('copyTo').value,'F:/ShadedRelief');
        for(const source of ['aerial','cbmt','ca_satellite','usgs_topo','usgs_imagery','au_topo','au_satellite','ar_standard','ar_satellite','uy_standard','uy_imagery','standard']){
            select(source);checkPreset(source);
            assert.equal(banner.hidden,false);
            assert.equal(lastFit.options.animate,false);
            assert.equal(lastFit.options.maxZoom,presets[source].zoom);
            assert.equal(JSON.stringify(lastFit.bounds),JSON.stringify([[presets[source].bbox[0],presets[source].bbox[1]],[presets[source].bbox[2],presets[source].bbox[3]]]));
            if(source==='cbmt'){
                assert.equal(layers.at(-1).options.maxNativeZoom,17);
                assert.equal(layers.at(-1).options.maxZoom,18);
                currentZoom=18;
                const before=zoomChanges.length;
                element('lakeContours').onchange();
                assert.equal(zoomChanges.length,before);
            }
        }
        bbox('35.200,139.010,35.210,139.020');
        element('mapName').value='TestEdited'; element('mapName').oninput();
        element('mapZoom').value='15';element('mapZoom').onchange();
        element('lakeContours').checked=false;element('lakeContours').onchange();
        element('copyTo').value='G:/ShadedRelief';element('copyTo').onchange();
        element('command').value+='; Write-Host TestEdited';
        await element('runPowerShell').onclick();await flush();
        assert.equal(builds.length,1);
        assert.equal(builds[0].at5Prefix,'TestEdited');
        assert.equal(builds[0].zoom,15);
        assert.equal(builds[0].lakeContours,false);
        assert.deepEqual(builds[0].bbox,[35.2,139.01,35.21,139.02]);
        assert.equal(builds[0].copyTo,'G:/ShadedRelief');
        assert.match(builds[0].command,/Write-Host TestEdited/);
        select('usgs_imagery');checkPreset('usgs_imagery');
        approve=false;await element('runPowerShell').onclick();assert.equal(builds.length,1);
        approve=true;await element('runPowerShell').onclick();await flush();
        assert.equal(builds.length,2);assert.match(builds[1].command,/--confirm-imagery-rights/);
        select('standard');checkPreset('standard');
        // 国メニューからも同じテストプリセットを適用する。
        for(const [country,source] of [['CA','cbmt'],['US','usgs_topo'],['AU','au_topo'],['AR','ar_standard'],['UY','uy_standard'],['JP','standard']]){
            selectCountry(country);checkPreset(source);
        }
        assert.deepEqual(element('baseMap').options.map(o=>o.value),originalOptions);
        assert.equal(element('copyTo').value,'G:/ShadedRelief');
        console.log('Device test mode UI passed (all 12 presets, edits, build, rights, reset, F8 screenshot mode).');
        return;
    }
    assert.doesNotMatch(html,/id="testModeBanner"/);
    assert.equal(documentListeners.keydown,undefined);
    assert.doesNotMatch(element('command').value,/map-test-ui-/);
    element('lakeContours').checked=true; element('lakeContours').onchange();
    assert.match(layers.at(-1).url,/lake1/);
    element('mapName').value='Production';element('mapName').oninput();
    select('aerial'); assert(layers.some(l=>l.url.includes('seamlessphoto')));
    assert.equal(element('mapName').value,'Production');
    select('cbmt'); assert.match(layers[0].url,/CBMT/);
    assert.equal(layers[0].kind,'wms');
    assert.match(element('bbox').value,/50\.214233/);
    assert.match(layers.at(-1).url,/manitoba-contours/);
    assert.equal(layers.at(-1).options.maxNativeZoom,17);
    assert.equal(layers.at(-1).options.maxZoom,18);
    select('ca_satellite'); assert.match(layers[0].url,/eox\.at/);
    assert.equal(layers[0].options.maxNativeZoom,14);
    assert.match(element('command').value, /--lake-contours/);
    select('usgs_topo'); assert.match(layers[0].url,/USGSTopo/);
    assert.equal(element('lakeContours').checked,false);
    assert.equal(element('lakeContours').disabled,true);
    assert.match(element('centerCoordinate').textContent,/W /);
    select('usgs_imagery'); assert.match(layers[0].url,/USGSImageryOnly/);
    assert.equal(element('mapZoom').value,'16');
    assert.equal(element('mapZoom').options.find(o=>o.value==='17').disabled,true);
    bbox('61.18,-149.95,61.23,-149.85');
    await element('runPowerShell').onclick();
    assert.match(element('status').textContent,/restricted/);
    assert.equal(confirms,0); assert.equal(builds.length,0);
    bbox('24.88,-80.73,24.97,-80.60');
    approve=false; await element('runPowerShell').onclick();
    assert.equal(builds.length,0);
    approve=true; await element('runPowerShell').onclick(); await flush();
    assert.equal(confirms,2); assert.equal(builds.length,1);
    assert.match(builds[0].command,/--confirm-imagery-rights/);
    select('au_topo'); assert.match(layers[0].url,/NationalBaseMap/);
    assert.equal(layers[0].options.maxNativeZoom,16);
    const pyUrl=execFileSync(process.env.PYTHON||'python',['-c','from map_raster_source import tile_url; print(tile_url("au_topo",16,60301,39320))'],{encoding:'utf8'}).trim();
    const jsUrl=layers[0].getTileUrl({x:60301,y:39320,z:16});
    const pyQuery=new URL(pyUrl).searchParams,jsQuery=new URL(jsUrl).searchParams;
    for(const key of ['bboxSR','imageSR','size','format','transparent','f'])assert.equal(jsQuery.get(key),pyQuery.get(key));
    const pyBbox=pyQuery.get('bbox').split(',').map(Number),jsBbox=jsQuery.get('bbox').split(',').map(Number);
    for(let i=0;i<4;i++)assert(Math.abs(pyBbox[i]-jsBbox[i])<1e-7);
    assert.match(element('bbox').value,/-34\.050000/);
    assert.match(element('centerCoordinate').textContent,/S /);
    assert.match(element('centerCoordinate').textContent,/E /);
    assert.equal(element('lakeContours').disabled,true);
    assert.equal(element('lakeContours').checked,false);
    assert.doesNotMatch(element('command').value,/--lake-contours/);
    assert.equal(element('mapZoom').options.find(o=>o.value==='17').disabled,false);
    const auBox=element('bbox').value;
    select('au_satellite'); assert.match(layers[0].url,/eox\.at/);
    assert.equal(layers[0].options.maxNativeZoom,14);
    assert.equal(element('bbox').value,auBox);
    assert.equal(element('lakeContours').disabled,true);
    assert.match(element('command').value,/'au_satellite'/);
    select('ar_standard'); assert.match(layers[0].url,/capabaseargenmap.*\{-y\}/);
    assert.equal(layers[0].options.maxNativeZoom,16);
    assert.match(element('centerCoordinate').textContent,/S /);
    assert.match(element('centerCoordinate').textContent,/W /);
    assert.equal(element('lakeContours').disabled,true);
    approve=false; await element('runPowerShell').onclick(); assert.equal(builds.length,1);
    approve=true; await element('runPowerShell').onclick(); await flush();
    assert.equal(builds.length,2); assert.match(builds[1].command,/--confirm-imagery-rights/);
    select('ar_satellite'); assert.equal(layers[0].options.maxNativeZoom,14);
    select('uy_standard'); assert.match(layers[0].url,/capa_base_ideuy_ideuy/);
    select('uy_imagery'); assert.match(layers[0].url,/ORTOFOTOS_2019.*\{z\}\/\{y\}\/\{x\}/);
    assert.equal(layers[0].options.maxNativeZoom,17);
    assert.equal(element('lakeContours').disabled,true);
    assert.match(element('command').value,/'uy_imagery'/);
    select('standard');checkRioDeLaPlataSwitch();
    select('standard'); assert.match(element('bbox').value,/35\.140000/);
    assert.equal(element('lakeContours').disabled,false);
    assert.equal(element('mapZoom').options.find(o=>o.value==='17').disabled,false);
    element('language').value='ja'; await element('language').onchange();
    assert.match(element('baseMap').options[0].textContent,/国土地理院/);
    // 全ての国を選択し、元地図メニューの既存順の先頭に切り替える。
    for(const [country,source] of [['CA','cbmt'],['US','usgs_topo'],['AU','au_topo'],['AR','ar_standard'],['UY','uy_standard'],['JP','standard']]){
        selectCountry(country);
        assert.equal(element('baseMap').value,source);
        assert.equal(element('bbox').value,regions[country].default_bbox.map(n=>n.toFixed(6)).join(', '));
        assert.match(element('command').value,new RegExp("'"+source+"'"));
        await flush();
        assert.equal(stateSaves.at(-1).baseMap,source);
        assert(!('mapCountry' in stateSaves.at(-1)));
    }
    assert.deepEqual(element('baseMap').options.map(o=>o.value),originalOptions);
    select('usgs_imagery');
    assert.equal(element('mapCountry').value,'US');
    element('language').value='en';await element('language').onchange();
    assert.equal(element('baseMap').value,'usgs_imagery');
    assert.equal(element('mapCountry').value,'US');
    select('local_imagery');
    assert.equal(element('localImageryPanel').hidden,false);
    assert.equal(element('lakeContours').disabled,true);
    assert.equal(element('command').value,'');
    localResponse={bounds:[29.7,-93,30.1,-92.8],initial_bbox:[29.99,-92.95,30.01,-92.93],
        files:36,crs:['EPSG:26915'],resolutions:[[1,1]],signature:'0123456789abcdef',url:'/local-preview/test.png',tile_url:'/local-preview/test/{z}/{x}/{y}.png'};
    element('localFolder').value="C:/Test's Imagery/2015";
    await element('scanLocal').onclick();
    await flush();
    assert.equal(layers[0].kind,'xyz');
    assert.equal(layers[0].url,localResponse.tile_url);
    assert.equal(layers[0].options.noWrap,true);
    assert.deepEqual(JSON.parse(JSON.stringify(lastFit.bounds)),[[29.7,-93],[30.1,-92.8]]);
    assert.equal(element('fitLocal').hidden,false);
    const oldBbox=element('bbox').value;
    element('fitLocal').onclick();
    assert.equal(element('bbox').value,oldBbox);
    assert.deepEqual(JSON.parse(JSON.stringify(lastFit.bounds)),[[29.7,-93],[30.1,-92.8]]);
    assert.match(element('localInfo').textContent,/36.*EPSG:26915/);
    assert.match(element('command').value, /--local-imagery.*Test''s Imagery/);
    assert.doesNotMatch(element('command').value,/--base-map/);
    assert.match(element('command').value,/map-ui-local-0123456789ab/);
    element('localFolder').value='C:/New';
    element('localFolder').oninput();
    assert.equal(element('command').value,'');
    select('standard');
    assert.equal(element('localImageryPanel').hidden,true);
    assert.match(layers[0].url,/gsi\.go\.jp/);
    // All three engines: confirmation is per-build, cancel does not launch anything.
    const startCount=builds.length;
    select('standard');
    element('mapName').value='ReplaceMap';element('mapName').oninput();
    for(const backend of ['native','seabathy','imc']){
        element('backend').value=backend;element('backend').onchange();
        conflictFiles=['ReplaceMap_3DTexture_1.at5','ReplaceMap_SOURCE_NOTICES.txt'];
        approve=false;await element('runPowerShell').onclick();await flush();
        const before=builds.length;
        approve=true;await element('runPowerShell').onclick();await flush();
        assert.equal(builds.length,before+1);
        assert.equal(builds.at(-1).backend,backend);
        assert.equal(builds.at(-1).overwrite,true);
        assert.match(builds.at(-1).command,/'--overwrite'/);
        assert.match(builds.at(-1).command,/'--expected-chart'/);
        assert.doesNotMatch(element('command').value,/'--overwrite'/);
        approve=false;await element('runPowerShell').onclick();await flush();
        assert.equal(builds.length,before+1);
    }
    assert.equal(builds.length,startCount+3);
    // Smartphone uses validated arguments, not the editable desktop command.
    element('backend').value='native';element('backend').onchange();
    approve=false;await vm.runInContext('runBuild(true)',context);await flush();
    assert.equal(builds.length,startCount+3);
    approve=true;await vm.runInContext('runBuild(true)',context);await flush();
    assert.equal(builds.length,startCount+4);
    assert.equal(builds.at(-1).backend,'native');assert.equal(builds.at(-1).overwrite,true);
    assert.equal(builds.at(-1).expectedChart,chartSignature);assert.equal(builds.at(-1).command,undefined);
    conflictFiles=[];await element('runPowerShell').onclick();await flush();
    assert.equal(builds.length,startCount+5);assert.equal(builds.at(-1).overwrite,undefined);
    assert.doesNotMatch(builds.at(-1).command,/'--overwrite'/);
    assert.ok(conflictChecks>=9);
    assert.equal(vm.runInContext('messages.ja.nativeOption',context),'内製Python');
    assert.equal(vm.runInContext('messages.ja.seabathyOption',context),'SeaBathy');
    assert.equal(vm.runInContext('messages.en.nativeOption',context),'Native Python');
    assert.equal(vm.runInContext('messages.en.seabathyOption',context),'SeaBathy');
    console.log('Provider UI regression passed (12 online maps, 6 countries, local imagery, saved source, overlays, rights and locale).');
})().catch(error=>{console.error(error);process.exitCode=1;});
