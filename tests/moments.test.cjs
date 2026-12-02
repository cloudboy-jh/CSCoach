const {test}=require('node:test');
const assert=require('node:assert/strict');
const ui=require('../cs2story/static/moments.js');
function dom(){
  const document={createElement:tag=>new Element(tag),createElementNS:(ns,tag)=>new Element(tag)};
  class Element{
    constructor(tag){this.tagName=tag;this.children=[];this.ownerDocument=document;this.textContent='';this.classList={add(){}};}
    append(...items){this.children.push(...items);}
    replaceChildren(...items){this.children=[];this.append(...items);}
    setAttribute(name,value){this[name]=value;}
    scrollIntoView(){this.scrolled=true;}
    focus(){this.focused=true;}
  }
  return document.createElement('div');
}
const all=(e,tag)=>(e.tagName===tag?[e]:[]).concat(e.children.flatMap(c=>all(c,tag)));
const text=e=>[e.textContent,...e.children.map(text)].join(' ');
function fixture(){return {player_id:'76561198000000001',moments:[{id:'utility:throw1',kind:'utility',round:3,title:'Flash timing',text:'Review your sequence.',frames:[],capture:{kind:'utility',throw_id:'throw1'},examples:{
  scope:'Practice illustrations; schematic positions.',observation:'Friendly exposure recorded.',application:'Call the pop.',
  images:['good','bad'].map(role=>({role,url:`/api/utility/examples/${'a'.repeat(64)}/${role}.svg`,alt:`${role} example`}))
}}]};}
test('ready comparison has a directly accessible replay panel and preserves capture ownership',()=>{
  const host=dom(),data=fixture();let capture,owner;
  ui.render(data,host,{onCapture:(m,p,id)=>{capture=m;owner=id;}});
  assert.equal(all(host,'img').length,2);
  assert.equal(all(host,'article')[0].open,true);
  const panels=all(host,'section').filter(e=>e.className==='moment-panel');
  const replay=all(host,'details').find(e=>e.className==='feed-replay');
  assert.equal(replay.open,false);replay.open=true;replay.ontoggle();
  all(replay,'button')[0].onclick();
  assert.equal(capture,data.moments[0]);assert.equal(owner,data.player_id);
  assert.match(text(host),/Friendly exposure recorded/);
  const img=all(host,'img')[0];img.onerror();assert.equal(img.hidden,true);
  assert.match(text(host),/Reopen Key moments/);
});
test('example URL allowlist rejects traversal and active content',()=>{
  for(const url of ['javascript:alert(1)','https://evil.test/picture.svg',`/api/utility/examples/${'a'.repeat(64)}/../good.svg`,`/api/utility/examples/${'a'.repeat(64)}/good.svg?x=1`])assert.equal(ui.exampleUrl(url),null);
  const data=fixture();data.moments[0].examples.images[0].url='javascript:alert(1)';
  const host=dom();ui.render(data,host);assert.equal(all(host,'img').length,1);
  assert.doesNotMatch(ui.text(data),/javascript:/);
});
test('held utility needs no capture and exports examples with their context',()=>{
  const data=fixture(),moment=data.moments[0];moment.id='utility-held:seq1:flash';moment.capture=null;
  const host=dom();ui.render(data,host,{onCapture(){},onUtility(){assert.fail('No fake throw');}});
  assert.ok(!all(host,'button').some(e=>/Capture|Full utility/.test(e.textContent)));assert.doesNotMatch(text(host),/not been captured/);
  for(const expected of ['good example: /api/utility/examples/','bad example: /api/utility/examples/','schematic positions','Friendly exposure recorded','Call the pop'])assert.ok(ui.text(data).includes(expected));
});
test('replacement pictures include the available grenade, advice and evidence scope',()=>{
  const data=fixture();data.moments[0].utility_alternatives=[{label:'Smoke',image:{role:'good',url:`/api/utility/examples/${'b'.repeat(64)}/good.svg`,alt:'Smoke the crossing'},observation:'Smoke held before contact.',advice:'Test a covered crossing.',benefit:'Reduce exposed angles.',scope:'Recorded inventory; conditional practice option.'}];
  const host=dom();ui.render(data,host);
  assert.equal(all(host,'img').length,3);
  assert.match(text(host),/Utility to use instead · Smoke/);
  assert.match(ui.text(data),/Smoke held before contact/);
  assert.match(ui.text(data),/conditional practice option/);
});
test('matched alternative setup photographs render with instructions and source',()=>{
  globalThis.UtilityUI=require('../cs2story/static/utility.js');
  const data=fixture(),recipe=require('../cs2story/knowledge/utility.json').lineups[0];
  data.moments[0].utility_alternatives=[{label:'Smoke',image:data.moments[0].examples.images[0],practice_reference:{title:recipe.title,photos:[{url:recipe.position_photo.url,role:'Where to stand'},{url:recipe.aim_photo.url,role:'Where to aim'}],steps:[recipe.execution.steps],source_url:recipe.source_url}}];
  const host=dom();ui.render(data,host);
  assert.equal(all(host,'img').length,5);
  assert.match(text(host),/Setup photos · 1/);
  const setups=all(host,'section').filter(e=>e.className==='moment-panel').at(-1);
  assert.equal(setups.hidden,true);
  all(host,'button').find(e=>e.textContent==='Setup photos · 1').onclick();
  assert.equal(setups.hidden,false);assert.match(text(setups),/Where to stand/);
  assert.equal(all(host,'a')[0].href,recipe.source_url);
});
test('feed keeps all moments visible and preserves practice focus and replay expansion on refresh',()=>{
  const data=fixture();data.moments.push({...structuredClone(data.moments[0]),id:'utility:throw2',round:7,title:'Second throw'});
  const host=dom();ui.render(data,host);
  const jumps=all(host,'button').filter(e=>e.className==='moment-jump');
  jumps[1].onclick();
  let cards=all(host,'article');assert.equal(cards[0].hidden,false);assert.equal(cards[1].hidden,false);
  assert.equal(all(cards[1],'h3')[0].focused,true);
  const replay=all(cards[1],'details').find(e=>e.className==='feed-replay');replay.open=true;replay.ontoggle();
  ui.render(data,host);cards=all(host,'article');
  assert.equal(cards[0].hidden,false);assert.equal(cards[1].hidden,false);
  assert.equal(all(cards[1],'details').find(e=>e.className==='feed-replay').open,true);
  assert.equal(host.momentState.focus,'utility:throw2');
  data.player_id='76561198000000002';ui.render(data,host);
  assert.equal(all(host,'article')[0].open,true);
  assert.equal(all(all(host,'article')[0],'details').find(e=>e.className==='feed-replay').open,false);
  assert.equal(all(all(host,'article')[0],'button').find(e=>e.textContent==='Good vs bad')['aria-pressed'],'true');
});
test('fight takeaway stays beside replay and frame stepping retains the assessed overlays',()=>{
  const url=i=>`/api/visual/frame/${'a'.repeat(64)}/76561198000000001/r1-t100-200/frame-000${i}.jpg`;
  const data={player_id:'76561198000000001',moments:[{id:'fight1',kind:'combat',round:1,title:'Aim preparation',text:'Set the crosshair before contact.',frames:[0,1].map(i=>({url:url(i),tick:100+i,label:'Before',status:'measured',annotations:[{kind:'arrow',start:[.5,.7],end:[.5,.4]}]}))}]};
  const host=dom();ui.render(data,host);
  const card=all(host,'article')[0];assert.ok(card.children.some(e=>e.className==='moment-takeaway'&&e.textContent==='Set the crosshair before contact.'));
  assert.equal(all(card,'details')[0].open,false);
  assert.equal(all(card,'line').length,1);
  all(card,'button').find(e=>e.textContent==='Next →').onclick();assert.equal(all(card,'img')[0].src,url(1));
  data.moments[0].frames[1].status='unassessable';ui.render(data,host);all(host,'button').find(e=>e.textContent==='Next →').onclick();assert.equal(all(host,'line').length,0);
});
