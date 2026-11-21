const $=id=>document.getElementById(id);
const mid=location.pathname.split('/').filter(Boolean).pop();
const element=(tag,text)=>{const el=document.createElement(tag);el.textContent=text;return el;};
const value=v=>v===null?'—':String(v);
(async()=>{
 try{
  const response=await fetch('/api/matches/'+encodeURIComponent(mid)+'/stats');
  const data=await response.json();if(!response.ok)throw new Error(data.detail || 'Match unavailable.');
  $('title').textContent=data.match.map.replace(/^(de_|cs_)/,'')+' · Match stats';
  $('score').textContent=Object.entries(data.match.teams).map(([id,name])=>name+' '+data.score[id]).join(' — ');
  $('coverage').textContent=(data.match.synthetic?'Synthetic test match · ':'')+(data.complete?'Completed recording':'Partial recording — totals may not represent the full match')+' · '+data.live_rounds+' recorded live rounds';
  $('scope').textContent=data.scope;
  data.match.warnings.forEach(w=>$('warnings').append(element('li',w)));
  data.players.forEach(p=>$('player').append(new Option(p.name,p.id)));
  const requested=new URLSearchParams(location.search).get('player');
  if(data.players.some(p=>p.id===requested))$('player').value=requested;
  function select(){
   const p=data.players.find(p=>p.id===$('player').value);
   $('personal').replaceChildren();$('scoreboard').replaceChildren();
   data.players.forEach(row=>{const tr=document.createElement('tr');if(row.id===p?.id)tr.className='selected';[row.name,data.match.teams[row.team],row.kills,row.deaths,row.assists,value(row.adr),value(row.headshot_percent)].forEach(v=>tr.append(element('td',v)));$('scoreboard').append(tr);});
   $('review').hidden=!p;$('copy').disabled=!p;if(!p)return;
   [['K / D / A',`${p.kills} / ${p.deaths} / ${p.assists}`],['ADR',value(p.adr)],['Headshot kills',value(p.headshot_percent)+(p.headshot_percent===null?'':'%')]].forEach(([label,total])=>{const card=element('div','');card.className='metric';card.append(element('span',label),element('strong',total));$('personal').append(card);});
   $('review').href='/coach?'+new URLSearchParams({match:mid,player:p.id});
   history.replaceState(null,'','/matches/'+encodeURIComponent(mid)+'?'+new URLSearchParams({player:p.id}));
  }
  $('player').onchange=select;select();$('report').hidden=false;$('status').textContent='';
  $('copy').onclick=async()=>{try{await navigator.clipboard.writeText(location.href);$('copy-status').textContent='Match link copied.';}catch{$('copy-status').textContent='Copy this address: '+location.href;}};
 }catch(error){$('title').textContent='Match unavailable';$('status').textContent=error.message;}
})();
