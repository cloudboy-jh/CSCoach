const fs=require('node:fs');
const path=require('node:path');
const CODE=/^CSGO(?:-[A-Za-z0-9]{5}){5}$/;
function save(file,state){fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file+'.tmp',JSON.stringify(state,null,2));fs.renameSync(file+'.tmp',file);}
function load(file,seed,recipient){
 if(!CODE.test(seed))throw new Error('Invalid starting match code.');
 if(!fs.existsSync(file))return {version:1,recipient,seed,cursor:seed,jobs:{}};
 const s=JSON.parse(fs.readFileSync(file));
 if(s.version!==1||s.recipient!==recipient||!CODE.test(s.cursor)||!s.jobs)throw new Error('Tracker state does not match this account.');
 if(s.seed && s.seed!==seed){s.cursor=seed;}
 s.seed=seed;
 for(const j of Object.values(s.jobs))if(j.status==='sending'){j.status='unknown';j.note='Interrupted during delivery; check Steam chat before retrying.';}
 return s;
}
async function discover(state,next,persist){
 for(let i=0;i<5;i++){
  const code=await next(state.cursor);
  if(!code||code===state.cursor)return;
  if(!CODE.test(code))throw new Error('Valve returned an invalid match code.');
  state.jobs[code]??={status:'queued',attempts:0,nextAttempt:0};
  state.cursor=code;persist();
 }
}
async function processOne(state,io,now=Date.now()){
 const entry=Object.entries(state.jobs).find(([,j])=>['queued','ready'].includes(j.status)&&(j.nextAttempt||0)<=now&&(j.matchId||io.canImport!==false));
 if(!entry)return false;
 const [code,job]=entry;
 try{
  if(!job.matchId){job.matchId=await io.importMatch(code);job.status='ready';io.persist();}
  const text=await io.summary(job.matchId);
  await io.canSend(); // Failures here are safe to retry without sending.
  job.status='sending';io.persist();
  try{await io.send(text);job.status='sent';job.sentAt=new Date().toISOString();}
  catch{job.status='unknown';job.note='Steam did not confirm delivery. Check chat before retrying.';}
  io.persist();io.log(job.status==='sent'?'Match summary sent.':job.note);
 }catch(error){
  // Never retry a send whose outcome might be ambiguous.
  if(job.status==='sending'){job.status='unknown';job.note='Delivery outcome uncertain.';}
  else{job.attempts++;job.status=job.attempts>=12?'failed':job.matchId?'ready':'queued';job.nextAttempt=now+Math.min(3600000,60000*2**Math.min(job.attempts-1,6));job.note=error.safeMessage||'Demo download, parsing or connection unavailable; will retry.';}
  io.persist();io.log(job.status==='failed'?'Match needs attention after 12 attempts; newer matches will still be processed.':job.note);
 }
 return true;
}
function replayURL(value){
 const u=new URL(value);
 if(!['http:','https:'].includes(u.protocol)||u.username||u.password||u.port||!/(^|\.)(valve\.net|steamcontent\.com|steamstatic\.com)$/.test(u.hostname)||!u.pathname.endsWith('.dem.bz2'))throw new Error('Unexpected replay download address.');
 return u.href;
}
function safeError(text){const e=new Error(text);e.safeMessage=text;return e;}
async function nextCode(fetcher,config,known){
 const url=new URL('https://api.steampowered.com/ICSGOPlayers_730/GetNextMatchSharingCode/v1/');
 url.search=new URLSearchParams({key:config.apiKey,steamid:config.recipient,steamidkey:config.authCode,knowncode:known});
 const r=await fetcher(url,{signal:AbortSignal.timeout(20000)});
 if(r.status===202)return null;
 if([401,403,412].includes(r.status)){const e=safeError('Valve rejected tracking access. Check the API key, game authentication code and recent starting match code in setup.');e.fatal=true;throw e;}
 if(!r.ok)throw safeError('Valve match history is temporarily unavailable; will retry.');
 const code=(await r.json()).result?.nextcode;
 if(code==='n/a')return null;
 if(!CODE.test(code||''))throw safeError('Unexpected match-history response; will retry.');
 return code;
}
module.exports={CODE,save,load,discover,processOne,replayURL,safeError,nextCode};

function validateConfig(config){
 if(!/^7656119[0-9]{10}$/.test(config.recipient||''))throw safeError('The saved main Steam ID is invalid. Run setup again.');
 if(!CODE.test(config.seed||''))throw safeError('The starting match code is invalid. Run setup again.');
 for(const [key,label] of Object.entries({authCode:'Game Authentication Code',apiKey:'Steam Web API key',accountName:'bot login name',password:'bot password'}))if(!config[key])throw safeError('Missing '+label+'. Run setup again.');
}
module.exports.validateConfig=validateConfig;
