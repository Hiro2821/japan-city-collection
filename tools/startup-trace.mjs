import {writeFileSync} from 'node:fs';
import {gzipSync} from 'node:zlib';

export async function traceStartup(page) {
  const session = await page.context().newCDPSession(page);
  const events = [];
  session.on('Tracing.dataCollected', ({value}) => events.push(...value));
  await session.send('Tracing.start', {
    categories: 'devtools.timeline,blink.user_timing,v8,gpu,viz,disabled-by-default-gpu.service,disabled-by-default-devtools.timeline,disabled-by-default-v8.cpu_profiler',
    transferMode: 'ReportEvents'
  });
  await page.addInitScript(() => {
    const proto = WebGLRenderingContext.prototype;
    for (const key of ['compileShader','linkProgram','getProgramParameter','bufferData','texImage2D','drawArrays','drawElements']) {
      const original = proto[key];
      proto[key] = function(...args) {
        performance.mark(key+'-begin');
        const result = original.apply(this,args);
        performance.mark(key+'-end');
        return result;
      };
    }
    const raf = requestAnimationFrame.bind(window);
    window.requestAnimationFrame = cb => raf(ms => {
      const i = window.audit.frames.length;
      performance.mark('frame-'+i);
      const start = performance.now();
      cb(ms);
      const frame = window.audit.frames[i];
      if (frame) Object.assign(frame,{start,end:performance.now()});
    });
  });
  return async () => {
    const frames = await page.evaluate(()=>audit.frames);
    const done = new Promise(resolve=>session.once('Tracing.tracingComplete',resolve));
    await session.send('Tracing.end');
    const {dataLossOccurred} = await done;
    writeFileSync('evidence/startup.json.gz',gzipSync(JSON.stringify({traceEvents:events,frames})));
    const threads = new Map(events.filter(e=>e.name==='thread_name').map(e=>[e.tid,e.args.name]));
    const marks = events.filter(e=>e.cat==='blink.user_timing');
    const spans = events.filter(e=>e.ph==='X' && e.dur);
    const ms = us=>Math.round(us/100)/10;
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
      if(frames[i].ms-frames[i-1].ms<200) continue;
      const time = j=>marks.find(e=>e.name==='frame-'+j)?.ts;
      console.log('GAP',i,frames.slice(i-1,i+1),JSON.stringify(longest(time(i-1),time(i))));
    }
  };
}
