const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function reader() {
  class Element {
    constructor(tag='div') { this.tagName=tag; this.children=[]; this.textContent=''; this.options=[{}]; this.style={}; this.ownerDocument=document; }
    removeAttribute(name) { delete this[name]; }
    append(...items) { this.children.push(...items); }
    replaceChildren(...items) { this.children=items; }
  }
  const elements = new Map();
  const document = {getElementById(id) { if(!elements.has(id))elements.set(id,new Element());return elements.get(id); },
    createElement(tag) { return new Element(tag); }, querySelectorAll() { return []; }};
  const ctx = vm.createContext({document,URLSearchParams,UtilityUI:require('../cs2story/static/utility.js'),location:{search:''},
    fetch:async()=>({ok:true,json:async()=>({model:'test',openai_available:false})})});
  vm.runInContext(fs.readFileSync(require.resolve('../cs2story/static/app.js'),'utf8'),ctx);
  const point = text => ({text,phase:'feedback',fact_ids:['f:1'],evidence_ids:['e:1']});
  const entry = (subject,round,text) => ({subject,round,subject_type:'player',subject_id:'one',
    text:'Legacy paragraph must not duplicate bullets.',narrative:[point(text)],analysis_facts:[],observation:{}});
  ctx.fixture={match_context:{teams:{A:'Alpha'},roster:[],game_type:'bomb_objective',game_mode:'unknown'},
    map:'de_mirage',title:'Player One — Mirage',summary_facts:[],presentation_facts:[],
    feedback:{rounds:[entry('Player One',1,'Round one takeaway.'),entry('Player One',2,'Round two takeaway.')],
      overall:[entry('Player One',null,'Whole-match takeaway.')]},
    rounds:[1,2].map(round=>({round,lives:[],team_story:'Round ending.',team_narrative:[]}))};
  vm.runInContext('report=fixture;',ctx);
  return ctx;
}
function descendants(element,tag) { return (element.tagName===tag?[element]:[]).concat(element.children.flatMap(c=>descendants(c,tag))); }
function text(element) { return [element.textContent,...element.children.map(text)].join(' '); }

test('expired utility request restores the retained demo and retries with the new session',async()=>{
  const ctx=reader(),requests=[];
  vm.runInContext("match={match_id:'old',source:'yesterday.dem'};report={source:'yesterday.dem',match_context:{extraction:{demo_sha256:'digest'}}};",ctx);
  ctx.fetch=async(url,options)=>{
    const body=JSON.parse(options.body);requests.push({url,body});
    if(url==='/api/matches/restore')return {ok:true,json:async()=>({match_id:'new',source:'yesterday.dem'})};
    return body.match_id==='old'?{ok:false,status:404,json:async()=>({detail:'This demo session expired. Load the demo again.'})}:{ok:true,json:async()=>({ready:true})};
  };
  assert.equal((await vm.runInContext("api('/api/utility',{body:JSON.stringify({match_id:'old',player:'one'})})",ctx)).ready,true);
  assert.equal(requests[1].body.demo_sha256,'digest');assert.equal(requests[2].body.match_id,'new');
  assert.equal(requests[2].body.player,'one');
});

test('failed utility analysis keeps the existing view and exports available',async()=>{
  const ctx=reader();
  vm.runInContext("match={match_id:'one'};document.getElementById('content').hidden=false;",ctx);
  ctx.fetch=async()=>({ok:false,status:500,json:async()=>({detail:'Analysis failed'})});
  await vm.runInContext("document.getElementById('analyze-utility').onclick()",ctx);
  assert.equal(ctx.document.getElementById('content').hidden,false);
  assert.equal(ctx.document.getElementById('download-json').disabled,false);
  assert.equal(ctx.document.getElementById('status').textContent,'Analysis failed');
});

test('round bullets and text export preserve reviewed wording, phases and evidence',()=>{
  const ctx=reader();
  const rows=[
    {text:'Vela tags Nova. Nova gets the frag.',phase:'live',paragraph:1,fact_ids:['hit'],evidence_ids:['e:hit']},
    {text:'After their death, Vela earns an assist.',phase:'after_death',paragraph:2,fact_ids:['assist'],evidence_ids:['e:assist']},
    {text:'After the round is decided, <b>Rook</b> dies.',phase:'post_round',paragraph:3,fact_ids:['late'],evidence_ids:['e:late']}
  ];
  ctx.fixture.rounds[0].lives=[{player:'Vela',status:'died',narrative:rows,text:'Legacy joined prose.',facts:[]}];
  const before=JSON.stringify(ctx.fixture);
  const panel=vm.runInContext('scene(report.rounds[0])',ctx);
  const list=descendants(panel,'ul').find(e=>e.className==='recap-bullets');
  assert.deepEqual(descendants(list,'li').map(e=>e.textContent),rows.map(r=>r.text));
  assert.equal(descendants(list,'b').length,0);
  assert.equal(descendants(panel,'details').length>=2,true);
  const exported=vm.runInContext('readingText()',ctx);
  for(const row of rows)assert.ok(exported.includes('- '+row.text));
  assert.doesNotMatch(exported,/Legacy joined prose/);
  assert.equal(JSON.stringify(ctx.fixture),before);
});

test('closing player plan has five headings, retains evidence and follows the conclusion in export',()=>{
  const ctx=reader();
  const labels=['Focus first','What you do well','How to improve','Stay consistent','Build on your strength'];
  ctx.plan={version:1,subject:'Player One',subject_id:'one',facts:[{id:'f:1',text:'A recorded contribution.',evidence_ids:['e:1']}],
    items:labels.map((label,i)=>({label,text:'Distinct plan point '+i,phase:'feedback',fact_ids:['f:1'],evidence_ids:['e:1']}))};
  ctx.fixture.feedback.overall[0].player_summary=ctx.plan;
  ctx.fixture.feedback.overall[0].narrative=ctx.plan.items;
  const panel=vm.runInContext('playerSummaryPanel([plan],{},report.match_context)',ctx);
  assert.deepEqual(descendants(panel,'dt').map(e=>e.textContent),labels);
  assert.equal(descendants(panel,'dd').length,5);
  assert.equal(descendants(panel,'details').length,1);
  const output=vm.runInContext('readingText()',ctx);
  assert.ok(output.indexOf('## Conclusion')<output.indexOf('Your next-match plan'));
  assert.equal(output.split('Distinct plan point 0').length-1,1);
  assert.doesNotMatch(text(vm.runInContext('feedbackPanel(report.feedback.overall,"Overall review")',ctx)),/Distinct plan point/);
  ctx.reviewFixture={player_summaries:[ctx.plan,{...ctx.plan,subject_id:'another',subject:'Another player'}],active_summary_player:'one'};
  vm.runInContext('matchReview=reviewFixture',ctx);
  assert.equal(vm.runInContext('activeMatchSummaries()[0].subject_id',ctx),'one');
  assert.equal(vm.runInContext('activeMatchSummaries().length',ctx),1);
});

test('utility comparison is visible and exported even without model coaching',()=>{
  const ctx=reader();ctx.fixture.feedback.rounds[0].narrative=[];
  ctx.fixture.feedback.rounds[0].utility_analysis={priorities:[{title:'Flashbang',family:'flash',round:1,
    observation:'Held before contact.',alternative:'Coordinate the teammate flash.',benefit:'Keep the rifle ready.',practice:'Repeat 10 times.',check:'Check facing.',
    pro_examples:[],pro_status:'No comparable professional example.',pro_scope:'Historical corpus.',evidence_ids:[]}]};
  const panel=vm.runInContext('feedbackPanel(report.feedback.rounds,"Round coaching")',ctx);
  assert.match(text(panel),/What you did/);assert.match(text(panel),/Coordinate the teammate flash/);
  assert.match(vm.runInContext('readingText()',ctx),/What to try instead: Coordinate the teammate flash/);
});

test('visual review renders findings, scope, overlays and exports without fabricated scores',()=>{
  const ctx=reader();
  ctx.visualEntry={subject:'Player One',round:1,visual_analysis:{assessed_windows:1,reviewed_windows:2,
    method:{perspective:'First-person replay',grade:'Head-relative separation',limits:['Sampled windows.']},
    windows:[{round:1,start_tick:100,end_tick:200,assessed_preparation_frames:2,frames:[],findings:[{kind:'placement_low',text:'Your crosshair was below the visible head.',frame_ids:['v1']}]}]}};
  const panel=vm.runInContext('visualPanel(visualEntry,{})',ctx);
  assert.match(text(panel),/1 of 2 rendered/);assert.match(text(panel),/below the visible head/);
  assert.doesNotMatch(text(panel),/why.*missed|score/);
  assert.match(vm.runInContext('visualText(visualEntry).join(" ")',ctx),/Round 1/);
  ctx.vframe={kind:'visual_frame',round:1,tick:120,image_url:'/api/visual/frame/test.jpg',visible_enemy_count:1,status:'measured',
    crosshair:[.5,.5],targets:[{head_box:[.48,.42,.52,.46],body_box:[.46,.42,.55,.8]}],target:{placement:'low'},prefire:true};
  const figure=vm.runInContext('visualFrame(vframe)',ctx);
  assert.equal(descendants(figure,'img')[0].src,'/api/visual/frame/test.jpg');
  assert.equal(descendants(figure,'span').find(x=>x.className==='visual-head-box').style.left,'48%');
  assert.match(text(figure),/Below head/);
});

test('round and match takeaways are visible lists, with distinct scope and retained evidence',()=>{
  const ctx=reader();
  const round=vm.runInContext('scene(report.rounds[0])',ctx);
  const panel=round.children.at(-1);
  assert.equal(panel.tagName,'section');
  assert.equal(panel.children[0].textContent,'Round 1 takeaways');
  assert.equal(descendants(panel,'ul').length,1);
  assert.deepEqual(descendants(panel,'li').map(p=>p.textContent),['Round one takeaway.']);
  assert.doesNotMatch(text(panel),/Round two|Whole-match|Legacy paragraph/);
  assert.equal(descendants(panel,'details')[0].children[0].textContent,'Inspect evidence · 1 observations');
  const overall=vm.runInContext("feedbackPanel(report.feedback.overall,'Overall match review')",ctx);
  assert.equal(overall.tagName,'section');
  assert.deepEqual(descendants(overall,'li').map(p=>p.textContent),['Whole-match takeaway.']);
});

test('existing reviewed text stays intact and missing coaching is not fabricated',()=>{
  const ctx=reader();
  ctx.fixture.feedback.overall[0].narrative[0].text='<b>After death</b>, an assist is recorded. Check playback before judging support.';
  const before=JSON.stringify(ctx.fixture);
  const panel=vm.runInContext("feedbackPanel(report.feedback.overall,'Overall match review')",ctx);
  assert.equal(descendants(panel,'li')[0].textContent,ctx.fixture.feedback.overall[0].narrative[0].text);
  assert.equal(JSON.stringify(ctx.fixture),before);
  const missing=vm.runInContext("feedbackPanel([{subject:'Player',text:'Unreviewed local diagnosis.'}],'Round takeaways')",ctx);
  assert.equal(descendants(missing,'li').length,0);
  assert.match(text(missing),/No coaching yet/);
  assert.doesNotMatch(text(missing),/Unreviewed local diagnosis/);
});

test('browser text export includes bullets under their rounds and overall scope',()=>{
  const ctx=reader();
  const output=vm.runInContext('readingText()',ctx);
  assert.match(output,/- Round one takeaway\./);
  assert.match(output,/- Whole-match takeaway\./);
  assert.ok(output.indexOf('Round one takeaway.')<output.indexOf('## Round 2'));
  assert.ok(output.indexOf('Round two takeaway.')<output.indexOf('### Overall match review'));
  assert.ok(output.indexOf('Whole-match takeaway.')<output.indexOf('## Conclusion'));
});

test('movement measurements render without generated coaching and retain review windows',()=>{
  const ctx=reader();
  const entry=ctx.fixture.feedback.overall[0];delete entry.narrative;
  entry.movement_analysis={text:'2/8 eligible openings above reference.',playback_status:'not_reviewed',
    limitations:['Unknown visibility.'],profile:{source:'https://example.test/data',criterion_source:'https://example.test/criterion'},
    summary:{firearm_shots:172,patterns:[],excluded_reasons:{crouched_or_transitioning:100}},
    shots:[{round:5,tick:33292,weapon:'galilar',first_in_burst:true,status:'above_reference',
      speed_before_at_after:[91.162,83.742,76.942],reference_speed:73.1,evidence_ids:['e:shot'],
      review_window:{start_tick:33272,end_tick:33305,available_ticks:34,requested_ticks:34}}]};
  const panel=vm.runInContext("feedbackPanel(report.feedback.overall,'Overall match review')",ctx);
  assert.match(text(panel),/2\/8 eligible/);assert.match(text(panel),/crouched or transitioning: 100/);
  assert.match(text(panel),/33272–33305/);assert.match(text(panel),/not reviewed/);
  assert.match(text(panel),/No recurring weapon-specific pattern/);
  assert.match(vm.runInContext("feedbackText(report.feedback.overall,'Review').join('\\n')",ctx),/2\/8/);
});

test('full practice instructions remain available beneath the takeaways',()=>{
  const ctx=reader(),entry=ctx.fixture.feedback.overall[0];
  entry.mechanics_analysis={practice_plan:[{title:'Small correction, then one shot',reason:'A recorded firearm exchange.',
    steps:'Alternate sides for 30 repetitions.',target:'Aim for 24/30 first-shot head hits.',basis:'scenario_practice',evidence_ids:['e:1']}],
    coverage:{measured_alignment_windows:0,combat_encounters:1},method:{limits:['No visible-target grade.']}};
  const panel=vm.runInContext("feedbackPanel(report.feedback.overall,'Review')",ctx);
  assert.match(text(panel),/30 repetitions/);assert.match(text(panel),/24\/30/);
  assert.equal(panel.children[1].tagName,'section');
  assert.match(text(panel.children[1]),/Whole-match takeaway/);
  assert.equal(panel.children[2].tagName,'details');
  assert.match(text(panel.children[2]),/Your practice plan/);
  assert.match(vm.runInContext('readingText()',ctx),/24\/30 first-shot head hits/);
});


test('failed visual review still generates narrative with an explicit exported notice',async()=>{
  const ctx=reader();ctx.requests=[];
  vm.runInContext(`match={match_id:'current',synthetic:false}; $('include-visual').checked=true; $('selection').value='one';
    $('writer').value='openai'; $('llm-feedback').checked=true;
    ensureVisualReview=async()=>{throw new Error('Round 14 timing mismatch');};
    api=async(url,options)=>{requests.push({url,body:JSON.parse(options.body)});return {...fixture,warnings:[]};};
    render=()=>{$('content').hidden=false;};`,ctx);
  await vm.runInContext("$('generate').onclick()",ctx);
  assert.equal(ctx.requests.length,1);
  assert.equal(ctx.requests[0].body.visual_review,false);
  assert.equal(vm.runInContext('busy',ctx),false);
  assert.match(vm.runInContext("$('status').textContent",ctx),/no new visual aim grade/);
  assert.match(vm.runInContext('readingText()',ctx),/Round 14 timing mismatch/);
  assert.equal(vm.runInContext("$('content').hidden",ctx),false);
});

test('failed regeneration preserves the previous report',async()=>{
  const ctx=reader();
  vm.runInContext(`match={match_id:'current',synthetic:false}; $('include-visual').checked=false;
    api=async()=>{throw new Error('Writer unavailable');};`,ctx);
  await vm.runInContext("$('generate').onclick()",ctx);
  assert.equal(vm.runInContext('report===fixture',ctx),true);
  assert.match(vm.runInContext("$('status').textContent",ctx),/Writer unavailable/);
});


test('utility advice is visible beneath takeaways without changing saved text or exports',()=>{
  const ctx=reader(),entry=ctx.fixture.feedback.rounds[0];
  entry.utility_analysis={priorities:[{title:'Flashbang',family:'flash',round:1,
    observation:'Held before contact.',alternative:'Coordinate the teammate flash.',benefit:'Keep the rifle ready.',practice:'Repeat 10 times.',check:'Check facing.',
    pro_examples:[],pro_status:'No comparable professional example.',pro_scope:'Historical corpus.',evidence_ids:[]}]};
  const before=JSON.stringify(ctx.fixture);
  const panel=vm.runInContext('feedbackPanel([report.feedback.rounds[0]],"Takeaways")',ctx);
  assert.equal(panel.children[1].className,'coaching-subject');
  const utility=panel.children[2];
  assert.equal(utility.tagName,'section');
  assert.equal(utility.className,'utility-priorities');
  assert.match(text(utility),/Coordinate the teammate flash/);
  assert.match(vm.runInContext('readingText()',ctx),/Coordinate the teammate flash/);
  assert.equal(JSON.stringify(ctx.fixture),before);
});


test('upload progress uses bytes then returns to indeterminate parsing',async()=>{
  const ctx=reader();let request;
  ctx.XMLHttpRequest=class {constructor(){request=this;this.upload={};}open(){}setRequestHeader(){}send(){}};
  const promise=vm.runInContext("uploadDemo({name:'test.dem'})",ctx);
  request.upload.onprogress({lengthComputable:true,loaded:50,total:100});
  assert.equal(vm.runInContext("$('task-meter').value",ctx),50);
  request.upload.onload();
  assert.equal(vm.runInContext("$('task-meter').value",ctx),undefined);
  assert.equal(vm.runInContext("$('task-phase').textContent",ctx),'Parsing demo');
  request.status=200;request.responseText=JSON.stringify({match_id:'ready'});request.onload();
  assert.equal((await promise).match_id,'ready');
});
