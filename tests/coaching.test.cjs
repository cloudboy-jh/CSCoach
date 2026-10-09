const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function reader() {
  class Element {
    constructor(tag='div') { this.tagName=tag; this.children=[]; this.textContent=''; this.options=[{}]; }
    append(...items) { this.children.push(...items); }
    replaceChildren(...items) { this.children=items; }
  }
  const elements = new Map();
  const document = {getElementById(id) { if(!elements.has(id))elements.set(id,new Element());return elements.get(id); },
    createElement(tag) { return new Element(tag); }, querySelectorAll() { return []; }};
  const ctx = vm.createContext({document,URLSearchParams,location:{search:''},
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
  assert.match(text(missing),/Coaching was not generated/);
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
