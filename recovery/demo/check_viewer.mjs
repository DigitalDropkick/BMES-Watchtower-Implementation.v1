// Existing local Playwright dependency only. No remote browser or production page.
import { chromium } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const base=resolve('.local/observation-demo');
const latest=(await readFile(resolve(base,'LATEST'),'utf8')).trim();
if(!/^\d{8}T\d{6}Z-[a-f0-9]{8}$/.test(latest)) throw Error('invalid run');
const run=resolve(base,latest);
const browser=await chromium.launch({headless:true,channel:'chrome'});
try {
 const page=await browser.newPage({viewport:{width:1280,height:1050}});
 const errors=[],network=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route(/^https?:/,route=>{network.push(route.request().url());return route.abort();});
 await page.goto(pathToFileURL(resolve(run,'index.html')).href);
 const expected=[['fresh',['PASS','PASS','PASS','PASS']],['stale',['PENDING','PENDING','PENDING','PENDING']],['fresh-resumed',['PASS','PASS','PASS','PASS']],['camera4-unknown',['PASS','PASS','PASS','PENDING']],['camera1-stopped-old-optional-playback',['FAIL','PASS','PASS','PASS']]];
 const result=JSON.parse(await readFile(resolve(run,'RESULT.json'),'utf8'));
 for(const [name,states] of expected){
  await page.selectOption('#stage',String(result.observation.events.findIndex(e=>e.stage===name)));
  const actual=await page.locator('.badge').allTextContents();
  if(JSON.stringify(actual)!==JSON.stringify(states))throw Error(name+': '+actual);
 }
 await page.selectOption('#stage','3');
 await page.screenshot({path:resolve(run,'viewer-desktop.png'),fullPage:true});
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:resolve(run,'viewer-mobile.png'),fullPage:true});
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('mobile horizontal overflow');
 if((await page.locator('#recovery tr').count())!==6)throw Error('recovery rows missing');
 if(errors.length||network.length)throw Error(JSON.stringify({errors,network}));
 console.log(JSON.stringify({pass:true,states_checked:expected.length,recovery_rows:6,page_errors:errors,external_requests:network,run}));
} finally {await browser.close();}
