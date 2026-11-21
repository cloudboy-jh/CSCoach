const $ = id => document.getElementById(id);
let matchReview = null, reviewActive = false;
let movementReport = null, movementActive = false;
let utilityReport = null, utilityActive = false;
let momentsReport = null, momentsActive = false;
function hideUtility(){momentsActive=false;$('moments-content').hidden=true;utilityActive=false; $('utility-content').hidden=true;document.body.classList.remove('utility-focus');}
let match = null, report = null, mode = 'player', busy = false;
let storyScroll = 0, restoringSession = false;
function node(tag, text, cls) { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; }
function status(text, error = false) { if(busy && $('task-detail')){$('task-detail').textContent=text; if(error)$('task-progress').hidden=true;}  $('status').textContent = text; $('status').className = error ? 'error' : ''; }
function setBusy(value) { busy = value; if($('review-now'))$('review-now').disabled=value||!match||mode!=='player'; if($('task-progress')){$('task-progress').hidden=!value; $('task-phase').textContent='Demo analysis';$('task-meter').removeAttribute('value');$('task-percent').textContent='';} $('show-moments').disabled=value || !match || mode!=='player'; $('browse-utility').disabled=value; $('analyze-utility').disabled=value || !match || mode!=='player'; $('analyze-visual').disabled=value || !match || mode!=='player' || match.synthetic; $('include-visual').disabled=value || mode!=='player' || !match || match.synthetic; $('selection').disabled=value || !match || mode==='all'; $('analyze-movement').disabled=value || !match || mode!=='player'; $('review-match').disabled=value || !match; $('show-story').disabled=value || (!report && !matchReview); $('generate').disabled = value || !match; $('sample').disabled = value; $('professional').disabled = value; $('file').disabled = value; $('home').disabled=value; syncReviewNavigation(); if(!value)saveSession(); }
function syncReviewNavigation(){
  const active=momentsActive?'moments':utilityActive?'utility':movementActive?'mechanics':reviewActive?'review':report&&!$('content').hidden?'story':null;
  for(const button of document.querySelectorAll('.review-tab'))button.setAttribute('aria-pressed',String(button.dataset.view===active));
  document.body?.classList.toggle('match-loaded',!!match);
  $('review-nav-hint').textContent=!match?'Load a match to explore its key moments.':mode!=='player'?'Choose Player in the perspective controls to open Key moments, Utility and Mechanics.':
    'Key moments brings replay images, utility comparisons and alternatives together.';
}
async function api(url, options, recover=true) {
  const res=await fetch(url,options),data=await res.json();
  if(!res.ok){
    if(recover && res.status===404 && data.detail?.includes('demo session expired') && match){
      const body=JSON.parse(options.body),previous=match;
      if(body.match_id===previous.match_id){
        status('Restoring the saved demo for analysis… This can take a minute.');
        const savedDigest=report?.source===previous.source ? report.match_context?.extraction?.demo_sha256 : null;
        const restored=await api('/api/matches/restore',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:previous.match_id,demo_sha256:previous.demo_sha256||savedDigest,source:previous.source})},false);
        if(match!==previous)throw new Error('The selected match changed. Open the analysis again.');
        match=restored;saveSession();
        return api(url,{...options,body:JSON.stringify({...body,match_id:restored.match_id})},false);
      }
    }
    throw new Error(typeof data.detail==='string'?data.detail:'The request could not be completed.');
  }
  return data;
}
function resetStory(clearReview=true) { momentsReport=null;storyScroll=0; hideUtility();utilityReport=null; movementReport=null;movementActive=false;$('movement-content').hidden=true; setReaderScope(false); report = null; if(clearReview)matchReview=null; reviewActive=false; $('review-content').hidden=true; $('content').hidden = true; $('empty').hidden = false; $('download-md').disabled = $('download-json').disabled = true; }
function choices() { $('analyze-utility').disabled=busy || !match || mode!=='player'; $('analyze-movement').disabled=busy || !match || mode!=='player'; const select = $('selection'); select.replaceChildren(); if (!match) return; select.disabled = mode === 'all'; if (mode === 'all') select.append(new Option('Every player in the recording', '')); else if (mode === 'team') Object.entries(match.teams).forEach(([id, name]) => select.append(new Option(name, id))); else match.players.forEach(p => select.append(new Option(`${p.name} · ${match.teams[p.team]}`, p.id))); }
function loaded(data) { globalThis.guidedReview?.contextChanged(); if($('practice-content')){$('practice-content').hidden=true;$('practice-content').replaceChildren();} match = data; resetStory(); $('match-files').open=false; $('include-visual').checked=!!data.visual_source_available; $('source').textContent = `${data.source} · ${data.map} · ${data.rounds} recorded rounds${data.synthetic ? ' · synthetic' : ''}`; choices(); try{const preferred=localStorage.getItem('cs2-preferred-player');if(mode==='player'&&data.players.some(p=>p.id===preferred))$('selection').value=preferred;}catch{} globalThis.guidedReview?.contextChanged(); status(data.synthetic ? 'Test match loaded. Confirm your player and select Review my match.' : 'Demo ready. Confirm your player and select Review my match.'); }
$('sample').onclick = async () => { setBusy(true); status('Loading the synthetic test match…'); try { loaded(await api('/api/sample', {method:'POST'})); } catch(e) { status(e.message, true); } finally { setBusy(false); } };
$('professional').onclick = async () => {
  setBusy(true);status('Opening the professional match…');
  try {
    const reviewRequested=new URLSearchParams(location.search).get('view')==='review';
    const data=await api(reviewRequested ? '/api/examples/current-review' : '/api/examples/current');
    loaded(data.match);matchReview=data.match_review || null;report=data.report || null;
    if(reviewRequested)renderMatchReview();
    else {mode='player';choices();$('selection').value=report.stats[0].player_id;render();}
    status('');
  } catch(e){status(e.message,true);}finally{setBusy(false);}
};
$('file').onchange = async e => { const file = e.target.files[0]; if (!file) return; setBusy(true); status(`Parsing ${file.name}… Large demos can take a minute.`); try { loaded(await uploadDemo(file)); } catch(e) { status(e.message, true); } finally { setBusy(false); e.target.value = ''; } };
document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { if(busy)return; mode = b.dataset.mode;globalThis.guidedReview?.contextChanged(); if($('practice-content'))$('practice-content').hidden=true; document.querySelectorAll('[data-mode]').forEach(x => x.classList.toggle('active', x === b)); choices(); setBusy(false); if (report) status('Perspective changed. Write the narrative to update the story.'); });
$('generate').onclick = async () => {
  if (!match || busy) return;
  setBusy(true);
  const previousReport=report;
  const visual=mode==='player' && !match.synthetic && $('include-visual').checked;
  const body={match_id:match.match_id,detail:$('detail').value,writer:$('writer').value,
    model:$('model').value || null,llm_feedback:$('writer').value==='openai' && $('llm-feedback').checked,visual_review:visual};
  if(mode!=='all')body[mode]=$('selection').value;
  let visualNotice='';
  try {
    if(visual){
      try { await ensureVisualReview(); }
      catch(e){
        body.visual_review=false;
        visualNotice='Visual review unavailable: '+e.message+' This narrative uses recorded demo events; no new visual aim grade is included. You can retry the visual review separately.';
      }
    }
    status(visualNotice ? 'Visual review could not finish. Writing the narrative from recorded demo events…' : 'Writing the narrative and performance review…');
    body.match_id=match.match_id;
    const next=await api('/api/story',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(visualNotice){next.visual_review_notice=visualNotice;next.warnings=[...(next.warnings || []),visualNotice];}
    report=next;storyScroll=0;
    render();
    status(visualNotice);
  } catch(e){report=previousReport;status(e.message,true);}
  finally{setBusy(false);}
};

function displayMap(name) { return name.replace(/^(de_|cs_|ar_)/,'').replace(/^./,c=>c.toUpperCase()); }
function settingLines() {
  const c = report.match_context;
  const labels = {bomb_objective:'Bomb defusal', professional_5v5:'Professional 5v5', competitive:'Competitive', premier:'Premier', wingman:'Wingman', casual:'Casual', deathmatch:'Deathmatch', arms_race:'Arms Race'};
  return ['Counter-Strike 2', displayMap(report.map), labels[c.game_type] || (c.game_type === 'unknown' ? 'Game type unconfirmed' : c.game_type.replaceAll('_',' ')), labels[c.game_mode] || (c.game_mode === 'unknown' ? 'Match mode unconfirmed' : c.game_mode.replaceAll('_',' ')), c.format];
}
function render() { hideUtility(); movementActive=false;$('movement-content').hidden=true;
  setReaderScope(false);
  reviewActive=false; $('review-content').hidden=true; $('show-story').disabled=false;
  if (!report.opening_narrative || !report.conclusion_narrative || !report.rounds.every(r=>r.team_narrative && r.lives.every(l=>l.narrative))) throw new Error('The continuous story has not completed model generation.');
  $('empty').hidden = true; $('content').hidden = false;
  $('sample-warning').hidden = !report.synthetic;
  const c = report.match_context;
  $('map-label').textContent = displayMap(report.map) + ' · ' + report.rounds.length + ' rounds';
  $('story-title').textContent = Object.values(c.teams).join(' vs ');
  $('writer-label').textContent = 'MATCH STORY';
  $('setting').replaceChildren(node('p',settingLines().join(' · ')));
  $('opening').replaceChildren(recapList(report.opening_narrative, report.opening));
  $('opening-evidence').replaceChildren(...(report.opening_narrative ? [traceFacts(report.opening_narrative)] : []));
  $('rosters').replaceChildren();
  for (const [id,name] of Object.entries(c.teams)) {
    const roster = node('section'); roster.append(node('h3',name),node('p',c.roster.filter(p=>p.team===id).map(p=>p.name).join(' · '))); $('rosters').append(roster);
  }
  const selected = new Set(report.stats.map(p=>p.player_id));
  const selectedTeams = [...new Set(c.roster.filter(p=>selected.has(p.id)).map(p=>c.teams[p.team]))];
  $('perspective-label').textContent = report.title.split(' — ')[0] + ' on ' + displayMap(report.map) + ' · Key fights, util and takeaways.';
  $('scenes').replaceChildren(...report.rounds.map(scene));
  $('overall-feedback').replaceChildren(feedbackPanel(report.feedback.overall,'Overall match review'));
  $('conclusion').replaceChildren(recapList(report.conclusion_narrative, report.conclusion));
  $('conclusion-section').hidden = !report.conclusion;
  $('conclusion-evidence').replaceChildren(...(report.conclusion_narrative ? [traceFacts(report.conclusion_narrative)] : []));
  $('player-summary').replaceChildren(playerSummaryPanel(report.feedback.overall.filter(e=>e.subject_type==='player').map(e=>e.player_summary).filter(Boolean),report.evidence,report.match_context));
  $('notes').replaceChildren(...[...report.notes,...report.warnings].map(t=>node('li',t)));
  $('download-md').disabled = $('download-json').disabled = false;
  syncReviewNavigation();
}
function recapItems(rows, fallback='') {
  // Keep reviewed entries intact, including phase labels and qualifications.
  return rows?.length ? rows.map(row=>typeof row==='string'?row:row.text) : (fallback ? [fallback] : []);
}
function recapList(rows, fallback='') {
  const list=node('ul',null,'recap-bullets');
  for(const text of recapItems(rows,fallback))list.append(node('li',text));
  return list;
}
function recapText(rows, fallback='') {
  return recapItems(rows,fallback).map(text=>'- '+text.replaceAll('\n','\n  ')).join('\n');
}
function scene(r) {
  const root = node('section',null,'round-scene'); root.id = 'round-' + r.round;
  root.append(node('h3','Round ' + r.round,'round-title'));
  if (!r.lives.length) root.append(node('p','No live player passages are available for this round.','scene-context'));
  for (const life of r.lives) {
    const article = node('article',null,'life'); const head = node('div',null,'life-head');
    head.append(node('h4',life.player),node('span',life.status.replaceAll('_',' ').toUpperCase(),'outcome'));
    article.append(head);
    // Each reviewed entry stays intact, with its explicit phase label.
    if (life.narrative) {
      article.append(recapList(life.narrative,life.text));
      article.append(traceFacts(life.narrative));
    } else article.append(recapList(null,life.text));
    const details = node('details',null,'fact-details'); details.append(node('summary',`Round details · ${life.facts.length} events`));
    const list = node('ol');
    for (const fact of life.facts) {
      const li = node('li'); const button = node('button',fact.text);
      button.onclick = () => showEvidence(fact.text, {fact_id:fact.id,phase:fact.phase,evidence:fact.evidence_ids.map(id=>({id,...report.evidence[id]}))}, report.match_context, fact.phase);
      li.append(button); list.append(li);
    }
    details.append(list); article.append(details); root.append(article);
  }
  const finish=node('div',null,'team-story round-ending');finish.append(recapList(r.team_narrative,r.team_story));
  root.append(finish,traceFacts(r.team_narrative));
  root.append(feedbackPanel(report.feedback.rounds.filter(f=>f.round===r.round),'Round '+r.round+' takeaways'));
  const moments=report.key_moments?.moments.filter(m=>m.round===r.round);
  if(moments?.length && typeof MomentUI!=='undefined'){const gallery=node('section');MomentUI.render({...report.key_moments,moments},gallery,{compact:true,onCapture:captureMoment,onUtility:openMomentUtility});root.append(gallery);}
  return root;
}
$('close-dialog').onclick = () => $('evidence-dialog').close();
$('evidence-dialog').onclick = e => { if (e.target === $('evidence-dialog')) { const r=e.target.getBoundingClientRect(); if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close(); } };
function download(text, ext, type) { const url=URL.createObjectURL(new Blob([text],{type})); const a=node('a'); a.href=url;a.download=`cs2-narrative.${ext}`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000); }
$('download-json').onclick = () => download(JSON.stringify(momentsActive ? momentsReport : utilityActive ? utilityReport : movementActive ? movementReport : reviewActive ? matchReview : report,null,2),'json','application/json');
function readingText() {
  const lines=[`# ${Object.values(report.match_context.teams).join(' vs ')}`,'',...settingLines(),'',recapText(report.opening_narrative,report.opening)];
  for(const [id,name] of Object.entries(report.match_context.teams)) lines.push('',`### ${name}`,report.match_context.roster.filter(p=>p.team===id).map(p=>p.name).join(' · '));
  lines.push('',`Following ${report.title.split(' — ')[0]}`);
  for(const r of report.rounds) { lines.push('',`## Round ${r.round}`); for(const l of r.lives) lines.push('',`### ${l.player} · ${l.status.replaceAll('_',' ')}`,'',recapText(l.narrative,l.text)); lines.push('',recapText(r.team_narrative,r.team_story),...feedbackText(report.feedback.rounds.filter(f=>f.round===r.round),'Round '+r.round+' takeaways')); }
  lines.push(...feedbackText(report.feedback.overall,'Overall match review'));
  if(report.visual_review_notice)lines.push('',report.visual_review_notice);
  lines.push('','## Conclusion','',recapText(report.conclusion_narrative,report.conclusion),...playerSummaryText(report.feedback.overall.map(e=>e.player_summary).filter(Boolean)));
  if(report.key_moments && typeof MomentUI!=='undefined')lines.push('',MomentUI.text(report.key_moments));
  return lines.join('\n');
}
$('download-md').onclick = () => download(momentsActive ? MomentUI.text(momentsReport) : utilityActive ? UtilityUI.text(utilityReport) : movementActive ? movementReadingText() : reviewActive ? reviewReadingText() : readingText(),'md','text/markdown');

$('writer').onchange = () => { $('model-controls').hidden = $('writer').value !== 'openai'; };
api('/api/writer-config').then(c => { $('model').value = c.model; $('writer').options[0].disabled = !c.openai_available; }).catch(() => {});
// Restore saved reading before considering the example URL.
if (typeof ReaderSession !== 'undefined') restoreSession();
else if (new URLSearchParams(location.search).get('example') === 'current') $('professional').click();
function showEvidence(text, payload, context, phase) {
  $('evidence-text').textContent = text;
  $('evidence-phase').textContent = phase ? 'Passage phase: ' + phase.replaceAll('_',' ') : '';
  $('evidence-preview-note').textContent = payload.preview_note || '';
  $('evidence-records').replaceChildren(...payload.evidence.map(record => {
    if(record.kind==='visual_frame')return visualFrame(record);
    const summary = CS2Evidence.summarize(record.id, Object.keys(record).length > 1 ? record : null, context?.roster, context?.teams);
    const card = node('section', null, 'evidence-record');
    card.append(node('h4', summary.title));
    const fields = node('dl');
    for (const [label, value] of summary.fields) fields.append(node('dt', label), node('dd', value));
    card.append(fields); return card;
  }));
  $('evidence-data').textContent = JSON.stringify(payload,null,2);
  $('evidence-raw').open = false;
  $('evidence-dialog').showModal();
}
function traceFacts(facts, sourceFacts = null, evidenceStore = report?.evidence || {}, context = report?.match_context) {
  const details = node('details', null, 'fact-details');
  details.append(node('summary', `Inspect evidence · ${facts.length} observations`));
  for (const fact of facts) {
    const button = node('button', fact.text);
    button.onclick = () => {
      const facts = sourceFacts || (report.presentation_facts || []).concat(report.feedback.rounds.concat(report.feedback.overall).flatMap(e=>e.analysis_facts || []), report.summary_facts).concat(...report.rounds.map(r=>r.context_facts.concat(...r.lives.map(l=>l.facts))));
      showEvidence(fact.text, {fact_ids:fact.fact_ids, facts:fact.fact_ids ? facts.filter(f=>fact.fact_ids.includes(f.id)).map(f=>({...f,evidence_count:f.evidence_ids?.length,evidence_ids:f.evidence_ids?.slice(0,25)})) : [], evidence_count:fact.evidence_ids.length, evidence_ids:fact.evidence_ids.slice(0,25), preview_note:fact.evidence_ids.length>25 ? 'Showing the first 25 source records. The complete evidence is retained in the evidence export.' : null, evidence:fact.evidence_ids.slice(0,25).map(id=>({id,...evidenceStore[id]}))}, context, fact.phase);
    };
    details.append(button);
  }
  return details;
}
function feedbackPanel(entries, title) {
  const panel = node('section', null, 'performance-review'); panel.append(node('h3', title));
  for (const entry of entries) {
    if (entry.narrative?.length && !entry.player_summary) {
      const subject = node('section', null, 'coaching-subject');
      subject.append(node('h4',entry.subject + (entry.subject_type === 'team' ? ' · Team' : ' · Player')));
      const bullets = node('ul', null, 'coaching-bullets');
      for (const point of entry.narrative) bullets.append(node('li',point.text));
      subject.append(bullets, traceFacts(entry.narrative, [...(entry.analysis_facts || []), ...(report.presentation_facts || []), ...report.summary_facts, {id:'metrics:' + entry.subject_type + ':' + entry.subject_id, ...entry.observation}]));
      panel.append(subject);
    }
    const support=node('details',null,'coaching-support');
    support.append(node('summary',entry.subject+' · Drills, utility and supporting analysis'));
    // Without generated takeaways, keep the available analysis visible.
    const target=entry.narrative?.length ? support : panel;
    if (entry.utility_analysis?.priorities?.length) {
      const utility=node('section',null,'utility-priorities');utility.append(node('h4',entry.subject+' · Utility decisions'));
      UtilityUI.renderPriorities(entry.utility_analysis,utility,p=>showEvidence(p.observation,{evidence_ids:p.evidence_ids,evidence:p.evidence_ids.map(id=>({id,...report.evidence[id]}))},report.match_context));panel.append(utility);
    }
    if (entry.visual_analysis) target.append(visualPanel(entry));
    if (entry.mechanics_analysis) target.append(practicePanel(entry));
    if (entry.movement_analysis) {
      const details=node('details');details.append(node('summary',entry.subject+' · Measurements and coverage'),movementPanel(entry));target.append(details);
    }

    if (target===support && support.children.length>1) panel.append(support);
  }
  if (!entries.some(entry=>entry.narrative?.length)) panel.append(node('p','No coaching yet. Enable “Include player & team coaching” when generating.','coaching-empty'));
  return panel;
}
function feedbackText(entries, title) {
  const available = entries.filter(entry=>entry.narrative?.length && !entry.player_summary);
  const measurements = entries.filter(entry=>entry.movement_analysis).flatMap(entry=>[
    '', '**'+entry.subject+' · Movement at shot**', entry.movement_analysis.text,
    ...entry.movement_analysis.summary.patterns.flatMap(p=>[p.practice,p.target]),
    'Playback: '+entry.movement_analysis.playback_status.replaceAll('_',' ')
  ]);
  const practice = entries.flatMap(entry=>[...visualText(entry),...practiceText(entry),...UtilityUI.prioritiesText(entry.utility_analysis)]);
  if (!available.length) return ['', '### '+title, ...practice, ...measurements];
  return ['', '### '+title, ...available.flatMap(entry=>[
    '', '**'+entry.subject+(entry.subject_type === 'team' ? ' · Team' : ' · Player')+'**', '',
    ...entry.narrative.map(point=>'- '+point.text)
  ]), ...practice, ...measurements];
}

function practicePanel(entry, evidenceStore=report?.evidence || {}, context=report?.match_context) {
  const data=entry.mechanics_analysis,panel=node('section',null,'practice-plan');
  panel.append(node('h4',entry.subject+(entry.round?' · Round '+entry.round:'')+' · Your practice plan'));
  for(const drill of data.practice_plan) {
    const card=node('article',null,'practice-card');
    card.append(node('h5',drill.title),node('p',drill.reason),node('p',drill.steps),node('p',drill.target,'practice-target'));
    card.append(node('span',drill.basis==='reviewed_visual_evidence'?'Exercise linked to reviewed replay images':drill.basis==='scenario_practice'?'Situation-based exercise':'Exercise linked to measurements','practice-basis'));
    const evidence=node('button','See why this exercise was selected');
    evidence.onclick=()=>showEvidence(drill.title,{prescription:drill,method:data.method,
      evidence:drill.evidence_ids.map(id=>({id,...evidenceStore[id]}))},context,'live');
    card.append(evidence);panel.append(card);
  }
  if(!data.practice_plan.length)panel.append(node('p','No live firearm exchange or firing was recorded for this scope.'));
  const coverage=node('details');coverage.append(node('summary','Aim evidence coverage'));
  coverage.append(node('p',entry.visual_analysis ? `${entry.visual_analysis.assessed_windows} of ${entry.visual_analysis.reviewed_windows} rendered combat windows have measurable head placement with the weapon ready. See the visual review for findings and frame coverage.` : `${data.coverage.measured_alignment_windows} of ${data.coverage.combat_encounters} combat windows have paired aim measurements. Run the visual review to assess visible enemies and head placement.`));
  coverage.append(node('p',data.method.limits.join(' ')));panel.append(coverage);
  return panel;
}
function practiceText(entry) {
  if(!entry.mechanics_analysis)return [];
  return ['', '**'+entry.subject+(entry.round?' · Round '+entry.round:'')+' · Your practice plan**', ...entry.mechanics_analysis.practice_plan.flatMap(d=>[
    '', '#### '+d.title, d.reason, d.steps, d.target,
    d.basis==='scenario_practice'?'Situation-based exercise.':'Exercise linked to measurements.'
  ])];
}

function movementPanel(entry, evidenceStore=report?.evidence || {}, context=report?.match_context) {
  const data=entry.movement_analysis;
  const panel=node('section',null,'movement-analysis');
  panel.append(node('h4',entry.subject+' · Movement at shot'),node('p',data.text));
  if (!data.summary.firearm_shots) panel.append(node('p','No recorded live firearm shots to assess.'));
  for(const p of data.summary.patterns) panel.append(node('p',p.practice),node('p',p.target));
  if (!data.summary.patterns.length) panel.append(node('p','No recurring weapon-specific pattern meets the evidence minimum.'));
  panel.append(node('p','Playback: '+data.playback_status.replaceAll('_',' ')+'. Recorded movement alone does not establish why a shot missed.'));
  panel.append(node('p','Shot coverage: '+Object.entries(data.summary.shot_statuses || {}).map(([k,v])=>k.replaceAll('_',' ')+': '+v).join(' · ')));
  const details=node('details'); details.append(node('summary','Shot windows and coverage'));
  details.append(node('p','Excluded or uncertain: '+Object.entries(data.summary.excluded_reasons).map(([k,v])=>k.replaceAll('_',' ')+': '+v).join('; ')));
  for(const shot of data.shots) {
    const window=shot.review_window;
    const label=`Round ${shot.round} · tick ${shot.tick} · ${shot.weapon} · ${shot.first_in_burst?'burst opening':'follow-up'} · ${shot.status.replaceAll('_',' ')}. Speed before / at / after: ${shot.speed_before_at_after.map(v=>v===null?'unknown':v).join(' / ')} u/s; reference ${shot.reference_speed??'unresolved'}. Review ticks ${window.start_tick}–${window.end_tick}; ${window.available_ticks}/${window.requested_ticks} states.`;
    const button=node('button',label);
    button.onclick=()=>showEvidence(label,{measurement:shot,profile:data.profile,evidence_count:shot.evidence_ids.length,
      preview_note:'First 25 source records shown; all tick evidence remains in the JSON export.',
      evidence:shot.evidence_ids.slice(0,25).map(id=>({id,...evidenceStore[id]}))},context,'live');
    details.append(button);
  }
  panel.append(details);
  const source=node('a','Weapon data and version');source.href=data.profile.source;
  const criterion=node('a','Reference criterion');criterion.href=data.profile.criterion_source;
  const method=node('details');method.append(node('summary','Criteria and limits'),node('p',data.limitations.join(' ')),source,node('span',' · '),criterion);
  panel.append(method);
  return panel;
}


function setReaderScope(review) {
  $('perspective-controls').hidden=false;$('feedback-option').hidden=review;$('generate').hidden=review;
  $('match-scope').hidden=!review;$('reading-scope').textContent=review?'CHOOSE A PLAYER FOR THE RECAP':'CHOOSE A PERSPECTIVE';
  $('reader-label').textContent=review?'MATCH REVIEW · BOTH TEAMS':'THE NARRATIVE';
}
function reviewReadingText() {
  const c=matchReview.match_context;
  return ['# '+Object.values(c.teams).join(' vs '),'',displayMap(c.map)+' · '+c.game_mode.replaceAll('_',' '),'',
    ...Object.entries(c.teams).flatMap(([id,name])=>['**'+name+'**: '+c.roster.filter(p=>p.team===id).map(p=>p.name).join(', '),'']),recapText(matchReview.article_paragraphs,matchReview.text),
    ...(matchReview.closing_sections || []).flatMap(s=>['','## '+s.title,'',...s.bullets.map(b=>'- '+b.text)]),
    ...playerSummaryText(activeMatchSummaries())].join('\n');
}
function renderMatchReview() { rememberReadingPosition();hideUtility(); movementActive=false;$('movement-content').hidden=true;
  if(!matchReview || matchReview.composition_version!==3)throw new Error('The whole-match article has not completed the new composition and reader review.');
  reviewActive=true;setReaderScope(true);$('content').hidden=true;$('empty').hidden=true;
  const root=$('review-content');root.hidden=false;const c=matchReview.match_context;
  root.replaceChildren(node('p','THE MATCH · BOTH TEAMS','eyebrow'),node('h2',Object.values(c.teams).join(' vs ')),
    node('p',displayMap(c.map)+' · '+c.game_mode.replaceAll('_',' ')+' · '+(c.game_type==='bomb_objective'?'Bomb defusal':c.game_type.replaceAll('_',' ')),'match-setting'));
  const paragraphs=matchReview.article_paragraphs;
  const article=node('article',null,'match-article');
  const rosters=node('div',null,'rosters');
  for(const [id,name] of Object.entries(c.teams)){
    const roster=node('section');roster.append(node('h3',name),node('p',c.roster.filter(p=>p.team===id).map(p=>p.name).join(' · ')));rosters.append(roster);
  }
  article.append(rosters);
  article.append(recapList(paragraphs));
  article.append(traceFacts(matchReview.narrative,matchReview.facts,matchReview.evidence,c));root.append(article);
  for(const s of matchReview.closing_sections || []){
    const section=node('section',null,'review-closing');section.append(node('h3',s.title));
    const list=node('ul');for(const b of s.bullets)list.append(node('li',b.text));section.append(list);
    section.append(traceFacts(s.bullets,matchReview.facts,matchReview.evidence,c));root.append(section);
  }
  const reference=node('details',null,'notes');reference.append(node('summary','Map and mode assessment context'));
  reference.append(node('p','Strategy coverage: '+matchReview.tactical_reference.coverage.map_strategy+' for this map, '+matchReview.tactical_reference.coverage.mode_strategy+' for this mode. Criteria guide interpretation; match claims use demo evidence.'));
  root.append(playerSummaryPanel(activeMatchSummaries(),matchReview.evidence,c,!!matchReview.active_summary_player),reference);$('download-md').disabled=$('download-json').disabled=false;
  const url=new URL(location.href);url.searchParams.set('view','review');history.replaceState(null,'',url);
  root.scrollIntoView({block:'start'});
  syncReviewNavigation();
}
$('review-match').onclick=async()=>{
  if(!match || busy)return;
  const player=mode==='player'?$('selection').value:null;
  rememberReadingPosition();setBusy(true);
  status('Reviewing the whole match…');
  try {
    if(!matchReview)matchReview=await api('/api/match-review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,model:$('model').value || null})});
    matchReview.active_summary_player=player;
    matchReview.player_summaries ||= [];
    renderMatchReview();
    if(player && !matchReview.player_summaries.some(s=>s.subject_id===player)) {
      const existing=report?.feedback.overall.find(e=>e.subject_type==='player' && e.subject_id===player)?.player_summary;
      let summary=existing,evidence=report?.evidence||{};
      if(!summary) {
        status('Writing your next-match plan: focus, strengths and how to build on them…');
        const result=await api('/api/player-summary',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player,model:$('model').value||null})});
        summary=result.summary;evidence=result.evidence;
        matchReview.model_requests=[...(matchReview.model_requests||[]),...(result.model_requests||[])];
      }
      matchReview.player_summaries.push(summary);
      for(const item of summary.items)for(const ref of item.evidence_ids)if(evidence[ref])matchReview.evidence[ref]=evidence[ref];
      renderMatchReview();
    }
    status('');
  } catch(e){status(e.message,true);}
  finally{setBusy(false);}
};
function activeMatchSummaries() {
  return (matchReview?.player_summaries||[]).filter(s=>s.subject_id===matchReview.active_summary_player);
}
function playerSummaryText(summaries) {
  return summaries.flatMap(s=>['','## '+s.subject+' · Your next-match plan','',...s.items.map(item=>'- **'+item.label+':** '+item.text)]);
}
function playerSummaryPanel(summaries,evidence,context,showMissing=true) {
  const panel=node('section',null,'player-summary');
  if(!summaries.length) {
    if(showMissing)panel.append(node('p','A player recap is not included in this saved review. Generate with performance review enabled, or choose a player and review the whole match to add one.','summary-missing'));
    return panel;
  }
  for(const summary of summaries) {
    const card=node('article',null,'player-summary-card');
    card.append(node('p','TAKE INTO YOUR NEXT MATCH','eyebrow'),node('h3',summary.subject+' · Your next-match plan'));
    const list=node('dl');
    for(const item of summary.items)list.append(node('dt',item.label),node('dd',item.text));
    card.append(list,traceFacts(summary.items,summary.facts,evidence,context));panel.append(card);
  }
  return panel;
}

function rememberReadingPosition() {
  if(report && !$('content').hidden && typeof window !== 'undefined') storyScroll=window.scrollY;
}
function returnHome(event) {
  event?.preventDefault();
  if(busy)return;
  if(report) {
    render();
    const url=new URL(location.href);url.searchParams.set('view','story');history.replaceState(null,'',url);
    window.scrollTo({top:storyScroll});
  } else if(matchReview) renderMatchReview();
  else {
    hideUtility();movementActive=false;reviewActive=false;setReaderScope(false);
    $('movement-content').hidden=$('review-content').hidden=$('content').hidden=true;
    $('empty').hidden=false;$('download-md').disabled=$('download-json').disabled=true;
  }
  status('');syncReviewNavigation();saveSession();
}
$('show-story').onclick=returnHome;
$('home').onclick=returnHome;
$('brand-home').onclick=returnHome;

function saveSession() {
  if(typeof ReaderSession === 'undefined' || restoringSession)return;
  if(!match && !report && !matchReview)return;
  ReaderSession.write({version:1,match,report,matchReview,momentsReport,mode,storyScroll,
    activeView:momentsActive?'moments':reviewActive?'review':'story',momentState:$('moments-content').momentState,
    selection:$('selection').value,detail:$('detail').value,model:$('model').value,
    feedback:$('llm-feedback').checked,visual:$('include-visual').checked})
    .then(()=>{$('session-note').textContent=report?'Review saved on this device':'Match selection saved on this device';})
    .catch(()=>{$('session-note').textContent='Device storage unavailable. Keep this tab open or export your review.';});
}
async function restoreSession() {
  restoringSession=true;setBusy(true);
  try {
    const link = new URLSearchParams(location.search);
    if (link.has('match')) {
      // An explicit match link takes precedence over the last browser session.
      const data = await api('/api/matches/' + encodeURIComponent(link.get('match')) + '/stats');
      mode='player'; loaded(data.match);
      document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode==='player'));
      if (link.has('player')) {
        if (!data.match.players.some(p=>p.id===link.get('player'))) throw new Error('This player is not in the linked match.');
        $('selection').value=link.get('player');
      }
      status('Linked match ready. Confirm your player and select Review my match.');
      return;
    }
    const saved=await ReaderSession.read();
    if(saved?.version===1 && saved.match) {
      loaded(saved.match);report=saved.report;matchReview=saved.matchReview;momentsReport=saved.momentsReport||null;mode=saved.mode;
      choices();$('selection').value=saved.selection;storyScroll=saved.storyScroll||0;
      document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));
      $('detail').value=saved.detail;$('model').value=saved.model;
      $('llm-feedback').checked=saved.feedback;$('include-visual').checked=saved.visual;
      if(saved.activeView==='moments'&&momentsReport?.player_id===saved.selection){$('moments-content').momentState=saved.momentState;renderMoments();}
      else if(saved.activeView==='review'&&matchReview)renderMatchReview();
      else if(report)render();else if(matchReview)renderMatchReview();
      status(report||matchReview?'Saved review restored.':'Saved match selection restored.');
      if(report&&!$('content').hidden)window.scrollTo({top:storyScroll});
    } else if(new URLSearchParams(location.search).get('example')==='current') {
      restoringSession=false;setBusy(false);await $('professional').onclick();
    }
  } catch(e) { status(new URLSearchParams(location.search).has('match') ? 'Could not open linked match: '+e.message : 'Saved review could not be restored. You can load a match or open the saved example.',true); }
  finally { restoringSession=false;setBusy(false);globalThis.guidedReview?.restore(); }
}
if(typeof window!=='undefined') {
  let scrollSave;
  window.addEventListener('scroll',()=>{clearTimeout(scrollSave);scrollSave=setTimeout(()=>{
    if(!report || $('content').hidden || restoringSession)return;
    rememberReadingPosition();
    if(typeof ReaderSession!=='undefined')ReaderSession.position(storyScroll).catch(()=>{});
  },350);},{passive:true});
  window.addEventListener('pagehide',()=>{rememberReadingPosition();saveSession();});
}

$('analyze-movement').onclick=async()=>{
  rememberReadingPosition();hideUtility();
  if(!match || busy || mode!=='player')return;
  movementReport=null;movementActive=false;$('movement-content').hidden=true;
  $('download-md').disabled=$('download-json').disabled=true;
  setBusy(true);status('Analysing combat, aim alignment and practice priorities…');
  try {
    movementReport=await api('/api/movement',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player:$('selection').value})});
    movementActive=true;reviewActive=false;
    $('content').hidden=$('review-content').hidden=$('empty').hidden=true;
    const measurement=node('details');measurement.append(node('summary','Movement measurements and coverage'),movementPanel(movementReport.entry,movementReport.evidence,movementReport.match_context));
    $('movement-content').replaceChildren(node('h2','Mechanics and practice'),node('p',movementReport.source+(movementReport.synthetic?' · Synthetic sample':'')),...(movementReport.entry.visual_analysis?[visualPanel(movementReport.entry,movementReport.evidence)]:[]),practicePanel(movementReport.entry,movementReport.evidence,movementReport.match_context),measurement);
    const rounds=node('details');rounds.append(node('summary','Round-by-round practice'));
    for(const entry of movementReport.round_practice || [])rounds.append(...(entry.visual_analysis?[visualPanel(entry,movementReport.evidence)]:[]),practicePanel(entry,movementReport.evidence,movementReport.match_context));
    $('movement-content').append(rounds);
    $('movement-content').hidden=false;$('reader-label').textContent='MECHANICS AND PRACTICE';
    $('download-md').disabled=$('download-json').disabled=false;status('');
  }catch(e){status(e.message,true);}finally{setBusy(false);}
};
function movementReadingText(){
  const entry=movementReport.entry,data=entry.movement_analysis;
  return ['# Mechanics and practice · '+entry.subject,movementReport.source,...visualText(entry),...practiceText(entry),...(movementReport.round_practice || []).flatMap(e=>[...visualText(e),...practiceText(e)]),data.text,
    ...data.summary.patterns.flatMap(p=>[p.practice,p.target]),...data.limitations,
    ...data.shots.map(s=>`Round ${s.round}, shot tick ${s.tick}: ${s.weapon}, ${s.status}; speed ${s.speed_before_at_after.join(' / ')} u/s, reference ${s.reference_speed??'unknown'}. Review ${s.review_window.start_tick}–${s.review_window.end_tick}.`)
  ].join('\n\n');
}

async function ensureVisualReview(){
  let job=await api('/api/visual/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player:$('selection').value})});
  while(!['complete','failed'].includes(job.status)){
    status(job.message+(job.total?` · ${job.completed}/${job.total}`:''));
    if($('task-meter') && job.total>0 && Number.isFinite(job.completed)){$('task-meter').value=Math.min(100,job.completed/job.total*100);$('task-percent').textContent=job.completed+' / '+job.total+' windows';}
    await new Promise(resolve=>setTimeout(resolve,2500));
    job=await api('/api/visual/jobs/'+job.id);
  }
  if(job.status==='failed')throw new Error(job.message);
}
$('analyze-visual').onclick=async()=>{
  if(!match || busy || mode!=='player')return;
  setBusy(true);status('Preparing the visual review…');let complete=false;
  try{await ensureVisualReview();complete=true;}
  catch(e){status(e.message,true);}finally{setBusy(false);}
  if(complete)await $('analyze-movement').onclick();
};

function visualText(entry){
  if(!entry.visual_analysis)return [];
  const v=entry.visual_analysis;
  return ['','### '+entry.subject+(entry.round?' · Round '+entry.round:'')+' · Visual review',
    `${v.assessed_windows}/${v.reviewed_windows} rendered combat windows have assessable weapon-ready placement.`,
    ...v.windows.flatMap(w=>w.findings.map(f=>`Round ${w.round}: ${f.text}`))];
}
function visualPanel(entry,evidence=report?.evidence || {}){
  const v=entry.visual_analysis,panel=node('section',null,'visual-review');
  panel.append(node('h4',entry.subject+(entry.round?' · Round '+entry.round:'')+' · Visible threats and crosshair placement'));
  const findings=v.windows.flatMap(w=>w.findings.map(f=>({...f,window:w})));
  panel.append(node('p',`${v.assessed_windows} of ${v.reviewed_windows} rendered combat windows have assessable head placement with the weapon ready.`,'visual-coverage'));
  if(!findings.length)panel.append(node('p',v.reviewed_windows?'The reviewed frames did not support a placement diagnosis. The practice plan below still gives you a concrete exercise for the recorded situation.':'No combat window was available to render in this scope.'));
  const labels={context_review_needed:'Placement: review clearing order and context',needs_attention:'Placement: adjustment to practise',prepared_in_assessed_frames:'Placement: prepared in assessed frames',no_supported_diagnosis:'Placement: no supported diagnosis'};
  if(v.placement_assessment)panel.append(node('p',labels[v.placement_assessment],'visual-rating'));
  const more=node('details');more.append(node('summary',`More visual findings · ${Math.max(0,findings.length-3)}`));
  findings.forEach((f,index)=>{
    const card=node('article',null,'visual-finding');
    const label=f.kind==='placement_ready'?'Prepared aim':f.kind==='multiple_visible_threats'?'Multiple visible threats':'Practice priority';
    card.append(node('span',label,'practice-basis'),node('p',`Round ${f.window.round}: ${f.text}`));
    const button=node('button','Inspect the reviewed frames');
    button.onclick=()=>{
      const records=Object.values(evidence).filter(r=>r.kind==='visual_frame' && f.frame_ids.includes(r.frame_id));
      showEvidence(f.text,{evidence:records,method:v.method},null,'live');
    };
    card.append(button);(index<3?panel:more).append(card);
  });
  if(findings.length>3)panel.append(more);
  const detail=node('details');detail.append(node('summary','Review coverage and method'));
  detail.append(node('p',v.method.perspective+'. '+v.method.grade+'.'),node('p',v.method.limits.join(' ')));
  for(const w of v.windows){
    const row=node('div',null,'visual-window');
    row.append(node('p',`Round ${w.round} · ticks ${w.start_tick}–${w.end_tick} · ${w.assessed_preparation_frames} weapon-ready frames assessed`));
    const inspect=node('button','View sampled frames');
    inspect.onclick=()=>showEvidence('Sampled combat window',{evidence:Object.values(evidence).filter(r=>r.kind==='visual_frame' && w.frames.some(f=>f.frame_id===r.frame_id)),method:v.method},null,'live');
    row.append(inspect);detail.append(row);
  }
  panel.append(detail);return panel;
}
function visualFrame(record){
  const card=node('figure',null,'visual-evidence');
  const stage=node('div',null,'visual-image');
  const img=node('img');img.src=record.image_url;img.loading='lazy';img.alt=`Round ${record.round}, replay frame at tick ${record.tick}.`;stage.append(img);
  const mark=(box,cls)=>{const b=node('span',null,cls);b.style.left=(box[0]*100)+'%';b.style.top=(box[1]*100)+'%';b.style.width=((box[2]-box[0])*100)+'%';b.style.height=((box[3]-box[1])*100)+'%';stage.append(b);};
  for(const t of record.targets || []){mark(t.body_box,'visual-body-box');mark(t.head_box,'visual-head-box');}
  if(record.crosshair){const [x,y]=record.crosshair;mark([x-.004,y-.007,x+.004,y+.007],'visual-crosshair');}
  const placement=record.status==='measured'?(record.target.placement==='near_head'?'Near head':record.target.placement==='low'?'Below head':record.target.placement==='high'?'Above head':'To the side'):'Unassessable';
  card.append(stage,node('figcaption',`Round ${record.round} · tick ${record.tick} · ${record.visible_enemy_count} agreed visible ${record.visible_enemy_count===1?'enemy':'enemies'} · ${placement}${record.prefire?(record.shot_follows?' · before shot':' · weapon ready'):''}`));
  const full=node('a','Open full-resolution frame');full.href=record.image_url;full.target='_blank';full.rel='noopener';card.append(full);
  card.append(node('p','Cyan: agreed target head. Amber circle: measured crosshair. '+(record.reason?record.reason.replaceAll('_',' ')+'. ':''),'hint'));
  return card;
}


$('analyze-utility').onclick=async(event,preferredThrow)=>{
  if(!match || busy || mode!=='player')return;
  rememberReadingPosition();
  setBusy(true);status('Analysing throws, effects and inventory before contact…');
  $('download-md').disabled=$('download-json').disabled=true;
  try {
    const next=await api('/api/utility',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player:$('selection').value})});
    const host=node('div');
    UtilityUI.render(next,host,sequence=>{
      const refs=sequence.evidence_ids;
      showEvidence('Utility sequence · round '+sequence.round,{evidence_ids:refs,evidence_count:refs.length,evidence:refs.map(id=>({id,...next.evidence[id]}))},next.match_context);
    },captureUtilityThrow,preferredThrow);
    hideUtility();utilityReport=next;utilityActive=true;movementActive=false;reviewActive=false;setReaderScope(false);
    $('movement-content').hidden=$('content').hidden=$('review-content').hidden=$('empty').hidden=true;
    $('utility-content').replaceChildren(...host.childNodes);
    $('utility-content').hidden=false;$('reader-label').textContent='UTILITY · SEE AND LEARN';document.body.classList.add('utility-focus');
    $('utility-content').scrollIntoView({block:'start'});
    $('download-md').disabled=$('download-json').disabled=false;status('');
  }catch(e){status(e.message,true);$('download-md').disabled=$('download-json').disabled=!(report||matchReview||utilityReport||momentsReport);}finally{setBusy(false);}
};

async function captureUtilityThrow(throwId,onProgress){
  if(busy)throw new Error('Wait for the current analysis to finish.');
  setBusy(true);
  try{
    let job=await api('/api/utility/capture',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player:$('selection').value,throw_id:throwId})});
    while(['queued','running'].includes(job.status)){
      onProgress(job.message);await new Promise(resolve=>setTimeout(resolve,1500));job=await api('/api/utility/capture/'+job.id);
    }
    if(job.status!=='complete')throw new Error(job.message||'Could not capture the replay.');
    setBusy(false);await $('analyze-utility').onclick(null,throwId);
  }finally{setBusy(false);}
}

$('browse-utility').onclick=async()=>{
  if(busy)return;
  rememberReadingPosition();setBusy(true);status('Loading photographed utility setups…');
  try {
    const library=await api('/api/utility/library');
    hideUtility();utilityReport=library;utilityActive=true;movementActive=false;reviewActive=false;setReaderScope(false);
    $('movement-content').hidden=$('content').hidden=$('review-content').hidden=$('empty').hidden=true;
    UtilityUI.renderLibrary(library,$('utility-content'),match?.map_name||match?.map);
    $('utility-content').hidden=false;$('reader-label').textContent='UTILITY LIBRARY · SEVEN MAPS';
    $('download-md').disabled=$('download-json').disabled=false;status('');
  }catch(e){status(e.message,true);}finally{setBusy(false);}
};


async function openMomentUtility(throwId,player){
  if(busy||!match)return;
  mode='player';choices();$('selection').value=player;
  document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));
  await $('analyze-utility').onclick(null,throwId);
}

function renderMoments(){
  rememberReadingPosition();hideUtility();setReaderScope(false);movementActive=false;reviewActive=false;
  $('movement-content').hidden=$('content').hidden=$('review-content').hidden=$('empty').hidden=true;
  MomentUI.render(momentsReport,$('moments-content'),{onCapture:captureMoment,onUtility:openMomentUtility});
  $('moments-content').hidden=false;momentsActive=true;$('reader-label').textContent='KEY MOMENTS · '+momentsReport.player;
  $('download-md').disabled=$('download-json').disabled=false;
  syncReviewNavigation();
}
async function fetchMoments(player=$('selection').value){
  const mid=match.match_id;
  const data=await api('/api/moments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:mid,player})});
  momentsReport=data;
  if(report?.stats?.some(p=>p.player_id===data.player_id))report.key_moments=data;
  if(['queued','running'].includes(data.replay_preparation?.status))watchMomentPreparation(data,match.match_id);
  return data;
}
async function watchMomentPreparation(data,mid){
  const current=()=>match?.match_id===mid&&momentsReport===data;
  try{
    while(current()){
      await new Promise(resolve=>setTimeout(resolve,1500));if(!current())return;
      const job=await api('/api/moments/preparation/'+data.replay_preparation.id);if(!current())return;
      const {report:ready,...state}=job;data.replay_preparation=state;
      const message=$('moments-content').querySelector('.moment-preparation');if(message)message.textContent=state.message;
      if(!['queued','running'].includes(state.status)){
        if(ready){momentsReport={...ready,replay_preparation:state};
          if(report?.stats?.some(p=>p.player_id===ready.player_id))report.key_moments=momentsReport;
          if(momentsActive){const scrollY=window.scrollY;renderMoments();
            window.scrollTo(0,scrollY);
          }
        }return;
      }
    }
  }catch(e){if(current()){data.replay_preparation={status:'failed',message:'Replay preparation status is unavailable. Reopen Key moments to reuse saved pictures.'};const message=$('moments-content').querySelector('.moment-preparation');if(message)message.textContent=data.replay_preparation.message;}}
}
$('show-moments').onclick=async()=>{
  if(!match||busy||mode!=='player')return;
  setBusy(true);status('Finding key coaching moments…');
  try{await fetchMoments();renderMoments();$('moments-content').scrollIntoView({block:'start'});status('');}
  catch(e){
    if(momentsReport?.player_id===$('selection').value){renderMoments();status('Showing saved moments. Reload the original demo to capture more frames.');}
    else status(e.message,true);
  }finally{setBusy(false);}
};
async function captureMoment(moment,onProgress,player=$('selection').value){
  if(!match||busy)throw new Error('Wait for the current analysis to finish.');
  if(!moment.capture)return;
  setBusy(true);
  try{
    const utility=moment.capture.kind==='utility';
    const path=utility?'/api/utility/capture':'/api/visual/jobs';
    let job=await api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player,...(utility?{throw_id:moment.capture.throw_id}:{rounds:[moment.round]})})});
    while(!['complete','failed'].includes(job.status)){
      onProgress(job.message);status(job.message);await new Promise(resolve=>setTimeout(resolve,1500));job=await api(path+'/'+job.id);
    }
    if(job.status==='failed')throw new Error(job.message);
    await fetchMoments(player);renderMoments();status('Replay frames ready. Step through the moment below.');
  }finally{setBusy(false);}
}

// Upload bytes are measurable; parser and model work have no reliable percentage.
function uploadDemo(file){
  return new Promise((resolve,reject)=>{
    const xhr=new XMLHttpRequest();
    xhr.open('POST',`/api/matches?filename=${encodeURIComponent(file.name)}`);
    xhr.setRequestHeader('Content-Type','application/octet-stream');
    $('task-phase').textContent='Uploading demo';
    xhr.upload.onprogress=e=>{if(e.lengthComputable){const percent=Math.round(e.loaded/e.total*100);$('task-meter').value=percent;$('task-percent').textContent=percent+'%';}};
    xhr.upload.onload=()=>{$('task-phase').textContent='Parsing demo';$('task-meter').removeAttribute('value');$('task-percent').textContent='';status('Reading rounds, players and recorded events. Parsing time depends on demo size.');};
    xhr.onerror=()=>reject(new Error('Connection lost. Check the server and try uploading again.'));
    xhr.onload=()=>{try{const data=JSON.parse(xhr.responseText);if(xhr.status>=200&&xhr.status<300)resolve(data);else reject(new Error(typeof data.detail==='string'?data.detail:'The demo could not be loaded.'));}catch{reject(new Error('The server returned an unreadable response. Try uploading again.'));}};
    xhr.send(file);
  });
}
if($('open-practice'))$('open-practice').onclick=async()=>{
  if(busy)return;
  if(!match||mode!=='player'){status('Load a match and choose Player to open your practice plan.');return;}
  setBusy(true);status('Preparing your practice plan…');
  try{
    const data=await api('/api/practice',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,player:$('selection').value})});
    const root=$('practice-content');root.replaceChildren(node('h3',data.player+' · Practice plan'),node('p',data.scope));root.hidden=false;
    const evidence=node('section',null,'practice-observations');evidence.append(node('h3','Utility before death'),node('p',data.coverage));
    if(!data.observations.length)evidence.append(node('p','No qualifying inventory snapshots found. This does not mean you used every grenade.'));
    for(const row of data.observations){const card=node('article');card.append(node('h4','Round '+row.round),node('p',row.text),node('p',row.next_step),node('small','Source records: '+row.evidence_ids.join(', ')));evidence.append(card);}
    root.append(evidence);
    for(const drill of data.drills){const card=node('details');card.append(node('summary',drill.title),node('p',drill.steps),node('p',drill.goal));root.append(card);}
    root.scrollIntoView({block:'start',behavior:'smooth'});status('Practice plan ready. Choose one drill for your next session.');
  }catch(e){status(e.message,true);}finally{setBusy(false);}
};

$('selection').addEventListener?.('change',()=>{if($('practice-content'))$('practice-content').hidden=true;});

$('open-match-stats').onclick=()=>{
  if(!match || busy)return;
  const query=mode==='player'?'?player='+encodeURIComponent($('selection').value):'';
  location.href='/matches/'+encodeURIComponent(match.match_id)+query;
};


if(typeof ReviewFlow!=='undefined' && $('guided-review')){
  globalThis.guidedReview=ReviewFlow.mount({host:$('guided-review'),startButton:$('review-now'),
    getContext:()=>({match,player:mode==='player'?$('selection').value:null,written:$('guided-written').checked,model:$('model').value||null}),
    selectReview:data=>{mode='player';document.querySelectorAll('[data-mode]').forEach(x=>x.classList.toggle('active',x.dataset.mode==='player'));loaded(data.match);$('selection').value=data.player_id;choices();$('selection').value=data.player_id;setBusy(false);saveSession();},
    onReview:()=>{momentsActive=false;utilityActive=false;movementActive=false;reviewActive=false;status('');for(const id of ['empty','content','review-content','moments-content','utility-content','movement-content'])$(id).hidden=true;$('download-md').disabled=$('download-json').disabled=true;syncReviewNavigation();},
    onMoments:data=>{momentsReport=data;renderMoments();$('review-tools').open=true;$('moments-content').scrollIntoView({block:'start'});}
  });
  $('selection').addEventListener('change',()=>{globalThis.guidedReview.contextChanged();try{localStorage.setItem('cs2-preferred-player',$('selection').value);}catch{}});
}
