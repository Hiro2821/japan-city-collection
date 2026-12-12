import fs from 'node:fs';
import {chromium} from 'playwright';
const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
  const results=[];
  for(const file of [process.argv[2],'tokyo-phase8-4.html']){
    const page=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true});
    await page.route('**/tokyo-phase8-4.html*',route=>route.fulfill({contentType:'text/html',
      body:fs.readFileSync(file,'utf8').replace('clock*.001','1.0')}));
    await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html?fixed');
    await page.waitForFunction(()=>window.performanceStats?.().frames>1);
    const hashes=await page.evaluate(async()=>{
      const out=[];
      for(const p of [0,.25,.5,.75,1]){
        setPreviewProgress(p);
        const previous=performanceStats().frames;
        const bytes=await new Promise(resolve=>requestAnimationFrame(function capture(){
          if(performanceStats().frames===previous)return requestAnimationFrame(capture);
          const data=new Uint8Array(c.width*c.height*4);
          gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,data);
          resolve(data);
        }));
        const hash=await crypto.subtle.digest('SHA-256',bytes);
        out.push({p,sha256:Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')});
      }
      return out;
    });
    results.push(hashes);
    await page.close();
  }
  fs.writeFileSync(process.argv[3]||'review85/visual.json',JSON.stringify({before:results[0],after:results[1]},null,2));
  console.log(results[0].map((x,i)=>x.sha256===results[1][i].sha256));
} finally {await b.close()}
