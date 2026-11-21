const {safeError}=require('./watcher-core.cjs');
function loginSteam({user,gc,config,ask,log,SteamUser,timeoutMs=120000}){
 return new Promise((resolve,reject)=>{
  let timer,done=false,friends=false,connected=false,prompting=false,challenges=0,startingGame=false;
  const arm=message=>{clearTimeout(timer);timer=setTimeout(()=>finish(safeError(message)),timeoutMs);};
  function finish(error,deferGC=false){
   if(done||(!error&&(!friends||(!connected&&!deferGC))))return;
   done=true;clearTimeout(timer);
   user.removeListener('error',onError);user.removeListener('steamGuard',onGuard);user.removeListener('loggedOn',onLogin);user.removeListener('friendsList',onFriends);gc.removeListener('connectedToGC',onGC);
   error?reject(error):resolve();
  }
  function onError(e){finish(safeError('Steam sign-in failed: '+(SteamUser.EResult[e.eresult]||'connection error')));}
  function onLogin(){log('Steam sign-in succeeded. Checking friendship...');arm('Signed into Steam, but the friend list did not arrive. Restart the watcher.');}
  async function onGuard(domain,callback,bad){
   if(done||prompting)return;
   if(bad)return finish(safeError('Steam rejected that code. Restart and use a fresh code from the bot account.'));
   clearTimeout(timer);prompting=true;challenges++;
   if(challenges>1)log('Steam requested another code; the previous attempt did not complete sign-in. Use the newest bot-account code.');
   log('Waiting for your code. Typing is hidden; press Enter to submit. There is no local timeout while you enter it.');
   try{
    let code;
    do{code=(await ask(domain?'Bot Steam Guard EMAIL code (hidden): ':'Bot Steam Guard MOBILE code (hidden): ')).trim();if(!/^[A-Za-z0-9]{5}$/.test(code))log('Enter the five-character Steam Guard code. Nothing was submitted.');}while(!done&&!/^[A-Za-z0-9]{5}$/.test(code));
    if(done)return;
    prompting=false;log('Code submitted. Waiting for Steam to confirm sign-in...');
    arm('Steam did not confirm sign-in after the code was submitted. Restart and use the latest bot-account code.');callback(code);
   }catch{finish(safeError('Steam Guard entry was cancelled.'));}finally{prompting=false;}
  }
  async function onFriends(){
   if(done||startingGame)return;
   if(user.steamID.getSteamID64()===config.recipient)return finish(safeError('The bot login is your main account. Run setup with the bot account login.'));
   if(user.myFriends[config.recipient]!==SteamUser.EFriendRelationship.Friend)return finish(safeError('Signed into Steam, but the bot and main account are not accepted friends.'));
   startingGame=true;log('Friendship confirmed. Requesting the free CS2 license for the bot...');
   arm('Steam did not answer the free CS2 license request. No game connection was attempted.');
   try{
    await user.requestFreeLicense([730]);
    if(done)return;
    friends=true;log('Free CS2 license request completed. Connecting to the CS2 coordinator...');
    clearTimeout(timer);timer=setTimeout(()=>{log('CS2 coordinator has not responded yet. Staying signed in and retrying in the background.');finish(null,true);},timeoutMs);
    user.setPersona(SteamUser.EPersonaState.Online);user.gamesPlayed([730]);finish();
   }catch(e){finish(safeError('The bot could not obtain its free CS2 license: '+(SteamUser.EResult[e.eresult]||'request failed')+'.'));}
  }
  function onGC(){connected=true;log('CS2 coordinator connected.');finish();}
  user.on('error',onError);user.on('steamGuard',onGuard);user.on('loggedOn',onLogin);user.on('friendsList',onFriends);gc.on('connectedToGC',onGC);
  log('Signing into the bot account...');arm('Steam sign-in did not respond. Check the connection and restart.');
  try{user.logOn({accountName:config.accountName,password:config.password});}catch{finish(safeError('Could not start Steam sign-in.'));}
 });
}
module.exports={loginSteam};
