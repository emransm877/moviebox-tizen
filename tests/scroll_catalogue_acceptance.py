"""Owned fixture browser evidence, not physical Samsung or Android TV evidence."""
import json, threading
from functools import partial
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from ui_acceptance import ROOT, STUB, QuietHandler
OUT=ROOT.parent/'browse-integration';OUT.mkdir(exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(ROOT/'app')))
threading.Thread(target=server.serve_forever,daemon=True).start()
checks={};errors=[]
fixture=STUB+"""
MovieBoxAPI.prototype.home=function(){return Promise.resolve({items:Array.from({length:100},(_,i)=>Object.assign({},i%2?movie:series,{subjectId:'home-'+i,title:'Story '+i}))});};
"""
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True)
  page=browser.new_page(viewport={'width':2560,'height':1440})
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.route('**/js/api.js',lambda r:r.fulfill(content_type='text/javascript',body=fixture))
  page.route('**/$WEBAPIS/**',lambda r:r.fulfill(content_type='text/javascript',body=''))
  page.route('https://api.github.com/**',lambda r:r.fulfill(content_type='application/json',body='{}'))
  page.route('**/releases/download/**',lambda r:r.abort())
  page.goto(f'http://127.0.0.1:{server.server_port}/')
  page.locator('.poster-card').first.wait_for()
  page.evaluate('MovieBoxTV.carousel.loaded=true')
  page.wait_for_function("document.querySelectorAll('.poster-card').length>12")
  checks['large_discover_fills_beyond_twelve']=page.locator('.poster-card').count()
  for i in range(12):
   page.evaluate("document.getElementById('main-content').scrollTop=100000")
   page.wait_for_timeout(70)
  assert page.locator('.poster-card').count()==100
  assert page.locator('#more-button').is_hidden()
  checks['discover_scroll_exposes_all_hundred_unique_fixture_titles']=True
  page.locator('[data-nav=movies]').click()
  page.wait_for_function("document.querySelectorAll('.poster-card').length===24")
  assert page.locator('#more-button').is_hidden()
  assert page.evaluate('__catalogueCalls.length')==2
  checks['movies_auto_pages_once_per_page_without_more_button']=True
  geo=page.evaluate("""(()=>{const a=document.querySelector('#filter-genre').getBoundingClientRect(),b=document.querySelector('#apply-filters').getBoundingClientRect(),c=document.querySelector('#reset-filters').getBoundingClientRect();return [a.y,b.y,c.y]})()""")
  assert max(geo)-min(geo)<5,geo
  checks['filter_apply_reset_share_single_row']=geo
  page.screenshot(path=str(OUT/'movies-2560.png'))
  page.evaluate("MovieBoxTV.state.history={'movie1:0:0':{subject:movie,position:1000,duration:100000,updated:3},'series1:1:1':{subject:series,position:2000,duration:100000,updated:2}};MovieBoxTV.browse('history')")
  page.locator('#history-select').click();page.locator('#history-all').click();page.locator('#history-remove').click()
  assert page.locator('.poster-card').count()==0
  assert page.locator('#history-done').is_hidden()
  assert page.locator('#history-undo').is_visible()
  page.locator('#history-undo').click();assert page.locator('.poster-card').count()==2
  checks['bulk_remove_exits_selection_and_undo_restores']=True
  page.locator('#history-select').click();page.locator('.poster-card').first.click();page.locator('#history-remove').click()
  page.wait_for_timeout(8300)
  assert page.locator('#history-undo').is_hidden()
  assert page.locator('#history-select').is_visible()
  checks['undo_expires_without_restart']=True
  page.locator('#history-select').click();page.locator('.poster-card').first.click();page.locator('#history-remove').click()
  page.locator('[data-nav=home]').click();Movie=None
  page.evaluate("MovieBoxTV.browse('history')")
  assert page.locator('#history-undo').is_hidden()
  checks['navigation_clears_transient_removal_state']=True
  # Duplicate-only pages must not cause an endless background request loop.
  page.evaluate("MovieBoxTV.catalogueStore.entries={};MovieBoxAPI.prototype.catalogue=function(kind,f,p){window.__duplicateCalls=(window.__duplicateCalls||0)+1;return Promise.resolve({items:[movie],hasMore:true,nextPage:p+1});};MovieBoxTV.browse('movies')")
  page.wait_for_timeout(600)
  assert page.evaluate('__duplicateCalls')==2
  assert page.locator('#more-button').is_visible()
  checks['duplicate_only_pages_stop_with_explicit_fallback']=True
  # A short failed page has a retry affordance even when there is no scrollbar.
  page.evaluate("MovieBoxTV.catalogueStore.entries={};MovieBoxAPI.prototype.catalogue=function(){return Promise.reject(Error('owned offline fixture'));};MovieBoxTV.browse('tv')")
  page.wait_for_timeout(250)
  assert page.locator('#more-button').is_visible()
  assert page.locator('#more-button').inner_text()=='Retry loading'
  checks['offline_short_catalogue_exposes_retry']=True
  page.evaluate("MovieBoxAPI.prototype.catalogue=function(k,f,p){window.__retriedPage=p;return Promise.resolve({items:[series],hasMore:false});}")
  page.locator('#more-button').click();page.wait_for_timeout(180)
  assert page.evaluate('__retriedPage')==1
  assert page.locator('#more-button').is_hidden()
  checks['initial_failure_retry_retries_page_one']=True
  page.evaluate("MovieBoxTV.catalogueStore.entries={};MovieBoxAPI.prototype.catalogue=function(){return Promise.reject(Error('owned failure'));};MovieBoxTV.browse('movies')")
  page.wait_for_timeout(180)
  page.evaluate("MovieBoxAPI.prototype.catalogue=function(){return Promise.resolve({items:[movie],hasMore:false});}")
  page.locator('#apply-filters').click();page.wait_for_timeout(180)
  assert page.locator('#more-button').is_hidden()
  checks['new_filter_clears_failed_paging_state']=True
  page.evaluate("MovieBoxAPI.prototype.search=function(){return Promise.reject(Error('owned search failure'));};MovieBoxTV.browse('search')")
  page.locator('#search-input').fill('first');page.locator('#search-go').click();page.wait_for_timeout(180)
  page.evaluate("MovieBoxAPI.prototype.search=function(){return Promise.resolve({items:[movie],hasMore:false});};void 0")
  page.locator('#search-input').fill('next');page.locator('#search-go').click();page.wait_for_timeout(180)
  assert page.locator('#more-button').is_hidden()
  checks['new_query_clears_failed_paging_state']=True
  assert not errors,errors
  browser.close()
finally:
 server.shutdown()
 result={'scope':'Headless Edge / owned API fixture / mocked AVPlay, not physical TV','checks':checks,'errors':errors,'passed':len(checks)==12 and not errors}
 (OUT/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps(result,indent=2))
