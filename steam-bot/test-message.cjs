const fs=require('node:fs');
const path=require('node:path');
const readline=require('node:readline/promises');
const {Writable}=require('node:stream');
const {message,reserve}=require('./message.cjs');
const {parseArgs}=require('node:util');
const {values}=parseArgs({options:{match:{type:'string'},recipient:{type:'string'},base:{type:'string',default:'http://127.0.0.1:8000'},preview:{type:'boolean',default:false}}});
async function main(){
 const {match:mid,recipient,base}=values;
 if(!mid||!recipient)throw new Error('Supply --match and --recipient.');
 const response=await fetch(new URL('/api/matches/'+encodeURIComponent(mid)+'/stats',base),{signal:AbortSignal.timeout(15000)});
 if(!response.ok)throw new Error('Match stats unavailable. Start the app and check the match link.');
 const payload=message(await response.json(),base,mid,recipient);
 console.log('Recipient: '+recipient+'\n\n'+payload+'\n');
 if(values.preview)return;
 if(!process.stdin.isTTY)throw new Error('Run this in an interactive terminal to sign in privately.');
 const dir=path.resolve(__dirname,'../output/steam-test-deliveries');fs.mkdirSync(dir,{recursive:true});
 const receipt=path.join(dir,mid+'-'+recipient+'.json');
 if(fs.existsSync(receipt))throw new Error('This match already has a delivery attempt. Check Steam chat before retrying; no duplicate was sent.');
 let muted=false;
 const output=new Writable({write(chunk,encoding,callback){if(!muted)process.stdout.write(chunk,encoding);callback();}});
 const rl=readline.createInterface({input:process.stdin,output,terminal:true});
 const ask=async(prompt,secret=false)=>{if(secret){process.stdout.write(prompt);muted=true;}try{const answer=await rl.question(secret?'':prompt);return secret?answer:answer.trim();}finally{if(secret){muted=false;process.stdout.write('\n');}}};
 let user;
 try{
  if((await ask('Send this one test message? Type SEND: '))!=='SEND'){console.log('Cancelled.');return;}
  const accountName=await ask('Bot Steam LOGIN name (not your main account): ');
  const password=await ask('Bot password (hidden): ',true);
  if(!accountName||!password)throw new Error('Login name and password are required.');
  const SteamUser=require('steam-user');
  user=new SteamUser({dataDirectory:null,autoRelogin:false});
  await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(new Error('Steam sign-in timed out.')),180000);
   const finish=(error)=>{clearTimeout(timer);error?reject(error):resolve();};
   user.on('error',error=>finish(new Error('Steam sign-in failed: '+(SteamUser.EResult[error.eresult]||'connection error'))));
   user.on('steamGuard',async(domain,callback,lastCodeWrong)=>{
    if(lastCodeWrong){finish(new Error('Steam Guard rejected the code. Wait for a fresh code before restarting.'));return;}
    try{callback(await ask(domain?'Steam Guard email code (hidden): ':'Steam Guard mobile code (hidden): ',true));}catch(error){finish(error);}
   });
   user.once('friendsList',()=>{
    if(user.steamID.getSteamID64()===recipient)return finish(new Error('You signed in as your main account. Use the bot account.'));
    if(user.myFriends[recipient]!==SteamUser.EFriendRelationship.Friend)return finish(new Error('Friendship is not accepted on both accounts yet.'));
    finish();
   });
   user.logOn({accountName,password});
  });
  reserve(receipt);
  try{
   await Promise.race([user.chat.sendFriendMessage(recipient,payload,{containsBbCode:false}),new Promise((_,reject)=>{const timer=setTimeout(()=>reject(new Error('Send timed out')),30000);timer.unref();})]);
   fs.writeFileSync(receipt,JSON.stringify({status:'accepted_by_steam',time:new Date().toISOString()}));
   console.log('Steam accepted the message. Check your main account chat, then open the match link.');
  }catch(error){
   fs.writeFileSync(receipt,JSON.stringify({status:'unknown',time:new Date().toISOString()}));
   throw new Error('Delivery was not confirmed. Check Steam chat before retrying; automatic retry is disabled to avoid duplicates.');
  }
 }finally{rl.close();if(user)user.logOff();}
}
main().then(()=>process.exit(0)).catch(error=>{console.error(error.message);process.exit(1);});
