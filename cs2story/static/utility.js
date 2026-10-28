/* Utility presentation is shared by the reader and offline DOM tests. Never render source HTML. */
(function(root){
  const labels={smoke:'Smoke',flash:'Flashbang',he:'HE grenade',fire:'Molotov / incendiary'};
  function safeUrl(value, image=false){
    if(image && /^\/static\/utility-reference\/[a-z0-9-]+\.jpg$/.test(value))return value;
    if(image && /^\/api\/visual\/frame\/[a-f0-9]{64}\/[0-9]{17}\/r[0-9]+-t[0-9]+-[0-9]+\/frame-[0-9]+\.jpg$/.test(value))return value;
    try { const u=new URL(value); return u.protocol==='https:' && (!image || ['assets.csnades.gg','assets.nades.ai'].includes(u.hostname)) ? u.href : null; } catch {return null;}
  }
  function executionText(lineup){const e=lineup.execution;return `${e.movement} · ${e.jump} · ${e.buttons}. ${e.steps}`;}
  function consoleText(x){return `setpos ${x.position.join(' ')}; setang ${x.angles.join(' ')}`;}
  function statusText(c){return c.status==='actual_throw'?(c.held_before_contact?'RECORDED THROW · HELD BEFORE CONTACT':'RECORDED THROW'):c.status==='team_support'?'TEAMMATE FLASH SUPPORT':'POSSIBLE MISSED OPPORTUNITY · CONDITIONAL';}
  function proText(ex){return `${ex.player} (${ex.team}) · ${ex.source.title} · ${ex.source.played_on} · round ${ex.round}, tick ${ex.tick}: ${ex.weapon} from ${ex.origin}, ${ex.seconds}s into live play. `+(ex.next_contact_seconds==null?'No personal firearm contact recorded in the next six seconds.':`Next recorded firearm contact ${ex.next_contact_seconds}s later at ${ex.contact_place||'an unrecorded location'}.`);}
  function prioritiesText(data){return (data?.priorities||[]).flatMap(p=>['',`Utility · ${p.title} · Round ${p.round}`,
    ...(p.timing||[]).map(t=>`${t.seconds}s into live play · ${t.weapon} released · tick ${t.tick}`),
    ...(p.assessment?[p.assessment.label+': '+p.assessment.text]:[]),
    'What you did: '+p.observation,'What to try instead: '+p.alternative,'Why: '+p.benefit,'Practice: '+p.practice,'Check: '+p.check,
    ...p.pro_examples.map(x=>x.text+'\n'+x.source_url),p.pro_status,p.pro_scope]);}
  function renderPriorities(data,host,onEvidence){
    const d=host.ownerDocument,n=(tag,text,cls)=>{const e=d.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
    for(const p of data.priorities||[]){
      const card=n('article',null,'utility-card '+p.family);
      card.append(n('h4',p.title+' · Round '+p.round));
      for(const t of p.timing||[])card.append(n('p',`${t.seconds}s into live play · ${t.weapon} released`,'utility-timing'));
      if(p.assessment)card.append(n('strong',p.assessment.label,'utility-verdict'),n('p',p.assessment.text));
      for(const [label,key] of [['What you did','observation'],['What to try instead','alternative'],['Why it may help','benefit'],['Practice','practice'],['Check in playback','check']])card.append(n('strong',label),n('p',p[key]));
      card.append(n('strong','Professional comparison'));
      for(const ex of p.pro_examples){
        card.append(n('p',ex.text));const a=n('a','Match source');const url=safeUrl(ex.source_url);if(url){a.href=url;a.target='_blank';a.rel='noopener noreferrer';}card.append(a);
        const detail=n('details');detail.append(n('summary','Professional demo records'),n('pre',JSON.stringify(ex.evidence,null,2)));card.append(detail);
      }
      card.append(n('p',p.pro_status),n('small',p.pro_scope));
      if(onEvidence){const b=n('button','Inspect your utility evidence','evidence-button');b.onclick=()=>onEvidence(p);card.append(b);}
      host.append(card);
    }
  }
  function photoSteps(l){return l.photos||[{role:'Where to stand',...l.position_photo},{role:'Where to aim',...l.aim_photo}];}
  function recipeText(l){return [l.title+' · '+l.map+' · '+(l.side===2?'T':'CT')+' · '+l.grenade,executionText(l),consoleText(l),l.use,
    `${l.source_url} · source updated ${l.source_updated||'not provided'} · checked ${l.checked_on} · not rethrown on current build`,
    ...photoSteps(l).map(p=>`${p.role}: ${p.url} — ${p.caption}\nSource: ${p.source_url}${p.timestamp_seconds!=null?' at '+p.timestamp_seconds+'s':''}`)];}
  function libraryText(library){return ['# Utility library',library.validation,library.execution_coverage,
    ...library.maps.map(m=>`${m.name}: ${m.count} setups. ${m.missing.length?'Missing: '+m.missing.join(', '):'Both sides cover every grenade family.'}`),
    ...(library.professional_corpus?[`Professional corpus: ${library.professional_corpus.example_count} releases. ${library.professional_corpus.scope}`,...library.professional_corpus.sources.map(s=>`${s.title} · ${s.played_on} · ${s.source_url}`)]:[]),
    ...library.lineups.flatMap(recipeText)].join('\n\n');}
  function renderLibrary(library,host,initialMap){
    const d=host.ownerDocument,n=(tag,text,cls)=>{const e=d.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
    const option=(label,value)=>{const o=n('option',label);o.value=value;return o;};
    host.replaceChildren(n('p','SOURCE PHOTOGRAPHS · NO DEMO REQUIRED','eyebrow'),n('h2','Utility library'),n('p',library.execution_coverage),n('p',library.validation,'utility-note'));
    if(library.professional_corpus)host.append(n('p',`${library.professional_corpus.example_count} professional releases indexed from ${library.professional_corpus.sources.length} match(es). Situation comparisons appear when you analyse a demo.`),n('p',library.professional_corpus.scope,'utility-note'));
    const filters=n('div',null,'utility-filters'),map=n('select'),side=n('select'),grenade=n('select');
    map.setAttribute('aria-label','Library map');side.setAttribute('aria-label','Library side');grenade.setAttribute('aria-label','Library grenade');
    for(const m of library.maps)map.append(option(`${m.name} · ${m.count} setups`,m.id));
    if(library.maps.some(m=>m.id===initialMap))map.value=initialMap;
    side.append(option('Both sides','all'),option('T','2'),option('CT','3'));
    for(const [key,label] of [['all','All grenades'],['smokegrenade','Smoke'],['flashbang','Flashbang'],['hegrenade','HE grenade'],['molotov','Molotov'],['incgrenade','Incendiary']])grenade.append(option(label,key));
    filters.append(map,side,grenade);const results=n('section',null,'utility-library');host.append(filters,results);
    function show(){
      const m=library.maps.find(m=>m.id===map.value);
      const entries=library.lineups.filter(l=>l.map===map.value&&(side.value==='all'||String(l.side)===side.value)&&(grenade.value==='all'||l.weapon===grenade.value));
      results.replaceChildren(n('h3',m.name+' · '+entries.length+(entries.length===1?' setup shown':' setups shown')));
      results.append(n('p',m.missing.length?'Coverage still missing: '+m.missing.join(', ')+'.':'Starter coverage includes every grenade family on both sides.'));
      results.append(n('p','Choose a setup to see its position, aim and any release photographs. These learning references are not recommendations for a particular fight.','utility-note'));
      if(!entries.length)results.append(n('p','No inspected recipe for this map, side and grenade combination yet.'));
      for(const l of entries)results.append(recipe(l,false,d));
    }
    map.onchange=side.onchange=grenade.onchange=show;show();
  }
  function timelineText(e,names){
    const who=names[e.actor]||'Unidentified player',target=names[e.target]||'unidentified player';
    const action=e.kind==='player_hurt'?`${who} → ${target}: ${e.damage} damage (${e.weapon||'weapon unknown'})${e.health!=null?`, ${e.health} HP remaining`:''}`:
      e.kind==='player_death'?`${who} eliminates ${target}`:e.kind==='player_blind'?`${who} blinds ${target}: ${e.duration==null?'duration unknown':e.duration.toFixed(2)+' s'}`:
      `${who}: ${e.kind.replaceAll('_',' ')}${e.weapon?' · '+e.weapon:''}`;
    return `${e.seconds.toFixed(2)}s · tick ${e.tick} · ${action}${e.phase==='after_death'?' · after selected player’s death':''}`;
  }
  function text(report){
    if(report.kind==='utility_library')return libraryText(report);
    const names=Object.fromEntries(report.match_context.roster.map(p=>[p.id,p.name]));
    return [`# Utility review · ${report.player.name}`,`${report.source} · ${report.map}${report.synthetic?' · SYNTHETIC':''}`,
      'Source check: '+report.reference.checked_on,report.reference.validation,
      ...(report.visual_comparisons||[]).flatMap(x=>['Round '+x.round+' · '+x.label,x.coaching,
        ...(x.recommendation?[x.recommendation.label,x.recommendation.reason,'What you did: '+x.recommendation.observation,'What to try: '+x.recommendation.alternative,'Why: '+x.recommendation.benefit,x.recommendation.practice,x.recommendation.check,x.recommendation.scope,x.recommendation.meta.label+': '+x.recommendation.meta.reason]:[]),
        ...x.photos.map(p=>p.role+': '+p.url),...(x.alternative?[x.alternative.title,...x.alternative.steps,x.alternative.source_url,x.comparison_note]:[]),...(x.spawn_tutorial?[x.spawn_tutorial.title,...x.spawn_tutorial.steps,x.spawn_tutorial.source_url,x.spawn_tutorial.attribution]:[])]),
      ...Object.entries(report.summary).map(([k,v])=>`${labels[k]}: ${v.throws} throws; ${v.held_options} held options to review.`),
      ...report.sequences.flatMap(s=>[`\n## Round ${s.round} · ticks ${s.start_tick}–${s.end_tick} · ${s.place||'location unrecorded'}`,
        s.context||'',`Inventory: ${s.inventory.status}${s.inventory.tick!=null?' at tick '+s.inventory.tick:''}`,
        ...s.timeline.map(e=>timelineText(e,names)),...s.cards.flatMap(c=>[
          `\n### ${c.label} · ${statusText(c)}`,c.observation,
          c.coaching.comparison,c.coaching.alternative,c.coaching.benefit,c.coaching.check,c.coaching.practice,c.coaching.practice_basis,
          ...(c.coaching.self_flash_option?[c.coaching.self_flash_option,c.coaching.team_flash_option]:[]),
          ...(c.flash_links||[]).map(x=>x.text),
          ...(c.team_context||[]).map(x=>`${names[x.actor]||'Teammate'} threw at tick ${x.tick}${x.seconds_from_contact==null?'':`; ${Math.abs(x.seconds_from_contact)}s ${x.seconds_from_contact<0?'before':'after/at'} contact`}. Timing context only; tactical support unverified.`),
          ...(c.pro_comparison?[c.pro_comparison.reason,c.pro_comparison.basis,...c.pro_comparison.examples.map(x=>proText(x)+'\n'+x.source.source_url),c.pro_comparison.limitation]:[]),
          ...(c.lineup_checks||[]).flatMap(check=>[check.reason,...check.matches.map(m=>`Matched practice: ${m.lineup_id} — ${m.reason} Evidence: ${m.anchor_id}${check.throw_id?' / '+check.throw_id:''}`)]),
          'Evidence: '+s.evidence_ids.join(', ')] )]),
      '\n## High-level comparison',...report.reference.sources.map(s=>`${s.title} (${s.published}; checked ${s.checked_on}): ${s.claim}\n${s.url}`),
      '\n## Published execution references',report.reference.execution_coverage,
      ...report.reference.lineups.flatMap(recipeText),
      '\n## Matching method',report.method.lineup_matching||'', '\n## Limits',...report.limitations].join('\n\n');
  }
  function recipe(l,expanded=false,d){
    const n=(tag,text,cls)=>{const e=d.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
    const link=(title,url)=>{const a=n("a",title);const safe=safeUrl(url);if(safe){a.href=safe;a.target="_blank";a.rel="noopener noreferrer";}return a;};
      const detail=n('details',null,'utility-recipe');detail.open=expanded;
      detail.append(n('summary',`${l.grenade} · ${l.title} · ${l.side===2?'T':'CT'}`),n('p',l.use),n('p',executionText(l)));
      const photos=n('div',null,'utility-photo-pair');
      for(const [role,photo] of photoSteps(l).map(p=>[p.role,p])){
        if(!photo)continue;
        const src=safeUrl(photo.url,true);if(!src)continue;
        const figure=n('figure'),img=n('img');img.src=src;img.alt=`${l.title} — ${role.toLowerCase()}`;
        img.loading='lazy';img.referrerPolicy='no-referrer';
        img.onerror=()=>{img.hidden=true;figure.append(n('p','Reference image could not load. Open the source page for the photograph.'));};
        const full=n('a');full.href=src;full.target='_blank';full.rel='noopener noreferrer';full.setAttribute('aria-label',`${l.title} — open full-size ${role.toLowerCase()} photo`);full.append(img);
        figure.append(n('strong',role),full,n('figcaption',photo.caption+' '+l.image_credit+
          (photo.timestamp_seconds!=null?` · video ${photo.timestamp_seconds}s`:'')+` · inspected ${photo.checked_on}.`));
        photos.append(figure);
      }
      detail.append(photos,n('p','Practice coordinates · match the photographed setup:'),n('code',consoleText(l)),link('Open source and execution reference',l.source_url),
        n('p',`Source updated ${l.source_updated||'date not provided'} · inspected ${l.checked_on}. Photographs and instructions checked against the source; current-build landing is unverified. These are source photos, not your replay.`,'utility-note'));
      return detail;
    }
  function renderEvidenceReport(report,host,onEvidence){
    const d=host.ownerDocument;
    const n=(tag,text,cls)=>{const e=d.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
    const link=(title,url)=>{const a=n('a',title);const safe=safeUrl(url);if(safe){a.href=safe;a.target='_blank';a.rel='noopener noreferrer';}return a;};
    const names=Object.fromEntries(report.match_context.roster.map(p=>[p.id,p.name]));
    host.replaceChildren(n('p','LOCAL ANALYSIS · NO MODEL CHARGES','eyebrow'),n('h2','Utility review · '+report.player.name),
      n('p',`${report.source} · ${report.map}${report.synthetic?' · SYNTHETIC TEST MATCH':''}`),
      n('p','Review what you threw, what was still available before contact, and what to practise next.'));
    if(report.professional_corpus)host.append(n('p',`${report.professional_corpus.example_count} indexed pro releases · ${report.professional_corpus.sources.map(s=>s.title+' ('+s.played_on+')').join('; ')}`),n('p',report.professional_corpus.scope,'utility-note'));
    const summary=n('div',null,'utility-summary');
    for(const [kind,c] of Object.entries(report.summary))summary.append(n('div',`${labels[kind]}\n${c.throws} throws · ${c.held_options} held options`));
    host.append(summary,n('p',`${report.coverage.inventory_assessable||0}/${report.coverage.combat_sequences||0} combat sequences have a recent inventory snapshot about two seconds before contact. Held options are possible opportunities, not proven errors.`,'utility-note'));
    if(report.coverage.throw_events_available!==true)host.append(n('p','Throw-event coverage is unavailable or unrecorded. Counts describe retained records only; an absent throw record cannot establish that no throw occurred. Re-parse the original demo for extraction coverage.','utility-note'));
    if(report.coverage.blind_events_available===false)host.append(n('p','This extraction has no blind-event stream. Flash throws are recorded, but enemy and friendly blind effectiveness cannot be assessed.','utility-note'));
    const filters=n('div',null,'utility-filters'),round=n('select'),type=n('select');
    round.setAttribute('aria-label','Utility round');type.setAttribute('aria-label','Utility grenade');
    const option=(label,value)=>{const o=n('option',label);o.value=value;return o;};
    round.append(option('Every round','all'));for(const x of [...new Set(report.sequences.map(s=>s.round))])round.append(option('Round '+x,String(x)));
    type.append(option('All utility','all'));for(const [k,v] of Object.entries(labels))type.append(option(v,k));
    const firstUseful=report.sequences.find(s=>s.cards.length);if(firstUseful)round.value=String(firstUseful.round);
    filters.append(round,type);host.append(filters);
    const results=n('div');host.append(results);
    function show(){
      results.replaceChildren();
      const sequences=report.sequences.filter(s=>(round.value==='all'||String(s.round)===round.value)&&(type.value==='all'||s.cards.some(c=>c.family===type.value)));
      if(!sequences.length)results.append(n('p','No matching utility sequences in this recording. Missing records do not establish that no opportunity existed.'));
      for(const s of sequences){
        const section=n('section',null,'utility-sequence');
        section.append(n('p',`ROUND ${s.round} · ${s.side===2?'T':s.side===3?'CT':'SIDE UNKNOWN'} · TICKS ${s.start_tick}–${s.end_tick}`,'eyebrow'),n('h3',s.place||'Location not recorded'),n('p',s.context||''));
        const details=n('details');details.append(n('summary','Recorded sequence and evidence'));
        const timeline=n('ol',null,'utility-timeline');for(const e of s.timeline)timeline.append(n('li',timelineText(e,names)));
        details.append(timeline,n('p',s.inventory.tick!=null?`Inventory at tick ${s.inventory.tick}: ${s.inventory.items.join(', ')||'empty'}`:'No sufficiently recent pre-contact inventory. No held-option diagnosis for this sequence.'));
        if(s.team_throw_ids.length)details.append(n('p',`${s.team_throw_ids.length} teammate throw(s) occurred in the same time window. Their position and tactical support relationship are not established.`));
        const evidence=n('button','Open source records','evidence-button');evidence.onclick=()=>onEvidence(s);details.append(evidence);section.append(details);
        const cards=s.cards.filter(c=>type.value==='all'||c.family===type.value);
        if(!cards.length)section.append(n('p','Combat recorded; no supported throw or held option was found.'));
        for(const c of cards){
          const card=n('article',null,'utility-card '+c.family);
          card.append(n('p',statusText(c),'eyebrow'),n('h4',c.label),n('p',c.observation));
          for(const [title,key] of [['What you did','comparison'],['What to try instead','alternative'],['Why it may help','benefit']])card.append(n('strong',title),n('p',c.coaching[key]));
          const drill=n('details');drill.append(n('summary','Practice this alternative'),n('p',c.coaching.practice),n('strong','Confirm before judging'),n('p',c.coaching.check),n('small',c.coaching.practice_basis));card.append(drill);
          if(c.coaching.self_flash_option){const options=n('details');options.append(n('summary','Self pop flash or teammate entry flash'),n('p',c.coaching.self_flash_option),n('p',c.coaching.team_flash_option));card.append(options);}
          if(c.flash_links?.length){card.append(n('strong','Flash timing linked to the actual fight'));for(const x of c.flash_links)card.append(n('p',x.text));}
          if(c.team_context?.length){const team=n('details');team.append(n('summary','Teammate utility timing'));
            for(const x of c.team_context)team.append(n('p',`${names[x.actor]||'Teammate'} · tick ${x.tick}`+(x.seconds_from_contact==null?'':` · ${Math.abs(x.seconds_from_contact)}s ${x.seconds_from_contact<0?'before':'after/at'} contact`)));
            team.append(n('p','Throw timing alone does not establish tactical support. Smoke coverage and intended targets remain unverified.'));card.append(team);}
          if(c.pro_comparison){const pro=c.pro_comparison;card.append(n('h5','Compare with professional play'),n('p',pro.reason));
            for(const ex of pro.examples){card.append(n('p',proText(ex)),link('Open match source',ex.source.source_url));const records=n('details');records.append(n('summary','Professional reference records'),n('pre',JSON.stringify(ex.evidence,null,2)));card.append(records);}
            const method=n('details');method.append(n('summary','Comparison basis and coverage'),n('p',pro.basis,'utility-note'),n('small',pro.limitation));card.append(method);}
          const source=report.reference.sources.find(x=>x.id===(c.coaching.reference_ids||['refrag-support'])[0]);
          if(source)card.append(n('p','Comparison basis: '+source.title+' · source checked '+source.checked_on),link('Read the high-level training reference',source.url));
          if(c.blinds.length){const ul=n('ul');for(const b of c.blinds)ul.append(n('li',`${names[b.target]||'Unknown player'} · ${b.relation} · ${b.seconds==null?'duration unknown':b.seconds.toFixed(2)+' s recorded blind time'}`));card.append(ul);}
          card.append(n('strong','Lineups for this situation'));
          const checks=c.lineup_checks||[];
          if(!checks.length)card.append(n('p','Re-run utility analysis to match source recipes to this recording.','utility-note'));
          for(const check of checks){
            const release=s.timeline.find(e=>e.evidence_id===check.throw_id);
            card.append(n('p',(release?`Release at tick ${release.tick}: `:'')+check.reason,'utility-note'));
            for(const m of check.matches){
              const l=report.reference.lineups.find(l=>l.id===m.lineup_id);if(!l)continue;
              card.append(n('p',m.reason),recipe(l,false,d));
            }
          }
          section.append(card);
        }
        results.append(section);
      }
    }
    round.onchange=type.onchange=show;show();
    const sources=n('section',null,'utility-sources');sources.append(n('h3','Compare with high-level practice'),n('p',report.reference.validation));
    for(const s of report.reference.sources)sources.append(link(s.title,s.url),n('p',s.claim),n('small',`Published ${s.published} · checked ${s.checked_on}`));
    host.append(sources);
    const library=n('section',null,'utility-library');library.append(n('h3','Published execution references'),n('p',report.reference.execution_coverage));
    if(!report.reference.lineups.length)library.append(n('p','No source-inspected lineup photos are included for this map yet.'));
    library.append(n('p','Full library for learning. Recipes inside an exchange state their matching basis; a nearby setup alone does not establish tactical fit.'));
    for(const l of report.reference.lineups)library.append(recipe(l,false,d));
    host.append(library);const limits=n('details');limits.append(n('summary','Coverage and limits'));
    for(const l of report.limitations)limits.append(n('p',l));limits.append(n('p',report.method.scope+' '+report.method.missing),n('p',report.method.lineup_matching||''));host.append(limits);
  }
  function render(report,host,onEvidence,onCapture,preferredThrow){
    if(!report.visual_comparisons?.length)return renderEvidenceReport(report,host,onEvidence);
    const d=host.ownerDocument,n=(tag,text,cls)=>{const e=d.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
    const link=(label,url)=>{const a=n('a',label);const u=safeUrl(url);if(u){a.href=u;a.target='_blank';a.rel='noopener noreferrer';}return a;};
    const gallery=(photos,parent)=>{const list=photos||[],primary=list.find(p=>/aim/i.test(p.role))||list[0];
      const more=n('details');more.append(n('summary','Standing position and other views'));
      for(const p of list){const src=safeUrl(p.url,true);if(!src)continue;
      const f=n('figure'),a=n('a'),img=n('img');a.href=src;a.target='_blank';a.rel='noopener noreferrer';img.src=src;img.alt=p.role;img.loading='lazy';
      img.onerror=()=>{img.hidden=true;f.append(n('p','Image unavailable. Use the tutorial link and written steps below.'));};
      a.append(img);f.append(a,n('figcaption',p.role+(p.caption?' — '+p.caption:'')));(p===primary?parent:more).append(f);}
      if(list.length>1)parent.append(more);};
    host.replaceChildren(n('p','SEE IT · LEARN IT · THROW IT','eyebrow'),n('h2','Your utility, side by side'),
      n('p',report.player.name+' · '+report.map.replace('de_','')+' · Review the spawn, setup and purpose before choosing another throw.'));
    const controls=n('button','Show match controls','evidence-button');controls.onclick=()=>d.body?.classList.remove('utility-focus');host.append(controls);
    const rows=[...new Map(report.visual_comparisons.map(x=>[x.throw_id,x])).values()];
    const choose=n('select');choose.setAttribute('aria-label','Choose your throw');
    for(const x of rows){const o=n('option',`Round ${x.round} · ${x.label} · ${x.origin||'Unknown position'}`);o.value=x.throw_id;choose.append(o);}
    const first=rows.find(x=>x.throw_id===preferredThrow)||rows.find(x=>x.recommendation?.status==='adjust')||rows.find(x=>x.recommendation?.status==='test')||rows.find(x=>x.photos.length&&x.alternative)||rows.find(x=>x.photos.length)||rows[0];if(first)choose.value=first.throw_id;
    const result=n('section',null,'utility-visual-review');host.append(choose,result);
    function show(){
      result.replaceChildren();const x=rows.find(x=>x.throw_id===choose.value);
      if(!x){result.append(n('p','No recorded releases are available for a screenshot review. Load the original demo to extract its utility.'));return;}
      result.append(n('h3',`Round ${x.round} · ${x.label}`));
      const advice=x.recommendation;
      if(advice){const verdict=n('section',null,'utility-coaching-takeaway');
        verdict.append(n('strong',advice.label),n('p',advice.reason),n('small',advice.scope));result.append(verdict);}
      if(x.spawn_context){const s=x.spawn_context;
        result.append(n('p',`${x.verdict==='keep_opening_timing'?'KEEP YOUR OPENING TIMING · ':''}Release +${s.release_seconds.toFixed(2)}s${s.detonation_seconds==null?'':` · Detonation +${s.detonation_seconds.toFixed(2)}s`} from round start`,'utility-coaching-takeaway'));}
      const pair=n('div',null,'utility-comparison'),own=n('article',null,'utility-visual-card'),alt=n('article',null,'utility-visual-card');
      own.append(n('p','HERE’S WHAT YOU DID','eyebrow'),n('h4',x.origin||'Your setup'));
      if(advice)own.append(n('p',advice.observation));
      if(x.photos.length){gallery(x.photos,own);own.append(n('small','Your first-person demo replay. Open a picture for full size.'));}
      else {own.append(n('p','Your replay pictures have not been captured yet.','utility-photo-empty'));
        if(onCapture){const b=n('button','Capture my setup and aim');b.onclick=async()=>{b.disabled=true;const msg=n('p','Preparing your replay…');own.append(msg);try{await onCapture(x.throw_id,t=>msg.textContent=t);}catch(e){msg.textContent=e.message;}finally{b.disabled=false;}};own.append(b,n('small','Uses the original demo and opens local CS2 to capture this throw.'));}}
      alt.append(n('p',advice?.status==='keep'?'BUILD ON WHAT WORKED':'WHAT TO TRY NEXT','eyebrow'));
      if(advice){alt.append(n('h4',advice.status==='keep'?'Keep and refine':'A better option to test'),n('p',advice.alternative),n('strong','Why it may help'),n('p',advice.benefit));
        if(advice.practice)alt.append(n('strong','Practise it'),n('p',advice.practice));
        if(advice.check)alt.append(n('strong','Check the result'),n('p',advice.check));}
      if(x.spawn_tutorial)alt.append(n('p','YOUR SPAWN · PRACTISE OR KEEP WHAT WORKS','eyebrow'));
      const a=x.spawn_tutorial||x.alternative;
      if(a){alt.append(n('h4',a.job||a.title));gallery(a.photos,alt);const steps=n('ol',null,'utility-tutorial-steps');for(const step of a.steps||[])steps.append(n('li',step));alt.append(steps,link('Watch the full tutorial',a.source_url));if(a.pro_usage||a.attribution)alt.append(n('p',a.pro_usage||a.attribution));}
      else if(!advice)alt.append(n('h4','Matching tutorial not verified yet'),n('p','A pro throw needs to reach the same area and fit this situation before it becomes your suggested replacement.','utility-photo-empty'));
      const matches=(advice?.lineup_matches||[]).map(m=>({match:m,lineup:report.reference.lineups.find(l=>l.id===m.lineup_id)})).filter(x=>x.lineup);
      for(const m of matches){alt.append(n('p',m.match.reason),recipe(m.lineup,true,d));}
      if(advice&&!a&&!matches.length)alt.append(n('p','No exact photographed replacement is verified for this release. Start with the timing and purpose drill above.','utility-note'));
      const learning=(x.practice_lineup_ids||[]).map(id=>report.reference.lineups.find(l=>l.id===id)).filter(l=>l&&!matches.some(m=>m.lineup.id===l.id));
      if(learning.length){const library=n('details');library.append(n('summary','Learn other '+x.label.toLowerCase()+' setups on this map'),
        n('p','These photographed setups use your side and grenade. Choose one whose target fits your next move; they are learning options, not verified replacements for this throw.'));
        for(const l of learning)library.append(recipe(l,false,d));alt.append(library);}
      pair.append(own,alt);result.append(pair,n('p',x.coaching,'utility-coaching-takeaway'));
      if(advice?.meta){const meta=n('details');meta.append(n('summary',advice.meta.label),n('p',advice.meta.reason),n('p','Library sources checked '+report.reference.checked_on+'. '+report.reference.validation));result.append(meta);}
      if(x.comparison_note)result.append(n('small',x.comparison_note));
      const detail=n('details');detail.append(n('summary','Measurements and source evidence'),n('pre',JSON.stringify(x.evidence,null,2)));result.append(detail);
    }
    choose.onchange=show;show();
    if(report.spawn_guides?.length){const guides=n('details',null,'utility-pro-lessons');guides.append(n('summary','Instant Window smokes by spawn'));
      guides.append(n('p','Choose the recipe for your actual spawn. Numbers follow CSNADES; aim variants and map updates can differ. These are published learning guides, not automatic upgrades.'));
      for(const t of report.spawn_guides){const row=n('details');row.append(n('summary',t.title));gallery(t.photos,row);const steps=n('ol');for(const s of t.steps)steps.append(n('li',s));row.append(steps,link('Open this spawn’s tutorial',t.source_url),n('small',`Guide updated ${t.source_updated} · current-build rethrow not verified`));guides.append(row);}host.append(guides);}
    if(report.pro_tutorials?.length){const library=n('details',null,'utility-pro-lessons');library.append(n('summary','Learn pro-used setups on this map'));
      library.append(n('p','These are learning options. They are not automatically matched replacements for your throw.'));
      for(const t of report.pro_tutorials){const article=n('article',null,'utility-visual-card');article.append(n('h3',t.title));const photos=n('div',null,'utility-photo-pair');gallery(t.photos,photos);article.append(photos);const steps=n('ol');for(const s of t.steps)steps.append(n('li',s));article.append(steps,n('p',t.pro_usage),link('Tutorial and professional usage',t.source_url));library.append(article);}host.append(library);}
    const technical=n('details',null,'utility-measurements'),body=n('div');technical.append(n('summary','Other utility opportunities, timing and full analysis'),body);
    renderEvidenceReport(report,body,onEvidence);host.append(technical);
  }
  const api={render,renderLibrary,renderPriorities,prioritiesText,text,safeUrl,executionText,timelineText};root.UtilityUI=api;if(typeof module!=='undefined')module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:this);
