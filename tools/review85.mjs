import { chromium } from 'playwright';
import fs from 'node:fs';

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
  args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader']
});
const out=process.argv[2];
const report = {browser:browser.version(),url:process.argv[3],errors:[], samples:[]};
fs.mkdirSync(out, {recursive:true});
try {
  const page = await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
  page.on('pageerror', e => report.errors.push(e.message));
  page.on('console', m => { if(m.type()==='error') report.errors.push(m.text()); });
  await page.addInitScript(() => {
    // Count actual submissions from this prototype's two passes.
    const audit = window.audit = {frames:[], southTop:-Infinity};
    let current;
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = callback => raf(ms => {
      current={ms,wall:performance.now(), triangles:0, drawCalls:0, points:0};
      callback(ms);
      if(current.drawCalls) audit.frames.push(current);
    });
    function instrument(proto){
      const {drawArrays, drawElements, bufferData} = proto;
      let elements;
      proto.bufferData = function(target, data, usage) {
        // Bound all triangles that reach the southern camera corridor (z >= 350).
        if(data instanceof Uint32Array) elements=data;
        if(data instanceof Float32Array && data.length > 6) {
          const count=elements?elements.length:data.length/7;
          const offset=i=>7*(elements?elements[i]:i);
          for(let i=0;i<count;i+=3) {
            const a=offset(i), b=offset(i+1), c=offset(i+2);
            if(Math.max(data[a+2],data[b+2],data[c+2])>=350)
              audit.southTop=Math.max(audit.southTop,data[a+1],data[b+1],data[c+1]);
          }
        }
        return bufferData.call(this,target,data,usage);
      };
      proto.drawElements = function(mode,count,type,offset) {
        if(mode!==this.TRIANGLES) throw Error('Unexpected indexed primitive');
        current.drawCalls++;
        current.triangles+=count/3;
        return drawElements.call(this,mode,count,type,offset);
      };
      proto.drawArrays = function(mode,start,count) {
        current.drawCalls++;
        if(mode===this.TRIANGLES) current.triangles+=count/3;
        else if(mode===this.POINTS) current.points+=count;
        else throw Error('Unexpected primitive');
        return drawArrays.call(this,mode,start,count);
      };
    }
    instrument(WebGLRenderingContext.prototype);
    if(window.WebGL2RenderingContext) instrument(WebGL2RenderingContext.prototype);
  });
  const response = await page.goto(process.argv[3]);
  report.localStatus=response.status();
  await page.waitForFunction(()=>window.audit.frames.length>=2);
  report.geometry=await page.evaluate(()=>window.prototypeStats);
  report.camera=await page.evaluate(()=>{
    let minY=Infinity,minZ=Infinity;
    for(let i=0;i<=10000;i++){
      const [[,y,z]]=camera(i/10000);
      minY=Math.min(y,minY);
      minZ=Math.min(z,minZ);
    }
    return {minY,minZ,southTop:audit.southTop,clearance:Math.min(minY-audit.southTop,minZ-350)};
  });
  for(const p of [0,.25,.5,.75,1]){
    const start=await page.evaluate(p=>{
      scrollTo(0,p*(document.documentElement.scrollHeight-innerHeight));
      return p===0?0:audit.frames.length;
    },p);
    await page.waitForTimeout(3000);
    const stats=await page.evaluate(start=>{
      const frames=audit.frames.slice(start);
      const dt=frames.slice(1).map((f,i)=>f.ms-frames[i].ms).sort((a,b)=>a-b);
      const quantile=q=>dt[Math.ceil(q*dt.length)-1];
      const slow=dt.slice(-Math.ceil(dt.length*.01));
      return {stalls:dt.filter(x=>x>100).length,low:1000*slow.length/slow.reduce((a,b)=>a+b,0),...performanceStats(), intervals:dt.length, measuredFps:1000*dt.length/dt.reduce((a,b)=>a+b,0),
        medianMs:quantile(.5),p95Ms:quantile(.95),maxMs:dt.at(-1)};
    },start);
    report.samples.push({target:p,...stats});
    await page.screenshot({path:out+'/scroll-'+p+'.png'});
  }
  Object.assign(report,await page.evaluate(()=>{
    const [first,...rest]=audit.frames;
    const peak=Object.fromEntries(['triangles','drawCalls','points'].map(k=>[k,Math.max(...rest.map(f=>f[k]))]));
    return {startup:audit.frames.slice(0,12),diagnostics:window.metrics?.(),first,steadyPeak:peak,glError:gl.getError()};
  }));
  if(report.localStatus!==200 || report.glError || !(report.camera.clearance>4) ||
    [report.first,report.steadyPeak].some(f=>f.triangles!==report.geometry.triangles ||
      f.drawCalls!==report.geometry.drawCalls || f.triangles>100000 || f.drawCalls>10 || f.points>200000) ||
    report.samples.some(s=>s.failed||s.lost||!s.intervals||Math.abs(s.progress-s.target)>.05))
    report.errors.push('Render, camera or budget check failed');
} catch(e) { report.errors.push(String(e)); }
finally {
  await browser.close();
  fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
}
if(report.errors.length||report.samples.length!==5) process.exitCode=1;
