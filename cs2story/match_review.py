"""Whole-map explanation from both rosters, independent of selected-player prose."""
from collections import Counter, defaultdict
import json
import hashlib

from .context import match_context
from .knowledge import tactical_reference
from .models import Match
from .round_state import reconstruct_round

def review_packet(match: Match):
    context, evidence = match_context(match)
    players = {p.id:p for p in match.players}
    totals = {p.id:Counter() for p in match.players}
    side_totals = {p.id:defaultdict(Counter) for p in match.players}
    refs = defaultdict(list)
    team_stats = {t:{'wins':0, 'side_wins':Counter(), 'side_rounds':Counter(),
                     'opening_rounds':0, 'opening_round_wins':0, 'plants':0,
                    'defuses':0, 'explosion_wins':0, 'quick_replies':0} for t in match.teams}
    facts = []
    def add(fid, data, ids):
        facts.append({'id':fid, 'text':json.dumps(data,ensure_ascii=False),
                      'evidence_ids':list(dict.fromkeys(ids))})
    score = Counter(r.winner for r in match.rounds if r.winner)
    full = bool(match.complete and match.rounds and
                [r.number for r in match.rounds]==list(range(1,len(match.rounds)+1)) and
                all(r.winner and r.live_tick is not None for r in match.rounds))
    leaders = [t for t in match.teams if score[t]==max([score[x] for x in match.teams],default=0)]
    winner = leaders[0] if full and len(leaders)==1 else None
    for r in match.rounds:
        rid = f'r:{r.number}'
        evidence[rid] = {'kind':'round_metadata', **r.model_dump(exclude={'events','samples'})}
        live = sorted([e for e in r.events if r.live_tick is not None and r.live_tick<=e.tick<=
                       (r.end_tick if r.end_tick is not None else r.observed_until)],key=lambda e:(e.tick,e.id))
        for e in live: evidence[e.id]={'round':r.number,'phase':'live',**e.model_dump()}
        deaths = {}
        for e in live:
            if e.kind=='player_death': deaths[e.target]=min(e.tick,deaths.get(e.target,e.tick))
        kills = [e for e in live if e.kind=='player_death' and e.actor in players and e.target in players
                 and players[e.actor].team!=players[e.target].team]
        round_damage=defaultdict(Counter)
        utility_weapons={'hegrenade','inferno','molotov','incgrenade','smokegrenade','flashbang','decoy'}
        opening = [e for e in kills if e.tick==kills[0].tick] if kills else []
        opening_teams = {players[e.actor].team for e in opening}
        if len(opening_teams)==1:
            t=next(iter(opening_teams));team_stats[t]['opening_rounds']+=1
            team_stats[t]['opening_round_wins']+=int(r.winner==t)
            if len(opening)==1:
                opener=opening[0]
                totals[opener.actor]['opening_kill_rounds']+=1
                refs[opener.actor].append(opener.id)
        replies=[]
        for e in kills:
            later=next((x for x in kills if e.tick<x.tick<=e.tick+5*match.tick_rate and x.target==e.actor
                        and players[x.actor].team==players[e.target].team and deaths.get(x.actor,x.tick)>=x.tick),None)
            if later:
                replies.append({'victim':players[e.target].name,'responder':players[later.actor].name,
                                'attacker':players[e.actor].name,'basis':'reply within five seconds, not proven coordination'})
                team_stats[players[later.actor].team]['quick_replies']+=1
        for e in live:
            actor_side=next(('T' if side=='2' else 'CT' for side,tid in r.side_teams.items()
                             if e.actor in players and players[e.actor].team==tid), 'unknown')
            if e.kind=='player_death' and e.target in players:
                target_side=next(('T' if side=='2' else 'CT' for side,tid in r.side_teams.items() if players[e.target].team==tid),'unknown')
                side_totals[e.target][target_side]['deaths']+=1
                totals[e.target]['deaths']+=1; refs[e.target].append(e.id)
            if e.actor not in players: continue
            actor=players[e.actor]; after=deaths.get(e.actor,e.tick)<e.tick
            if e in kills:
                totals[e.actor]['kills']+=1
                side_totals[e.actor][actor_side]['kills']+=1
                totals[e.actor]['after_death_kills']+=int(after)
                totals[e.actor]['headshot_kills']+=int(e.headshot)
                refs[e.actor].append(e.id)
                if e.assister in players and players[e.assister].team==actor.team:
                    totals[e.assister]['assists']+=1
                    totals[e.assister]['after_death_assists']+=int(deaths.get(e.assister,e.tick)<e.tick)
                    if 'assistedflash' in e.data:
                        totals[e.assister]['flash_assists']+=int(e.data['assistedflash'] is True)
                    refs[e.assister].append(e.id)
            if e.kind=='player_hurt' and e.target in players and actor.team!=players[e.target].team:
                totals[e.actor]['health_damage']+=e.damage
                totals[e.actor]['after_death_health_damage']+=e.damage if after else 0;refs[e.actor].append(e.id)
                round_damage[actor.team]['enemy_health_damage']+=e.damage
                if e.weapon in utility_weapons:
                    totals[e.actor]['utility_health_damage']+=e.damage
                    totals[e.actor]['after_death_utility_health_damage']+=e.damage if after else 0
                    round_damage[actor.team]['utility_health_damage']+=e.damage
            if e.kind=='player_hurt' and e.target in players and actor.team==players[e.target].team and e.target!=e.actor:
                totals[e.actor]['friendly_health_damage']+=e.damage;refs[e.actor].append(e.id)
                round_damage[actor.team]['friendly_health_damage']+=e.damage
            if e.kind=='grenade_thrown':
                totals[e.actor]['recorded_grenades_thrown']+=1;refs[e.actor].append(e.id)
            if e.kind in {'bomb_planted','bomb_defused'}:
                metric='plants' if e.kind=='bomb_planted' else 'defuses'
                totals[e.actor][metric]+=1;team_stats[actor.team][metric]+=1;refs[e.actor].append(e.id)
        for t in match.teams:
            side=next((('T' if s=='2' else 'CT') for s,tid in r.side_teams.items() if tid==t),None)
            if side:
                team_stats[t]['side_rounds'][side]+=1
                team_stats[t]['side_wins'][side]+=int(r.winner==t)
            team_stats[t]['wins']+=int(r.winner==t)
            if r.winner==t and any(e.kind=='bomb_exploded' for e in live):team_stats[t]['explosion_wins']+=1
        openings={s.player:s for s in r.samples if s.tick==r.live_tick}
        equipment={}; survivors={}
        sample_refs=[]
        for t in match.teams:
            members=[p.id for p in match.players if p.team==t]
            values=[openings[p].equipment_value for p in members if p in openings]
            equipment[t]=sum(values) if len(values)==len(members) and all(v is not None for v in values) else None
            ends=[s for s in r.samples if s.tick==r.end_tick and s.player in members] if r.end_tick is not None else []
            survivors[t]=sum(s.alive for s in ends) if len({s.player for s in ends})==len(members) else None
            sample_refs += [s.id for s in ends]+[openings[p].id for p in members if p in openings]
        for s in r.samples:
            if s.id in sample_refs:evidence[s.id]={'round':r.number,'kind':'sample',**s.model_dump()}
        state=reconstruct_round(match,r)
        plant_states=[{k:x[k] for k in ('event_id','elapsed_seconds','alive_before','alive_after','bomb_after')}
                      for x in state['transitions'] if x['kind']=='bomb_planted']
        plants=[e for e in live if e.kind=='bomb_planted']
        plant_positions=[]
        for plant in plants:
            snapshots=[s for s in r.samples if s.tick==plant.tick]
            for s in snapshots:evidence[s.id]={'round':r.number,'kind':'sample',**s.model_dump()}
            sample_refs.extend(s.id for s in snapshots)
            plant_positions.append({'event_id':plant.id,'place':plant.place,'positions':[{
                'player':players[s.player].name,'team':players[s.player].team,'alive':s.alive,
                'health':s.health,'place':s.place,'weapon':s.weapon} for s in snapshots],
                'basis':'Exact plant-tick snapshots only; positions are not proof of map control or sightlines.'})
        bomb_finish=next((e for e in reversed(live) if e.kind in {'bomb_exploded','bomb_defused'}),None)
        row={'round':r.number,'winner':r.winner,'reason':r.reason,'side_teams':r.side_teams,
             'score_before':context['progression'][match.rounds.index(r)]['score_before'],
             'score_after':context['progression'][match.rounds.index(r)]['score_after'],
             'state_coverage':state['coverage'],'alive_at_plant':plant_states,
             'positions_at_plant':plant_positions,
             'utility_contacts':[{'event_id':e.id,'actor':players[e.actor].name,'actor_team':players[e.actor].team,
                'target':players[e.target].name,'target_team':players[e.target].team,'weapon':e.weapon,
                'health_removed':e.damage,'target_health_after':e.health,'target_place':e.target_place,
                'after_actor_death':deaths.get(e.actor,e.tick)<e.tick,
                'seconds':round((e.tick-r.live_tick)/match.tick_rate,3)} for e in live
                if e.kind=='player_hurt' and e.weapon in utility_weapons and e.actor in players and e.target in players],
             'recorded_round_time_limit':r.time_limit_seconds,
             'plant_to_resolution_seconds':round((bomb_finish.tick-plants[-1].tick)/match.tick_rate,3)
                 if plants and bomb_finish and bomb_finish.tick>=plants[-1].tick else None,
             'damage_summary':{t:dict(round_damage[t]) for t in match.teams},
             'opening_resources':[{ 'player':players[pid].name,'team':players[pid].team,
                    'weapon_in_hand':s.weapon,'inventory':s.inventory,'cash':s.balance,'armor':s.armor,
                    'helmet':s.helmet,'defuse_kit':s.defuse_kit} for pid,s in openings.items() if pid in players],
             'bomb_custody_events':[{'event_id':e.id,'kind':e.kind,'actor':players[e.actor].name if e.actor in players else None,
                    'place':e.place,'seconds':round((e.tick-r.live_tick)/match.tick_rate,3)}
                    for e in live if e.kind in {'bomb_pickup','bomb_dropped','player_given_c4'}],
             'equipment_value_at_live_start':equipment,'survivors_at_result':survivors,
             'opening_kills':[e.id for e in opening], 'quick_replies':replies,
             'opening_contest':[{'actor':players[e.actor].name,'actor_team':players[e.actor].team,
                    'target':players[e.target].name,'actor_place':e.place,'target_place':e.target_place,
                    'weapon':e.weapon,'seconds':round((e.tick-r.live_tick)/match.tick_rate,3)} for e in opening],
             'events':[{'id':e.id,'kind':e.kind,'actor':players[e.actor].name if e.actor in players else None,
                        'target':players[e.target].name if e.target in players else None,
                        'actor_team':players[e.actor].team if e.actor in players else None,
                        'actor_place':e.place,'target_place':e.target_place,'weapon':e.weapon,
                        'headshot':e.headshot,'shot_context':e.data,
                        'after_actor_death':deaths.get(e.actor,e.tick)<e.tick,
                        'seconds':round((e.tick-r.live_tick)/match.tick_rate,2)}
                       for e in live if e.kind in {'player_death','bomb_planted','bomb_defused','bomb_exploded'}]}
        add('review:round:'+str(r.number),row,[rid,*[e.id for e in live],*sample_refs])
    add('review:outcome',{'full_map_recorded':full,'winner':winner,
        'losers':[t for t in match.teams if t!=winner] if winner else [],
        'score':dict(score),'teams':match.teams,'team_metrics':team_stats,
        'metric_basis':'live round events only; excludes post-round events; damage is health removed; replies are sequence counts, not tactical grades'},
        ['m:context', *evidence.keys()])
    for p in match.players:
        add('review:player:'+p.id,{'player':p.name,'team':p.team,'metrics':dict(totals[p.id]),'side_metrics':side_totals[p.id],
                                 'basis':'live-round credited output; after-death kills separately counted'},
            refs[p.id] or ['m:context'])
    add('review:setting', {k:context[k] for k in ('map','game_type','game_mode','teams','roster','format','complete')}
        | {'broadcast':context.get('broadcast'), 'objective_rule':evidence['rules:bomb']['text']
           if context['game_type']=='bomb_objective' else None},
        ['m:context'] + (['m:broadcast'] if match.broadcast_context else [])
        + (['rules:bomb'] if context['game_type']=='bomb_objective' else []))
    add('review:coverage',{'recorded_event_types':sorted({e.kind for r in match.rounds for e in r.events}),
        'native_flash_assist_flags':all('assistedflash' in e.data for r in match.rounds for e in r.events if e.kind=='player_death'),
        'limits':['No enemy visibility reconstruction or verified smoke coverage.',
                  'No aim accuracy, comms, intended roles, purchase history or loss-bonus model.',
                  'Grenade counts are deployments, not effectiveness; damage records establish direct health loss only.',
                  'Missing player_blind events do not mean nobody was blinded.',
                  'Bomb custody and plant counts do not establish an earlier safe plant opportunity.']},['m:context'])
    signature=hashlib.sha256(json.dumps({'context':context,'facts':facts},sort_keys=True).encode()).hexdigest()
    return {'source':match.source,'match_signature':signature,'match_context':context,'evidence':evidence,'facts':facts,
            'tactical_reference':tactical_reference(context),'winner':winner}


def generate_match_review(match, model=None, *, revision=None):
    from .writer import load_environment, role_model, model_key, REQUEST_LOG
    from .review_article import compose_review
    load_environment();model=model or role_model('writer');key=model_key(model)
    packet=review_packet(match)
    log=[];token=REQUEST_LOG.set(log)
    try:
        article=compose_review(packet,model,key,revision=revision)
        return {**packet,**article,'model':model,'model_requests':log,'style':'caster_match_review_v3',
                'composition_version':3}
    finally:REQUEST_LOG.reset(token)


def review_markdown(review):
    from .player_summary import summary_markdown
    teams=' vs '.join(review['match_context']['teams'].values())
    roster='\n\n'.join('**'+name+'**: '+', '.join(p['name'] for p in review['match_context']['roster'] if p['team']==tid)
                         for tid,name in review['match_context']['teams'].items())
    closing=''.join('\n\n## '+s['title']+'\n\n'+'\n'.join('- '+b['text'] for b in s['bullets'])
                    for s in review.get('closing_sections',[]))
    summary = next((s for s in review.get('player_summaries', []) if s['subject_id'] == review.get('active_summary_player')), None)
    points = review.get('article_paragraphs') or [review['text']]
    body = '\n'.join('- '+point.replace('\n', '\n  ') for point in points)
    return '# '+teams+' · Match review\n\n'+roster+'\n\n'+body+closing+summary_markdown([summary])+'\n'
