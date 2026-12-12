// Serve the archived baseline and current checkout on loopback.
import {chromium} from 'playwright';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const results=[];
try {
for(const city of ['sapporo','sendai','tokyo','kyoto','osaka','kobe']){
  const images=[];
  for(const port of [8766,8765]){
    const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1});
    page.on('pageerror',console.error);
    await page.goto(`http://127.0.0.1:${port}/scroll.html?three=local&freeze=1&tier=T0&city=${city}`);
    await page.waitForFunction(()=>window.__ready && window.__scroll,null,{timeout:240000});
    for(const p of [0,.5,1]){
      const {data,width,height,id}=await page.evaluate(p=>{
        window.__scroll.renderAtProgress(p);
        const c=document.querySelector('#cv');
        const ctx=document.createElement('canvas');
        ctx.width=c.width;ctx.height=c.height;
        const d=ctx.getContext('2d');d.drawImage(c,0,0);
        const pixels=d.getImageData(0,0,c.width,c.height).data;
        let s='';
        for(let i=0;i<pixels.length;i+=8192)s+=String.fromCharCode(...pixels.subarray(i,i+8192));
        return {data:btoa(s),width:c.width,height:c.height,id:window.__scroll.cityModule.meta.id};
      },p);
      const buf=Buffer.from(data,'base64');
      if(id!==city||new Set(buf).size<16)throw Error('Invalid frame '+city);
      const hash=createHash('sha256').update(buf).digest('hex');
      if(port===8766)images.push({buf,hash,width,height});
      else {
        const old=images.shift();
        if(old.width!==width||old.height!==height)throw Error('Size mismatch');
        let diff=0;
        for(let i=0;i<buf.length;i+=4)if(buf.readUInt32LE(i)!==old.buf.readUInt32LE(i))diff++;
        results.push({city,p,width,height,before:old.hash,after:hash,diff});
        if(diff)process.exitCode=1;
      }
    }
    await page.close();
  }
  console.log(city,results.slice(-3).map(r=>r.diff));
  fs.writeFileSync('review85/pixels.json',JSON.stringify(results,null,2));
}
} finally {await browser.close()}
