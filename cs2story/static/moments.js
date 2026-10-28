(function(root){
  'use strict';
  const replayUrl=url=>typeof url==='string' && /^\/api\/visual\/frame\/[a-f0-9]{64}\/\d{17}\/r\d+-t\d+-\d+\/frame-\d{4}\.jpg$/.test(url) ? url : null;
  const exampleUrl=url=>typeof url==='string' && /^\/api\/utility\/examples\/[a-f0-9]{64}\/(good|bad)\.svg$/.test(url) ? url : null;
  const point=p=>Array.isArray(p)&&p.length===2&&p.every(v=>Number.isFinite(v)&&v>=0&&v<=1);
  const box=b=>Array.isArray(b)&&b.length===4&&point(b.slice(0,2))&&point(b.slice(2))&&b[0]<b[2]&&b[1]<b[3];
  function render(data,host,{onCapture,onUtility,compact=false}={}) {
    const d=host.ownerDocument,n=(tag,text,cls)=>{const e=d.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
    const viewKey=JSON.stringify([data.match_signature,data.player_id,data.moments?.map(m=>m.id)]);
    const state=host.momentState?.key===viewKey?host.momentState:{key:viewKey,open:{},panels:{}};host.momentState=state;
    host.replaceChildren();host.classList.add('moment-gallery');
    if(!compact)host.append(n('p','YOUR COACHING FEED','feed-eyebrow'),n('h2','Small adjustments. Better rounds.'),n('p',`${data.moments?.length||0} moments for ${data.player||'your player'} · See what happened, then take one thing into your next match.`,'hint'));
    if(!compact&&data.replay_preparation){const state=n('p',data.replay_preparation.message,'moment-preparation hint');state.setAttribute('role','status');host.append(state);}
    if(!data.moments?.length){host.append(n('p','No visual coaching moments are available yet. Load an original demo and choose a player.'));return;}
    const index=n('nav',null,'moment-index');index.setAttribute('aria-label','Jump to a key moment');
    const cards=[],layout=n('div',null,'coaching-feed'),stream=n('div',null,'coaching-stream'),practice=n('section',null,'coaching-practice');
    practice.setAttribute('aria-label','Practice focus');
    const practiceRound=n('p',null,'feed-eyebrow'),practiceTitle=n('h3'),practiceText=n('p');
    practice.append(n('p','TAKE INTO YOUR NEXT MATCH','feed-eyebrow'),practiceRound,practiceTitle,practiceText,n('p','Keep the source evidence in view. Practice suggestions are not claims about unseen intent.','hint'),index);
    function focusPractice(moment){state.focus=moment.id;practiceRound.textContent=`Round ${moment.round} · ${moment.kind==='utility'?'Utility':'Mechanics'}`;practiceTitle.textContent=moment.title;practiceText.textContent=moment.examples?.application||moment.recommendation?.alternative||moment.utility_alternatives?.[0]?.advice||moment.text||'Review the evidence before choosing an adjustment.';}
    if(!compact){layout.append(stream,practice);host.append(layout);focusPractice(data.moments.find(m=>m.id===state.focus)||data.moments.find(m=>m.examples?.application||m.recommendation?.alternative)||data.moments[0]);}
    state.replays=state.replays||{};
    state.frames=state.frames||{};
    for(const moment of data.moments){
      const card=n(compact?'details':'article',null,'moment-card');card.open=compact?(state.open[moment.id]??false):true;card.hidden=false;
      const summary=n(compact?'summary':'h3',null,'moment-heading');summary.tabIndex=-1;summary.append(n('span',`Round ${moment.round} · ${moment.title}`));
      const jump=n('button',null,'moment-jump');jump.append(n('span',`Round ${moment.round} · ${moment.kind==='utility'?'Utility':'Fight'}`),n('strong',moment.title));
      jump.setAttribute('aria-expanded',String(card.open));
      card.ontoggle=()=>{state.open[moment.id]=card.open;jump.setAttribute('aria-expanded',String(card.open));};
      cards.push({card,id:moment.id,jump});
      jump.onclick=()=>{focusPractice(moment);summary.scrollIntoView({block:'start',behavior:'auto'});summary.focus({preventScroll:true});};
      if(!compact)index.append(jump);
      card.append(summary,n('p',moment.recommendation?.reason||moment.text,'moment-takeaway'));
      const tabs=n('div',null,'moment-tabs');tabs.setAttribute('role','group');tabs.setAttribute('aria-label',`Explore round ${moment.round}: ${moment.title}`);
      const overview=n('section',null,'moment-panel'),replay=n('section',null,'moment-panel'),alternatives=n('section',null,'moment-panel'),setups=n('section',null,'moment-panel');
      const examples=moment.examples;
      const pictures=(examples?.images||[]).filter(p=>['good','bad'].includes(p.role)&&exampleUrl(p.url));
      if(pictures.length){
        const section=n('section',null,'moment-examples');
        section.append(n('h3','Good vs bad utility'),n('p',examples.scope,'hint'));
        const pair=n('div',null,'moment-example-pair');
        for(const photo of pictures){
          const figure=n('figure',null,'moment-example '+photo.role),img=n('img');img.src=photo.url;img.alt=photo.alt;img.loading='lazy';img.width=640;img.height=540;
          const missing=n('p','This practice image is unavailable. Reopen Key moments to prepare it again.','moment-missing');missing.hidden=true;
          img.onerror=()=>{img.hidden=true;missing.hidden=false;};
          figure.append(img,missing,n('figcaption',(photo.role==='good'?'Practice this: ':'Avoid this: ')+photo.alt));pair.append(figure);
        }
        section.append(pair,n('strong','In your match'),n('p',examples.observation),n('strong','Try this'),n('p',examples.application));overview.append(section);
      }
      for(const option of moment.utility_alternatives||[]){
        if(!exampleUrl(option.image?.url))continue;
        const section=n('section',null,'moment-alternative');section.append(n('h3',`Utility to use instead · ${option.label}`),n('p',option.observation));
        const figure=n('figure'),img=n('img');img.src=option.image.url;img.alt=option.image.alt;img.loading='lazy';img.width=640;img.height=540;
        const missing=n('p','Practice picture unavailable. Reopen Key moments to prepare it again.','moment-missing');missing.hidden=true;img.onerror=()=>{img.hidden=true;missing.hidden=false;};
        figure.append(img,missing,n('figcaption','Suggested alternative · practice illustration'));
        section.append(figure,n('p',option.advice),n('p','Why: '+option.benefit),n('p',option.scope,'hint'));
        const reference=option.practice_reference;
        if(reference&&root.UtilityUI){
          const setup=n('section',null,'moment-setup');setup.append(n('h3',option.label+' · '+reference.title));
          for(const photo of reference.photos||[]){
            const url=root.UtilityUI.safeUrl(photo.url,true);if(!url)continue;
            const photoFigure=n('figure'),photoImg=n('img');photoImg.src=url;photoImg.alt=photo.role;photoImg.loading='lazy';
            const unavailable=n('p','This reference photo is unavailable. Use the source link below.','hint');unavailable.hidden=true;photoImg.onerror=()=>{photoImg.hidden=true;unavailable.hidden=false;};
            photoFigure.append(photoImg,unavailable,n('figcaption',photo.role+' · practice reference'));setup.append(photoFigure);
          }
          const steps=n('ol');for(const step of reference.steps||[])steps.append(n('li',step));setup.append(steps);
          const url=root.UtilityUI.safeUrl(reference.source_url);if(url){const link=n('a','Open practice reference');link.href=url;link.target='_blank';link.rel='noopener';setup.append(link);}setups.append(setup);
        }
        alternatives.append(section);
      }
      if(moment.recommendation){const r=moment.recommendation;if(!pictures.length)overview.append(n('strong',r.label),n('p',r.alternative));if(r.benefit)overview.append(n('p','Why: '+r.benefit));}
      let fullAnalysis;
      if(moment.kind==='utility'&&onUtility&&(moment.throw_id||moment.capture?.throw_id||moment.id?.startsWith('utility:'))){const open=n('button','Full utility analysis →', 'moment-full-analysis');
        const throwId=moment.throw_id||moment.capture?.throw_id||moment.id?.replace(/^utility:/,'');
        open.onclick=()=>onUtility(throwId,data.player_id);fullAnalysis=open;}
      const frames=(moment.frames||[]).filter(f=>replayUrl(f.url));
      if(frames.length){
        replay.append(n('p',moment.source+' · sampled frames','moment-source'));
        const figure=n('figure'),stage=n('div',null,'moment-stage'),img=n('img');img.loading='lazy';stage.append(img);
        const overlay=d.createElementNS('http://www.w3.org/2000/svg','svg');overlay.setAttribute('viewBox','0 0 1000 1000');overlay.setAttribute('preserveAspectRatio','none');overlay.setAttribute('aria-hidden','true');stage.append(overlay);
        const missing=n('p','This replay image is unavailable. Reload the original demo to restore its local captures.','moment-missing');missing.hidden=true;
        img.onerror=()=>{missing.hidden=false;overlay.hidden=true;};img.onload=()=>{missing.hidden=true;overlay.hidden=false;};
        const caption=n('figcaption');figure.append(stage,missing,caption);replay.append(figure);
        const controls=n('div',null,'moment-controls'),previous=n('button','← Previous'),next=n('button','Next →'),counter=n('span');counter.setAttribute('aria-live','polite');
        const slider=n('input');slider.type='range';slider.min='0';slider.max=String(frames.length-1);slider.step='1';slider.setAttribute('aria-label',`Frame in round ${moment.round}: ${moment.title}`);
        controls.append(previous,counter,next);replay.append(controls,slider);
        const options=n('div',null,'moment-options'),observed=n('input'),suggested=n('input');observed.type=suggested.type='checkbox';observed.checked=suggested.checked=true;
        const o=n('label'),s=n('label');o.append(observed,n('span','Cyan: observed heads'));s.append(suggested,n('span','Amber: suggested aim adjustment'));if(frames.some(f=>f.crosshair||(f.annotations||[]).some(a=>a.kind==='box')))options.append(o);if(frames.some(f=>(f.annotations||[]).some(a=>a.kind==='arrow')))options.append(s);replay.append(options);
        const full=n('a','Open original image');full.target='_blank';full.rel='noopener';replay.append(full);
        let index=Math.min(Math.max(state.frames[moment.id]??moment.focus??0,0),frames.length-1);
        function draw(){
          state.frames[moment.id]=index;
          const f=frames[index];img.src=f.url;img.alt=`Round ${moment.round}, ${f.label}, replay tick ${f.tick}`;full.href=f.url;
          overlay.replaceChildren();slider.value=String(index);counter.textContent=`${index+1} / ${frames.length}`;previous.disabled=index===0;next.disabled=index===frames.length-1;
          caption.textContent=`${f.label} · tick ${f.tick}${f.seconds!=null?' · '+f.seconds.toFixed(2)+'s into clip':''}${f.status==='unassessable'?' · No reliable aim assessment':''}`;
          const shape=(tag,attrs)=>{const el=d.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));overlay.append(el);return el;};
          for(const a of f.annotations||[]){
            if(a.kind==='box'&&observed.checked&&box(a.box)){
              const [x,y,r,b]=a.box;shape('rect',{x:x*1000,y:y*1000,width:(r-x)*1000,height:(b-y)*1000,fill:'none',stroke:'#37e5e9','stroke-width':2,'vector-effect':'non-scaling-stroke'});
            }
            if(a.kind==='arrow'&&suggested.checked&&f.status==='measured'&&point(a.start)&&point(a.end)){
              const [x,y]=a.start.map(v=>v*1000),[tx,ty]=a.end.map(v=>v*1000);const angle=Math.atan2(ty-y,tx-x),size=16;
              shape('line',{x1:x,y1:y,x2:tx,y2:ty,stroke:'#ffbf47','stroke-width':3,'vector-effect':'non-scaling-stroke'});
              shape('polygon',{points:`${tx},${ty} ${tx-size*Math.cos(angle-.5)},${ty-size*Math.sin(angle-.5)} ${tx-size*Math.cos(angle+.5)},${ty-size*Math.sin(angle+.5)}`,fill:'#ffbf47'});
            }
          }
          if(observed.checked&&point(f.crosshair))shape('circle',{cx:f.crosshair[0]*1000,cy:f.crosshair[1]*1000,r:5,fill:'none',stroke:'#37e5e9','stroke-width':2,'vector-effect':'non-scaling-stroke'});
        }
        previous.onclick=()=>{index=Math.max(0,index-1);draw();};next.onclick=()=>{index=Math.min(frames.length-1,index+1);draw();};slider.oninput=()=>{index=Number(slider.value);draw();};observed.onchange=suggested.onchange=draw;draw();
      }else if(moment.capture||!pictures.length){
        const captureHost=replay;
        captureHost.append(n('p','Replay images have not been captured for this moment.','moment-missing'));
        if(moment.capture&&onCapture){
          const capture=n('button',moment.capture.kind==='utility'?'Capture this throw':'Capture and review this round');
          const progress=n('p');progress.setAttribute('role','status');
          capture.onclick=async()=>{capture.disabled=true;try{await onCapture(moment,message=>{progress.textContent=message;},data.player_id);}catch(e){progress.textContent=e.message;}finally{capture.disabled=false;}};
          captureHost.append(capture,progress);
        }
      }
      if(moment.alternative&&root.UtilityUI){
        const detail=n('section',null,'moment-setup');detail.append(n('h3','Practice reference · not your replay'));
        detail.append(n('p',moment.alternative.title));
        for(const photo of moment.alternative.photos||[]){
          const url=root.UtilityUI.safeUrl(photo.url,true);if(!url)continue;
          const figure=n('figure'),image=n('img');image.src=url;image.alt=photo.role;image.loading='lazy';image.style.width='100%';
          figure.append(image,n('figcaption',photo.role));detail.append(figure);
        }
        const steps=n('ol');for(const step of moment.alternative.steps||[])steps.append(n('li',step));detail.append(steps);
        const source=root.UtilityUI.safeUrl(moment.alternative.source_url);
        if(source){const link=n('a','Open practice reference');link.href=source;link.target='_blank';link.rel='noopener';detail.append(link);}
        setups.append(detail);
      }
      const sections=[...(overview.children.length?[{key:'compare',label:pictures.length?'Good vs bad':'Takeaway',panel:overview}]:[]),
        ...(replay.children.length?[{key:'replay',label:frames.length?`Replay · ${frames.length} frames`:'Replay · not captured',panel:replay}]:[]),
        ...(alternatives.children.length?[{key:'alternatives',label:`Use instead · ${alternatives.children.length}`,panel:alternatives}]:[]),
        ...(setups.children.length?[{key:'setups',label:`Setup photos · ${setups.children.length}`,panel:setups}]:[])];
      if(!compact){
        // Replays expand independently: reading the coaching never waits for images.
        const replaySection=sections.find(s=>s.key==='replay');
        if(replaySection){
          sections.splice(sections.indexOf(replaySection),1);
          const disclosure=n('details',null,'feed-replay');disclosure.open=state.replays[moment.id]??false;
          disclosure.append(n('summary',frames.length?`See the play · ${frames.length} replay frames`:'See the play · replay preparation'),replay);
          disclosure.ontoggle=()=>{state.replays[moment.id]=disclosure.open;};card.append(disclosure);
        }
        const cue=moment.examples?.application||moment.recommendation?.alternative||moment.utility_alternatives?.[0]?.advice;
        if(cue){const action=n('div',null,'feed-cue');action.append(n('strong','Next time'),n('p',cue));card.append(action);}
        const focus=n('button','Make this my practice focus','feed-focus');focus.onclick=()=>{focusPractice(moment);focus.textContent='Practice focus updated';};card.append(focus);
      }
      const defaultPanel=pictures.length?'compare':sections.some(s=>s.key==='replay')?'replay':sections[0]?.key;
      let selected=sections.some(s=>s.key===state.panels[moment.id])?state.panels[moment.id]:defaultPanel;
      summary.append(n('small',sections.map(s=>s.label).join(' · '),'moment-contents'));
      function choose(key){selected=key;state.panels[moment.id]=key;for(const s of sections){s.panel.hidden=s.key!==key;s.button.setAttribute('aria-pressed',String(s.key===key));}}
      card.append(tabs);
      for(const section of sections){const button=n('button',section.label);section.button=button;button.onclick=()=>choose(section.key);tabs.append(button);card.append(section.panel);}
      tabs.hidden=sections.length<2;
      choose(selected);
      if(fullAnalysis)card.append(fullAnalysis);
      if(moment.note)card.append(n('p',moment.note,'hint moment-note'));
      (compact?host:stream).append(card);
    }
  }
  function text(data){return ['# Key moments',data.scope,...(data.moments||[]).flatMap(m=>['',`## Round ${m.round} · ${m.title}`,m.text,m.note,...(m.examples?['Good vs bad utility',m.examples.scope,'In your match: '+m.examples.observation,'Apply the comparison: '+m.examples.application,...m.examples.images.filter(p=>exampleUrl(p.url)).map(p=>`${p.role} example: ${p.url}`)]:[]),...(m.utility_alternatives||[]).flatMap(o=>['Utility to use instead: '+o.label,o.observation,o.advice,'Why: '+o.benefit,o.scope,...(exampleUrl(o.image?.url)?[o.image.url]:[])]),...(m.frames||[]).map(f=>`${f.label} · tick ${f.tick}: ${f.url}`),...(m.alternative?['Practice reference (not your replay): '+m.alternative.title,...(m.alternative.steps||[]),m.alternative.source_url]:[])])].join('\n');}
  const api={render,text,replayUrl,exampleUrl};root.MomentUI=api;if(typeof module!=='undefined')module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
