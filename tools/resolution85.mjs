import {chromium} from 'playwright';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
 for(const dpr of [1,3]) for(let run=1;run<=2;run++) for(const version of ['before','after']){
  const page=await browser.newPage({viewport:{width:402,height:714},deviceScaleFactor:dpr,isMobile:true,hasTouch:true});
  // Synthetic mismatch, not a Safari emulation.
  await page.addInitScript(()=>{
    Object.defineProperties(window,{innerWidth:{value:339},innerHeight:{value:636}});
  });
  if(version==='before')await page.route('**/tokyo-phase8-4.html',r=>r.fulfill({contentType:'text/html',body:fs.readFileSync(process.argv[2])}));
  await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html');
  await page.waitForFunction(()=>window.metrics?.().loadMs);
  await page.waitForTimeout(3000);
  for(const p of [0,.25,.5,.75,1]){
    await page.evaluate(p=>setPreviewProgress(p),p);
    await page.waitForTimeout(2000);
  }
  const m=await page.evaluate(()=>metrics());
  const checks=[];
  if(version==='after'){
    for(const [w,h] of [[402,714],[402,780.5],[714.25,402]]){
      await page.evaluate(([w,h])=>Object.assign(document.querySelector('canvas').style,{width:w+'px',height:h+'px'}),[w,h]);
      await page.waitForFunction(([w,h])=>metrics().buffer.every((v,i)=>v===Math.ceil([w,h][i]*Math.min(devicePixelRatio,1.35))),[w,h]);
      checks.push(await page.evaluate(()=>metrics().ratio));
    }
    assert(m.ratio.every(v=>v>=1)&&!m.lost&&!m.failed);
  }
  console.log(JSON.stringify({browser:browser.version(),version,dpr,run,...m,checks}));
  await page.close();
 }
} finally {await browser.close()}
