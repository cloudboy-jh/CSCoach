// Offline browser regression: start the local server and run from the repository root.
// NODE_PATH may point at the bundled Playwright installation. No paid requests are made.
const {chromium} = require('playwright');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {execFileSync}=require('node:child_process');

(async()=>{
  execFileSync(process.platform==='win32'?'.venv/Scripts/python.exe':'.venv/bin/python', ['-m','scripts.make_reader_fixture']);
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try {
    const context=await browser.newContext({viewport:{width:1440,height:1000}});
    const page=await context.newPage(),errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    const fixture=JSON.parse(fs.readFileSync('output/reader-validation/report.json','utf8'));
    let generations=0,articles=0,recaps=0;
    await page.route('**/api/story',async route=>{generations++;await route.fulfill({json:fixture});});
    const savedPlan=fixture.feedback.overall.find(e=>e.player_summary).player_summary;
    await page.route('**/api/match-review',async route=>{articles++;await route.fulfill({json:{composition_version:3,
      match_context:fixture.match_context,article_paragraphs:['Synthetic whole-match article.'],text:'Synthetic whole-match article.',
      narrative:[],facts:[],evidence:fixture.evidence,closing_sections:[],tactical_reference:{coverage:{map_strategy:'fixture',mode_strategy:'fixture'}}}});});
    await page.route('**/api/player-summary',async route=>{
      recaps++;
      if(recaps===1)return route.fulfill({status:400,json:{detail:'Simulated recap rejection. Retry the player plan.'}});
      const player=route.request().postDataJSON().player;
      await route.fulfill({json:{summary:{...savedPlan,subject_id:player,subject:fixture.match_context.roster.find(p=>p.id===player).name},evidence:fixture.evidence}});
    });
    await page.goto('http://127.0.0.1:8000');
    await page.click('#sample');
    await page.click('#generate');
    await page.waitForSelector('#content:not([hidden])');
    await page.waitForFunction(()=>document.querySelector('#session-note').textContent==='Review saved on this device');
    const before=await page.locator('#content').innerText();
    assert.match(before,/1s into live play/);
    assert.match(before,/Review the effect/);
    await page.locator('#round-2').scrollIntoViewIfNeeded();
    // Invoke the same handler without Playwright scrolling the sidebar back to the top.
    const position=await page.evaluate(()=>window.scrollY);
    await page.evaluate(()=>document.querySelector('#browse-utility').click());
    await page.waitForSelector('#utility-content:not([hidden])');
    await page.evaluate(()=>document.querySelector('#home').click());
    await page.waitForSelector('#content:not([hidden])');
    assert.equal(await page.locator('#content').innerText(),before);
    assert.ok(Math.abs(await page.evaluate(()=>window.scrollY)-position)<3);
    await page.evaluate(()=>document.querySelector('#analyze-utility').click());
    await page.waitForSelector('#utility-content:not([hidden])');
    await page.evaluate(()=>document.querySelector('#brand-home').click());
    await page.waitForSelector('#content:not([hidden])');
    assert.equal(await page.locator('#content').innerText(),before);
    await page.reload();
    await page.waitForSelector('#content:not([hidden])');
    assert.equal(await page.locator('#content').innerText(),before);
    assert.equal(generations,1);
    assert.equal(await page.locator('#player-summary dt').count(),5);
    assert.ok(await page.evaluate(()=>document.querySelector('#conclusion-section').compareDocumentPosition(document.querySelector('#player-summary')) & Node.DOCUMENT_POSITION_FOLLOWING));
    await page.click('#review-match');
    await page.waitForFunction(()=>!document.querySelector('#review-match').disabled);
    assert.match(await page.locator('#review-content .player-summary-card').innerText(),/Vela/);
    assert.equal(recaps,0); // The narrative's accepted recap is reused.
    await page.selectOption('#selection','2');
    await page.click('#review-match');
    await page.waitForFunction(()=>!document.querySelector('#review-match').disabled);
    assert.match(await page.locator('#status').innerText(),/Simulated recap rejection/);
    assert.equal(await page.locator('#review-content .player-summary-card').count(),0);
    await page.click('#review-match');
    await page.waitForFunction(()=>!document.querySelector('#review-match').disabled);
    assert.match(await page.locator('#review-content .player-summary-card').innerText(),/Rook/);
    assert.equal(articles,1);assert.equal(recaps,2);
    await page.evaluate(()=>document.querySelector('#home').click());
    await page.locator('#player-summary').evaluate(el=>el.scrollIntoView({block:'start'}));
    await page.screenshot({path:'output/reader-validation/player-summary-desktop.png'});
    await page.locator('#player-summary details summary').click();
    await page.locator('#player-summary .fact-details button').first().click();
    assert.equal(await page.locator('#evidence-dialog').isVisible(),true);
    await page.click('#close-dialog');
    await page.locator('#player-summary details summary').click();
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:'output/reader-validation/desktop.png'});
    await page.locator('#round-1 .utility-priorities').scrollIntoViewIfNeeded();
    await page.screenshot({path:'output/reader-validation/utility-in-round.png'});
    await page.setViewportSize({width:390,height:844});
    await page.locator('#round-1').evaluate(el=>el.scrollIntoView({block:'start'}));
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    await page.screenshot({path:'output/reader-validation/mobile.png'});
    await page.locator('#player-summary').evaluate(el=>el.scrollIntoView({block:'start'}));
    await page.screenshot({path:'output/reader-validation/player-summary-mobile.png'});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    // Starting another match intentionally clears the previous report, including on reload.
    await page.locator('#match-files > summary').click();
    await page.click('#sample');
    await page.waitForFunction(()=>!document.querySelector('#generate').disabled);
    await page.reload();
    await page.waitForFunction(()=>!document.querySelector('#sample').disabled);
    assert.equal(await page.locator('#content').isVisible(),false);
    assert.deepEqual(errors,[]);
    console.log('PASS: navigation/reload, five-point closing recap, source evidence, reuse, player switching, failed recap retry without regenerating article, desktop/mobile.');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
