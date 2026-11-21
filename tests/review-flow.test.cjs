const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const settle=()=>new Promise(resolve=>setImmediate(resolve));

function setup(fetcher,href='http://localhost/coach'){
  let document;
  class Element{
    constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.events={};this.textContent='';this.value='';this.open=false;}
    append(...items){this.children.push(...items);for(const n of items)n.parent=this;}
    replaceChildren(...items){this.children=[];this.append(...items);}
    setAttribute(k,v){this[k]=v;}
    addEventListener(k,v){this.events[k]=v;}
    contains(node){return this===node||this.children.some(c=>c.contains(node));}
    blur(){document.activeElement=document.body;}
    querySelectorAll(selector){const nodes=this.children.flatMap(c=>[c,...c.querySelectorAll('*')]);return nodes.filter(n=>selector==='*'||(selector==='[data-draft]'?n.dataset.draft!=null:selector.includes('details')?n.tagName==='DETAILS'&&n.dataset.key!=null&&(!selector.includes('[open]')||n.open):false));}
  }
  const elements=new Map();document={body:new Element('body'),createElement:t=>new Element(t),getElementById:id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id);}};document.activeElement=document.body;
  const timers=new Map(),storage=new Map();let nextTimer=0;
  const location={href,search:new URL(href).search};
  const context={document,location,URL,URLSearchParams,Map,console,crypto:{randomUUID:()=>`request-${++nextTimer}`},
    setTimeout:(fn,delay)=>{const id=++nextTimer;timers.set(id,{fn,delay});return id;},clearTimeout:id=>timers.delete(id),
    localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},
    history:{replaceState:(_,__,url)=>{location.href=String(url);location.search=new URL(url).search;}},
    fetch:async(url,options)=>{const data=await fetcher(url,options);return {ok:true,json:async()=>structuredClone(data)};}};
  vm.createContext(context);vm.runInContext(fs.readFileSync(require.resolve('../cs2story/static/review-flow.js'),'utf8'),context);
  const host=new Element(),startButton=new Element('button');let selection={match:{match_id:'m1'},player:'1',written:false};let flow;
  flow=context.ReviewFlow.mount({host,startButton,getContext:()=>selection,selectReview:r=>{selection={...selection,match:r.match,player:r.player_id};flow.contextChanged();},onMoments:()=>{}});
  return {host,startButton,flow,context,document,timers,change:p=>{selection={...selection,player:p};flow.contextChanged();},nodes:()=>host.querySelectorAll('*'),async timer(delay){const item=[...timers].find(([id,t])=>t.delay===delay);assert.ok(item);timers.delete(item[0]);await item[1].fn();await settle();}};
}
function fixture(status='complete'){
  return {id:'r1',match_id:'m1',match:{match_id:'m1'},player_id:'1',player:'One',map:'de_test',synthetic:true,updated:1,status,
    feedback:[],goal:null,comparison:{available:false,message:'Need another match.'},
    stages:{coaching:{label:'Coaching',status:status==='complete'?'complete':'running'}},
    results:{overview:{players:[{id:'1',kills:1,deaths:1,assists:0,adr:50}],scope:'Recorded'},
      coaching:{cards:[{id:'c1',round:1,title:'Review contact',observation:'Recorded contact',interpretation:'A scenario',action:'Practise',evidence:[],frames:[],drill:{title:'Test drill',steps:'Repeat 10 times',goal:'Count hits'}}],coverage:'Recorded'}}};
}

test('duplicate clicks are single flight and late responses cannot replace another player',async()=>{
  let resolveStart,calls=0;
  const ui=setup(async(url)=>{if(url==='/api/reviews'){calls++;if(calls===1)return {reviews:[]};return await new Promise(resolve=>resolveStart=resolve);}return fixture();});
  await settle();const pending=ui.startButton.onclick();await ui.startButton.onclick();assert.equal(calls,2);
  ui.change('2');resolveStart(fixture());await pending;
  assert.ok(!ui.nodes().some(n=>n.textContent==='One · test'));
  assert.equal(new URL(ui.context.location.href).searchParams.get('player'),'2');
});

test('polling defers replacement while typing and preserves feedback drafts afterward',async()=>{
  let result=fixture('running');
  const ui=setup(async(url,options)=>url==='/api/reviews'&&!options?.method?{reviews:[]}:result);
  await settle();await ui.startButton.onclick();
  const note=ui.nodes().find(n=>n.dataset.draft==='feedback:c1');note.value='I was clearing another angle';ui.document.activeElement=note;
  result=fixture();result.updated=2;await ui.timer(1500);
  assert.ok(ui.host.contains(note));
  ui.document.activeElement=ui.document.body;ui.host.events.focusout();await ui.timer(200);
  assert.equal(ui.nodes().find(n=>n.dataset.draft==='feedback:c1').value,'I was clearing another angle');
});

test('refresh restores the explicit review even after initial context cleanup',async()=>{
  const ui=setup(async(url)=>url==='/api/reviews'?{reviews:[]}:fixture(),'http://localhost/coach?review=r1');
  await settle();await ui.flow.restore();
  assert.ok(ui.nodes().some(n=>n.textContent==='One · test'));
  assert.equal(new URL(ui.context.location.href).searchParams.get('review'),'r1');
});
