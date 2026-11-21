/* Persistent review workflow. Plain text rendering; polling never blocks exploration. */
(function(root){
  const active=s=>s==='queued'||s==='running';
  function el(tag,text,cls){const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;}
  function button(text,action){const b=el('button',text,'subtle-button');b.type='button';b.onclick=action;return b;}
  async function request(url,body){const response=await fetch(url,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});let data;try{data=await response.json();}catch{throw Error('The server response could not be read. Your saved review is still available in history.');}if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Could not complete this action. Try again.');return data;}
  function evidence(card){const panel=el('details');panel.append(el('summary','Why this advice? · View evidence'));
    panel.append(el('p',card.interpretation));
    for(const record of card.evidence||[]){const item=el('details');item.append(el('summary',`Round ${record.round} · ${record.kind.replaceAll('_',' ')} · tick ${record.tick}`),el('pre',JSON.stringify(record,null,2)));panel.append(item);}
    for(const frame of card.frames||[]){if(!/^\/api\/visual\/frame\/[a-f0-9]{64}\/[0-9]{17}\/r[0-9]+-t[0-9]+-[0-9]+\/frame-[0-9]+\.jpg$/.test(frame.url))continue;
      const figure=el('figure'),image=el('img');image.src=frame.url;image.alt=`Replay ${frame.label||'frame'} at tick ${frame.tick}`;image.loading='lazy';figure.append(image,el('figcaption',image.alt));panel.append(figure);}
    if(!card.frames?.length)panel.append(el('p','No verified replay images attached to this finding. The observation uses the source records above.','hint'));
    return panel;
  }
  function mount({host,startButton,getContext,selectReview,onMoments,onReview}){
    let review=null,timer=null,epoch=0,inFlight=false,rendered='',operation=false;const drafts=new Map();
    const initialReview=new URLSearchParams(location.search).get('review');
    const history=document.getElementById('review-history-list');
    const announce=document.getElementById('review-announcement');
    function say(message){announce.textContent=message;}
    function remember(){const url=new URL(location.href);url.searchParams.set('review',review.id);url.searchParams.set('match',review.match_id);url.searchParams.set('player',review.player_id);root.history.replaceState(null,'',url);try{localStorage.setItem('cs2-guided-current',JSON.stringify({id:review.id,match:review.match_id,player:review.player_id}));}catch{}}
    function stop(){epoch++;clearTimeout(timer);timer=null;}
    function matches(){const c=getContext();return review&&c.match?.match_id===review.match_id&&c.player===review.player_id;}
    async function refreshHistory(){try{const data=await request('/api/reviews');history.replaceChildren();if(!data.reviews.length)history.append(el('p','Your reviewed matches will appear here.'));
      for(const item of data.reviews){history.append(button(`${item.player} · ${item.map} · ${new Date(item.created*1000).toLocaleDateString()}${item.synthetic?' · Test match':''} · ${item.status}`,()=>open(item.id)));}}
      catch{history.replaceChildren(el('p','History is unavailable while the server is disconnected.'),button('Try history again',refreshHistory));}}
    async function open(id){stop();const token=epoch;say('Opening saved review…');try{const data=await request('/api/reviews/'+id);if(token!==epoch)return;selectReview(data);review=data;rendered='';remember();onReview?.();draw();poll();say('Saved review opened.');}catch(e){say(e.message);}}
    function contextChanged(){stop();say('');drafts.clear();const url=new URL(location.href);url.searchParams.delete('review');const context=getContext();if(context.match)url.searchParams.set('match',context.match.match_id);if(context.player)url.searchParams.set('player',context.player);else url.searchParams.delete('player');root.history.replaceState(null,'',url);review=null;rendered='';host.replaceChildren(el('h2','Your next match starts here.'),el('p','Confirm your player, then review the match. Recorded results appear first; deeper coaching follows.'));startButton.disabled=!getContext().match||!getContext().player;}
    function draw(){if(!review||!matches())return;
      const key=JSON.stringify([review.updated,review.feedback,review.goal,review.comparison]);if(key===rendered)return;
      // Do not replace a feedback form, practice note, or evidence view while it is in use.
      if(host.contains(document.activeElement)&&['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName))return;
      for(const field of host.querySelectorAll('[data-draft]'))drafts.set(field.dataset.draft,field.value);
      const opened=[...host.querySelectorAll('details[open][data-key]')].map(n=>n.dataset.key);
      rendered=key;host.replaceChildren();
      host.append(el('p',review.synthetic?'SYNTHETIC TEST MATCH':'YOUR MATCH REVIEW','eyebrow'),el('h2',`${review.player} · ${review.map.replace(/^de_/,'')}`));
      const stages=el('div',null,'guided-stages'),meter=el('progress');const included=Object.values(review.stages).filter(s=>s.status!=='not_requested');meter.max=included.length;meter.value=included.filter(s=>s.status==='complete').length;meter.setAttribute('aria-label','Completed review steps');stages.append(meter);
      for(const [name,stage] of Object.entries(review.stages)){if(stage.status==='not_requested')continue;const line=el('p',`${stage.label}: ${stage.status==='complete'?'ready':stage.status}${stage.seconds!=null?' · '+stage.seconds+'s':''}`);
        if(['failed','interrupted'].includes(stage.status))line.append(button('Retry this step',()=>mutate('/retry',{stage:name})));stages.append(line);}
      if(active(review.status))stages.append(el('p','You can read the results below or explore other tools while the review continues.','hint'));
      if(review.status==='interrupted')stages.append(button('Resume saved review',()=>mutate('/retry',{})));
      if(review.message)stages.append(el('p',review.message));host.append(stages);
      const overview=review.results.overview,personal=overview.players.find(p=>p.id===review.player_id);
      if(personal){const stats=el('p',`${personal.kills} kills · ${personal.deaths} deaths · ${personal.assists} assists · ${personal.adr==null?'ADR unavailable':personal.adr+' ADR'}`,'guided-stats');host.append(stats,el('p',overview.scope,'hint'));}
      const result=review.results.coaching;
      if(result){host.append(el('h3','Start with these moments'),el('p',result.coverage,'hint'));
        if(!result.cards.length)host.append(el('p',result.empty_message));
        for(const card of result.cards){const article=el('article',null,'guided-card'),disputed=review.feedback.some(f=>f.card_id===card.id);
          article.append(el('p','ROUND '+card.round,'eyebrow'),el('h3',card.title),el('p',card.observation));
          if(disputed)article.append(el('p','You flagged this advice. Its recommendation is withheld from your practice choices. The source evidence remains available.','hint'),button('Undo feedback',()=>mutate('/feedback',{card_id:card.id,reason:'resolved',note:''})));
          else{article.append(el('p',card.interpretation,'hint'),el('p',card.action));const drill=el('details');drill.dataset.key='drill:'+card.id;drill.append(el('summary','Try this exercise · '+card.drill.title),el('p',card.drill.steps),el('p','Check: '+card.drill.goal));article.append(drill,button('Make this my next-match focus',()=>mutate('/goal',{card_id:card.id},true)));}
          const proof=evidence(card);proof.dataset.key='proof:'+card.id;article.append(proof);
          if(!disputed){const feedback=el('details');feedback.dataset.key='feedback:'+card.id;feedback.append(el('summary','This advice missed something'));
            const reason=el('select');reason.dataset.draft='reason:'+card.id;reason.setAttribute('aria-label','Why the advice missed something');for(const [value,label] of [['missing_context','Missing context'],['wrong_observation','Observation looks wrong'],['not_useful','Not useful to practise']]){const opt=el('option',label);opt.value=value;reason.append(opt);}
            const note=el('textarea');note.dataset.draft='feedback:'+card.id;note.maxLength=1500;note.placeholder='What should the coach know? (optional)';note.setAttribute('aria-label','Advice feedback');feedback.append(reason,note,button('Save feedback',()=>mutate('/feedback',{card_id:card.id,reason:reason.value,note:note.value})));article.append(feedback);}
          host.append(article);
        }
      }
      if(review.results.moments)host.append(button('Explore all key moments and replays',()=>onMoments(review.results.moments)));
      if(review.results.summary){const section=el('section');section.append(el('h3','Your personal recap'));for(const item of review.results.summary.summary.items){section.append(el('h4',item.label),el('p',item.text));const refs=(item.evidence_ids||[]).map(id=>({id,...review.results.summary.evidence[id]})).filter(r=>r.tick!=null);if(refs.length)section.append(evidence({interpretation:'Supporting source records for this takeaway.',evidence:refs,frames:[]}));}host.append(section);}
      if(review.goal){const goal=review.goal,section=el('section',null,'guided-goal');section.append(el('h3','Your saved practice focus'),el('p',goal.title),el('p',goal.drill.steps),el('p','Check: '+goal.drill.goal),el('p',`${goal.sessions.length} practice sessions logged · self-reported`));
        if(goal.disputed)section.append(el('p','This focus was flagged. Choose another supported exercise.'));
        else{const note=el('textarea');note.dataset.draft='practice:'+goal.review_id+':'+goal.card_id;note.maxLength=1000;note.placeholder='What did you practise? Record your result.';note.setAttribute('aria-label','Practice result');const requestId=root.crypto.randomUUID();section.append(note,button('Log a practice session',()=>mutate('/practice',{request_id:requestId,note:note.value,goal_review_id:goal.review_id,goal_card_id:goal.card_id},true)));}host.append(section);}
      if(review.comparison.available){const c=review.comparison;host.append(el('h3','Compared with your previous reviewed match on this map'),el('p',`Previously: utility held before ${c.previous.held_before_death} of ${c.previous.inventory_assessable} assessable deaths (${c.previous.deaths} deaths total). Now: ${c.current.held_before_death} of ${c.current.inventory_assessable} assessable deaths (${c.current.deaths} total).`),el('p',c.message,'hint'));}
      else host.append(el('p',review.comparison.message,'hint'));
      for(const field of host.querySelectorAll('[data-draft]'))if(drafts.has(field.dataset.draft))field.value=drafts.get(field.dataset.draft);
      for(const details of host.querySelectorAll('details[data-key]'))details.open=opened.includes(details.dataset.key);
    }
    async function mutate(path,body,reload=false){if(operation||!review)return;operation=true;const rid=review.id,token=epoch;try{const data=await request('/api/reviews/'+rid+path,body);if(token!==epoch)return;review=reload?await request('/api/reviews/'+rid):data;if(token!==epoch)return;if(path==='/practice'){for(const field of host.querySelectorAll('[data-draft]'))if(field.dataset.draft.startsWith('practice:'))field.value='';}rendered='';document.activeElement?.blur();draw();say(path==='/feedback'?(body.reason==='resolved'?'Feedback withdrawn. The practice option is available again.':'Feedback saved. This advice is withheld from your practice choices.'):path==='/practice'?'Practice session saved.':'Saved.');poll();}catch(e){say(e.message);}finally{operation=false;}}
    function poll(){clearTimeout(timer);if(!review||!active(review.status))return;const token=epoch,rid=review.id;timer=setTimeout(async()=>{try{const data=await request('/api/reviews/'+rid);if(token!==epoch)return;review=data;draw();if(!active(data.status)){say(data.status==='complete'?'Review ready. Your results are saved.':'Available results saved. You can retry the unfinished step.');refreshHistory();}poll();}catch{if(token!==epoch)return;say('Connection lost. Saved results are still readable; reconnecting…');timer=setTimeout(()=>poll(),4000);}},1500);}
    startButton.onclick=async()=>{if(inFlight)return;const context=getContext();if(!context.match||!context.player){say('Load a match and confirm your player first.');return;}stop();const token=epoch;inFlight=true;say('Opening your review…');try{const data=await request('/api/reviews',{match_id:context.match.match_id,player:context.player,written:context.written,model:context.model});if(token!==epoch)return;if(context.match.match_id!==data.match_id)selectReview(data);review=data;rendered='';remember();onReview?.();try{localStorage.setItem('cs2-preferred-player',context.player);}catch{}draw();refreshHistory();poll();say(active(data.status)?'Recorded results are ready. More coaching is on its way.':'Saved review opened.');}catch(e){say(e.message);}finally{inFlight=false;}};
    document.getElementById('refresh-review-history').onclick=refreshHistory;
    host.addEventListener('focusout',()=>{const token=epoch;setTimeout(()=>{if(token===epoch&&review&&!operation)draw();},200);});
    contextChanged();refreshHistory();
    async function restore(){if(initialReview){await open(initialReview);return;}try{const saved=JSON.parse(localStorage.getItem('cs2-guided-current')||'null'),c=getContext();if(saved&&saved.match===c.match?.match_id&&saved.player===c.player)await open(saved.id);}catch{}}
    return {contextChanged,open,refreshHistory,restore};
  }
  root.ReviewFlow={mount,active,request};
  if(typeof module!=='undefined')module.exports=root.ReviewFlow;
})(globalThis);
