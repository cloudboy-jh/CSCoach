const {test}=require('node:test');const assert=require('node:assert/strict');const {EventEmitter}=require('node:events');const {loginSteam}=require('./login.cjs');
function setup(ask,timeoutMs=100){const user=new EventEmitter(),gc=new EventEmitter(),logs=[];Object.assign(user,{logOn(){},setPersona(){},async requestFreeLicense(){return {}},gamesPlayed(){},steamID:{getSteamID64:()=> 'bot'},myFriends:{main:3}});const result=loginSteam({user,gc,config:{recipient:'main',accountName:'bot',password:'fixture'},ask,log:s=>logs.push(s),SteamUser:{EResult:{},EFriendRelationship:{Friend:3},EPersonaState:{Online:1}},timeoutMs});return {user,gc,result,logs};}
test('waiting for human code does not consume connection timeout',async()=>{let enter;const x=setup(()=>new Promise(r=>enter=r),100);x.user.emit('steamGuard','mail',()=>{x.user.emit('loggedOn');x.user.emit('friendsList');x.gc.emit('connectedToGC')},false);await new Promise(r=>setTimeout(r,160));enter('ABCDE');await x.result;assert.ok(x.logs.includes('CS2 coordinator connected.'));assert.equal(x.user.listenerCount('steamGuard'),0);});
test('invalid input is not sent to Steam',async()=>{const inputs=['','123','ABCDE'];const x=setup(async()=>inputs.shift());let calls=0;x.user.emit('steamGuard','mail',code=>{calls++;assert.equal(code,'ABCDE');x.user.emit('friendsList');x.gc.emit('connectedToGC')},false);await x.result;assert.equal(calls,1);});
test('CS2 timeout preserves authenticated session for background retries',async()=>{const x=setup(async()=>'',15);x.user.emit('loggedOn');x.user.emit('friendsList');await x.result;assert.ok(x.logs.some(s=>s.includes('Staying signed in')));});

test('free license is requested before connecting the bot to CS2',async()=>{
 const x=setup(async()=>'',100);const steps=[];let grant;
 x.user.requestFreeLicense=ids=>{assert.deepEqual(ids,[730]);steps.push('license');return new Promise(r=>grant=r)};
 x.user.gamesPlayed=ids=>{assert.deepEqual(ids,[730]);steps.push('game');x.gc.emit('connectedToGC')};
 x.user.emit('friendsList');assert.deepEqual(steps,['license']);grant({grantedAppIds:[730]});await x.result;assert.deepEqual(steps,['license','game']);
});
test('license rejection is reported and does not launch CS2',async()=>{
 const x=setup(async()=>'',100);x.user.requestFreeLicense=async()=>{throw new Error('unavailable')};x.user.gamesPlayed=()=>assert.fail('must not launch');
 const check=assert.rejects(x.result,/free CS2 license/);x.user.emit('friendsList');await check;
});
