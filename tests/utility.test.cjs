const {test}=require('node:test');
const assert=require('node:assert/strict');
const ui=require('../cs2story/static/utility.js');
const reference=require('../cs2story/knowledge/utility.json');
const {summarize}=require('../cs2story/static/evidence.js');

test('evidence distinguishes empty and unknown inventory and shows blind duration',()=>{
  const fields=r=>Object.fromEntries(summarize('e',r).fields);
  assert.equal(fields({kind:'sample',inventory:[]})['Recorded inventory'],'Empty');
  assert.equal(fields({kind:'sample',inventory:null})['Recorded inventory'],undefined);
  assert.equal(fields({kind:'player_blind',actor:'1',duration:2.5})['Recorded blind duration (seconds)'],'2.5');
});

function fixture(){return {player:{name:'Player <script>alert(1)</script>'},source:'example.dem',map:'de_nuke',synthetic:false,
  summary:{smoke:{throws:1,held_options:0},flash:{throws:0,held_options:1}},coverage:{inventory_assessable:1,combat_sequences:1},
  reference:{...reference,lineups:reference.lineups.filter(l=>l.map==='de_nuke')},limitations:['No current-build verification.'],method:{scope:'Live only.',missing:'Visibility unknown.'},match_context:{roster:[{id:'1',name:'One'},{id:'2',name:'Two'}]},
  sequences:[{round:1,side:2,start_tick:100,end_tick:500,place:'Outside',evidence_ids:['e1'],team_throw_ids:[],inventory:{status:'recorded_before_contact',tick:120,items:['Flashbang']},
    timeline:[{evidence_id:'e1',tick:200,seconds:2,kind:'player_blind',actor:'1',target:'2',duration:null,phase:'live'}],
    cards:[{family:'flash',label:'Flashbang',status:'held_option',observation:'Flashbang held at tick 120.',blinds:[],coaching:{comparison:'No throw before contact.',alternative:'Test from cover.',benefit:'Time the peek.',check:'Check facing.',practice:'10 repetitions.',practice_basis:'Editorial target.'}}]}]};}

function dom(){
  const document={createElement(tag){return new Element(tag);}};
  class Element{
    constructor(tag){this.tagName=tag;this.children=[];this.textContent='';this.ownerDocument=document;this.value='';}
    append(...items){this.children.push(...items);if(this.tagName==='select'&&!this.value)this.value=this.children[0].value;}
    replaceChildren(...items){this.children=[];this.append(...items);}
    setAttribute(name,value){this[name]=value;}
  }
  return document.createElement('div');
}
function all(e,tag){return (e.tagName===tag?[e]:[]).concat(e.children.flatMap(c=>all(c,tag)));}
function text(e){return [e.textContent,...e.children.map(text)].join(' ');}

test('standalone library filters all seven maps, exact fire variants and missing coverage',()=>{
  const maps=[...new Set(reference.lineups.map(l=>l.map))].map(id=>({id,name:id,count:reference.lineups.filter(l=>l.map===id).length,missing:id==='de_cache'?['T HE grenade']:[]}));
  const library={...reference,kind:'utility_library',maps};const host=dom();
  ui.renderLibrary(library,host,'de_cache');
  const [map,side,grenade]=all(host,'select');
  assert.equal(map.value,'de_cache');assert.equal(map.children.length,7);
  assert.match(text(host),/Coverage still missing: T HE grenade/);
  assert.equal(all(host,'img').length,15);
  assert.match(text(host),/Release alignment/);
  for(const m of maps){map.value=m.id;map.onchange();assert.equal(all(host,'details').length,m.count);}
  map.value='de_anubis';side.value='3';grenade.value='incgrenade';map.onchange();
  assert.equal(all(host,'details').length,1);assert.match(text(host),/Both left \+ right buttons/);
  grenade.value='molotov';grenade.onchange();assert.match(text(host),/No inspected recipe/);
  const exported=ui.text(library);assert.match(exported,/Zoomed aim landmark/);assert.match(exported,/Release alignment/);
  assert.match(exported,/Source: https:\/\/gonade.app/);
});

test('utility reader renders conditional cards, timeline, photos, filters and source evidence',()=>{
  const host=dom(),report=fixture();let clicked;
  ui.render(report,host,s=>clicked=s);
  assert.match(text(host),/POSSIBLE MISSED OPPORTUNITY/);
  assert.match(text(host),/source updated|Source updated/);
  assert.match(text(host),/not rethrown|unverified/);
  assert.equal(all(host,'img').length,16);
  assert.equal(all(host,'img')[0].referrerPolicy,'no-referrer');
  all(host,'button')[0].onclick();assert.equal(clicked,report.sequences[0]);
  const grenade=all(host,'select')[1];grenade.value='he';grenade.onchange();
  assert.match(text(host),/No matching utility sequences/);
  all(host,'img')[0].onerror();assert.match(text(host),/Reference image could not load/);
});

test('source URLs are HTTPS and image hosts are restricted; values are plain text',()=>{
  assert.equal(ui.safeUrl('javascript:alert(1)'),null);
  assert.equal(ui.safeUrl('https://evil.test/image.png',true),null);
  assert.equal(ui.safeUrl('/static/utility-reference/nuke-ct-inc-dark-stand.jpg',true),'/static/utility-reference/nuke-ct-inc-dark-stand.jpg');
  assert.equal(ui.safeUrl('/static/utility-reference/../secrets.jpg',true),null);
  const host=dom();ui.render(fixture(),host,()=>{});
  assert.match(all(host,'h2')[0].textContent,/<script>/);
  assert.equal(all(host,'script').length,0);
});

test('only explicitly matched recipes appear inside exchange cards and export keeps the reason',()=>{
  const r=fixture(),card=r.sequences[0].cards[0];
  card.lineup_checks=[{throw_id:null,reason:'Practice references matched.',matches:[{lineup_id:'nuke-flash-roof',reason:'Outside at tick 120; 25 units. Hindsight only.',anchor_id:'sample120'}]}];
  const host=dom();ui.render(r,host,()=>{});
  const article=all(host,'article')[0];
  assert.equal(all(article,'img').length,2);
  assert.match(text(article),/Where to stand/);
  assert.match(text(article),/25 units/);
  assert.doesNotMatch(text(article),/B Dark/);
  assert.match(ui.text(r),/sample120/);
  card.lineup_checks=[{reason:'No nearby setup.',matches:[]}];
  ui.render(r,host,()=>{});
  assert.equal(all(all(host,'article')[0],'img').length,0);
  assert.match(text(host),/No nearby setup/);
});

test('text export retains warnings, source dates, exact controls, evidence and unknown durations',()=>{
  const result=ui.text(fixture());
  for(const value of ['2026-10-14','Both left + right buttons','setpos','Evidence: e1','duration unknown','Editorial target.','No current-build verification.'])assert.ok(result.includes(value),value);
  assert.match(ui.executionText(reference.lineups[0]),/Jump throw/);
  assert.match(result,/forward-tap jump and crouch-jump/);
});

test('decision cards retain late throws, actual flash links and dated pro examples in view and export',()=>{
  const r=fixture(),c=r.sequences[0].cards[0];
  c.status='actual_throw';c.held_before_contact=true;
  c.coaching.self_flash_option='Self pop flash from cover.';c.coaching.team_flash_option='Call a teammate entry flash.';
  c.flash_links=[{text:'Two flashed the actual opponent before contact.'}];
  c.team_context=[{actor:'2',tick:190,seconds_from_contact:-.5}];
  c.pro_comparison={reason:'Historical example.',basis:'Same origin, side and phase.',limitation:'One historical match; not current meta.',examples:[{
    player:'Pro',team:'Team',round:2,tick:320,weapon:'flashbang',origin:'Ramp',seconds:12,next_contact_seconds:1.5,contact_place:'Ramp',
    source:{title:'Final',played_on:'2025-02-09',source_url:'https://example.com/match'},evidence:[{kind:'grenade_thrown',tick:320}]}]};
  const host=dom();ui.render(r,host,()=>{});const display=text(host),exported=ui.text(r);
  for(const value of ['HELD BEFORE CONTACT','Self pop flash','teammate entry flash','actual opponent','2025-02-09','320','not current meta']){
    assert.ok(display.includes(value),value);assert.ok(exported.includes(value),value);
  }
  c.status='team_support';c.held_before_contact=false;ui.render(r,host,()=>{});
  assert.match(text(host),/TEAMMATE FLASH SUPPORT/);assert.doesNotMatch(text(host),/POSSIBLE MISSED OPPORTUNITY/);
});

test('compact utility priorities preserve source records and safe links',()=>{
  const p={title:'Smoke',family:'smoke',round:3,observation:'Held smoke.',alternative:'Isolate an angle.',benefit:'Cross with fewer angles.',practice:'Repeat 10 times.',check:'Verify coverage.',
    pro_examples:[{text:'Dated pro example.',source_url:'javascript:alert(1)',evidence:[{tick:300}]}],pro_status:'Matched.',pro_scope:'Historical corpus.',evidence_ids:['e1']};
  const host=dom();let clicked;ui.renderPriorities({priorities:[p]},host,x=>clicked=x);
  assert.match(text(host),/What you did/);assert.match(text(host),/What to try instead/);
  assert.equal(all(host,'a')[0].href,undefined);assert.match(text(host),/300/);
  all(host,'button')[0].onclick();assert.equal(clicked,p);
  assert.match(ui.prioritiesText({priorities:[p]}).join('\n'),/Historical corpus/);
});

test('visual review leads with actual frames, hides measurements and wires capture',async()=>{
  const report=fixture();report.visual_comparisons=[{throw_id:'t1',round:1,label:'Smoke',origin:'T Spawn',photos:[],coaching:'Compare coverage.',evidence:{tick:123},alternative:null}];
  const host=dom();let requested=null;
  ui.render(report,host,()=>{},async id=>{requested=id;});
  assert.match(text(host),/Your utility, side by side/);
  assert.match(text(host),/Matching tutorial not verified yet/);
  assert.ok(all(host,'details').every(x=>!x.open));
  await all(host,'button').find(x=>x.textContent==='Capture my setup and aim').onclick();assert.equal(requested,'t1');
  report.visual_comparisons[0].photos=[{role:'Your aim',url:'/api/visual/frame/'+'a'.repeat(64)+'/76561198000000001/r2-t100-200/frame-0005.jpg'}];
  ui.render(report,host,()=>{});assert.ok(all(host,'img').some(x=>x.alt==='Your aim'));
  assert.equal(ui.safeUrl('/api/visual/frame/../../secret.jpg',true),null);
  assert.equal(ui.safeUrl('https://assets.nades.ai.evil.test/photo.jpg',true),null);
});

test('spawn review keeps early timing and shows the matching guide without a replacement claim',()=>{
  const report=fixture();const recipe=require('../cs2story/knowledge/utility_spawns.json').spawns[3];
  report.visual_comparisons=[{throw_id:'spawn',round:2,label:'Smoke',origin:'TSpawn',photos:[],coaching:'Keep the early spawn-smoke timing.',evidence:{},alternative:null,spawn_tutorial:recipe,spawn_context:{release_seconds:.438,detonation_seconds:8.234},verdict:'keep_opening_timing'}];
  report.spawn_guides=[recipe];const host=dom();ui.render(report,host,()=>{});
  assert.match(text(host),/KEEP YOUR OPENING TIMING/);
  assert.match(text(host),/Release \+0.44s · Detonation \+8.23s/);
  assert.match(text(host),/YOUR SPAWN/);
  assert.doesNotMatch(text(host),/Matching tutorial not verified yet/);
  assert.ok(all(host,'img').some(x=>x.src===recipe.photos[0].url));
  assert.match(ui.text(report),/spawn #4/);
  assert.match(ui.text(report),/Keep the early spawn-smoke timing/);
});

test('no recorded throws still shows held-utility coaching without opening a disclosure',()=>{
  const report=fixture();report.visual_comparisons=[];
  const host=dom();ui.render(report,host,()=>{});
  assert.match(text(host),/Test from cover/);
  assert.equal(all(host,'article').length,1);
  assert.doesNotMatch(text(host),/No recorded releases are available/);
});

test('recommendations render without capture, prioritize adjustments and export the basis',()=>{
  const report=fixture();
  const advice={status:'adjust',label:'Adjust this utility sequence',reason:'Friendly exposure recorded.',observation:'You flashed before contact.',
    alternative:'Call the pop and turn away.',benefit:'Preserve the entry timing.',practice:'Repeat from cover.',check:'Check the opponent view.',scope:'Sequence evidence.',
    lineup_matches:[],meta:{label:'Current meta not verified',reason:'Historical use is not a current ranking.'}};
  report.visual_comparisons=[{throw_id:'keep',round:1,label:'Smoke',photos:[],coaching:'Keep timing.',recommendation:{...advice,status:'keep'}},
    {throw_id:'adjust',round:2,label:'Flashbang',photos:[],coaching:'Compare timing.',recommendation:advice}];
  const host=dom();ui.render(report,host,()=>{});
  assert.equal(all(host,'select')[0].value,'adjust');
  const alt=all(host,'article')[1];
  assert.match(text(alt),/Call the pop and turn away/);assert.match(text(alt),/Preserve the entry timing/);
  assert.match(text(host),/Current meta not verified/);
  assert.match(ui.text(report),/Historical use is not a current ranking/);
  ui.render(report,host,()=>{},null,'keep');assert.equal(all(host,'select')[0].value,'keep');
});
