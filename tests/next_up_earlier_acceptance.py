"""Real DOM/remote input with owned API/AVPlay fixtures, not hardware evidence."""
import json,threading,hashlib,argparse
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from ui_acceptance import STUB,QuietHandler,ROOT
parser=argparse.ArgumentParser();parser.add_argument('--app-root',type=Path);parser.add_argument('--output',type=Path);args=parser.parse_args()
APP=args.app_root or ROOT/'app'
OUT=args.output or ROOT/'verification/next-up-earlier';OUT.mkdir(parents=True,exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(APP)))
threading.Thread(target=server.serve_forever,daemon=True).start()
checks={};errors=[]
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True)
  def start(subject='series',season=1,episode=1):
   page=browser.new_page(viewport={'width':1920,'height':1080})
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.route('**/js/api.js',lambda r:r.fulfill(content_type='text/javascript',body=STUB))
   page.route('**/$WEBAPIS/**',lambda r:r.fulfill(content_type='text/javascript',body=''))
   page.route('https://api.github.com/**',lambda r:r.fulfill(content_type='application/json',body='{}'))
   page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('.poster-card').first.wait_for()
   page.evaluate('(name)=>MovieBoxTV.openDetail(window[name])',subject)
   page.wait_for_function('!document.getElementById("watch-button").disabled')
   if subject!='movie':
    page.locator('#season-select').select_option(str(season));page.locator(f'#episodes [data-episode="{episode}"]').click()
   else:page.locator('#watch-button').click()
   page.wait_for_function('MovieBoxTV.player.active && nativeState==="PLAYING"')
   page.evaluate('nativePosition=1200;MovieBoxTV.player.tick(nativePosition)')
   return page
  def tick(page,value):page.evaluate('(n)=>{nativePosition=n;MovieBoxTV.player.tick(n);}',value)
  page=start();tick(page,29999);assert page.locator('#next-up').is_hidden()
  before=page.evaluate('__avcalls.filter(c=>c[0]==="open").length')
  tick(page,30000);assert page.locator('#next-up').is_visible()
  assert page.evaluate('document.activeElement.id')=='next-up-play'
  style=page.locator('#next-up').evaluate('el=>({right:getComputedStyle(el).right,bottom:getComputedStyle(el).bottom,width:getComputedStyle(el).width})')
  assert style=={'right':'60px','bottom':'280px','width':'430px'},style
  page.screenshot(path=str(OUT/'prompt-focused.png'))
  page.keyboard.press('Enter');page.wait_for_function('MovieBoxTV.player.active&&MovieBoxTV.player.options.episode===2&&nativeState==="PLAYING"')
  assert page.evaluate('__avcalls.filter(c=>c[0]==="open").length')==before+1
  checks['threshold_one_minute_earlier_same_position_focus_and_OK_plays_next_once']=True;page.close()
  page=start();tick(page,30000)
  page.locator('#next-up-hide').focus();tick(page,31000);assert page.evaluate('document.activeElement.id')=='next-up-hide'
  page.locator('#play-pause').focus();tick(page,32000);assert page.evaluate('document.activeElement.id')=='play-pause'
  tick(page,10000);assert page.locator('#next-up').is_hidden();tick(page,33000)
  assert page.locator('#next-up').is_visible() and page.evaluate('document.activeElement.id')=='play-pause'
  checks['repeated_ticks_and_seek_recross_do_not_steal_focus']=True
  page.locator('#next-up-hide').click();tick(page,95000);assert page.locator('#next-up').is_hidden() and page.evaluate('nativeState')=='PLAYING'
  checks['dismissal_keeps_playback_and_prompt_hidden_for_current_episode']=True;page.close()
  page=start();page.locator('#episode-browser').click();tick(page,30000)
  assert page.locator('#episode-drawer').is_visible() and page.locator('#next-up').is_hidden()
  page.keyboard.press('Escape');tick(page,31000)
  assert page.locator('#next-up').is_visible() and page.evaluate('document.activeElement.id')=='next-up-play'
  checks['drawer_defers_first_prompt_focus_until_closed']=True;page.close()
  page=start();page.evaluate('MovieBoxTV.navigation.openPicker(document.getElementById("quality-select"))');tick(page,30000)
  assert page.locator('.remote-picker').is_visible() and page.locator('#next-up').is_hidden()
  page.keyboard.press('Escape');tick(page,31000);assert page.evaluate('document.activeElement.id')=='next-up-play'
  checks['picker_defers_first_prompt_focus_until_closed']=True;page.close()
  for overlay in ('player-more','volume-popover'):
   page=start();page.evaluate('(id)=>document.getElementById(id).hidden=false',overlay);tick(page,30000)
   assert page.locator('#next-up').is_hidden()
   page.evaluate('(id)=>document.getElementById(id).hidden=true',overlay);tick(page,31000)
   assert page.evaluate('document.activeElement.id')=='next-up-play';page.close()
  checks['more_and_volume_overlay_do_not_lose_focus_to_prompt']=True
  page=start();page.evaluate('MovieBoxTV.player.stream.creditsStartMs=70000');tick(page,9999)
  assert page.locator('#next-up').is_hidden();tick(page,10000);assert page.locator('#next-up').is_visible()
  checks['credits_metadata_threshold_advances_exact_minute']=True;page.close()
  page=start();page.evaluate('MovieBoxTV.player.duration=0');tick(page,0);assert page.locator('#next-up').is_hidden()
  page.evaluate('MovieBoxTV.player.duration=40000');tick(page,0)
  assert page.locator('#next-up').is_visible() and page.evaluate('document.activeElement.id')=='next-up-play'
  checks['short_duration_clamps_to_start_unknown_duration_never_prompts']=True;page.close()
  for args in [('movie',1,1),('series',2,8)]:
   page=start(*args);tick(page,99000);assert page.locator('#next-up').is_hidden();page.close()
  checks['movies_and_final_series_episode_never_offer_nonexistent_next']=True
  page=start();page.locator('#play-pause').focus();page.keyboard.press('Escape')
  assert page.locator('#player-page').is_hidden();tick(page,99000);assert page.locator('#next-up').is_hidden()
  checks['left_player_route_rejects_late_progress_prompt']=True;page.close()
  assert not errors,errors
  browser.close()
  status='PASS'
except Exception:
 import traceback
 status='FAIL';errors.append(traceback.format_exc())
finally:
 result={'status':status,'app_root':str(APP),'scope':'Headless Edge actual DOM/navigation with owned AVPlay/API fixtures. When using Android assets this uses browser AVPlay fallback, not Android Media3. Samsung hardware and Android WebView hardware are unverified.','checks':checks,'errors':errors,'source_hashes':{n:hashlib.sha256((APP/n).read_bytes()).hexdigest() for n in ['js/app.js','js/series-policy.js','css/themes.css']}}
 (OUT/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8');server.shutdown();print(json.dumps(result,indent=2))
raise SystemExit(0 if status=='PASS' else 1)
