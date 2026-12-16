"""Browser regression: serve actual render output on loopback and test scroll both ways.

Requires Playwright Python and Chromium (system Chrome can be selected with
CHROME_PATH). This is browser emulation, never an iPhone performance test.
"""
import hashlib
import json
import os
import re
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import urlopen
import sys
import time
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1]).resolve()
manifest = json.loads((root / 'frames/manifest.json').read_text())['frames']
assert len(manifest) >= 3
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/'
report = {'environment': 'Chromium desktop, mobile viewport emulation; not iOS Safari', 'http': {}, 'scenarios': []}

def scroll(page, fraction):
    page.evaluate('(p) => window.scrollTo(0, Math.round(p * (document.documentElement.scrollHeight - innerHeight)))', fraction)

def frame(page, i):
    page.wait_for_function('(i) => document.querySelector("#view").dataset.frame === String(i)', arg=i)
    data = page.locator('#view').evaluate('(c) => c.toDataURL()')
    return hashlib.sha256(data.encode()).hexdigest()

try:
    for path in ('', 'frames/manifest.json', 'tokyo.png', *('frames/' + n for n in manifest)):
        with urlopen(url + path, timeout=10) as response:
            assert response.status == 200
            report['http'][path or 'index.html'] = {'status': response.status, 'bytes': len(response.read())}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None,
                                    args=['--no-sandbox'])
        try:
            for width,height in [(390,844),(820,1180)]:
                page = browser.new_page(viewport={'width':width,'height':height}, device_scale_factor=2, is_mobile=True, has_touch=True)
                errors=[]; image_requests=[]
                page.on('request',lambda request: image_requests.append(request.url) if request.resource_type=='image' else None)
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(url, wait_until='domcontentloaded')
                hashes=[]; seek_ms=[]
                indices=[0,len(manifest)//2,len(manifest)-1,len(manifest)//2,0]
                for i in indices:
                    start=time.perf_counter()
                    scroll(page,i/(len(manifest)-1)); hashes.append(frame(page,i))
                    seek_ms.append(round((time.perf_counter()-start)*1000,1))
                assert hashes[0]==hashes[-1] and hashes[1]==hashes[3]
                assert len(set(hashes))==3, 'Distinct scroll frames expected'
                assert not errors, errors
                assert not any(u.endswith('/tokyo.png') for u in image_requests), image_requests
                report['scenarios'].append({'viewport':[width,height],'indices':indices,'distinct_frames':3,'seek_ms_including_canvas_hash':seek_ms,'reverse_hash_match':True,'png_downloads':0,'page_errors':errors})
                page.close()
            # Fail a single middle frame: keep the last valid frame, don't retry forever,
            # and recover when scrolling to an available one.
            page=browser.new_page(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
            requests=[]; errors=[]; middle=len(manifest)//2
            page.on('pageerror',lambda error: errors.append(str(error)))
            def missing(route):
                requests.append(route.request.url)
                route.abort()
            page.route(re.compile(r'/frames/'+re.escape(manifest[middle])+r'(?:\?.*)?$'),missing)
            page.goto(url); first=frame(page,0)
            scroll(page,middle/(len(manifest)-1))
            page.wait_for_function("document.querySelector('#view').dataset.state === 'unavailable'")
            assert frame(page,0)==first
            scroll(page,1); last=frame(page,len(manifest)-1)
            assert last!=first
            scroll(page,middle/(len(manifest)-1))
            page.wait_for_function("document.querySelector('#view').dataset.state === 'unavailable'")
            assert frame(page,len(manifest)-1)==last
            assert len(requests)==3, requests
            assert not errors, errors
            report['scenarios'].append({'missing_frame':manifest[middle],'failed_requests':len(requests),'retained_last_frame':True,'valid_frame_recovery':True,'page_errors':errors})
            page.unroute(re.compile(r'/frames/'+re.escape(manifest[middle])+r'(?:\?.*)?$'),missing)
            page.evaluate("window.dispatchEvent(new Event('online'))")
            assert frame(page,middle) not in (first,last)
            report['scenarios'][-1]['online_recovery']=True
            page.close()
            # One transient failure must be retried without changing scroll position.
            page=browser.new_page(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
            attempts=[]
            def transient(route):
                attempts.append(route.request.url)
                if len(attempts)==1: route.abort()
                else: route.continue_()
            page.route(re.compile(r'/frames/'+re.escape(manifest[middle])+r'(?:\?.*)?$'),transient)
            page.goto(url); frame(page,0)
            scroll(page,middle/(len(manifest)-1)); frame(page,middle)
            assert len(attempts)==2 and '?retry=1' in attempts[-1], attempts
            report['scenarios'].append({'transient_frame':manifest[middle],'attempts':len(attempts),'automatic_recovery':True})
            page.close()
            page=browser.new_page(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
            page.route('**/frames/manifest.json',lambda route: route.fulfill(status=500,body='unavailable'))
            errors=[]; requests=[]; page.on('pageerror',lambda error: errors.append(str(error)))
            page.on('request',lambda request:requests.append(request.url))
            page.goto(url); page.wait_for_function("document.querySelector('#view').dataset.state === 'poster'")
            assert not errors, errors
            assert not any(u.endswith('/tokyo.png') for u in requests), requests
            assert sum(u.endswith('/frames/manifest.json') for u in requests)==3, requests
            report['scenarios'].append({'manifest_failure':'webp poster','manifest_attempts':3,'png_downloads':0,'page_errors':errors})
            page.close()
            page=browser.new_page(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
            page.route('**/frames/manifest.json',lambda route: route.fulfill(status=500,body='unavailable'))
            page.route(re.compile(r'/frames/frame-0000\.webp(?:\?.*)?$'),lambda route: route.abort())
            requests=[]; errors=[]
            page.on('request',lambda request:requests.append(request.url))
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(url); page.wait_for_function("document.querySelector('#view').dataset.state === 'poster'")
            assert sum(u.endswith('/tokyo.png') for u in requests)==1, requests
            assert not errors,errors
            report['scenarios'].append({'manifest_and_webp_failure':'emergency PNG','png_downloads':1,'page_errors':errors})
            page.close()
        finally:
            browser.close()
    report['passed']=True
except Exception as exc:
    report['passed']=False
    report['failure']={'type':type(exc).__name__,'message':str(exc)}
    raise
finally:
    (root/'browser-report.json').write_text(json.dumps(report,indent=2))
    server.shutdown()
