const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const source=fs.readFileSync('prerender/preview.html','utf8').split('<script>')[1].split('</script>')[0];
async function run(failFrame,failManifest){
  const queue=[],listeners={},loads={};
  let drawn='',raf=0;
  const canvas={width:540,height:960,dataset:{},getContext:()=>({drawImage(im){drawn=im.src}})};
  const status={textContent:''};
  const ctx={document:{querySelector:s=>s==='#view'?canvas:status,documentElement:{scrollHeight:4000}},innerHeight:1000,scrollY:0,
    fetch:async()=>({ok:!failManifest,json:async()=>({frames:[0,1,2,3,4].map(i=>'frame-'+String(i).padStart(4,'0')+'.webp')})}),
    Image:class {constructor(){this.naturalWidth=540;this.naturalHeight=960} set src(v){this._src=v;loads[v]=(loads[v]||0)+1;queue.push(()=>v===failFrame?this.onerror?.():this.onload?.())}get src(){return this._src}},
    requestAnimationFrame:f=>{queue.push(f);return ++raf},addEventListener:(n,f)=>listeners[n]=f};
  vm.runInNewContext(source,ctx);await new Promise(resolve=>setImmediate(resolve));
  function settle(){let n=0;while(queue.length){if(++n>200)throw Error('scheduler loop');queue.shift()()}}
  function scroll(p){ctx.scrollY=3000*p;listeners.scroll();settle()}
  settle();
  if(failManifest){assert.equal(canvas.dataset.state,'poster');assert.equal(drawn,failFrame==='frames/frame-0000.webp'?'tokyo.png':'frames/frame-0000.webp');assert.equal(loads['tokyo.png']||0,failFrame==='frames/frame-0000.webp'?1:0);return}
  assert.equal(canvas.dataset.frame,'0');assert.equal(loads['tokyo.png']||0,0);
  if(failFrame){scroll(.5);assert.equal(canvas.dataset.state,'unavailable');assert.equal(canvas.dataset.frame,'0');scroll(1);assert.equal(canvas.dataset.frame,'4');scroll(.5);assert.equal(canvas.dataset.frame,'4');assert.equal(canvas.dataset.state,'unavailable');assert.equal(loads[failFrame],1)}
  else for(let i of [2,4,2,0]){scroll(i/4);assert.equal(canvas.dataset.frame,String(i));assert.equal(canvas.dataset.state,'ready')}
}
(async()=>{await run();await run('frames/frame-0002.webp');await run(null,true);await run('frames/frame-0000.webp',true);console.log('4 simulated-DOM scenarios passed; not real browser')})().catch(e=>{console.error(e);process.exitCode=1});
