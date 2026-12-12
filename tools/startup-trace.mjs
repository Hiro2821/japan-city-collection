import {writeFileSync} from 'node:fs';
import {gzipSync} from 'node:zlib';

export async function traceStartup(page,mode) {
  const session = await page.context().newCDPSession(page);
  const events = [];
  session.on('Tracing.dataCollected', ({value}) => events.push(...value));
  await session.send('Tracing.start', {
    categories: 'devtools.timeline,blink.user_timing,v8,gpu,viz,disabled-by-default-gpu.service,disabled-by-default-devtools.timeline,disabled-by-default-v8.cpu_profiler',
    transferMode: 'ReportEvents'
  });
  await page.addInitScript(() => {
    function instrument(proto){
      for (const key of ['compileShader','linkProgram','getProgramParameter','bufferData','texImage2D','drawArrays','drawElements']) {
        const original = proto[key];
        proto[key] = function(...args) {
          performance.mark(key+'-begin');
          const result = original.apply(this,args);
          performance.mark(key+'-end');
          return result;
        };
      }
    }
    instrument(WebGLRenderingContext.prototype);
    if(window.WebGL2RenderingContext) instrument(WebGL2RenderingContext.prototype);
  });
  return async () => {
    const frames = await page.evaluate(()=>audit.frames);
    const done = new Promise(resolve=>session.once('Tracing.tracingComplete',resolve));
    await session.send('Tracing.end');
    const {dataLossOccurred} = await done;
    writeFileSync(mode==='normal'?'evidence/startup.json.gz':'evidence/'+mode+'.json.gz',gzipSync(JSON.stringify({traceEvents:events,frames})));
    const threads = new Map(events.filter(e=>e.name==='thread_name').map(e=>[e.tid,e.args.name]));
    const ms = us=>Math.round(us/100)/10;
    const origin = events.find(e=>e.name==='frame-0').ts - frames[0].start*1000;
    console.log('TIMELINE',JSON.stringify(spansOfInterest()));
    function spansOfInterest(){
      return events.filter(e=>e.ph==='X' && (e.dur>100000 || (/GC/.test(e.name)&&e.dur>5000)))
        .map(e=>[threads.get(e.tid),e.name,ms(e.ts-origin),ms(e.dur),ms(e.tdur),e.args?.src_func]).slice(0,60);
    }
    const marks = events.filter(e=>e.cat==='blink.user_timing');
    const spans = events.filter(e=>e.ph==='X' && e.dur);
    const longest = (a,b)=>{
      const byName = new Map();
      for (const e of spans) {
        const overlap = Math.min(b,e.ts+e.dur)-Math.max(a,e.ts);
        const key = (threads.get(e.tid)||e.tid)+'/'+e.name;
        if(overlap>500 && overlap>(byName.get(key)||0)) byName.set(key,overlap);
      }
      return [...byName].sort((x,y)=>y[1]-x[1]).slice(0,25).map(([k,v])=>[k,ms(v)]);
    };
    console.log('TRACE',JSON.stringify({dataLossOccurred,frames:frames.slice(0,9),longest:longest(0,Infinity),
      init:marks.filter(e=>/begin|end/.test(e.name)).slice(0,24).map(e=>[e.name,ms(e.ts-marks[0].ts)])}));
    for(let i=1;i<frames.length;i++){
      if(Math.max(frames[i].ms-frames[i-1].ms,frames[i].start-frames[i-1].start)<200) continue;
      const time = j=>origin+frames[j].start*1000;
      console.log('GAP',i,JSON.stringify(frames.slice(i-2<0?0:i-2,i+2)),JSON.stringify(longest(time(i-1),time(i))));
    }
  };
}
