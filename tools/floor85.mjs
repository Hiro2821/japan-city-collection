import {chromium} from 'playwright';
import assert from 'node:assert/strict';

const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,
  args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
  for(const dpr of [1,3]){
    const page=await browser.newPage({viewport:{width:402,height:754},deviceScaleFactor:dpr,isMobile:true});
    await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html');
    await page.waitForFunction(()=>window.metrics?.().loadMs);
    for(const [width,height] of [[402,754],[402,810.5],[754.25,402],[402,754]]){
      const start=await page.evaluate(([w,h])=>{
        Object.assign(document.querySelector('canvas').style,{width:w+'px',height:h+'px'});
        return performanceStats().frames;
      },[width,height]);
      await page.waitForFunction(n=>performanceStats().frames>=n+4,start);
      const m=await page.evaluate(()=>metrics());
      assert.deepEqual(m.css,[width,height]);
      assert.deepEqual(m.buffer,m.css.map(x=>Math.ceil(x*Math.min(dpr,1.35))));
      assert(m.minRatio.every(x=>x>=1)&&m.belowCssFrames===0&&!m.failed&&!m.lost);
      console.log(JSON.stringify({dpr,css:m.css,buffer:m.buffer,minRatio:m.minRatio,belowCssFrames:m.belowCssFrames}));
    }
    await page.close();
  }
} finally {await browser.close()}
