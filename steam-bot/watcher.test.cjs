const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const os=require('node:os');const path=require('node:path');
const c=require('./watcher-core.cjs');
const seed='CSGO-SSSSS-SSSSS-SSSSS-SSSSS-SSSSS',next='CSGO-AAAAA-AAAAA-AAAAA-AAAAA-AAAAA',third='CSGO-BBBBB-BBBBB-BBBBB-BBBBB-BBBBB',recipient='76561198000000001';
const fresh=()=>({version:1,recipient,cursor:seed,jobs:{}});
test('discovery saves jobs and cursor together, then sends only once',async()=>{
 const state=fresh();let writes=0,sends=0,imports=0;
 await c.discover(state,async code=>code===seed?next:null,()=>writes++);
 assert.equal(state.cursor,next);assert.equal(writes,1);
 const io={persist(){},log(){},async importMatch(){imports++;return 'a'.repeat(32)},async summary(){return 'summary'},async canSend(){},async send(){sends++}};
 await c.processOne(state,io);await c.processOne(state,io);
 assert.equal(sends,1);assert.equal(imports,1);assert.equal(state.jobs[next].status,'sent');
});
test('demo not ready retries later while newer matches can proceed',async()=>{
 const state=fresh();state.jobs[next]={status:'queued',attempts:0};state.jobs[third]={status:'queued',attempts:0};let sends=0;
 const io={persist(){},log(){},async importMatch(code){if(code===next)throw Error('not ready');return 'b'.repeat(32)},async summary(){return 'summary'},async canSend(){},async send(){sends++}};
 await c.processOne(state,io,100);assert.equal(state.jobs[next].nextAttempt,60100);
 await c.processOne(state,io,101);assert.equal(sends,1);assert.equal(state.jobs[third].status,'sent');
});
test('uncertain delivery is not automatically sent twice',async()=>{
 const state=fresh();state.jobs[next]={status:'ready',matchId:'a'.repeat(32),attempts:0};let sends=0;
 const io={persist(){},log(){},async summary(){return 'summary'},async canSend(){},async send(){sends++;throw Error('connection lost')}};
 await c.processOne(state,io);await c.processOne(state,io);assert.equal(sends,1);assert.equal(state.jobs[next].status,'unknown');
});
test('connection failure before send remains retryable and retains imported match',async()=>{
 const state=fresh();state.jobs[next]={status:'ready',matchId:'a'.repeat(32),attempts:0};
 await c.processOne(state,{persist(){},log(){},async summary(){return 'summary'},async canSend(){throw Error('offline')},async send(){assert.fail('must not send')}},0);
 assert.equal(state.jobs[next].status,'ready');assert.equal(state.jobs[next].matchId,'a'.repeat(32));
});
test('state persists across restarts and interrupted send is held',()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'cs2watch-')),file=path.join(dir,'state.json');
 try{const state=fresh();state.jobs[next]={status:'sending'};c.save(file,state);const restored=c.load(file,seed,recipient);assert.equal(restored.jobs[next].status,'unknown');assert.equal(restored.cursor,seed);assert.throws(()=>c.load(file,seed,'different'));}finally{fs.unlinkSync(file);fs.rmdirSync(dir)}
});
test('replay download accepts Valve CDN and rejects arbitrary or local destinations',()=>{
 assert.equal(c.replayURL('http://replay123.valve.net/730/test.dem.bz2'),'http://replay123.valve.net/730/test.dem.bz2');
 for(const url of ['http://127.0.0.1/test.dem.bz2','https://valve.net.attacker.com/test.dem.bz2','file:///test.dem.bz2','http://replay.valve.net:8080/test.dem.bz2','http://user:pass@replay.valve.net/test.dem.bz2'])assert.throws(()=>c.replayURL(url));
});
test('match API handles not-ready, success, rate limiting and revoked credentials',async()=>{
 const cfg={recipient,authCode:'private-auth',apiKey:'private-key'};
 assert.equal(await c.nextCode(async()=>({status:202}),cfg,seed),null);
 assert.equal(await c.nextCode(async()=>({status:200,ok:true,json:async()=>({result:{nextcode:next}})}),cfg,seed),next);
 await assert.rejects(()=>c.nextCode(async()=>({status:403}),cfg,seed),e=>e.fatal&&!e.message.includes('private-'));
 await assert.rejects(()=>c.nextCode(async()=>({status:429,ok:false}),cfg,seed),e=>!e.fatal);
});

test('startup accepts a real numeric Steam ID and names missing settings',()=>{
 const config={recipient,seed,authCode:'test',apiKey:'test',accountName:'test',password:'test'};
 assert.doesNotThrow(()=>c.validateConfig(config));
 assert.throws(()=>c.validateConfig({...config,recipient:'7656119dddddddddd'}),/Steam ID/);
 assert.throws(()=>c.validateConfig({...config,apiKey:''}),/Web API key/);
});

test('coordinator downtime does not exhaust queued demo attempts',async()=>{const state=fresh();state.jobs[next]={status:'queued',attempts:0};const processed=await c.processOne(state,{canImport:false,importMatch(){assert.fail('no coordinator')},persist(){},log(){}});assert.equal(processed,false);assert.equal(state.jobs[next].attempts,0);assert.equal(state.jobs[next].status,'queued');});
