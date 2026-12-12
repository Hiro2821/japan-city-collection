// Capture intermediate views outside timed runs.
import {chromium} from 'playwright';
import fs from 'node:fs';
const out='review85/path';
fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,
  args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
  const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
  await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html?fixed');
  const views=[];
  for(let i=0;i<=16;i++){
    const p=i/16;
    await page.evaluate(p=>scrollTo(0,p*(document.documentElement.scrollHeight-innerHeight)),p);
    await page.waitForFunction(p=>performanceStats().frames>2 && Math.abs(performanceStats().progress-p)<.0005,p);
    views.push(await page.evaluate(()=>{
      const {progress,width,height}=performanceStats();
      return {progress,width,height,camera:camera(progress)};
    }));
    await page.screenshot({path:out+'/'+i+'.png'});
  }
  fs.writeFileSync(out+'/views.json',JSON.stringify(views,null,2)+'\n');
} finally {await browser.close()}
