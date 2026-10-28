"""Replay state used to exclude draw/reload/bolt intervals from visual aim grades."""
import hashlib
import json
import math


def attack_states(demo,root,receipts):
    from demoparser2 import DemoParser
    from .visual import save_json
    from .parser import value
    ticks=sorted({tick for r in receipts for f in r['frames']
                  for tick in range(max(0,math.floor(f['tick'])-r['timing_uncertainty_ticks']),
                                    math.ceil(f['tick'])+r['timing_uncertainty_ticks']+1)})
    if not receipts:return {}
    fields=['game_time','next_attack_time','needs_bolt_action','active_weapon_name',
            'active_weapon_ammo','is_in_reload','is_alive','looking_at_weapon']
    key=hashlib.sha256(json.dumps({'source':receipts[0]['source_sha256'],
        'player':receipts[0]['player_id'],'ticks':ticks,'fields':fields,'version':1},sort_keys=True).encode()).hexdigest()
    path=root/'attack-state.json'
    if path.exists():
        try:
            cached=json.loads(path.read_text(encoding='utf-8'))
            if cached.get('key')==key:return {int(k):v for k,v in cached['states'].items()}
        except (ValueError,OSError):pass
    try:
        table=DemoParser(str(demo)).parse_ticks(fields,ticks=ticks,players=[int(receipts[0]['player_id'])])
    except BaseException as exc:
        if isinstance(exc,(KeyboardInterrupt,SystemExit)):raise
        raise ValueError('The demo’s weapon-draw state could not be extracted; no aim grade was published.') from None
    states={int(row['tick']):{field:value(row.get(field)) for field in fields} for row in table.to_dict('records')}
    save_json(path,{'key':key,'states':states})
    return states


def apply_attack_state(row,states,receipt):
    from .visual import ready_firearm
    lo=math.floor(row['tick'])-receipt['timing_uncertainty_ticks']
    hi=math.ceil(row['tick'])+receipt['timing_uncertainty_ticks']
    window=[states.get(t) for t in range(lo,hi+1)]
    def ready(s):
        return bool(s and s['game_time'] is not None and s['next_attack_time'] is not None
            and s['next_attack_time']<=s['game_time'] and s['is_alive'] is True
            and ready_firearm(s['active_weapon_name']) and s['is_in_reload'] is False
            and s['active_weapon_ammo'] is not None and s['active_weapon_ammo']>0
            and s['needs_bolt_action'] is not True and s['looking_at_weapon'] is not True)
    valid=all(ready(s) for s in window) and len({s['active_weapon_name'] for s in window if s})==1
    row['attack_state']={'ready':valid,'start_tick':lo,'end_tick':hi,
        'first':window[0],'last':window[-1],
        'basis':'Native player next-attack time compared with native game time; weapon, reload, bolt and life state across the capture timing bracket.'}
    if not valid:
        row['prefire']=False
        if row['status']=='measured':row.update(status='unassessable',reason='weapon_draw_bolt_or_attack_state_unresolved')
    return row
