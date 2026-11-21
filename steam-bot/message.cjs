const fs=require('node:fs');
function message(data,base,mid,recipient){
 if(!/^[a-f0-9]{32}$/.test(mid)||!/^7656119\d{10}$/.test(recipient))throw new Error('Invalid match or Steam ID.');
 const origin=new URL(base);
 if(!['http:','https:'].includes(origin.protocol)||origin.username||origin.password)throw new Error('Invalid app URL.');
 const player=data.players.find(p=>p.id===recipient);
 if(!player)throw new Error('The recipient is not a player in this match.');
 const link=new URL('/matches/'+mid,origin);link.searchParams.set('player',recipient);
 const clean=s=>String(s).replace(/[\r\n\[\]]/g,' ').slice(0,100);
 const score=Object.entries(data.match.teams).map(([id,name])=>clean(name)+' '+data.score[id]).join(' - ');
 return `CS2 Narrative: ${clean(data.match.map)} match report ready${data.match.synthetic?' (test data)':''}\n${score}${data.complete?'':' (partial recording)'}\n${player.kills} K / ${player.deaths} D / ${player.assists} A | ${player.adr??'N/A'} ADR | ${player.headshot_percent??'N/A'}% HS\nWould you like to review this match?\n${link.href}\nLocal test: open this link on the PC running the app.`;
}
function reserve(path){
 // Exclusive create also prevents concurrent tests from sending the same match.
 const fd=fs.openSync(path,'wx');fs.writeFileSync(fd,JSON.stringify({status:'sending',time:new Date().toISOString()}));fs.closeSync(fd);
}
module.exports={message,reserve};
