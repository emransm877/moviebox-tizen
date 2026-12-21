"""Remote OK event routing through real navigation/player/inline handlers."""
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
import argparse,json,threading,hashlib
from playwright.sync_api import sync_playwright
from ui_acceptance import STUB,ROOT,QuietHandler
parser=argparse.ArgumentParser();parser.add_argument('--app-root',type=Path);parser.add_argument('--output',type=Path);parser.add_argument('--baseline',action='store_true');args=parser.parse_args()
APP=args.app_root or ROOT/'app';OUT=args.output or ROOT/'verification/remote-prompt-ok';OUT.mkdir(parents=True,exist_ok=True)
android_source=ROOT.parent/'moviebox-android-tv/platform/android-bootstrap.js'
android_dispatch=android_source.read_text(encoding='utf-8').split('  global.MovieBoxAndroidKey=',1)[1].split("\n  document.addEventListener('focusin'",1)[0]
server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(APP)));threading.Thread(target=server.serve_forever,daemon=True).start()
checks={};errors=[];traces={};status='FAIL'
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True)
  def start(hidden=True,prompt=True):
   page=browser.new_page(viewport={'width':1920,'height':1080});page.on('pageerror',lambda e:errors.append(str(e)))
   page.route('**/js/api.js',lambda r:r.fulfill(content_type='text/javascript',body=STUB))
   page.route('**/$WEBAPIS/**',lambda r:r.fulfill(content_type='text/javascript',body=''))
   page.route('https://api.github.com/**',lambda r:r.fulfill(content_type='application/json',body='{}'))
   page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('.poster-card').first.wait_for()
   page.evaluate('MovieBoxTV.openDetail(series)');page.wait_for_function('!document.getElementById("watch-button").disabled')
   page.locator('#episodes [data-episode="1"]').click();page.wait_for_function('MovieBoxTV.player.active&&nativeState==="PLAYING"')
   page.evaluate('''({hidden,prompt})=>{const app=MovieBoxTV;window.__routing=[];window.__promptClicks=0;window.__toggles=0;
    const nav=app.navigation,original=nav.onKey,toggle=app.player.toggle,button=document.getElementById('next-up-play'),click=button.onclick;
    document.addEventListener('keydown',e=>__routing.push({phase:'capture',key:e.key,keyCode:e.keyCode,target:e.target.id||e.target.nodeName,active:document.activeElement.id,hidden:app.player.page.classList.contains('controls-hidden')}),true);
    nav.onKey=function(e){__routing.push({phase:'navigation-before',active:document.activeElement.id});const result=original.call(this,e);__routing.push({phase:'navigation-after',prevented:e.defaultPrevented,active:document.activeElement.id,state:nativeState});return result;};
    app.player.toggle=function(){__toggles++;return toggle.apply(this,arguments);};
    button.onclick=function(){__promptClicks++;return click.apply(this,arguments);};
    app.player.page.classList.toggle('controls-hidden',hidden);app.player.page.focus();nativePosition=prompt?30000:1200;app.player.tick(nativePosition);
   }''',{'hidden':hidden,'prompt':prompt})
   if prompt:assert page.evaluate('document.activeElement.id')=='next-up-play'
   page.evaluate('(function(global){global.MovieBoxAndroidKey='+android_dispatch+'})(window)')
   return page
  def dispatch(page,shape,key='Enter',code=13,repeat=False):
   if shape=='trusted':page.keyboard.press(key);return
   if shape=='android':
    page.evaluate('({key,repeat})=>{MovieBoxAndroidKey(key,true,repeat);MovieBoxAndroidKey(key,false,false);}',{'key':key,'repeat':repeat});return
   page.evaluate('''({shape,key,code,repeat})=>{const target=shape==='document-code13'?document:document.activeElement;
    const options={bubbles:true,cancelable:true,keyCode:code,which:code,repeat};if(shape!=='keycode-only')options.key=key;
    if(shape==='enter-code13')options.code=key==='Enter'?'Enter':key;
    target.dispatchEvent(new KeyboardEvent('keydown',options));target.dispatchEvent(new KeyboardEvent('keyup',options));
   }''',{'shape':shape,'key':key,'code':code,'repeat':repeat})
  if args.baseline:
   for shape in ('trusted','keycode-only','enter-code13','document-code13','android'):
    page=start();dispatch(page,shape);page.wait_for_timeout(120)
    observed=page.evaluate('({state:nativeState,episode:MovieBoxTV.player.options.episode,clicks:__promptClicks,toggles:__toggles,routing:__routing})')
    traces[shape]=observed;assert observed['state']=='PAUSED' and observed['episode']==1 and observed['clicks']==0
    page.close()
   checks['old_hidden_controls_reproduces_pause_for_all_remote_shapes']=True;status='BASELINE FAILURE REPRODUCED'
  else:
   for hidden in (True,False):
    for shape in ('trusted','keycode-only','enter-code13','document-code13','android'):
     page=start(hidden);before=page.evaluate('__avcalls.filter(c=>c[0]==="open").length');dispatch(page,shape)
     page.wait_for_function('MovieBoxTV.player.options.episode===2&&MovieBoxTV.player.active&&nativeState==="PLAYING"')
     observed=page.evaluate('({state:nativeState,episode:MovieBoxTV.player.options.episode,clicks:__promptClicks,toggles:__toggles,routing:__routing,opens:__avcalls.filter(c=>c[0]==="open").length})')
     assert observed['clicks']==1 and observed['toggles']==0 and observed['opens']==before+1,observed
     assert observed['routing'][0]['phase']=='capture' and any(e.get('prevented') for e in observed['routing']),observed
     traces[str(hidden)+'-'+shape]=observed;page.close()
   checks['hidden_and_visible_remote_OK_shapes_activate_next_once_never_toggle']=True
   page=start();before=page.evaluate('__avcalls.filter(c=>c[0]==="seekTo").length')
   dispatch(page,'keycode-only','ArrowRight',39);assert page.evaluate('document.activeElement.id')=='next-up-hide'
   assert page.evaluate('__avcalls.filter(c=>c[0]==="seekTo").length')==before
   dispatch(page,'keycode-only');assert page.locator('#next-up').is_hidden() and page.evaluate('nativeState')=='PLAYING' and page.evaluate('__toggles')==0
   checks['hidden_prompt_arrows_navigate_and_Hide_OK_dismisses_without_seek_or_pause']=True;page.close()
   page=start();dispatch(page,'enter-code13',repeat=True);page.wait_for_timeout(40)
   assert page.evaluate('__promptClicks')==0 and page.evaluate('__toggles')==0 and page.evaluate('nativeState')=='PLAYING'
   dispatch(page,'enter-code13');page.wait_for_function('MovieBoxTV.player.options.episode===2')
   checks['held_OK_repeat_does_not_activate_then_fresh_OK_works']=True;page.close()
   page=start();dispatch(page,'keycode-only','MediaPlayPause',10252);assert page.evaluate('nativeState')=='PAUSED'
   dispatch(page,'keycode-only','MediaPlayPause',10252);assert page.evaluate('nativeState')=='PLAYING' and page.evaluate('MovieBoxTV.player.options.episode')==1
   checks['dedicated_media_playpause_keeps_intentional_transport_behavior']=True;page.close()
   page=start(prompt=False);dispatch(page,'keycode-only');assert page.evaluate('nativeState')=='PAUSED' and page.evaluate('__toggles')==1
   checks['hidden_canvas_OK_still_pauses_when_no_overlay_has_focus']=True;page.close()
   assert not errors,errors;status='PASS'
  browser.close()
except Exception:
 import traceback
 errors.append(traceback.format_exc())
finally:
 result={'status':status,'scope':'Actual shared navigation/player/inline handlers in Edge, owned API/AVPlay fixture. Android actual JS key-dispatch function extracted unchanged from platform source; not physical Samsung or Android Media3 evidence.','checks':checks,'traces':traces,'errors':errors,'source_hashes':{n:hashlib.sha256((APP/n).read_bytes()).hexdigest() for n in ['js/player.js','js/navigation.js','js/app.js','js/series-policy.js']},'android_key_dispatch_source_sha256':hashlib.sha256(android_source.read_bytes()).hexdigest()}
 (OUT/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8');server.shutdown();print(json.dumps({k:v for k,v in result.items() if k!='traces'},indent=2))
raise SystemExit(0 if status in ('PASS','BASELINE FAILURE REPRODUCED') else 1)
