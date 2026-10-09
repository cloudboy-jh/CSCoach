const {test} = require('node:test');
const assert = require('node:assert/strict');
const {summarize} = require('../cs2story/static/evidence.js');
const roster = [{id:'one',name:'Player One',team:'A'}, {id:'two',name:'Player Two',team:'B'}];

test('event sides come from the event, not stable roster identity', () => {
  const event = {kind:'player_death',actor:'one',target:'two',actor_side:3,target_side:2,
    weapon:'ak47',place:'CTSpawn',target_place:'BombsiteA',round:13,tick:1024,phase:'post_round',headshot:true};
  const original = JSON.stringify(event);
  const fields = Object.fromEntries(summarize('e:1',event,roster).fields);
  assert.equal(fields.Actor,'Player One');
  assert.equal(fields.Target,'Player Two');
  assert.equal(fields['Actor side at event'],'CT');
  assert.equal(fields['Target side at event'],'T');
  assert.equal(fields['Event phase'],'post round');
  assert.equal(fields['Actor location'],'CTSpawn');
  assert.equal(fields['Target location'],'BombsiteA');
  assert.equal(fields['Recorded weapon'],'AK-47');
  assert.equal(JSON.stringify(event),original);
});

test('missing identity, weapon, position and source remain unknown', () => {
  const fields = Object.fromEntries(summarize('e:2',{kind:'player_death',actor:null,target:'absent',weapon:null},roster).fields);
  assert.equal(fields.Actor,'Not recorded');
  assert.equal(fields.Target,'Unresolved player (absent)');
  assert.equal(fields['Actor location'],'Not recorded');
  assert.equal(fields['Recorded weapon'],'Not recorded');
  assert.equal(fields.Headshot,'Not recorded');
  assert.deepEqual(summarize('missing',null,roster),{title:'Source record unavailable',fields:[['Evidence ID','missing']]});
});

test('damage uses health damage and does not resolve the ambiguous M4 family code', () => {
  const fields = Object.fromEntries(summarize('e:3',{kind:'player_hurt',actor:'one',target:'two',damage:8,reported_damage:140,weapon:'m4a1'},roster).fields);
  assert.equal(fields['Health damage'],'8');
  assert.equal(fields['Recorded weapon'],'m4a1');
});

test('snapshots retain zero health and observed dead state without inventing a phase', () => {
  const fields = Object.fromEntries(summarize('s:1',{kind:'sample',player:'one',side:2,alive:false,health:0,place:null},roster).fields);
  assert.equal(fields.Health,'0');
  assert.equal(fields.Alive,'No');
  assert.equal(fields['Recorded location'],'Not recorded');
  assert.equal(fields['Event phase'],undefined);
});

test('round winners resolve stable team labels without guessing a missing result', () => {
  const fields = Object.fromEntries(summarize('r:1',{kind:'round_metadata',winner:'B',round:1},{}, {B:'Blue'}).fields);
  assert.equal(fields.Winner,'Blue');
  assert.equal(Object.fromEntries(summarize('r:2',{kind:'round_metadata',winner:null}).fields).Winner,'Not recorded');
});

test('the UI uses the active review roster, retains raw citations and uses safe text nodes', () => {
  const fs = require('node:fs');
  const vm = require('node:vm');
  class Element {
    constructor() { this.children=[]; this.textContent=''; this.open=false; this.options=[{}]; }
    append(...items) { this.children.push(...items); }
    replaceChildren(...items) { this.children=items; }
    showModal() { this.open=true; }
  }
  const elements = new Map();
  const document = {getElementById(id) { if(!elements.has(id))elements.set(id,new Element());return elements.get(id); },
    createElement() { return new Element(); },querySelectorAll() { return []; }};
  const context = vm.createContext({document,CS2Evidence:{summarize},URLSearchParams,
    location:{search:''},fetch:async()=>({ok:true,json:async()=>({model:'test',openai_available:false})})});
  vm.runInContext(fs.readFileSync(require.resolve('../cs2story/static/app.js'),'utf8'),context);
  const source = {id:'e:4',kind:'player_death',round:2,phase:'live',actor:'one',target:'two',actor_side:2,target_side:3};
  context.inputs={source};
  vm.runInContext(`
    report={match_context:{roster:[{id:'one',name:'Wrong stale roster'}]}};
    const references=Array.from({length:26},(_,i)=>'e:'+i);
    const store=Object.fromEntries(references.map(id=>[id,{...inputs.source,id}]));
    const reviewContext={roster:[{id:'one',name:'<script>literal name</script>'},{id:'two',name:'Actual opponent'}]};
    const passage={text:'Unchanged passage.',phase:'after_death',fact_ids:['f:1'],evidence_ids:references};
    const trace=traceFacts([passage],[{id:'f:1',evidence_ids:references}],store,reviewContext);
    trace.children[1].onclick();
  `,context);
  function texts(el) { return [el.textContent,...el.children.flatMap(texts)].join(' '); }
  assert.match(texts(elements.get('evidence-records')),/<script>literal name<\/script>/);
  assert.doesNotMatch(texts(elements.get('evidence-records')),/Wrong stale roster/);
  assert.equal(elements.get('evidence-phase').textContent,'Passage phase: after death');
  assert.match(texts(elements.get('evidence-records')),/Event phase live/);
  assert.match(elements.get('evidence-preview-note').textContent,/first 25/);
  const raw=JSON.parse(elements.get('evidence-data').textContent);
  assert.equal(raw.evidence_count,26);
  assert.equal(raw.evidence.length,25);
  assert.equal(raw.evidence[0].actor,'one');
  assert.equal(raw.facts[0].id,'f:1');
  assert.equal(elements.get('evidence-raw').open,false);
  assert.equal(elements.get('evidence-dialog').open,true);
});
