import json, threading
from functools import partial
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from ui_acceptance import ROOT, STUB, QuietHandler
server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(ROOT/'app')));threading.Thread(target=server.serve_forever,daemon=True).start()
checks=[]
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page()
  p.route('**/js/api.js',lambda r:r.fulfill(content_type='text/javascript',body=STUB))
  p.route('**/$WEBAPIS/**',lambda r:r.fulfill(content_type='text/javascript',body=''))
  p.route('https://api.github.com/**',lambda r:r.fulfill(content_type='application/json',body='{}'))
  p.route('**/releases/download/**',lambda r:r.abort())
  p.goto(f'http://127.0.0.1:{server.server_port}/');p.locator('.poster-card').first.wait_for();p.locator('[data-nav=movies]').click()
  for width in [1280,1920,2560]:
   p.set_viewport_size({'width':width,'height':1080});p.wait_for_timeout(80)
   boxes=p.locator('#catalogue-filter-fields select,#apply-filters,#reset-filters').evaluate_all('els=>els.map(e=>{let r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})')
   assert max(x['y'] for x in boxes)-min(x['y'] for x in boxes)<5,boxes
   assert all(x['h']>=44 for x in boxes)
   p.locator('#reset-filters').focus();p.wait_for_timeout(60)
   bounds=p.locator('#reset-filters').bounding_box();assert bounds['x']>=0 and bounds['x']+bounds['width']<=width
   checks.append({'viewport':width,'same_row':True,'minimum_target_44':True,'focus_reveals_actions':True})
  b.close()
finally:server.shutdown()
result={'checks':checks,'passed':len(checks)==3,'scope':'Browser geometry/focus, not physical remote'}
(ROOT.parent/'FILTER-RESPONSIVE.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
