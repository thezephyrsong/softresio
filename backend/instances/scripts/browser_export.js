// Paste into the browser console on any wowhead.com page. Saves wowhead_drops.json.
(async () => {
  const ids = [["npc", 10184], ["npc", 249787], ["npc", 249790], ["npc", 250070], ["npc", 250074], ["npc", 250075], ["npc", 250076], ["npc", 250077], ["npc", 250081], ["npc", 250085], ["npc", 253745], ["npc", 253861], ["npc", 256466], ["npc", 256477], ["npc", 256478], ["npc", 256502], ["npc", 256506], ["npc", 257638], ["npc", 259866], ["npc", 259867], ["npc", 259902], ["npc", 259904], ["npc", 259905], ["npc", 259906], ["npc", 259907], ["npc", 259913], ["npc", 260151], ["npc", 260152], ["npc", 260154], ["npc", 260433], ["npc", 260451], ["npc", 260452], ["npc", 260455], ["npc", 260456], ["npc", 260575], ["npc", 260786], ["npc", 260787], ["npc", 262443], ["npc", 263298], ["npc", 263338], ["npc", 265016], ["npc", 265265], ["npc", 265272], ["npc", 265694], ["npc", 265713], ["npc", 266586], ["npc", 266590], ["npc", 266592], ["npc", 266595], ["npc", 266598], ["npc", 266605], ["npc", 266749], ["npc", 267527], ["npc", 267528], ["npc", 267530], ["npc", 267531], ["npc", 267532], ["npc", 267533], ["npc", 267535], ["npc", 267799], ["npc", 267834], ["npc", 267967], ["npc", 267968], ["npc", 267969], ["npc", 268017], ["npc", 268252], ["npc", 269090], ["npc", 271356], ["npc", 271381], ["npc", 271405], ["npc", 271411], ["npc", 271412], ["npc", 271418], ["npc", 271494], ["object", 651023], ["object", 665113], ["object", 673725], ["zone", 16597], ["zone", 16871]];
  const out = {};
  for (const [kind, id] of ids) {
    const t = await (await fetch(`/forever/${kind}=${id}`)).text();
    const m = t.match(/id: '(?:drops|contains)'[\s\S]*?data:\s*(?=\[)/);
    if (!m) { console.warn('no drop table', kind, id); continue; }
    let i = m.index + m[0].length, j = i, depth = 0, str = false, esc = false;
    for (; j < t.length; j++) {
      const c = t[j];
      if (str) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') str = false; }
      else if (c === '"') str = true;
      else if (c === '[') depth++;
      else if (c === ']' && --depth === 0) { j++; break; }
    }
    out[kind + ':' + id] = JSON.parse(t.slice(i, j));
    console.log('ok', kind, id);
    await new Promise(r => setTimeout(r, 1500));
  }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], {type: 'application/json'}));
  a.download = 'wowhead_drops.json';
  a.click();
})();
