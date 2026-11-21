const fs=require('node:fs');const path=require('node:path');
const {spawnSync}=require('node:child_process');const {Readable,Transform}=require('node:stream');const {pipeline}=require('node:stream/promises');
const readline=require('node:readline/promises');const {Writable}=require('node:stream');
const SteamUser=require('steam-user');const GlobalOffensive=require('globaloffensive');const {ShareCode}=require('globaloffensive-sharecode');
const {message}=require('./message.cjs');const core=require('./watcher-core.cjs');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const config={recipient:process.env.CS2_RECIPIENT,seed:process.env.CS2_SEED,authCode:process.env.CS2_AUTH,apiKey:process.env.CS2_API,accountName:process.env.CS2_BOT_NAME,password:process.env.CS2_BOT_PASSWORD};
for(const k of Object.keys(process.env))if(k.startsWith('CS2_'))delete process.env[k];
const base='http://127.0.0.1:8000';const folder=path.join(process.env.LOCALAPPDATA,'CS2Narrative','steam-watcher');
let user,steamConnected=false,lockOwned=false;const lock=path.join(folder,'watcher.lock');
function log(text){
 console.log(new Date().toLocaleTimeString()+' '+text);
 // Only status messages reach this logger; credentials and Guard input never do.
 try{const file=path.join(folder,'watcher.log');if(fs.existsSync(file)&&fs.statSync(file).size>2*1024*1024)fs.renameSync(file,file+'.previous');fs.appendFileSync(file,new Date().toISOString()+' '+text+'\n');}catch{}
}
function acquire(){
 fs.mkdirSync(folder,{recursive:true});
 if(fs.existsSync(lock)){
  const pid=Number(fs.readFileSync(lock,'utf8'));let alive=true;
  try{process.kill(pid,0);}catch(e){if(e.code==='ESRCH')alive=false;}
  if(alive)throw core.safeError('A watcher is already running. Close its window before starting another.');
  fs.unlinkSync(lock);
 }
 fs.writeFileSync(lock,String(process.pid),{flag:'wx'});lockOwned=true;
}
function cleanup(){if(lockOwned){try{fs.unlinkSync(lock);}catch{}}}
process.on('exit',cleanup);process.on('SIGINT',()=>{if(user)user.logOff();process.exit(0);});
async function login(gc){
 let muted=false;const output=new Writable({write(c,e,cb){if(!muted)process.stdout.write(c,e);cb();}});
 const rl=readline.createInterface({input:process.stdin,output,terminal:true});
 const ask=async prompt=>{process.stdout.write(prompt);muted=true;try{return await rl.question('');}finally{muted=false;console.log();}};
 try{await require('./login.cjs').loginSteam({user,gc,config,ask,log,SteamUser});}
 finally{config.password='';rl.close();}
}

function gameURL(gc,code){
 if(!gc.haveGCSession)throw core.safeError('Waiting for the CS2 coordinator connection.');
 const id=String(new ShareCode(code).decode().matchId);
 return new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>finish(core.safeError('Demo details are not ready yet; will retry.')),30000);
  function finish(error,url){clearTimeout(timer);gc.removeListener('matchList',onList);error?reject(error):resolve(url);}
  function onList(matches){
   const match=matches.find(m=>String(m.matchid)===id);if(!match)return;
   const urls=[...(match.roundstatsall||[]),match.roundstats_legacy].filter(Boolean).map(r=>r.map).filter(Boolean);
   const url=urls.find(u=>u.includes('.dem.bz2'));
   if(!url)return finish(core.safeError('Valve has not published this replay yet; will retry.'));
   try{finish(null,core.replayURL(url));}catch{finish(core.safeError('Replay server address was not recognized; check tracker support.'));}
  }
  gc.on('matchList',onList);try{gc.requestGame(code);}catch{finish(core.safeError('Unable to request replay details.'));}
 });
}
async function download(url,file){
 for(let i=0;i<5;i++){
  const response=await fetch(core.replayURL(url),{redirect:'manual',signal:AbortSignal.timeout(180000)});
  if([301,302,303,307,308].includes(response.status)){await response.body?.cancel();url=new URL(response.headers.get('location'),url).href;continue;}
  if(!response.ok){await response.body?.cancel();throw core.safeError('Replay is not downloadable yet; will retry.');}
  let size=0;const cap=new Transform({transform(chunk,encoding,cb){size+=chunk.length;cb(size>512*1024*1024?new Error('Too large'):null,chunk);}});
  await pipeline(Readable.fromWeb(response.body),cap,fs.createWriteStream(file));return;
 }
 throw core.safeError('Too many replay download redirects.');
}
async function importMatch(gc,code){
 const work=fs.mkdtempSync(path.join(folder,'demo-'));const compressed=path.join(work,'match.dem.bz2'),demo=path.join(work,'match.dem');
 try{
  log('New match: requesting and downloading replay.');await download(await gameURL(gc,code),compressed);
  const python=path.resolve(__dirname,'../.venv/Scripts/python.exe');
  const result=spawnSync(python,[path.join(__dirname,'unpack_demo.py'),compressed,demo],{timeout:120000,windowsHide:true,stdio:'pipe'});
  if(result.status!==0)throw core.safeError('Replay decompression failed or exceeded the 512 MB limit.');
  log('Parsing replay. Large demos can take several minutes.');
  const stream=fs.createReadStream(demo);
  let response;
  try{response=await fetch(base+'/api/matches?filename='+encodeURIComponent(code+'.dem'),{method:'POST',body:stream,duplex:'half',headers:{'Content-Type':'application/octet-stream','Content-Length':String(fs.statSync(demo).size)},signal:AbortSignal.timeout(900000)});}finally{stream.destroy();}
  if(!response.ok){
   let detail='';try{const body=await response.json();if(typeof body.detail==='string')detail=body.detail.slice(0,400).replace(/[\r\n]/g,' ');}catch{}
   throw core.safeError(response.status===409?'The app is parsing another demo; will retry.':'Replay import failed (HTTP '+response.status+'): '+(detail||'No error detail returned.')+' Will retry.');
  }
  const data=await response.json();if(!/^[a-f0-9]{32}$/.test(data.match_id))throw new Error('Invalid match response');return data.match_id;
 }finally{for(const file of [compressed,demo]){try{fs.unlinkSync(file);}catch{}}try{fs.rmdirSync(work);}catch{}}
}
async function main(){
 core.validateConfig(config);
 acquire();const file=path.join(folder,config.recipient+'.json');const state=core.load(file,config.seed,config.recipient);const persist=()=>core.save(file,state);persist();
 user=new SteamUser({dataDirectory:null,autoRelogin:true});const gc=new GlobalOffensive(user);
 user.on('loggedOn',()=>{steamConnected=true;});
 user.on('disconnected',()=>{steamConnected=false;log('Steam disconnected; waiting to reconnect.');});
 user.on('error',()=>log('Steam connection unavailable. If it does not recover, restart the watcher.'));
 gc.on('connectedToGC',()=>log('CS2 connection ready. Queued demos can now be processed.'));
 gc.on('disconnectedFromGC',()=>log('CS2 connection lost. Keeping queued matches while reconnecting.'));
 await login(gc);
 log('Watching match history every 60 seconds. Leave this window open.');
 if(!gc.haveGCSession)log('Demo processing is waiting for CS2. Match discovery remains active.');
 log('Only matches newer than the starting match are sent. Ctrl+C stops the watcher.');
 for(;;){
  try{await core.discover(state,code=>core.nextCode(async(...args)=>{const response=await fetch(...args);await sleep(1500);return response;},config,code),persist);}
  catch(e){log(e.safeMessage||'Match-history connection unavailable; will retry.');if(e.fatal)throw e;}
  await core.processOne(state,{
   canImport:steamConnected&&gc.haveGCSession,
   importMatch:code=>importMatch(gc,code),persist,log,
   summary:async mid=>{const response=await fetch(base+'/api/matches/'+mid+'/stats',{signal:AbortSignal.timeout(30000)});if(!response.ok)throw new Error('Stats unavailable');return message(await response.json(),base,mid,config.recipient);},
   canSend:async()=>{if(!steamConnected||!user.steamID||user.myFriends[config.recipient]!==SteamUser.EFriendRelationship.Friend)throw core.safeError('Steam friendship or connection unavailable; will retry.');},
   send:text=>Promise.race([user.chat.sendFriendMessage(config.recipient,text,{containsBbCode:false}),new Promise((_,reject)=>setTimeout(()=>reject(new Error('Timeout')),30000).unref())])
  });
  await sleep(60000);
 }
}
main().catch(e=>{log(e.safeMessage||'Watcher stopped unexpectedly. Restart it; saved progress will be retained.');if(user)user.logOff();process.exit(1);});
