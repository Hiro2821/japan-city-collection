const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const source=fs.readFileSync('prerender/preview.html','utf8').split('<script>')[1].split('</script>')[0];
async function run({failFrame,failCount=Infinity,failManifest=false}={}){
  const queue=[],listeners={},loads={},timers=new Map();
  let drawn='',raf=0,timerId=0,manifestAttempts=0,now=0;
  const canvas={width:540,height:960,dataset:{},getContext:()=>({drawImage(im){drawn=im.src}})};
  const status={textContent:''};
  const ctx={document:{querySelector:s=>s==='#view'?canvas:status,documentElement:{scrollHeight:4000}},innerHeight:1000,scrollY:0,
    AbortController,fetch:async()=>({ok:!(++manifestAttempts && failManifest),json:async()=>({frames:[0,1,2,3,4].map(i=>'frame-'+String(i).padStart(4,'0')+'.webp')})}),
    setTimeout:(f,ms)=>{const id=++timerId;timers.set(id,{f,due:now+ms});return id},clearTimeout:id=>timers.delete(id),
    Image:class {constructor(){this.naturalWidth=540;this.naturalHeight=960} set src(v){this._src=v;const base=v.split('?')[0];loads[base]=(loads[base]||0)+1;queue.push(()=>base===failFrame&&loads[base]<=failCount?this.onerror?.():this.onload?.())}get src(){return this._src}removeAttribute(){}},
    requestAnimationFrame:f=>{queue.push(f);return ++raf},addEventListener:(n,f)=>listeners[n]=f};
  vm.runInNewContext(source,ctx);
  async function settle(){
    for(let n=0;n<200;n++){
      await new Promise(resolve=>setImmediate(resolve));
      if(queue.length){queue.shift()();continue}
      const next=[...timers.entries()].sort((a,b)=>a[1].due-b[1].due)[0];
      if(next){timers.delete(next[0]);now=next[1].due;next[1].f();continue}
      return;
    }
    throw Error('scheduler loop');
  }
  async function scroll(p){ctx.scrollY=3000*p;listeners.scroll();await settle()}
  await settle();
  if(failManifest){
    assert.equal(manifestAttempts,3);assert.equal(canvas.dataset.state,'poster');
    assert.equal(drawn,failFrame==='frames/frame-0000.webp'?'tokyo.png':'frames/frame-0000.webp');
    assert.equal(loads['tokyo.png']||0,failFrame==='frames/frame-0000.webp'?1:0);return;
  }
  assert.equal(canvas.dataset.frame,'0');assert.equal(loads['tokyo.png']||0,0);
  if(failFrame&&failCount===Infinity){
    await scroll(.5);assert.equal(canvas.dataset.state,'unavailable');assert.equal(canvas.dataset.frame,'0');
    await scroll(1);assert.equal(canvas.dataset.frame,'4');await scroll(.5);assert.equal(canvas.dataset.frame,'4');
    assert.equal(canvas.dataset.state,'unavailable');assert.equal(loads[failFrame],3);
    failCount=3;listeners.online();await settle();assert.equal(canvas.dataset.frame,'2');assert.equal(loads[failFrame],4)
  } else {
    for(let i of [2,4,2,0]){await scroll(i/4);assert.equal(canvas.dataset.frame,String(i));assert.equal(canvas.dataset.state,'ready')}
    if(failFrame)assert.equal(loads[failFrame],failCount+1)
  }
}
(async()=>{await run();await run({failFrame:'frames/frame-0002.webp',failCount:1});await run({failFrame:'frames/frame-0002.webp'});await run({failManifest:true});await run({failFrame:'frames/frame-0000.webp',failManifest:true});console.log('5 simulated-DOM scenarios passed; not real browser')})().catch(e=>{console.error(e);process.exitCode=1});
