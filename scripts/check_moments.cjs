// Uses saved replay images; no capture or paid model calls.
const {chromium}=require('playwright');
const fs=require('node:fs');
const assert=require('node:assert/strict');
(async()=>{
  const data=JSON.parse(fs.readFileSync('output/moments-ui-fixture.json','utf8'));
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/api/moments',r=>r.fulfill({json:data}));
    await page.goto('http://127.0.0.1:8000');await page.click('#sample');await page.click('#show-moments');
    const first=page.locator('#moments-content .moment-card').first();
    await first.locator('.feed-replay > summary').click();
    await first.locator('img').first().evaluate(img=>img.complete&&img.naturalWidth?true:new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=()=>reject(Error('Replay image missing'));}));
    assert.ok(await first.locator('svg line').count()>0);
    const before=await first.locator('figcaption').textContent();
    await first.getByRole('button',{name:'Next →'}).click();
    assert.notEqual(await first.locator('figcaption').textContent(),before);
    await first.getByLabel('Amber: suggested aim adjustment').uncheck();
    assert.equal(await first.locator('svg line').count(),0);
    assert.ok(await first.locator('svg rect').count()>0);
    await first.getByLabel('Amber: suggested aim adjustment').check();
    await page.locator('#moments-content').scrollIntoViewIfNeeded();
    await page.screenshot({path:'output/moments-desktop.png'});
    await page.setViewportSize({width:390,height:844});
    await first.scrollIntoViewIfNeeded();await page.screenshot({path:'output/moments-mobile.png'});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const utility=page.locator('#moments-content .moment-card').last();
    if(data.moments.at(-1).kind==='utility'){
      await page.locator('#moments-content .moment-index button').last().click();
      assert.equal(await utility.locator('.moment-stage svg line').count(),0);
      const reference=utility.getByRole('button',{name:/Setup photos/});
      if(await reference.count())await reference.click();
    }
    let request;
    await page.route('**/api/visual/jobs',route=>{request=route.request().postDataJSON();return route.fulfill({json:{id:'fixture',status:'complete'}});});
    await page.evaluate(()=>MomentUI.render({player_id:'76561198000000001',moments:[{id:'capture',round:3,title:'Capture test',text:'A capture candidate.',frames:[],capture:{kind:'combat',round:3}}]},document.getElementById('moments-content'),{onCapture:captureMoment}));
    await page.locator('.feed-replay > summary').click();
    await page.getByRole('button',{name:'Capture and review this round'}).click();
    await page.waitForFunction(()=>document.getElementById('status').textContent.includes('Replay frames ready'));
    assert.deepEqual(request.rounds,[3]);
    assert.equal(request.player,'76561198000000001'); // Card owner, not a changed selector.
    await page.click('#browse-utility');
    await page.waitForSelector('#utility-content:not([hidden])');
    assert.equal(await page.locator('#moments-content').isVisible(),false);
    assert.equal(await page.evaluate(()=>momentsActive),false);
    await page.click('#show-moments');
    await page.waitForSelector('#moments-content:not([hidden])');
    const malicious=await page.evaluate(()=>MomentUI.replayUrl('javascript:alert(1)'));
    assert.equal(malicious,null);
    // Unassessable frames never render a suggested aim arrow, even in malformed saved data.
    await page.evaluate(()=>{const host=document.getElementById('moments-content');MomentUI.render({moments:[{id:'bad',round:1,title:'Unknown',frames:[{url:document.querySelector('.moment-stage img').getAttribute('src'),tick:1,status:'unassessable',annotations:[{kind:'arrow',start:[.1,.1],end:[.2,.2]}]}]}]},host);});
    assert.equal(await page.locator('#moments-content svg line').count(),0);
    await page.getByRole('button',{name:'Home · return to review',exact:true}).click();
    assert.equal(await page.locator('#moments-content').isVisible(),false);
    assert.deepEqual(errors,[]);
    console.log('PASS: real images, frame stepping, independent overlays, mobile layout, unsafe URL rejection, and return navigation.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
