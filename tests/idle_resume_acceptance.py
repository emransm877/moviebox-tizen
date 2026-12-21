"""Real HTML media resume/seeks plus controlled TV transport and failure policy."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import json, threading, os
from playwright.sync_api import sync_playwright
from ui_acceptance import ROOT, STUB, QuietHandler
OUT=Path(os.environ.get('MOVIEBOX_IDLE_QA_OUT',str(ROOT/'verification/idle-resume')));OUT.mkdir(parents=True,exist_ok=True)
FIXTURE=Path(os.environ.get('MOVIEBOX_MEDIA_FIXTURE',str(Path.home()/'MovieBoxDesktop/verification/sintel-1080p.mp4')))
assert FIXTURE.is_file(), 'Required existing owned local media unavailable'
class Handler(QuietHandler):
 def do_GET(self):
  if self.path.split('?')[0]!='/fixture.mp4':return super().do_GET()
  size=FIXTURE.stat().st_size;start=0;end=size-1;partial=self.headers.get('Range')
  if partial:
   left,right=partial.removeprefix('bytes=').split('-',1);start=int(left);end=min(end,int(right)) if right else end
  self.send_response(206 if partial else 200);self.send_header('Content-Type','video/mp4');self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes')
  if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  self.end_headers()
  try:
   with FIXTURE.open('rb') as f:
    f.seek(start);remaining=end-start+1
    while remaining:
     data=f.read(min(65536,remaining))
     if not data:break
     self.wfile.write(data);remaining-=len(data)
  except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'app')))
threading.Thread(target=server.serve_forever,daemon=True).start();checks={};errors=[]
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True)
  page=browser.new_page(viewport={'width':1920,'height':1080})
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.add_init_script("window.clockOffset=0;const realNow=Date.now;Date.now=()=>realNow()+clockOffset;window.tizen={websetting:{setUserAgentString:function(agent,ok){ok();}}};")
  stub=STUB+"""
    window.fixtureCalls=[];window.holdRefresh=false;window.releaseRefresh=null;window.wrongCut=false;window.wrongQuality=false;window.refreshDuration=52;
    MovieBoxAPI.prototype.playback=function(subject,se,ep){fixtureCalls.push({id:subject.subjectId,se:se,ep:ep});
      const streams=[{id:'owned-'+fixtureCalls.length,url:location.origin+'/fixture.mp4?fresh='+fixtureCalls.length,resolutions:wrongQuality?720:1080,duration:wrongCut?refreshDuration+40:refreshDuration,size:14621544}];
      if(holdRefresh)return new Promise(resolve=>{releaseRefresh=()=>resolve(streams);});return Promise.resolve(streams);};
  """
  page.route('**/js/api.js',lambda r:r.fulfill(content_type='text/javascript',body=stub))
  page.route('**/$WEBAPIS/**',lambda r:r.fulfill(content_type='text/javascript',body=''))
  page.route('https://api.github.com/**',lambda r:r.fulfill(content_type='application/json',body='{}'))
  page.route('**/releases/download/**',lambda r:r.abort())
  page.goto(f'http://127.0.0.1:{server.server_port}/')
  page.wait_for_function('!!window.MovieBoxTV')
  page.evaluate('MovieBoxTV.openDetail(movie)')
  page.wait_for_function('!document.getElementById("watch-button").disabled')
  page.locator('#watch-button').click()
  page.wait_for_function('!MovieBoxTV.player.native&&!MovieBoxTV.player.preparing&&MovieBoxTV.player.video.videoWidth>0&&!MovieBoxTV.player.video.paused')
  checks['actual_html_fixture_decodes']=True
  page.evaluate('MovieBoxTV.player.pause();clockOffset+=119999;MovieBoxTV.player.play()')
  assert page.evaluate('fixtureCalls.length')==1
  checks['short_pause_has_no_source_request']=True
  page.evaluate('MovieBoxTV.player.pause();holdRefresh=true;clockOffset+=600000;MovieBoxTV.player.play();MovieBoxTV.player.play();MovieBoxTV.player.play()')
  page.wait_for_function('fixtureCalls.length===2')
  assert page.evaluate('MovieBoxTV.player.transportRecovering&&MovieBoxTV.player.video.paused')
  page.evaluate('MovieBoxTV.player.handleKey("MediaPause",{});holdRefresh=false;releaseRefresh()')
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.transportRecovering')
  assert page.evaluate('MovieBoxTV.player.paused&&MovieBoxTV.player.video.paused')
  checks['simulated_600s_refresh_is_single_flight_and_pending_pause_is_retained']=True
  page.evaluate('MovieBoxTV.player.play()')
  page.wait_for_function('!MovieBoxTV.player.video.paused')
  page.evaluate('MovieBoxTV.player.seek(18000,true)')
  page.wait_for_function('!MovieBoxTV.player.seekInFlight&&MovieBoxTV.player.position>=17500')
  before=page.evaluate('MovieBoxTV.player.position')
  page.evaluate('MovieBoxTV.player.pause();clockOffset+=120000;MovieBoxTV.player.play()')
  page.wait_for_function('fixtureCalls.length===3&&!MovieBoxTV.player.preparing&&!MovieBoxTV.player.video.paused')
  assert abs(page.evaluate('MovieBoxTV.player.position')-before)<2000
  assert page.evaluate('MovieBoxTV.player.stream.resolutions')==1080
  at=page.evaluate('MovieBoxTV.player.video.currentTime')
  page.wait_for_function('(at)=>MovieBoxTV.player.video.currentTime>at+.2',arg=at)
  checks['new_pause_has_independent_budget_same_quality_position_and_real_advancement']=True
  # Fit events operate on actual HTML video, separately from native enum mocks.
  page.locator('#video-fit').click();assert page.evaluate('MovieBoxTV.player.video.style.objectFit')=='cover'
  page.locator('#video-fit').click();assert page.evaluate('MovieBoxTV.player.video.style.objectFit')=='fill'
  page.locator('#video-fit').click();assert page.evaluate('MovieBoxTV.player.video.style.objectFit')=='contain'
  checks['movie_fit_button_cycles_actual_html_contain_cover_fill']=True
  page.evaluate("(()=>{const p=MovieBoxTV.player;p.open(Object.assign({},series,{subjectId:'series-hi',_audio_code:'hi'}),[{id:'owned-series',url:location.origin+'/fixture.mp4',resolutions:1080,duration:52}],{canonicalSubject:series,season:2,episode:4,position:12000,audioLanguage:'hi',quality:1080,engine:'auto'});})()")
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.seekInFlight&&!MovieBoxTV.player.video.paused')
  page.locator('#video-fit').click();assert page.evaluate('MovieBoxTV.player.video.style.objectFit')=='cover'
  checks['series_fit_button_uses_actual_html_event']=True
  page.evaluate('MovieBoxTV.player.pause();clockOffset+=600000;MovieBoxTV.player.play()')
  page.wait_for_function('fixtureCalls.length===4&&!MovieBoxTV.player.preparing&&!MovieBoxTV.player.video.paused')
  assert page.evaluate('fixtureCalls[3]')=={'id':'series-hi','se':2,'ep':4}
  assert page.evaluate('MovieBoxTV.player.options.audioLanguage')=='hi'
  checks['series_episode_audio_edition_and_quality_retained']=True
  # A refreshed different cut or missing selected quality must fail, not silently switch.
  for flag in ['wrongCut','wrongQuality']:
   page.evaluate(f'MovieBoxTV.player.pause();{flag}=true;clockOffset+=120000;MovieBoxTV.player.play()')
   page.wait_for_function('MovieBoxTV.player.transportFailed')
   assert page.evaluate('MovieBoxTV.player.video.paused')
   assert page.locator('#transport-retry').is_visible()
   page.evaluate(f'{flag}=false')
   page.locator('#transport-retry').click()
   page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.transportFailed&&!MovieBoxTV.player.video.paused')
  checks['different_cut_and_missing_quality_fail_safely_and_retry_recovers']=True
  # This is a real 12-second deadline wait, distinct from the simulated idle clock.
  old_source=page.evaluate('MovieBoxTV.player.stream.url')
  page.evaluate('MovieBoxTV.player.pause();holdRefresh=true;clockOffset+=120000;MovieBoxTV.player.play()')
  page.wait_for_function('MovieBoxTV.player.transportFailed',timeout=15000)
  page.evaluate('holdRefresh=false;releaseRefresh()')
  page.wait_for_timeout(150)
  assert page.evaluate('MovieBoxTV.player.transportFailed&&MovieBoxTV.player.video.paused')
  assert page.evaluate('MovieBoxTV.player.stream.url')==old_source
  page.locator('#transport-retry').click()
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.transportFailed&&!MovieBoxTV.player.video.paused')
  checks['refresh_deadline_rejects_late_result_and_explicit_retry_recovers']=True
  page.evaluate('MovieBoxTV.player.start(MovieBoxTV.player.stream,12000,true)')
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.seekInFlight&&MovieBoxTV.player.paused&&MovieBoxTV.player.video.paused')
  count=page.evaluate('fixtureCalls.length')
  assert page.evaluate('MovieBoxTV.player.transportPausedAt!==null')
  page.evaluate('clockOffset+=600000;MovieBoxTV.player.play();MovieBoxTV.player.play()')
  page.wait_for_function('(count)=>fixtureCalls.length===count+1&&!MovieBoxTV.player.preparing&&!MovieBoxTV.player.video.paused',arg=count)
  checks['stable_html_start_paused_then_long_idle_refreshes_once']=True
  # Native mock is a separate evidence lane: enum calls, episode and audio track.
  page.evaluate("(()=>{window.fitMethods=[];webapis.avplay.setDisplayMethod=x=>fitMethods.push(x);const p=MovieBoxTV.player;p.open(series,[{id:'native',url:'https://owned.invalid/native',resolutions:1080,duration:100}],{canonicalSubject:series,season:1,episode:2,position:10000,audioLanguage:'hi',quality:1080,engine:'native'});})()")
  page.wait_for_function('MovieBoxTV.player.native&&!MovieBoxTV.player.preparing&&!MovieBoxTV.player.seekInFlight')
  for _ in range(3):page.locator('#video-fit').click()
  assert set(page.evaluate('fitMethods')).issubset({'PLAYER_DISPLAY_MODE_LETTER_BOX','PLAYER_DISPLAY_MODE_FULL_SCREEN','PLAYER_DISPLAY_MODE_AUTO_ASPECT_RATIO'})
  assert page.evaluate('MovieBoxTV.player.options.audioLanguage')=='hi'
  checks['native_mock_uses_existing_fit_modes_without_fake_crop']=True
  page.evaluate('refreshDuration=100;MovieBoxTV.player.start(MovieBoxTV.player.stream,10000,true)')
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.seekInFlight&&MovieBoxTV.player.paused')
  count=page.evaluate('fixtureCalls.length')
  assert page.evaluate('MovieBoxTV.player.transportPausedAt!==null')
  page.evaluate('clockOffset+=600000;MovieBoxTV.player.play();MovieBoxTV.player.play()')
  page.wait_for_function('(count)=>fixtureCalls.length===count+1&&!MovieBoxTV.player.preparing&&!MovieBoxTV.player.seekInFlight&&!MovieBoxTV.player.paused',arg=count)
  checks['stable_native_mock_start_paused_then_long_idle_refreshes_once']=True
  page.evaluate('MovieBoxTV.player.pause();clockOffset+=600000;__seekDelay=250;MovieBoxTV.player.seek(18000,true)')
  before=page.evaluate('fixtureCalls.length')
  opens=page.evaluate('__avcalls.filter(x=>x[0]==="open").length')
  page.evaluate('MovieBoxTV.player.play();MovieBoxTV.player.play()')
  assert page.evaluate('fixtureCalls.length')==before
  assert page.evaluate('__avcalls.filter(x=>x[0]==="open").length')==opens
  page.wait_for_function('!MovieBoxTV.player.seekInFlight&&!MovieBoxTV.player.paused')
  checks['long_idle_play_during_native_seek_keeps_callback_owner_and_play_intent']=True
  page.evaluate("(()=>{const p=MovieBoxTV.player;__prepareDelay=250;p.start(p.stream,0,true);clockOffset+=600000;p.play();p.play();})()")
  assert page.evaluate('fixtureCalls.length')==before
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.seekInFlight&&!MovieBoxTV.player.paused')
  checks['long_idle_play_during_new_prepare_does_not_refresh_or_restart']=True
  # Exact zero and near-end positions are retained by the native mock; no real600s claim.
  page.evaluate('MovieBoxTV.player.pause();MovieBoxTV.player.position=0;refreshDuration=52;MovieBoxTV.player.stream.duration=52;clockOffset+=120000;MovieBoxTV.player.transportRecoveryCount=2;MovieBoxTV.player.play();MovieBoxTV.player.play()')
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.transportRecovering')
  assert page.evaluate('MovieBoxTV.player.transportRecoveryPosition')==0
  assert page.evaluate('MovieBoxTV.player.transportRecoveryCount')==1
  page.evaluate('MovieBoxTV.player.pause();MovieBoxTV.player.position=49000;clockOffset+=120000;MovieBoxTV.player.play()')
  page.wait_for_function('!MovieBoxTV.player.preparing&&!MovieBoxTV.player.transportRecovering&&!MovieBoxTV.player.seekInFlight')
  assert page.evaluate('MovieBoxTV.player.transportRecoveryPosition')==49000
  assert page.evaluate('MovieBoxTV.player.transportRecoveryCount')==1
  checks['zero_near_end_and_per_pause_budget_are_retained']=True
  # Deferred source result after navigation must not reopen either engine.
  page.evaluate('holdRefresh=true;MovieBoxTV.player.pause();clockOffset+=600000;MovieBoxTV.player.play()')
  page.wait_for_function('MovieBoxTV.player.transportRecovering&&!!releaseRefresh')
  page.evaluate('MovieBoxTV.player.stop();releaseRefresh()')
  page.wait_for_timeout(200)
  assert page.evaluate('!MovieBoxTV.player.active&&!MovieBoxTV.player.transportRecovering')
  checks['late_refresh_after_stop_cannot_restart_playback']=True
  assert not errors,errors
  page.screenshot(path=str(OUT/'final-stopped.png'))
  browser.close()
finally:
 server.shutdown()
 result={'scope':'Actual local HTML media decoding in HeadlessEdge; mocked Samsung agent/AVPlay separately labelled; elapsed600s/120s/shortpause simulated via Date.now offset, not actual600s wait. Real12s refresh deadline exercised.','checks':checks,'errors':errors,'passed':len(checks)==16 and all(checks.values()) and not errors}
 (OUT/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps(result,indent=2))
