// Paste into the browser console on any wowhead.com page. Saves wowhead_drops.json when it finishes.
// If Wowhead starts refusing requests it waits and retries; if it keeps refusing it stops and downloads what it has.
// Progress is kept in this browser, so you can run it again later and it carries on where it stopped.
(async () => {
  const ids = [["npc", 10184], ["npc", 249787], ["npc", 249790], ["npc", 250070], ["npc", 250074], ["npc", 250075], ["npc", 250076], ["npc", 250077], ["npc", 250081], ["npc", 250085], ["npc", 253745], ["npc", 253861], ["npc", 256466], ["npc", 256477], ["npc", 256478], ["npc", 256502], ["npc", 256506], ["npc", 257638], ["npc", 259866], ["npc", 259867], ["npc", 259902], ["npc", 259904], ["npc", 259905], ["npc", 259906], ["npc", 259907], ["npc", 259913], ["npc", 260151], ["npc", 260152], ["npc", 260154], ["npc", 260433], ["npc", 260451], ["npc", 260452], ["npc", 260455], ["npc", 260456], ["npc", 260575], ["npc", 260786], ["npc", 260787], ["npc", 262443], ["npc", 263298], ["npc", 263338], ["npc", 265016], ["npc", 265265], ["npc", 265272], ["npc", 265694], ["npc", 265713], ["npc", 266586], ["npc", 266590], ["npc", 266592], ["npc", 266595], ["npc", 266598], ["npc", 266605], ["npc", 266749], ["npc", 267527], ["npc", 267528], ["npc", 267530], ["npc", 267531], ["npc", 267532], ["npc", 267533], ["npc", 267535], ["npc", 267799], ["npc", 267834], ["npc", 267967], ["npc", 267968], ["npc", 267969], ["npc", 268017], ["npc", 268252], ["npc", 269090], ["npc", 271356], ["npc", 271381], ["npc", 271405], ["npc", 271411], ["npc", 271412], ["npc", 271418], ["npc", 271494], ["object", 651023], ["object", 665113], ["object", 673725], ["zone", 16597], ["zone", 16871]];
  const KEY = 'softresio_export';
  const out = JSON.parse(localStorage.getItem(KEY) || '{}');
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(out)); } catch (e) { console.warn('could not save progress', e); } };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const download = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], {type: 'application/json'}));
    a.download = 'wowhead_drops.json';
    a.click();
  };
  const table = t => {  // the drop table of a page, or null if the page has none
    const m = t.match(/id: '(?:drops|contains)'[\s\S]*?data:\s*(?=\[)/);
    if (!m) return null;
    let i = m.index + m[0].length, j = i, depth = 0, str = false, esc = false;
    for (; j < t.length; j++) {
      const c = t[j];
      if (str) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') str = false; }
      else if (c === '"') str = true;
      else if (c === '[') depth++;
      else if (c === ']' && --depth === 0) { j++; break; }
    }
    return JSON.parse(t.slice(i, j));
  };
  let todo = ids.filter(([k, i]) => !(k + ':' + i in out)), done = 0, stopped = false;
  console.log(todo.length + ' pages to fetch (' + (ids.length - todo.length) + ' already saved)');
  for (const [kind, id] of todo) {
    const key = kind + ':' + id;
    let rows = null;
    for (let attempt = 0; attempt < 4 && rows === null; attempt++) {
      let res, t = '';
      try { res = await fetch(`/forever/${kind}=${id}`); t = await res.text(); } catch (e) { res = null; }
      const normal = res && res.ok && t.length > 30000;  // a real Wowhead page; refusals and challenges are tiny
      if (normal) { rows = table(t) || []; break; }  // a real page without a drop table means it drops nothing
      const wait = 30 * (attempt + 1);
      console.warn(`${key}: Wowhead refused (status ${res ? res.status : 'none'}), waiting ${wait}s (try ${attempt + 1}/4)`);
      await sleep(wait * 1000);
    }
    if (rows === null) { console.error('Still refused at ' + key + '. Stopping; run this again in a while to carry on.'); stopped = true; break; }
    out[key] = rows; save(); done++;
    console.log(`ok ${key} (${rows.length} rows) [${done}/${todo.length}]`);
    await sleep(2500 + Math.random() * 1500);
  }
  download();
  if (!stopped) { localStorage.removeItem(KEY); console.log('Done. wowhead_drops.json downloaded.'); }
  else console.log('Partial wowhead_drops.json downloaded. Import it, then paste the script again later to fetch the rest.');
})();
