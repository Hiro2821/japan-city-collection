"""Cold-load timings of actual rendered WebPs on Chromium over loopback.
Emulated network and mobile viewport, not iPhone/Safari nor production CDN.
"""
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright
import json, os, sys

root=Path(sys.argv[1]).resolve()
files=json.loads((root/'frames/manifest.json').read_text())['frames']
assert len(files)==60
actual_initial=sum((root/'frames'/f).stat().st_size for f in files[:3])
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
results={'environment':'Linux desktop Chromium; mobile viewport emulation, loopback HTTP, cold contexts; not iOS Safari or production CDN',
         'expected_initial_webp_names':files[:3],'initial_webp_file_bytes':actual_initial,'scenarios':[]}
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None,args=['--no-sandbox'])
        try:
            for width,height in [(390,844),(820,1180)]:
                for throttled in [False,True]:
                    context=browser.new_context(viewport={'width':width,'height':height},is_mobile=True,has_touch=True,device_scale_factor=2)
                    page=context.new_page()
                    cdp=context.new_cdp_session(page)
                    cdp.send('Network.enable')
                    cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
                    if throttled:
                        cdp.send('Network.emulateNetworkConditions',{'offline':False,'latency':100,
                            'downloadThroughput':1_250_000,'uploadThroughput':250_000,'connectionType':'cellular4g'})
                    http=[];errors=[]
                    page.on('response',lambda r:http.append({'url':r.url,'status':r.status}))
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.goto(url,wait_until='domcontentloaded')
                    page.wait_for_function("performance.getEntriesByName('tokyo-first-frame').length===1")
                    page.wait_for_function("""() => performance.getEntriesByType('resource').filter(x=>new URL(x.name).pathname.endsWith('.webp')).length>=3""")
                    page.wait_for_function("document.querySelector('#view').dataset.frame==='0'")
                    m=page.evaluate("""() => {
                      const mark=performance.getEntriesByName('tokyo-first-frame')[0].startTime;
                      const rows=performance.getEntriesByType('resource').map(x=>({path:new URL(x.name).pathname,
                        transfer_bytes:x.transferSize,body_bytes:x.encodedBodySize,response_end_ms:x.responseEnd}));
                      const nav=performance.getEntriesByType('navigation')[0];
                      return {first_frame_ms:mark, resources:rows, html_transfer_bytes:nav.transferSize,
                        initial_3_complete_ms:Math.max(...rows.filter(x=>x.path.endsWith('.webp')).map(x=>x.response_end_ms)),
                        webp_transfer_bytes_through_first_paint:rows.filter(x=>x.path.endsWith('.webp')&&x.response_end_ms<=mark).reduce((a,x)=>a+x.transfer_bytes,0)};
                    }""")
                    webps=[r for r in m['resources'] if r['path'].endswith('.webp')]
                    assert sorted(r['path'].split('/')[-1] for r in webps)==files[:3],m
                    assert sum(r['body_bytes'] for r in webps)==actual_initial
                    assert not any(r['path'].endswith('.png') for r in m['resources'])
                    assert not errors and all(r['status']==200 for r in http), (errors,http)
                    results['scenarios'].append({'viewport':[width,height],
                        'network':'10 Mbit/s down, 2 Mbit/s up, 100ms latency (emulated)' if throttled else 'unthrottled loopback',
                        **m,'webp_transfer_bytes':sum(r['transfer_bytes'] for r in webps),'http':http,'page_errors':errors})
                    context.close()
        finally:browser.close()
    results['passed']=True
except Exception as e:
    results['passed']=False;results['failure']=str(e)
    raise
finally:
    (root/'initial-load-report.json').write_text(json.dumps(results,indent=2))
    server.shutdown()
