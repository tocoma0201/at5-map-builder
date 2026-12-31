"""Optional Chromium UI smoke test; only synthetic map tiles, no conversion or network.

See MOBILE_LAYOUT.md for usage.
"""
import argparse, io, sys, tempfile, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent))
from at5_map_builder_ui import render_html
from at5_map_viewer import export_viewer
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--leaflet-dir',type=Path,required=True,help='Directory containing Leaflet 1.9.4 leaflet.js and leaflet.css')
parser.add_argument('--chromium',help='Optional Chromium executable; otherwise use Playwright-installed Chromium')
parser.add_argument('--baseline-builder',type=Path,help='Optional pre-change Builder HTML')
parser.add_argument('--baseline-viewer',type=Path,help='Optional trusted local pre-change at5_map_viewer.py')
args=parser.parse_args()
tmp=Path(tempfile.mkdtemp(prefix='at5-phone-'))
class Tile:
 def __init__(self,c):self.c=c
 def image(self):
  im=Image.new('RGBA',(256,256),self.c)
  d=ImageDraw.Draw(im);d.line((0,100,256,150),fill='white',width=4);d.rectangle((30,30,130,110),outline='black',width=2)
  return im
levels={l:{(0,0):Tile(c),(1,0):Tile(c),(0,1):Tile(c),(1,1):Tile(c)} for l,c in [(1,'#94b9a0'),(2,'#779fad'),(4,'#d1bb83')]}
after=export_viewer(levels,tmp/'after')
htmls={'builder':render_html(False),'viewer':after.read_text(encoding='utf-8')}
if args.baseline_builder:
 htmls['builder-before']=args.baseline_builder.read_text(encoding='utf-8')
if args.baseline_viewer:
 import importlib.util
 spec=importlib.util.spec_from_file_location('old_viewer',args.baseline_viewer)
 old_viewer=importlib.util.module_from_spec(spec);spec.loader.exec_module(old_viewer)
 before=old_viewer.export_viewer(levels,tmp/'before')
 htmls['viewer-before']=before.read_text(encoding='utf-8')
im=Image.new('RGB',(256,256),'#d9e8dc');d=ImageDraw.Draw(im);d.line((0,240,80,120,150,150,256,50),fill='#89b3c6',width=22);d.line((0,10,256,240),fill='white',width=4)
for x in range(0,256,64):d.line((x,0,x,256),fill='#c1d6c7')
buf=io.BytesIO();im.save(buf,format='PNG');tile=buf.getvalue()
refs=args.leaflet_dir
if not all((refs/name).is_file() for name in ('leaflet.js','leaflet.css')):
 parser.error('--leaflet-dir must contain leaflet.js and leaflet.css')
state={'bbox':[35.14,139.13,35.33,139.59],'baseMap':'standard','zoom':16,'language':'ja','coordinateFormat':'DDM','backend':'native','at5Prefix':'PhoneTest','copyTo':'C:/maps','imcValid':False,'seabathyValid':False}
log={'running':False,'log':'','resultKey':'','logMode':''}
requests=[];settings_writes=[];errors=[];conflicts=[]
def route(r):
 from urllib.parse import urlsplit
 u=urlsplit(r.request.url);path=u.path
 if u.netloc=='unpkg.com' and path.endswith('leaflet.js'):r.fulfill(path=str(refs/'leaflet.js'),content_type='application/javascript');return
 if u.netloc=='unpkg.com' and path.endswith('leaflet.css'):r.fulfill(path=str(refs/'leaflet.css'),content_type='text/css');return
 if path[1:] in htmls:r.fulfill(body=htmls[path[1:]],content_type='text/html');return
 if re.fullmatch(r'/level-\d+\.png',path):r.fulfill(path=str(after.parent/path[1:]),content_type='image/png');return
 if path=='/state' and r.request.method=='GET':r.fulfill(json=state);return
 if path=='/state':settings_writes.append(r.request.post_data_json);r.fulfill(json={'saved':True});return
 if path=='/chart-conflicts':r.fulfill(json={'files':conflicts,'signature':'a'*64,'destination':state['copyTo']});return
 if path=='/log':r.fulfill(json=log);return
 if path=='/version-check':r.fulfill(json={'newer':None});return
 if path in ['/build','/powershell']:
  requests.append((path,r.request.post_data_json));log.update(running=True,log='Processing raster...',resultKey='buildRunning',logMode='background' if path=='/build' else 'terminal');r.fulfill(status=202,json={'started':True});return
 r.fulfill(body=tile,content_type='image/png')
sessions={}
def touch(page, points, kind):
 if page not in sessions:sessions[page]=page.context.new_cdp_session(page)
 cdp=sessions[page]
 cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[{'x':x,'y':y,'id':i,'radiusX':3,'radiusY':3,'force':1} for i,x,y in points]})
def wait(page):page.wait_for_timeout(350)
def check_no_overflow(page):
 assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),page.evaluate('({w:document.documentElement.scrollWidth,inner:innerWidth})')
def bounds(page,selector):return page.locator(selector).bounding_box()
def ctx(browser,w,h,mobile=False):
 c=browser.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile,device_scale_factor=1)
 c.route('**/*',route);p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));return c,p
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=args.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 # Exact desktop before/after render using the same fixtures.
 c,p=ctx(browser,1366,900)
 for name in ['builder','viewer']:
  if name+'-before' not in htmls:continue
  p.goto('http://at5.test/'+name+'-before');wait(p);b=p.screenshot()
  p.goto('http://at5.test/'+name);wait(p);a=p.screenshot()
  ib=Image.open(io.BytesIO(b)).convert('RGB');ia=Image.open(io.BytesIO(a)).convert('RGB')
  diff=ImageChops.difference(ib,ia);box=diff.getbbox(); print('desktop diff',name,box)
  if box:diff.save(tmp/(name+'-diff.png'))
  print('changed pixels',sum(1 for px in (diff.get_flattened_data() if hasattr(diff,'get_flattened_data') else diff.getdata()) if any(px)),'max channel delta',max(x[1] for x in diff.getextrema()))
  assert max(diff.getextrema()[0][1],diff.getextrema()[1][1],diff.getextrema()[2][1])<=4, f'desktop {name} visual diff {box}'
 p.goto('http://at5.test/builder');wait(p);assert p.locator('#runPowerShell').is_visible();p.locator('#runPowerShell').click();p.wait_for_timeout(150)
 assert requests[-1][0]=='/powershell' and 'command' in requests[-1][1]
 log.update(running=False,log='',resultKey='',logMode='')
 c.close()
 for w,h in [(320,568),(390,844),(844,390),(412,915)]:
  c,p=ctx(browser,w,h,True);p.goto('http://at5.test/builder');wait(p);check_no_overflow(p)
  assert p.locator('#phoneTabs').is_visible() and not p.locator('#settingsPanel').is_visible()
  assert bounds(p,'#map')['height']>=130,(w,h,bounds(p,'#map'))
  p.screenshot(path=tmp/f'builder-{w}x{h}-map.png')
  p.locator('#phoneMenuTab').tap();wait(p);assert p.locator('#settingsPanel').is_visible();check_no_overflow(p)
  assert p.locator('#phoneEngine').is_visible() and not p.locator('#backend').is_visible()
  assert not p.locator('#imcSettings').is_visible() and not p.locator('#seabathySettings').is_visible()
  p.locator('[data-phone-help="mapZoom"]').tap();assert p.locator('#phoneHelpDialog').is_visible();assert len(p.locator('#phoneHelpText').inner_text())>20;p.locator('#phoneHelpClose').tap()
  p.screenshot(path=tmp/f'builder-{w}x{h}-menu.png')
  p.locator('#phoneMapTab').tap();wait(p)
  if w==390:
   p.locator('#phoneSelectMode').tap();m=bounds(p,'#map');x,y=m['x']+m['width']*.25,m['y']+m['height']*.25
   old=p.locator('#bbox').input_value()
   touch(p,[(0,x,y)],'touchStart');touch(p,[(0,x+100,y+130)],'touchMove');touch(p,[],'touchEnd');wait(p)
   assert p.locator('#bbox').input_value()!=old,(p.locator('#bbox').input_value(),old)
   p.locator('#phoneSelectMode').tap();p.locator('#phoneMenuTab').tap();p.locator('#language').select_option('en');wait(p)
   assert p.locator('#phoneMenuTab').inner_text()=='Menu'
   p.locator('[data-phone-help="mapZoom"]').tap();assert 'Increasing ZL' in p.locator('#phoneHelpText').inner_text();p.locator('#phoneHelpClose').tap()
   p.locator('#language').select_option('ja');wait(p)
   conflicts[:]=['PhoneTest_3DTexture_1.at5','PhoneTest_SOURCE_NOTICES.txt']
   before=len(requests)
   def cancel_replace(dialog):
    assert 'PhoneTest_3DTexture_1.at5' in dialog.message
    dialog.dismiss()
   p.once('dialog',cancel_replace);p.locator('#phoneBuild').tap();wait(p)
   assert len(requests)==before
   p.once('dialog',lambda dialog:dialog.accept());p.locator('#phoneBuild').tap();p.wait_for_timeout(200)
   assert requests[-1][1]['overwrite'] is True and requests[-1][1]['expectedChart']=='a'*64
   conflicts.clear()
   assert requests[-1][0]=='/build' and 'command' not in requests[-1][1] and requests[-1][1]['backend']=='native';assert p.locator('#phoneLogPanel').is_visible();assert p.locator('#phoneBuild').is_disabled()
   log.update(running=False,log='ERROR: synthetic conversion error',resultKey='buildFailed',logMode='background')
   p.wait_for_timeout(1500);assert 'synthetic conversion error' in p.locator('#phoneLogText').inner_text();assert not p.locator('#phoneBuild').is_disabled()
   p.screenshot(path=tmp/'builder-error.png');log.update(running=False,log='',resultKey='',logMode='')
  p.goto('http://at5.test/viewer');wait(p);check_no_overflow(p)
  assert bounds(p,'#view')['height']>=130,(w,h,bounds(p,'#view'))
  assert p.locator('#viewerHelp').is_visible();p.locator('#viewerHelp').tap();assert p.locator('#viewerHelpDialog').is_visible();p.locator('#viewerHelpClose').tap()
  if w==390:
   p.locator('#minus').tap();assert p.locator('#level').input_value()=='2'
   m=bounds(p,'#view');x=m['x']+m['width']/2;y=m['y']+m['height']/2
   touch(p,[(0,x-35,y),(1,x+35,y)],'touchStart');touch(p,[(0,x-85,y),(1,x+85,y)],'touchMove');touch(p,[],'touchEnd');wait(p)
   assert p.locator('#level').input_value()=='1',p.locator('#level').input_value()
  p.screenshot(path=tmp/f'viewer-{w}x{h}.png');c.close();print('phone passed',w,h)
 for w,h in [(768,1024),(1024,768),(834,1194)]:
  c,p=ctx(browser,w,h,True);p.goto('http://at5.test/builder');wait(p);check_no_overflow(p)
  assert not p.locator('#phoneTabs').is_visible() and p.locator('#settingsPanel').is_visible() and p.locator('#map').is_visible()
  assert p.locator('#backend').is_visible() and p.locator('#backend option').count()==3
  assert bounds(p,'#map')['x']>=bounds(p,'#settingsPanel')['width']-1
  p.goto('http://at5.test/viewer');wait(p);assert not p.locator('#viewerHelp').is_visible();check_no_overflow(p);c.close();print('iPad passed',w,h)
 # Saved desktop engines must remain stored but invisible and unusable on phone.
 for engine in ('imc','seabathy'):
  state.update(backend=engine,imcValid=False,seabathyValid=False)
  c,p=ctx(browser,390,844,True);p.goto('http://at5.test/builder');wait(p)
  assert not p.locator('#imcDialog').is_visible() and not p.locator('#seabathyDialog').is_visible()
  p.locator('#phoneMenuTab').tap();wait(p)
  assert p.locator('#phoneEngine').is_visible() and not p.locator('#backend').is_visible()
  assert not p.locator('#imcPanel').is_visible() and not p.locator('#seabathyPanel').is_visible()
  p.locator('#language').select_option('en');wait(p)
  assert 'backend' not in settings_writes[-1] and 'imcExe' not in settings_writes[-1] and 'seabathyExe' not in settings_writes[-1]
  p.locator('#phoneBuild').tap();wait(p)
  assert requests[-1][0]=='/build' and requests[-1][1]['backend']=='native'
  log.update(running=False,log='done',resultKey='buildDone',logMode='background');p.wait_for_timeout(1500)
  p.set_viewport_size({'width':1366,'height':900});wait(p)
  assert p.locator('#backend').is_visible() and p.locator('#backend').input_value()==engine
  assert p.locator('#backend option').count()==3
  assert p.locator('#imcPanel' if engine=='imc' else '#seabathyPanel').is_visible()
  log.update(running=False,log='',resultKey='',logMode='');c.close();print('desktop engine preserved',engine)
 state.update(backend='native')
 # Developer-tools resizing, same document.
 c,p=ctx(browser,1366,900);p.goto('http://at5.test/builder');wait(p);p.set_viewport_size({'width':390,'height':844});wait(p);assert p.locator('#phoneTabs').is_visible();p.set_viewport_size({'width':1366,'height':900});wait(p);assert not p.locator('#phoneTabs').is_visible();assert p.locator('#settingsPanel').is_visible();c.close()
 browser.close()
 print('screenshots',tmp,'errors',errors);assert not errors,errors
