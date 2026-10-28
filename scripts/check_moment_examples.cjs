// UI fixture only: no game launch or paid API calls.
const {chromium}=require('playwright');
const fs=require('node:fs');
const assert=require('node:assert/strict');
(async()=>{
  const data=JSON.parse(fs.readFileSync('output/moments-examples-fixture.json','utf8'));
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1100}}),errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/api/moments',r=>r.fulfill({json:data}));
    await page.route('**/api/moments/preparation/preview-job',r=>r.fulfill({json:{id:'preview-job',status:'complete',message:'Your utility replay pictures are ready.',report:data}}));
    await page.goto(process.env.MOMENTS_TEST_URL||'http://127.0.0.1:8765');
    await page.click('#sample');await page.click('#show-moments');
    await page.waitForFunction(()=>document.querySelector('.moment-preparation')?.textContent==='Your utility replay pictures are ready.');
    const utility=page.locator('#moments-content .moment-card').filter({has:page.locator('.moment-examples')}).first();
    if(!await utility.evaluate(e=>e.open))await utility.locator(':scope > .moment-heading').click();
    assert.equal(await utility.locator('.moment-example-pair img').count(),2);
    assert.equal(await utility.locator('.moment-alternative img').count(),1);
    await utility.scrollIntoViewIfNeeded();
    await utility.locator('.moment-example-pair img').evaluateAll(imgs=>Promise.all(imgs.map(img=>img.complete&&img.naturalWidth?true:new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=()=>reject(Error('Image missing: '+img.src));}))));
    await utility.getByRole('button',{name:'Use instead · 1',exact:true}).click();
    assert.equal(await utility.locator('.moment-alternative').isVisible(),true);
    await utility.locator('.feed-replay > summary').click();
    assert.equal(await utility.getByRole('button',{name:'Capture this throw',exact:true}).isVisible(),true);
    await utility.getByRole('button',{name:'Good vs bad',exact:true}).click();
    await utility.locator(':scope > .moment-heading').scrollIntoViewIfNeeded();
    await page.screenshot({path:'output/moment-examples-desktop.png'});
    await page.setViewportSize({width:390,height:844});await utility.locator(':scope > .moment-heading').scrollIntoViewIfNeeded();
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const columns=await utility.locator('.moment-example-pair').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length);
    assert.equal(columns,1);
    await page.screenshot({path:'output/moment-examples-mobile.png'});
    assert.deepEqual(errors,[]);
    console.log('PASS: ready good/bad and replacement pictures load, background completion refreshes cards, capture stays optional, mobile has no overflow.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
