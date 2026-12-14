import {traceStartup} from './startup-trace.mjs';
import { chromium } from 'playwright';
import fs from 'node:fs';

// Diagnostic control only. Drain queued GPU work every second frame in a fresh browser.
const mode = process.env.TOKYO_CONTROL || 'normal';
const probe = mode !== 'normal';
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
  args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader']
});
const report = {errors:[], samples:[]};
fs.mkdirSync('evidence', {recursive:true});
try {
  const page = await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
  page.on('pageerror', e => report.errors.push(e.message));
  page.on('console', m => { if(m.type()==='error') report.errors.push(m.text()); });
  await page.addInitScript(sync => {
    const pixel = new Uint8Array(4);
    // Count actual submissions from this prototype's two passes.
    const audit = window.audit = {frames:[], southTop:-Infinity};
    let current;
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = callback => raf(ms => {
      current={ms,start:performance.now(), triangles:0, drawCalls:0, points:0};
      callback(ms);
      current.end=performance.now();
      if(current.drawCalls) {
        performance.mark("frame-"+audit.frames.length,{startTime:current.start});
        audit.frames.push(current);
      }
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
        drawElements.call(this,mode,count,type,offset);
        if(sync && audit.frames.length%2===1)
          this.readPixels(0,0,1,1,this.RGBA,this.UNSIGNED_BYTE,pixel);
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
  },mode==='sync');
  // Control the API and queue limit independently, without changing the scene.
  if(mode==='unbounded') await page.addInitScript(()=>{
    WebGL2RenderingContext.prototype.fenceSync=()=>null;
  });
  if(mode==='legacy') await page.addInitScript(()=>{
    const get=HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext=function(type,...args){
      return type==='webgl2'?null:get.call(this,type,...args);
    };
  });
  const stopTrace = await traceStartup(page,mode);
  const response = await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html');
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
      return audit.frames.length;
    },p);
    await page.waitForTimeout(3000);
    const stats=await page.evaluate(start=>{
      const frames=audit.frames.slice(start);
      const dt=frames.slice(1).map((f,i)=>f.ms-frames[i].ms).sort((a,b)=>a-b);
      const quantile=q=>dt[Math.ceil(q*dt.length)-1];
      return {...performanceStats(), intervals:dt.length, measuredFps:1000*dt.length/dt.reduce((a,b)=>a+b,0),
        medianMs:quantile(.5),p95Ms:quantile(.95),maxMs:dt.at(-1)};
    },start);
    report.samples.push({target:p,...stats});
    if(p===0) await stopTrace();
    if(probe) break;
    await page.screenshot({path:'evidence/scroll-'+p+'.png'});
  }
  Object.assign(report,await page.evaluate(()=>{
    const diagnostics={...window.metrics(),api:gl.getParameter(gl.VERSION)};
    // Separate callback arrival delay from time spent submitting GL commands.
    const gaps=audit.frames.slice(1).map((f,i)=>{
      const prev=audit.frames[i];
      return {rafMs:f.ms-prev.ms,arrivalMs:f.start-prev.start,previousSubmitMs:prev.end-prev.start,atMs:f.start};
    });
    diagnostics.longGaps=gaps.filter(g=>g.rafMs>100||g.arrivalMs>100);
    diagnostics.auditFrameCount=audit.frames.length;
    diagnostics.renderer=gl.getParameter(gl.RENDERER);
    diagnostics.hardwareConcurrency=navigator.hardwareConcurrency;
    const [first,...rest]=audit.frames;
    const peak=Object.fromEntries(['triangles','drawCalls','points'].map(k=>[k,Math.max(...rest.map(f=>f[k]))]));
    return {diagnostics,first,steadyPeak:peak,glError:gl.getError()};
  }));
  if(report.localStatus!==200 || report.glError || !(report.camera.clearance>4) ||
    [report.first,report.steadyPeak].some(f=>f.triangles!==report.geometry.triangles ||
      f.drawCalls!==report.geometry.drawCalls || f.triangles>1800000 || f.drawCalls>250 || f.points>200000) ||
    report.samples.some(s=>s.failed||s.lost||!s.intervals||Math.abs(s.progress-s.target)>.05))
    report.errors.push('Render, camera or budget check failed');
  if(!probe) try{const r=await page.request.get('https://hiro2821.github.io/japan-city-collection/tokyo-phase8-4.html',{timeout:15000});report.publicStatus=r.status();report.publicMatches=(await r.text()).trim()===fs.readFileSync('tokyo-phase8-4.html','utf8').trim()}catch(e){report.publicError=String(e)}
} catch(e) { report.errors.push(String(e)); }
finally {
  await browser.close();
  fs.writeFileSync(probe?'evidence/'+mode+'-report.json':'evidence/report.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
}
if(report.errors.length||report.samples.length!==(probe?1:5)) process.exitCode=1;

else if(!probe) {
  const {execFileSync} = await import('node:child_process');
  for(const control of ['unbounded','legacy','sync']){
    console.log('CONTROL',control);
    execFileSync(process.execPath,[process.argv[1]],{
      stdio:'inherit',env:{...process.env,TOKYO_CONTROL:control}
    });
  }
}
