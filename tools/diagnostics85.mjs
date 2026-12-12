import {chromium} from 'playwright';
import assert from 'node:assert/strict';
const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
  const page=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true,permissions:['clipboard-read','clipboard-write']});
  page.on('pageerror',console.error);
  await page.goto('http://127.0.0.1:8765/tokyo-phase8-4.html');
  await page.waitForFunction(()=>window.metrics?.().samples>5);
  await page.tap('#diag');
  await page.tap('#panel button');
  await page.waitForSelector('#panel button:text("コピーしました")');
  const result=JSON.parse(await page.evaluate(()=>navigator.clipboard.readText()));
  console.log(result);
  assert(result.avgFPS>=result.low1FPS && result.low1FPS>0 && result.loadMs>0 && result.ratio.every(n=>n>=1));
  assert(Number.isInteger(result.stallsOver100ms)&&!result.failed&&!result.lost);
  await page.tap('#diag');
  assert(await page.isHidden('#panel'));
} finally {await b.close()}
