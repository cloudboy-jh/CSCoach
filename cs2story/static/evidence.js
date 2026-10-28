// Presentation only: never modify source records or infer tactical intent.
(function (root) {
  const knownWeapons = {ak47: 'AK-47', galilar: 'Galil AR', awp: 'AWP', usp_silencer: 'USP-S',
    glock: 'Glock-18', deagle: 'Desert Eagle', m4a1_silencer: 'M4A1-S',
    hegrenade: 'HE grenade', flashbang: 'Flashbang', smokegrenade: 'Smoke grenade'};
  const words = value => String(value).replaceAll('_', ' ');
  const present = value => value !== null && value !== undefined && value !== '';
  function summarize(id, record, roster = [], teams = {}) {
    if (!record) return {title: 'Source record unavailable', fields: [['Evidence ID', id]]};
    const fields = [['Evidence ID', id]];
    const add = (label, value) => { if (present(value)) fields.push([label, String(value)]); };
    const person = value => {
      if (!present(value)) return 'Not recorded';
      const player = roster.find(p => p.id === value);
      return player ? player.name : `Unresolved player (${value})`;
    };
    const side = value => value === 2 ? 'T' : value === 3 ? 'CT' : 'Not recorded';
    add('Round', record.round);
    add('Demo tick', record.tick);
    add('Event phase', present(record.phase) ? words(record.phase) : null);
    if (record.kind === 'sample') {
      add('Player', person(record.player));
      add('Side at this snapshot', side(record.side));
      add('Recorded location', record.place || 'Not recorded');
      add('Alive', typeof record.alive === 'boolean' ? (record.alive ? 'Yes' : 'No') : 'Not recorded');
      add('Health', record.health);
      if (Array.isArray(record.inventory)) add('Recorded inventory', record.inventory.join(', ') || 'Empty');
      if (Array.isArray(record.velocity)) add('Horizontal speed (u/s)', Math.hypot(...record.velocity.slice(0,2)).toFixed(3));
      for(const [key,label] of [['airborne','Airborne'],['scoped','Scoped'],['reloading','Reloading'],['duck_amount','Duck amount']]) add(label,record[key]);
    } else if (record.kind === 'round_metadata') {
      add('Winner', present(record.winner) ? (teams[record.winner] || record.winner) : 'Not recorded');
      add('Result', record.reason);
    } else if (present(record.kind) && ('actor' in record || 'target' in record)) {
      add('Actor', person(record.actor));
      add('Actor side at event', side(record.actor_side));
      add('Actor location', record.place || 'Not recorded');
      if ('target' in record) {
        add('Target', person(record.target));
        add('Target side at event', side(record.target_side));
        add('Target location', record.target_place || 'Not recorded');
      }
      if (present(record.assister)) add('Credited assister', person(record.assister));
      if (record.kind === 'player_death') add('Headshot', record.headshot === true ? 'Yes' : record.headshot === false ? 'No' : 'Not recorded');
      if (record.kind === 'player_hurt') add('Health damage', record.damage);
      if (record.kind === 'player_blind') add('Recorded blind duration (seconds)', record.duration ?? 'Not recorded');
    }
    if ('weapon' in record) add('Recorded weapon', knownWeapons[record.weapon] || record.weapon || 'Not recorded');
    return {title: present(record.kind) ? words(record.kind) : 'Source context', fields};
  }
  const api = {summarize};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.CS2Evidence = api;
})(globalThis);
