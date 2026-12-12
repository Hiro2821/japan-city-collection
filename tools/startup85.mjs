// Separate cold launches. Diagnostic readback serializes GPU work in both builds.
import {chromium} from 'playwright';
import fs from 'node:fs';
const rows=[];
for(const mode of ['none','sky','city','before','after']){
  const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const page=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
    await page.addInitScript(mode=>{
      const timings=window.timings={mode,shaderMs:0};
      function instrument(proto){
        for(const key of ['getShaderParameter','getProgramParameter','drawArrays','drawElements','bufferData']){
          const original=proto[key];
          proto[key]=function(...args){
            const start=performance.now();
            if(key==='bufferData'&&!timings.uploadStart)timings.uploadStart=start;
            if(key==='drawArrays'&&!timings.firstSubmit)timings.firstSubmit=start;
            if(key==='drawArrays'&&['city','none'].includes(mode))return;
            if(key==='drawElements'&&['sky','none'].includes(mode))return;
            const result=original.apply(this,args);
            if(key.startsWith('get'))timings.shaderMs+=performance.now()-start;
            return result;
          };
        }
        const read=proto.readPixels;
        proto.readPixels=function(...args){
          const t=performance.now();
          const result=read.apply(this,args);
          timings.ready=performance.now();
          timings.wait=timings.ready-t;
          return result;
        };
      }
      instrument(WebGLRenderingContext.prototype);
      if(window.WebGL2RenderingContext) instrument(WebGL2RenderingContext.prototype);
    },mode);
    await page.route('**/tokyo-phase8-4.html*',route=>{
      let html=fs.readFileSync(mode==='after'?'tokyo-phase8-4.html':process.argv[2],'utf8');
      html=html.replace('frames++;schedule()', 'if(!frames)gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4));frames++;schedule()');
      return route.fulfill({contentType:'text/html',body:html});
    });
    await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html?fixed');
    await page.waitForFunction(()=>timings.ready);
    rows.push(await page.evaluate(()=>timings));
    console.log(rows.at(-1));
  }finally{await b.close()}
}
fs.writeFileSync('review85/startup.json',JSON.stringify(rows,null,2));
