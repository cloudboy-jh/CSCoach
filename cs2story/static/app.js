const $ = id => document.getElementById(id);
let matchReview = null, reviewActive = false;
let match = null, report = null, mode = 'player', busy = false;
function node(tag, text, cls) { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; }
function status(text, error = false) { $('status').textContent = text; $('status').className = error ? 'error' : ''; }
function setBusy(value) { busy = value; $('review-match').disabled=value || !match; $('show-story').disabled=value || (!report && !matchReview); $('generate').disabled = value || !match; $('sample').disabled = value; $('professional').disabled = value; $('file').disabled = value; }
async function api(url, options) { const res = await fetch(url, options); const data = await res.json(); if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The request could not be completed.'); return data; }
function resetStory(clearReview=true) { setReaderScope(false); report = null; if(clearReview)matchReview=null; reviewActive=false; $('review-content').hidden=true; $('content').hidden = true; $('empty').hidden = false; $('download-md').disabled = $('download-json').disabled = true; }
function choices() { const select = $('selection'); select.replaceChildren(); if (!match) return; select.disabled = mode === 'all'; if (mode === 'all') select.append(new Option('Every player in the recording', '')); else if (mode === 'team') Object.entries(match.teams).forEach(([id, name]) => select.append(new Option(name, id))); else match.players.forEach(p => select.append(new Option(`${p.name} · ${match.teams[p.team]}`, p.id))); }
function loaded(data) { match = data; resetStory(); $('source').textContent = `${data.source} · ${data.map} · ${data.rounds} recorded rounds${data.synthetic ? ' · synthetic' : ''}`; choices(); status(data.synthetic ? 'Synthetic test match loaded. Choose a perspective to explore the narrative.' : 'Demo parsed. Choose a player or team to write the narrative.'); }
$('sample').onclick = async () => { setBusy(true); status('Loading the synthetic test match…'); try { loaded(await api('/api/sample', {method:'POST'})); } catch(e) { status(e.message, true); } finally { setBusy(false); } };
$('professional').onclick = async () => {
  resetStory();setBusy(true);status('Opening the professional match…');
  try {
    const reviewRequested=new URLSearchParams(location.search).get('view')==='review';
    const data=await api(reviewRequested ? '/api/examples/current-review' : '/api/examples/current');
    loaded(data.match);matchReview=data.match_review || null;report=data.report || null;
    if(reviewRequested)renderMatchReview();
    else {mode='player';choices();$('selection').value=report.stats[0].player_id;render();}
    status('');
  } catch(e){status(e.message,true);}finally{setBusy(false);}
};
$('file').onchange = async e => { const file = e.target.files[0]; if (!file) return; setBusy(true); status(`Parsing ${file.name}… Large demos can take a minute.`); try { loaded(await api(`/api/matches?filename=${encodeURIComponent(file.name)}`, {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:file})); } catch(e) { status(e.message, true); } finally { setBusy(false); e.target.value = ''; } };
document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { mode = b.dataset.mode; document.querySelectorAll('[data-mode]').forEach(x => x.classList.toggle('active', x === b)); choices(); if (report) status('Perspective changed. Write the narrative to update the story.'); });
$('generate').onclick = async () => { if (!match || busy) return; resetStory(false); setBusy(true); status('Writing the narrative and performance review…'); const body = {match_id:match.match_id, detail:$('detail').value, writer:$('writer').value, model:$('model').value || null, llm_feedback:$('writer').value === 'openai' && $('llm-feedback').checked}; if (mode !== 'all') body[mode] = $('selection').value; try { report = await api('/api/story', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)}); render(); status(''); } catch(e) { status(e.message,true); } finally { setBusy(false); } };
function displayMap(name) { return name.replace(/^(de_|cs_|ar_)/,'').replace(/^./,c=>c.toUpperCase()); }
function settingLines() {
  const c = report.match_context;
  const labels = {bomb_objective:'Bomb defusal', professional_5v5:'Professional 5v5', competitive:'Competitive', premier:'Premier', wingman:'Wingman', casual:'Casual', deathmatch:'Deathmatch', arms_race:'Arms Race'};
  return ['Counter-Strike 2', displayMap(report.map), labels[c.game_type] || (c.game_type === 'unknown' ? 'Game type unconfirmed' : c.game_type.replaceAll('_',' ')), labels[c.game_mode] || (c.game_mode === 'unknown' ? 'Match mode unconfirmed' : c.game_mode.replaceAll('_',' ')), c.format];
}
function render() {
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
  $('opening').textContent = report.opening || '';
  $('opening-evidence').replaceChildren(...(report.opening_narrative ? [traceFacts(report.opening_narrative)] : []));
  $('rosters').replaceChildren();
  for (const [id,name] of Object.entries(c.teams)) {
    const roster = node('section'); roster.append(node('h3',name),node('p',c.roster.filter(p=>p.team===id).map(p=>p.name).join(' · '))); $('rosters').append(roster);
  }
  const selected = new Set(report.stats.map(p=>p.player_id));
  const selectedTeams = [...new Set(c.roster.filter(p=>selected.has(p.id)).map(p=>c.teams[p.team]))];
  $('perspective-label').textContent = 'FOLLOWING ' + report.title.split(' — ')[0] + ' · ' + selectedTeams.join(' & ');
  $('scenes').replaceChildren(...report.rounds.map(scene));
  $('overall-feedback').replaceChildren(feedbackPanel(report.feedback.overall,'Overall match review'));
  $('conclusion').textContent = report.conclusion || '';
  $('conclusion-section').hidden = !report.conclusion;
  $('conclusion-evidence').replaceChildren(...(report.conclusion_narrative ? [traceFacts(report.conclusion_narrative)] : []));
  $('notes').replaceChildren(...[...report.notes,...report.warnings].map(t=>node('li',t)));
  $('download-md').disabled = $('download-json').disabled = false;
}
function scene(r) {
  const root = node('section',null,'round-scene'); root.id = 'round-' + r.round;
  root.append(node('h3','Round ' + r.round,'round-title'));
  if (!r.lives.length) root.append(node('p','No live player passages are available for this round.','scene-context'));
  for (const life of r.lives) {
    const article = node('article',null,'life'); const head = node('div',null,'life-head');
    head.append(node('h4',life.player),node('span',life.status.replaceAll('_',' ').toUpperCase(),'outcome'));
    article.append(head);
    // Preserve paragraph boundaries and explicit labels for deferred contributions.
    if (life.narrative) {
      let paragraph = '', phase = null, block = null;
      for (const sentence of life.narrative) {
        if (phase !== null && (phase !== sentence.phase || block !== sentence.paragraph)) { article.append(node('p',paragraph)); paragraph=''; }
        paragraph += (paragraph ? ' ' : '') + sentence.text; phase=sentence.phase; block=sentence.paragraph;
      }
      if (paragraph) article.append(node('p',paragraph));
      article.append(traceFacts(life.narrative));
    } else article.append(node('p',life.text));
    const details = node('details',null,'fact-details'); details.append(node('summary',`Trace the scene · ${life.facts.length} recorded beats`));
    const list = node('ol');
    for (const fact of life.facts) {
      const li = node('li'); const button = node('button',fact.text);
      button.onclick = () => showEvidence(fact.text, {fact_id:fact.id,phase:fact.phase,evidence:fact.evidence_ids.map(id=>({id,...report.evidence[id]}))}, report.match_context, fact.phase);
      li.append(button); list.append(li);
    }
    details.append(list); article.append(details); root.append(article);
  }
  root.append(node('p',r.team_story,'team-story round-ending'),traceFacts(r.team_narrative));
  root.append(feedbackPanel(report.feedback.rounds.filter(f=>f.round===r.round),'Round '+r.round+' takeaways'));
  return root;
}
$('close-dialog').onclick = () => $('evidence-dialog').close();
$('evidence-dialog').onclick = e => { if (e.target === $('evidence-dialog')) { const r=e.target.getBoundingClientRect(); if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close(); } };
function download(text, ext, type) { const url=URL.createObjectURL(new Blob([text],{type})); const a=node('a'); a.href=url;a.download=`cs2-narrative.${ext}`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000); }
$('download-json').onclick = () => download(JSON.stringify(reviewActive ? matchReview : report,null,2),'json','application/json');
function readingText() {
  const lines=[`# ${Object.values(report.match_context.teams).join(' vs ')}`,'',...settingLines(),'',report.opening || ''];
  for(const [id,name] of Object.entries(report.match_context.teams)) lines.push('',`### ${name}`,report.match_context.roster.filter(p=>p.team===id).map(p=>p.name).join(' · '));
  lines.push('',`Following ${report.title.split(' — ')[0]}`);
  for(const r of report.rounds) { lines.push('',`## Round ${r.round}`); for(const l of r.lives) lines.push('',`### ${l.player} · ${l.status.replaceAll('_',' ')}`,'',l.text); lines.push('',r.team_story,...feedbackText(report.feedback.rounds.filter(f=>f.round===r.round),'Round '+r.round+' takeaways')); }
  lines.push(...feedbackText(report.feedback.overall,'Overall match review'));
  lines.push('','## Conclusion','',report.conclusion || '');
  return lines.join('\n');
}
$('download-md').onclick = () => download(reviewActive ? reviewReadingText() : readingText(),'md','text/markdown');

$('writer').onchange = () => { $('model-controls').hidden = $('writer').value !== 'openai'; };
api('/api/writer-config').then(c => { $('model').value = c.model; $('writer').options[0].disabled = !c.openai_available; }).catch(() => {});
if (new URLSearchParams(location.search).get('example') === 'current') $('professional').click();
function showEvidence(text, payload, context, phase) {
  $('evidence-text').textContent = text;
  $('evidence-phase').textContent = phase ? 'Passage phase: ' + phase.replaceAll('_',' ') : '';
  $('evidence-preview-note').textContent = payload.preview_note || '';
  $('evidence-records').replaceChildren(...payload.evidence.map(record => {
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
    if (!entry.narrative?.length) continue;
    const subject = node('section', null, 'coaching-subject');
    subject.append(node('h4',entry.subject + (entry.subject_type === 'team' ? ' · Team' : ' · Player')));
    const bullets = node('ul', null, 'coaching-bullets');
    for (const point of entry.narrative) bullets.append(node('li',point.text));
    subject.append(bullets, traceFacts(entry.narrative, [...(entry.analysis_facts || []), ...(report.presentation_facts || []), ...report.summary_facts, {id:'metrics:' + entry.subject_type + ':' + entry.subject_id, ...entry.observation}]));
    panel.append(subject);
  }
  if (!entries.some(entry=>entry.narrative?.length)) panel.append(node('p','Coaching was not generated for this report. Enable “Include player and team performance review” when generating to include takeaways.','coaching-empty'));
  return panel;
}
function feedbackText(entries, title) {
  const available = entries.filter(entry=>entry.narrative?.length);
  if (!available.length) return [];
  return ['', '### '+title, ...available.flatMap(entry=>[
    '', '**'+entry.subject+(entry.subject_type === 'team' ? ' · Team' : ' · Player')+'**', '',
    ...entry.narrative.map(point=>'- '+point.text)
  ])];
}


function setReaderScope(review) {
  $('perspective-controls').hidden=review;$('feedback-option').hidden=review;$('generate').hidden=review;
  $('match-scope').hidden=!review;$('reading-scope').textContent=review?'READ THE WHOLE MATCH':'CHOOSE A PERSPECTIVE';
  $('reader-label').textContent=review?'MATCH REVIEW · BOTH TEAMS':'THE NARRATIVE';
}
function reviewReadingText() {
  const c=matchReview.match_context;
  return ['# '+Object.values(c.teams).join(' vs '),'',displayMap(c.map)+' · '+c.game_mode.replaceAll('_',' '),'',
    ...Object.entries(c.teams).flatMap(([id,name])=>['**'+name+'**: '+c.roster.filter(p=>p.team===id).map(p=>p.name).join(', '),'']),matchReview.text,
    ...(matchReview.closing_sections || []).flatMap(s=>['','## '+s.title,'',...s.bullets.map(b=>'- '+b.text)])].join('\n');
}
function renderMatchReview() {
  if(!matchReview || matchReview.composition_version!==3)throw new Error('The whole-match article has not completed the new composition and reader review.');
  reviewActive=true;setReaderScope(true);$('content').hidden=true;$('empty').hidden=true;
  const root=$('review-content');root.hidden=false;const c=matchReview.match_context;
  root.replaceChildren(node('p','THE MATCH · BOTH TEAMS','eyebrow'),node('h2',Object.values(c.teams).join(' vs ')),
    node('p',displayMap(c.map)+' · '+c.game_mode.replaceAll('_',' ')+' · '+(c.game_type==='bomb_objective'?'Bomb defusal':c.game_type.replaceAll('_',' ')),'match-setting'));
  const paragraphs=matchReview.article_paragraphs;
  const article=node('article',null,'match-article');article.append(node('p',paragraphs[0],'article-opening'));
  const rosters=node('div',null,'rosters');
  for(const [id,name] of Object.entries(c.teams)){
    const roster=node('section');roster.append(node('h3',name),node('p',c.roster.filter(p=>p.team===id).map(p=>p.name).join(' · ')));rosters.append(roster);
  }
  article.append(rosters);
  for(const p of paragraphs.slice(1))article.append(node('p',p));
  article.append(traceFacts(matchReview.narrative,matchReview.facts,matchReview.evidence,c));root.append(article);
  for(const s of matchReview.closing_sections || []){
    const section=node('section',null,'review-closing');section.append(node('h3',s.title));
    const list=node('ul');for(const b of s.bullets)list.append(node('li',b.text));section.append(list);
    section.append(traceFacts(s.bullets,matchReview.facts,matchReview.evidence,c));root.append(section);
  }
  const reference=node('details',null,'notes');reference.append(node('summary','Map and mode assessment context'));
  reference.append(node('p','Strategy coverage: '+matchReview.tactical_reference.coverage.map_strategy+' for this map, '+matchReview.tactical_reference.coverage.mode_strategy+' for this mode. Criteria guide interpretation; match claims use demo evidence.'));
  root.append(reference);$('download-md').disabled=$('download-json').disabled=false;
  const url=new URL(location.href);url.searchParams.set('view','review');history.replaceState(null,'',url);
  root.scrollIntoView({block:'start'});
}
$('review-match').onclick=async()=>{
  if(!match || busy)return;
  if(matchReview){renderMatchReview();return;}
  setBusy(true);$('content').hidden=true;$('review-content').hidden=true;$('empty').hidden=false;
  $('download-md').disabled=$('download-json').disabled=true;
  status('Reviewing the whole match: both teams, decisive rounds and why the result takes shape…');
  try { matchReview=await api('/api/match-review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({match_id:match.match_id,model:$('model').value || null})});renderMatchReview();status(''); }
  catch(e){reviewActive=false;status(e.message,true);}
  finally{setBusy(false);}
};
$('show-story').onclick=async()=>{
  if(busy)return;
  if(!report){
    setBusy(true);status('Opening the saved round story…');
    try {const data=await api('/api/examples/current');match=data.match;report=data.report;mode='player';choices();$('selection').value=report.stats[0].player_id;}
    catch(e){status(e.message,true);return;}finally{setBusy(false);}
  }
  render();status('');const url=new URL(location.href);url.searchParams.set('view','story');history.replaceState(null,'',url);$('content').scrollIntoView({block:'start'});
};
