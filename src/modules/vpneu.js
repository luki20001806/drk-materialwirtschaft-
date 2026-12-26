/* ================= Verpflegung neu (Übersicht nach Standort, Kontextmenü, Nach-Einsatz-Kontrolle) ================= */
const vpSel = new Set(); let vpSelMode = false, VP_EMBED = false; const VP_LAST = {};
const vpOrtKey = b => b.frn.trim() || 'Ohne Standort';
function vpOrte() {
  const order = (typeof EGB_WAGEN !== 'undefined' ? EGB_WAGEN.map(w => w.ort) : []), g = {};
  vpBoxes().forEach(b => (g[vpOrtKey(b)] = g[vpOrtKey(b)] || []).push(b));
  const egbName = o => (typeof EGB_WAGEN !== 'undefined' ? EGB_WAGEN.find(w => w.ort === o)?.n : '') || '';
  return Object.keys(g).sort((a, b) => { const ia = order.indexOf(a), ib = order.indexOf(b); if (a === 'Ohne Standort') return 1; if (b === 'Ohne Standort') return -1; if (ia >= 0 || ib >= 0) return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); return a.localeCompare(b, 'de'); })
    .map(o => ({ o, n: egbName(o), boxes: g[o].sort((a, b) => a.nr.localeCompare(b.nr, 'de', { numeric: true })) }));
}
function vpBoxSt(b) {
  const L = b.lines.filter(l => l.i.trim()), r = [];
  const over = L.filter(l => lineSt(l) === 'over').length, soon = L.filter(l => lineSt(l) === 'soon').length, need = L.filter(l => needOf(l)?.why === 'auffüllen').length;
  if (b.post) r.push(['post', 'Nach Einsatz prüfen']);
  if (over) r.push(['over', `MHD abgelaufen${over > 1 ? ' (' + over + ')' : ''}`]);
  if (need) r.push(['need', `${need} auffüllen`]);
  if (soon) r.push(['soon', `MHD bald${soon > 1 ? ' (' + soon + ')' : ''}`]);
  if (chkDue(b) && !b.post) r.push(['due', b.chk ? 'Kontrolle fällig' : 'Kontrolle offen']);
  return r;
}
const vpPill = ([k, t]) => `<span class="vps ${k}">${esc(t)}</span>`;
const vpEv = (b, t, by) => { b.ev = [...(b.ev || []), { d: today(), ts: new Date().toISOString(), t, by: by || '' }].slice(-60); };
function vpMisNames() {
  const s = new Set(); const m = curMis(); if (m?.name) s.add(m.name);
  [...S.missions].filter(x => !x.practice).sort((a, b) => (b.start || '').localeCompare(a.start || '')).slice(0, 8).forEach(x => x.name && s.add(x.name));
  vpBoxes().flatMap(b => [b.post?.why, ...(b.ev || []).map(e => e.why)]).filter(Boolean).forEach(x => s.add(x));
  return [...s];
}
/* ---------- Kontextmenü ---------- */
function vpMenuClose() { $('vpcm')?.remove(); document.removeEventListener('pointerdown', vpMenuOut, true); }
function vpMenuOut(e) { if (!e.target.closest('#vpcm')) vpMenuClose(); }
function vpMenu(x, y, head, items) {
  vpMenuClose();
  const m = document.createElement('div'); m.id = 'vpcm'; m.setAttribute('role', 'menu');
  m.innerHTML = (head ? `<div class="cmh">${head}</div>` : '') + items.map((it, i) => it === '-' ? '<hr>' : `<button role="menuitem" data-cm="${i}" class="${it[2] || ''}">${it[0]}</button>`).join('');
  document.body.appendChild(m);
  m.querySelectorAll('[data-cm]').forEach(bt => bt.onclick = () => { const it = items[+bt.dataset.cm]; vpMenuClose(); it[1](); });
  const phone = matchMedia('(max-width:700px)').matches;
  if (phone) m.classList.add('sheet');
  else { const r = m.getBoundingClientRect(); m.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + 'px'; m.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 8)) + 'px'; }
  setTimeout(() => document.addEventListener('pointerdown', vpMenuOut, true), 0);
  m.querySelector('[data-cm]')?.focus();
  m.onkeydown = e => { if (e.key === 'Escape') vpMenuClose(); };
}
addEventListener('scroll', () => { if ($('vpcm') && !$('vpcm').classList.contains('sheet')) vpMenuClose(); }, { passive: true });
addEventListener('hashchange', vpMenuClose);
function vpBoxMenu(b, x, y) {
  const ed = can('vp'), it = [['Öffnen', () => vpOpen(b.id)]];
  if (ed) {
    it.push('-');
    if (b.post) it.push(['<b>Nach-Einsatz-Kontrolle</b>', () => vpCheckDlg(b), 'acc'], ['Alles da, vollständig', () => vpAllOk([b])], ['Von der Kontrollliste nehmen', () => { b.post = null; put('boxes', b, 0); render(); }]);
    else it.push(['<b>War im Einsatz</b><small>kommt auf die Kontrollliste</small>', () => vpPostDlg([b.id]), 'acc']);
    it.push(['Box kontrollieren', () => vpCheckDlg(b)], ['Verbrauch eintragen', () => vpUseDlg(b)], ['Alles aufgefüllt', () => { b.lines.forEach(l => l.n = ''); put('boxes', b, 0); toast(`Box ${b.nr} wieder auf Soll.`); render(); }]);
  }
  it.push('-', ['Zettel drucken', () => labelPdf([b])]);
  if (ed) it.push(['Mehrere auswählen', () => { vpSelMode = true; vpSel.clear(); vpSel.add(b.id); vVp(); }]);
  vpMenu(x, y, `<span class="bdot" style="background:${rgb(boxCol(b))}"></span>Box ${esc(b.nr)}${b.title ? ' · ' + esc(b.title) : ''}`, it);
}
function vpOrtMenu(g, x, y) {
  const ids = g.boxes.map(b => b.id), ed = can('vp'), it = [];
  if (ed) it.push([`<b>Ganzer ${/rollwagen/i.test(g.o) ? 'Rollwagen' : 'Standort'} war im Einsatz</b><small>${ids.length} Boxen auf die Kontrollliste</small>`, () => vpPostDlg(ids), 'acc'], ['Boxen einzeln auswählen', () => { vpSelMode = true; vpSel.clear(); vVp(); }]);
  it.push(['Zettel aller Boxen drucken', () => labelPdf(g.boxes)]);
  vpMenu(x, y, esc(g.n || g.o), it);
}
/* Rechtsklick, langes Drücken am Handy, ⋮-Knopf */
function vpPress(el, fn) {
  el.addEventListener('contextmenu', e => { e.preventDefault(); el._lp = Date.now(); fn(e.clientX, e.clientY); });
  let t = null, sx = 0, sy = 0;
  el.addEventListener('pointerdown', e => { if (e.pointerType !== 'touch') return; sx = e.clientX; sy = e.clientY; t = setTimeout(() => { if (Date.now() - (el._lp || 0) > 800) { el._lp = Date.now(); fn(sx, sy); navigator.vibrate?.(15); } }, 520); });
  ['pointerup', 'pointercancel', 'pointerleave'].forEach(k => el.addEventListener(k, () => clearTimeout(t)));
  el.addEventListener('pointermove', e => { if (Math.abs(e.clientX - sx) + Math.abs(e.clientY - sy) > 12) clearTimeout(t); });
}
const vpJustPressed = el => Date.now() - (el._lp || 0) < 900;
function vpOpen(id) { curBox = id; vpTab = 'box'; vpSelMode = false; vVp(); scrollTo(0, 0); }
/* ---------- Dialog: War im Einsatz ---------- */
function vpPostDlg(pre, goList, why0) {
  const d = $('dlg'); d.onclose = null; const sel = new Set(pre || []), G = vpOrte(), names = vpMisNames();
  const draw = () => {
    $('dlgIn').innerHTML = `<div class="hd"><h3>War im Einsatz</h3><button class="s" id="poX">Schließen</button></div>
      <div class="bd"><p class="hint" style="margin-top:0">Die gewählten Boxen kommen auf die Kontrollliste „Nach Einsatz“. Bei der Kontrolle trägst du ein, was fehlt. Das landet dann automatisch auf der Einkaufsliste.</p>
        <div class="g3"><div><label for="poW">Einsatz / Dienst</label><input type="text" id="poW" list="poL" value="${esc(why0 || names[0] || '')}" placeholder="z. B. Hochwasser Ermstal"><datalist id="poL">${names.map(n => `<option value="${esc(n)}">`).join('')}</datalist></div>
          <div><label for="poD">Datum</label><input type="date" id="poD" value="${today()}"></div><div><label for="poB">Eingetragen von</label><input type="text" id="poB" list="people" value="${esc(settings.inspector)}"></div></div>
        <div class="vlb">Welche Boxen waren draußen?</div>
        <div class="popk">${G.map((g, gi) => { const all = g.boxes.every(b => sel.has(b.id)); return `<div class="pog"><label class="pogh"><input type="checkbox" class="chk" data-pg="${gi}" ${all ? 'checked' : ''}><b>${esc(g.n || g.o)}</b><span class="hint">${g.boxes.length} Boxen</span></label>
          <div class="pob">${g.boxes.map(b => `<button type="button" class="${sel.has(b.id) ? 'on' : ''}" data-pb="${esc(b.id)}" style="--c:${rgb(boxCol(b))}"><b>${esc(b.nr)}</b> ${esc(b.title)}</button>`).join('')}</div></div>`; }).join('') || '<p class="hint">Noch keine Boxen angelegt.</p>'}</div></div>
      <div class="ft"><span class="hint" id="poN"></span><span class="sp"></span><button id="poNo">Abbrechen</button><button class="p" id="poOk">Auf Kontrollliste setzen</button></div>`;
    const cnt = () => { $('poN').textContent = `${sel.size} ${sel.size === 1 ? 'Box' : 'Boxen'} gewählt`; $('poOk').disabled = !sel.size; };
    $('poX').onclick = $('poNo').onclick = () => d.close();
    d.querySelectorAll('[data-pb]').forEach(x => x.onclick = () => { const id = x.dataset.pb; sel.has(id) ? sel.delete(id) : sel.add(id); x.classList.toggle('on'); const g = x.closest('.pog'); g.querySelector('[data-pg]').checked = [...g.querySelectorAll('[data-pb]')].every(y => sel.has(y.dataset.pb)); cnt(); });
    d.querySelectorAll('[data-pg]').forEach(x => x.onchange = () => { G[+x.dataset.pg].boxes.forEach(b => x.checked ? sel.add(b.id) : sel.delete(b.id)); x.closest('.pog').querySelectorAll('[data-pb]').forEach(y => y.classList.toggle('on', x.checked)); cnt(); });
    $('poOk').onclick = () => {
      const why = $('poW').value.trim(), dd = $('poD').value || today(), by = $('poB').value.trim();
      if (!why) { $('poW').focus(); toast('Bitte kurz den Einsatz oder Dienst eintragen.'); return; }
      const L = vpBoxes().filter(b => sel.has(b.id));
      L.forEach(b => { b.post = { why, d: dd, by }; vpEv(b, 'Im Einsatz: ' + why, by); b.ev.at(-1).why = why; put('boxes', b, 0); });
      d.close(); vpSel.clear(); vpSelMode = false;
      toast(`${L.length} ${L.length === 1 ? 'Box steht' : 'Boxen stehen'} auf der Kontrollliste „Nach Einsatz“.`);
      if (goList) vpTab = 'nach'; render();
    };
    cnt();
  };
  draw(); d.showModal();
}
function vpAllOk(L) {
  const by = settings.inspector || '';
  L.forEach(b => { b.lines.forEach(l => { if (l.i.trim()) l.n = ''; }); const w = b.post?.why; b.chk = today(); b.chkBy = by; vpEv(b, 'Nach Einsatz kontrolliert: vollständig' + (w ? ' · ' + w : ''), by); b.post = null; put('boxes', b, 0); });
  toast(L.length === 1 ? `Box ${L[0].nr} ist vollständig und wieder einsatzbereit.` : `${L.length} Boxen vollständig und wieder einsatzbereit.`); render();
}
/* ---------- Dialog: Verbrauch einer Box ---------- */
function vpUseDlg(b) {
  const d = $('dlg'); d.onclose = null; const q = {};
  $('dlgIn').innerHTML = `<div class="hd"><h3>Verbrauch · Box ${esc(b.nr)}${b.title ? ' · ' + esc(b.title) : ''}</h3><button class="s" id="ugX">Schließen</button></div>
    <div class="bd"><div class="g2"><div><label for="ugW">Einsatz / Dienst</label><input type="text" id="ugW" list="ugL" value="${esc(b.post?.why || vpMisNames()[0] || '')}"><datalist id="ugL">${vpMisNames().map(n => `<option value="${esc(n)}">`).join('')}</datalist></div><div><label for="ugB">Eingetragen von</label><input type="text" id="ugB" list="people" value="${esc(settings.inspector)}"></div></div>
      <div class="ugl">${b.lines.map((l, i) => l.i.trim() ? `<div class="urow"><span>${esc(l.i)} <span class="hint">(da: ${esc(l.n !== '' ? l.n : l.q)})</span></span><span class="qty"><button class="s" data-ug="${i}|-1" aria-label="einen weniger">−</button><input type="text" inputmode="numeric" data-ugi="${i}" placeholder="0" aria-label="verbraucht ${esc(l.i)}"><button class="s" data-ug="${i}|1" aria-label="einen mehr">+</button></span></div>` : '').join('')}</div></div>
    <div class="ft"><span class="sp"></span><button id="ugNo">Abbrechen</button><button class="p" id="ugOk">Verbrauch buchen</button></div>`;
  $('ugX').onclick = $('ugNo').onclick = () => d.close();
  d.querySelectorAll('[data-ug]').forEach(x => x.onclick = () => { const [i, n] = x.dataset.ug.split('|'), inp = d.querySelector(`[data-ugi="${i}"]`); const v = Math.max(0, (Number(inp.value) || 0) + Number(n)); inp.value = v ? String(v) : ''; });
  $('ugOk').onclick = () => {
    const why = $('ugW').value.trim(), by = $('ugB').value.trim(), ts = new Date().toISOString(); let n = 0;
    d.querySelectorAll('[data-ugi]').forEach(x => { const v = Number(x.value) || 0; if (v <= 0) return; const l = b.lines[+x.dataset.ugi], have = l.n === '' ? Number(l.q) || 0 : Number(l.n) || 0; l.n = String(Math.max(0, have - v)); b.use = [...(b.use || []), { d: today(), why, by, i: l.i, q: String(v), ts }].slice(-200); n++; });
    if (!n) { toast('Bitte bei mindestens einer Position eine Menge eintragen.'); return; }
    put('boxes', b, 0); d.close(); toast(`${n} ${n === 1 ? 'Position' : 'Positionen'} gebucht und auf die Einkaufsliste gesetzt.`); render();
  };
  d.showModal();
}
function vpDaysDlg() {
  const d = $('dlg'); d.onclose = null;
  $('dlgIn').innerHTML = `<div class="hd"><h3>Vorwarnzeit MHD</h3><button class="s" id="vdX">Schließen</button></div><div class="bd"><p class="hint" style="margin-top:0">So viele Tage vor Ablauf wird ein MHD gelb markiert und kommt auf die Einkaufsliste.</p>
    <select id="vdS">${[...new Set([7, 14, 30, 60, 90, Number(settings.vpDays) || 30])].sort((a, b) => a - b).map(n => `<option value="${n}" ${n === Number(settings.vpDays) ? 'selected' : ''}>${n} Tage</option>`).join('')}</select></div>
    <div class="ft"><span class="sp"></span><button class="p" id="vdOk">Übernehmen</button></div>`;
  $('vdX').onclick = () => d.close();
  $('vdOk').onclick = () => { settings.vpDays = Number($('vdS').value); saveSettings(); d.close(); render(); toast(`Vorwarnzeit für MHD: ${settings.vpDays} Tage.`); };
  d.showModal();
}
/* ---------- Seite ---------- */
function vVp() {
  vpMenuClose();
  const boxes = vpBoxes(), ed = can('vp');
  const post = boxes.filter(b => b.post), need = vpLines().map(x => ({ ...x, need: needOf(x.l) })).filter(x => x.need);
  const over = vpLines().filter(x => lineSt(x.l) === 'over'), soon = vpLines().filter(x => lineSt(x.l) === 'soon'), chk = boxes.filter(b => chkDue(b) && !b.post);
  const refill = need.filter(x => x.need.why === 'auffüllen');
  if (vpTab === 'box' && !boxes.some(b => b.id === curBox)) vpTab = 'boxen';
  if (vpTab === 'mhd') { vpTab = 'bestand'; F.vp.bm = 'mhd'; }
  const AREAS = [
    ['lager', 'Lager', 'Boxen, Kontrolle, Einkauf', [['boxen', 'Boxen', 0], ['nach', 'Nach Einsatz', post.length], ['einkauf', 'Einkaufsliste', need.length], ['bestand', 'Bestand & MHD', over.length + soon.length]]],
    ['einsatz', 'Einsatz', 'Planen, Stützhilfe, Beladung', [['plan', 'Einsatz planen', 0], ['hilfe', 'Stützhilfe', 0], ['laden', 'Beladung 3D', 0]]],
    ['wissen', 'Wissen', 'Konzept, Rezepte', [['konzept', 'Konzept EGB', 0], ['rezepte', 'Rezepte', 0]]]];
  const subOf = { box: 'boxen', verbrauch: 'nach', mhd: 'bestand' }, cur = subOf[vpTab] || vpTab;
  const area = AREAS.find(a => a[3].some(t => t[0] === cur)) || AREAS[0];
  const TABS = area[3], tabOn = k => k === cur;
  const aBadge = a => a[0] === 'lager' ? post.length + over.length : 0;
  const seg = (k, n, t, tab, f) => `<button class="vseg ${n ? k : 'zero'}" data-vgo="${tab}" ${f ? `data-vpf="${f}"` : ''}><b>${n}</b><span>${t}</span></button>`;
  const allOk = boxes.length && !post.length && !need.length && !chk.length;
  $('main').innerHTML = `
    <div class="head"><h2>Verpflegung</h2>
      ${ed ? `<button id="vpEin">War im Einsatz …</button><button class="p" id="vpNew">+ Neue Box</button>` : ''}<button id="vpMore" aria-label="Weitere Funktionen" title="Weitere Funktionen">⋯</button></div>
    <div class="varea">${AREAS.map(a => `<button data-varea="${a[0]}" class="${a === area ? 'on' : ''}"><b>${a[1]}${aBadge(a) ? ` <span class="vtn r">${aBadge(a)}</span>` : ''}</b><span>${a[2]}</span></button>`).join('')}</div>
    ${boxes.length && area[0] === 'lager' ? `<div class="card vstat amp-${vpAmp(boxes)} ${allOk ? 'ok' : ''}">
      <div class="vsum"><div class="vstu">${vpStufen().map(x => `<span title="${x.st}: ${AMP[x.a][0]}">${ampDot(x.a)}${x.n}</span>`).join('')}</div>${allOk ? '<b>✓ Alles einsatzbereit</b><span>Alle Boxen voll, kein MHD läuft ab.</span>' : `<b>${post.length ? 'Nach dem Einsatz: Boxen prüfen' : 'Offene Punkte'}</b><span>${boxes.length - boxes.filter(b => vpBoxSt(b).length).length} von ${boxes.length} Boxen ohne offene Punkte</span>`}</div>
      ${seg('post', post.length, 'nach Einsatz', 'nach')}${seg('over', over.length, 'MHD abgelaufen', 'mhd', 'over')}${seg('need', refill.length, 'auffüllen', 'einkauf')}${seg('soon', soon.length, 'MHD bald', 'mhd', 'soon')}${seg('due', chk.length, 'Kontrolle fällig', 'boxen')}
    </div>` : ''}
    <div class="subnav vsub">${TABS.map(([k, t, n]) => `<button data-vpt="${k}" class="${tabOn(k) ? 'on' : ''}">${t}${n ? ` <span class="vtn ${k === 'nach' ? 'r' : ''}">${n}</span>` : ''}</button>`).join('')}</div>
    <div id="vpbody"></div>`;
  const tabs = () => document.querySelectorAll('[data-vpt]').forEach(b => b.onclick = () => { vpTab = b.dataset.vpt; vpSelMode = false; vVp(); });
  document.querySelectorAll('[data-vgo]').forEach(b => b.onclick = () => { vpTab = b.dataset.vgo; if (b.dataset.vpf) F.vp.f = b.dataset.vpf; F.vp.bf = vpTab === 'boxen' && b.classList.contains('due') ? 'chk' : ''; vVp(); });
  document.querySelectorAll('[data-varea]').forEach(b => b.onclick = () => { const a = AREAS.find(x => x[0] === b.dataset.varea); vpTab = (VP_LAST[a[0]] && a[3].some(t => t[0] === VP_LAST[a[0]])) ? VP_LAST[a[0]] : a[3][0][0]; vpSelMode = false; vVp(); });
  VP_LAST[area[0]] = cur;
  $('vpEin') && ($('vpEin').onclick = () => vpPostDlg([], true));
  $('vpNew') && ($('vpNew').onclick = vpNewDlg);
  $('vpMore').onclick = e => { const r = e.currentTarget.getBoundingClientRect(); vpMenu(r.right - 240, r.bottom + 4, 'Verpflegung', [['MHD-Liste als PDF', () => mhdPdf()], ['Einkaufsliste als PDF', () => shopPdf()], ['Zettel aller Boxen drucken', () => labelPdf(vpBoxes())], '-', ...(ed ? [['Verbrauch für mehrere Boxen', () => { vpTab = 'verbrauch'; vVp(); }]] : []), [`Vorwarnzeit MHD: ${settings.vpDays} Tage`, vpDaysDlg]]); };
  const el = $('vpbody');
  if (vpTab === 'boxen') { vpOverInto(el); tabs(); return; }
  if (vpTab === 'box') { vpDetailInto(el, boxes.find(b => b.id === curBox)); tabs(); return; }
  if (vpTab === 'nach') { vpNachInto(el); tabs(); return; }
  if (vpTab === 'plan') { vpPlanInto(el); tabs(); return; }
  if (vpTab === 'hilfe') { vpHilfeInto(el); tabs(); return; }
  if (vpTab === 'laden') { vp3dInto(el); tabs(); return; }
  if (vpTab === 'konzept') { egbInto(el); tabs(); return; }
  if (vpTab === 'rezepte') { rcpInto(el); tabs(); return; }
  if (vpTab === 'verbrauch') { vpUseInto(el); el.insertAdjacentHTML('afterbegin', '<button class="s" id="vpBk2" style="margin-bottom:10px">← Zurück zu „Nach Einsatz“</button>'); $('vpBk2').onclick = () => { vpTab = 'nach'; vVp(); }; tabs(); return; }
  if (vpTab === 'bestand') {
    el.innerHTML = '<div class="filters vbm" style="margin:0 0 12px"><button class="chip" data-bmode="mat">Materialbestand</button><button class="chip" data-bmode="mhd">MHD-Übersicht</button></div><div id="vpbody2"></div>';
    el.querySelectorAll("[data-bmode]").forEach(x => { x.classList.toggle("on", (F.vp.bm || "mat") === x.dataset.bmode); x.onclick = () => { F.vp.bm = x.dataset.bmode; vVp(); }; });
    el.id = 'vpbodyX'; $('vpbody2').id = 'vpbody';
    const real = vpTab; vpTab = F.vp.bm === 'mhd' ? 'mhd' : 'bestand';
    VP_EMBED = true; try { vVpOld(); } finally { VP_EMBED = false; vpTab = real; }
    tabs(); return;
  }
  VP_EMBED = true; try { vVpOld(); } finally { VP_EMBED = false; }
  tabs();
}
function vpOverInto(el) {
  const f = F.vp, q = lkey(f.bq || ''), G = vpOrte(), ed = can('vp');
  const match = b => (!q || lkey(b.nr + ' ' + b.title + ' ' + b.frn + ' ' + b.lines.map(l => l.i).join(' ')).includes(q)) && (f.bf !== 'chk' || vpBoxSt(b).length);
  if (!vpBoxes().length) {
    el.innerHTML = `<div class="card pad vempty"><h3 style="margin-top:0">Noch keine Boxen</h3><p>Leg die Boxen aus dem Verpflegungskonzept mit einem Klick an, oder starte mit einer eigenen Box.</p>
      <div class="row">${ed ? '<button class="p" id="veEgb">Boxen aus Konzept EGB anlegen</button><button id="veNew">+ Eigene Box</button>' : ''}</div></div>`;
    $('veEgb') && ($('veEgb').onclick = () => { vpTab = 'konzept'; vVp(); }); $('veNew') && ($('veNew').onclick = vpNewDlg); return;
  }
  el.innerHTML = `<div class="vtool"><input type="search" id="vbQ" placeholder="Box oder Inhalt suchen …" value="${esc(f.bq || '')}" aria-label="Box oder Inhalt suchen">
      <div class="filters" style="margin:0"><button class="chip ${f.bf !== 'chk' ? 'on' : ''}" data-bf="">Alle</button><button class="chip ${f.bf === 'chk' ? 'on' : ''}" data-bf="chk">Nur mit offenen Punkten</button></div>
      <span class="hint vtip">${matchMedia('(pointer:coarse)').matches ? 'Tippen öffnet, lange drücken zeigt das Menü.' : 'Klick öffnet die Box, Rechtsklick zeigt das Menü.'}</span></div>
    ${vpSelMode ? `<div class="vselbar card"><b id="vsN"></b><span class="sp"></span><button class="p" id="vsPost">War im Einsatz</button><button id="vsPdf">Zettel drucken</button><button id="vsX">Abbrechen</button></div>` : ''}
    <div class="vgrid">${G.map((g, gi) => { const L = g.boxes.filter(match); if (!L.length) return ''; const open = g.boxes.filter(b => vpBoxSt(b).length).length, pst = g.boxes.filter(b => b.post).length;
      return `<section class="card vort" data-gi="${gi}"><div class="voh"><div><h3>${esc(g.n || g.o)}</h3><span class="hint">${g.n ? esc(g.o) + ' · ' : ''}${g.boxes.length} ${g.boxes.length === 1 ? 'Box' : 'Boxen'}</span></div>
          ${(a => `<span class="vamp ${a}">${ampDot(a)}${pst ? pst + ' nach Einsatz' : AMP[a][0]}</span>`)(vpAmp(g.boxes))}<button class="s vdots" data-gm="${gi}" aria-label="Menü für ${esc(g.n || g.o)}">⋮</button></div>
        <div class="vboxes">${L.map(b => { const st = vpBoxSt(b), sel = vpSel.has(b.id);
          return `<div class="vbx ${st[0] ? 'st-' + st[0][0] : 'st-ok'} ${sel ? 'sel' : ''}" data-vb="${esc(b.id)}" tabindex="0" role="button" style="--c:${rgb(boxCol(b))}" aria-label="Box ${esc(b.nr)} ${esc(b.title)}">
            ${vpSelMode ? `<span class="vck">${sel ? '✓' : ''}</span>` : ''}<div class="vbt"><b>${esc(b.nr) || '–'}</b><span>${esc(b.title) || 'ohne Bezeichnung'}</span></div>
            <div class="vbs">${st.length ? st.slice(0, 2).map(vpPill).join('') : '<span class="vps ok">✓ bereit</span>'}</div>
            ${vpSelMode ? '' : `<button class="vdots s" data-bm="${esc(b.id)}" aria-label="Menü Box ${esc(b.nr)}">⋮</button>`}</div>`; }).join('')}</div></section>`; }).join('') || '<div class="card pad"><p class="hint" style="margin:0">Keine Box passt zur Suche.</p></div>'}</div>`;
  const B = id => S.boxes.find(x => x.id === id);
  $('vbQ').oninput = e => { f.bq = e.target.value; const pos = e.target.selectionStart; vpOverInto(el); const n = $('vbQ'); n.focus(); n.setSelectionRange(pos, pos); };
  el.querySelectorAll('[data-bf]').forEach(x => x.onclick = () => { f.bf = x.dataset.bf; vpOverInto(el); });
  el.querySelectorAll('[data-vb]').forEach(x => {
    const b = B(x.dataset.vb);
    x.onclick = e => { if (e.target.closest('[data-bm]') || vpJustPressed(x)) return; if (vpSelMode) { vpSel.has(b.id) ? vpSel.delete(b.id) : vpSel.add(b.id); vpOverInto(el); return; } vpOpen(b.id); };
    x.onkeydown = e => { if (e.key === 'Enter') x.click(); if (e.key === 'ContextMenu' || (e.shiftKey && e.key === 'F10')) { e.preventDefault(); const r = x.getBoundingClientRect(); vpBoxMenu(b, r.left + 20, r.bottom); } };
    if (!vpSelMode) vpPress(x, (cx, cy) => vpBoxMenu(b, cx, cy));
  });
  el.querySelectorAll('[data-bm]').forEach(x => x.onclick = e => { e.stopPropagation(); const r = x.getBoundingClientRect(); vpBoxMenu(B(x.dataset.bm), r.right - 230, r.bottom + 2); });
  el.querySelectorAll('[data-gm]').forEach(x => x.onclick = e => { const r = x.getBoundingClientRect(); vpOrtMenu(G[+x.dataset.gm], r.right - 260, r.bottom + 2); });
  el.querySelectorAll('.voh').forEach(h => vpPress(h, (cx, cy) => vpOrtMenu(G[+h.closest('[data-gi]').dataset.gi], cx, cy)));
  if (vpSelMode) {
    $('vsN').textContent = `${vpSel.size} ${vpSel.size === 1 ? 'Box' : 'Boxen'} ausgewählt`; $('vsPost').disabled = $('vsPdf').disabled = !vpSel.size;
    $('vsPost').onclick = () => vpPostDlg([...vpSel]); $('vsPdf').onclick = () => labelPdf(vpBoxes().filter(b => vpSel.has(b.id)));
    $('vsX').onclick = () => { vpSelMode = false; vpSel.clear(); vpOverInto(el); };
  }
}
function vpDetailInto(el, b) {
  boxVp = true; boxVeh = null; const st = vpBoxSt(b), ed = can('vp');
  const hist = [...(b.ev || []).map(e => ({ ts: e.ts || e.d, d: e.d, t: e.t, by: e.by })), ...(b.use || []).map(u => ({ ts: u.ts || u.d, d: u.d, t: `Verbrauch: ${u.q} × ${u.i}${u.why ? ' · ' + u.why : ''}`, by: u.by }))].sort((a, c) => (c.ts || '').localeCompare(a.ts || ''));
  el.innerHTML = `<button class="s" id="vdBack" style="margin-bottom:12px">← Alle Boxen</button>
    <div class="card vdh" style="--c:${rgb(boxCol(b))}"><div class="vdt"><span class="vdn">${esc(b.nr) || '–'}</span><div><h3>${esc(b.title) || 'ohne Bezeichnung'}</h3><span class="hint">${esc(b.frn) || 'ohne Standort'}</span></div></div>
      <div class="vbs">${st.length ? st.map(vpPill).join('') : '<span class="vps ok">✓ einsatzbereit</span>'}</div>
      ${ed ? `<div class="row vda">${b.post ? '<button class="p" id="vdChk">Nach-Einsatz-Kontrolle</button><button id="vdOk">Alles da</button>' : '<button class="p" id="vdChk">Box kontrollieren</button><button id="vdPost">War im Einsatz</button>'}<button id="vdUse">Verbrauch eintragen</button><button id="vdPdf">Zettel drucken</button></div>` : ''}</div>
    ${b.post ? `<div class="vpost"><b>War im Einsatz: ${esc(b.post.why)}</b> · ${fmt(b.post.d)}${b.post.by ? ' · ' + esc(b.post.by) : ''}<br><span>Bitte kontrollieren und Fehlendes eintragen. Es landet dann auf der Einkaufsliste.</span></div>` : ''}
    <div class="vdgrid"><section class="card pad" id="bed"></section>
      <aside class="card"><div class="pad" style="padding-bottom:4px"><h3 style="margin:0">Verlauf</h3></div>${hist.length ? hist.slice(0, 25).map(h => `<div class="li"><div class="t" style="white-space:normal"><b style="font-weight:normal">${esc(h.t)}</b><small>${fmt(h.d)}${h.by ? ' · ' + esc(h.by) : ''}</small></div></div>`).join('') : '<p class="hint pad" style="margin:0">Noch keine Einträge. Einsätze, Kontrollen und Verbrauch erscheinen hier.</p>'}</aside></div>`;
  $('vdBack').onclick = () => { vpTab = 'boxen'; vVp(); };
  if (ed) {
    $('vdChk').onclick = () => vpCheckDlg(b); $('vdOk') && ($('vdOk').onclick = () => vpAllOk([b])); $('vdPost') && ($('vdPost').onclick = () => vpPostDlg([b.id]));
    $('vdUse').onclick = () => vpUseDlg(b); $('vdPdf').onclick = () => labelPdf([b]);
  }
  renderVpEd(b);
}
function vpNachInto(el) {
  const ed = can('vp'), P = vpBoxes().filter(b => b.post), groups = [];
  P.forEach(b => { const k = b.post.why + '|' + b.post.d; let g = groups.find(x => x.k === k); if (!g) groups.push(g = { k, why: b.post.why, d: b.post.d, by: b.post.by, boxes: [] }); g.boxes.push(b); });
  groups.sort((a, b) => b.d.localeCompare(a.d));
  const done = vpBoxes().flatMap(b => (b.ev || []).filter(e => /^Nach Einsatz kontrolliert/.test(e.t)).map(e => ({ ...e, b }))).sort((a, c) => (c.ts || c.d).localeCompare(a.ts || a.d)).slice(0, 12);
  el.innerHTML = `${ed ? `<div class="row" style="margin-bottom:12px"><span class="hint" style="flex:1">Nach jedem Einsatz kommen die Boxen, die draußen waren, hierher. Jede Box kurz prüfen: „Alles da“ oder „Kontrollieren“ und eintragen, was fehlt.</span><button class="p" id="vnAdd">+ Boxen vom Einsatz erfassen</button></div>` : ''}
    ${groups.length ? groups.map((g, gi) => `<section class="card vnach"><div class="vnh"><div><h3>${esc(g.why)}</h3><span class="hint">${fmt(g.d)}${g.by ? ' · ' + esc(g.by) : ''} · noch ${g.boxes.length} ${g.boxes.length === 1 ? 'Box' : 'Boxen'} offen</span></div>
        ${ed ? `<button class="s" data-vnu="${gi}">Verbrauch für mehrere Boxen</button><button class="s" data-vnall="${gi}">Alle vollständig</button>` : ''}</div>
      ${g.boxes.map(b => `<div class="vnr" style="--c:${rgb(boxCol(b))}"><div class="vnt" data-vo="${esc(b.id)}"><b>${esc(b.nr)}</b><span>${esc(b.title)}<small>${esc(b.frn)}</small></span></div>
        ${ed ? `<button class="s" data-vnok="${esc(b.id)}">Alles da</button><button class="s p" data-vnchk="${esc(b.id)}">Kontrollieren</button><button class="s vdots" data-vnm="${esc(b.id)}" aria-label="Menü">⋮</button>` : ''}</div>`).join('')}</section>`).join('')
      : `<div class="card pad vempty"><h3 style="margin-top:0">✓ Nichts offen</h3><p style="margin-bottom:0">Nach einem Einsatz: oben „+ Boxen vom Einsatz erfassen“, ganzen Rollwagen über sein Menü ⋮ oder eine Box mit Rechtsklick (am Handy lange drücken) → „War im Einsatz“.</p></div>`}
    ${done.length ? `<div class="card" style="margin-top:16px"><div class="pad" style="padding-bottom:4px"><h3 style="margin:0">Zuletzt kontrolliert</h3></div>${done.map(e => `<div class="li click" data-vo="${esc(e.b.id)}"><div class="t" style="white-space:normal"><b>${boxTag(e.b)}</b><small>${esc(e.t.replace(/^Nach Einsatz kontrolliert:?\s*/, '') || 'kontrolliert')} · ${fmt(e.d)}${e.by ? ' · ' + esc(e.by) : ''}</small></div></div>`).join('')}</div>` : ''}`;
  const B = id => S.boxes.find(x => x.id === id);
  $('vnAdd') && ($('vnAdd').onclick = () => vpPostDlg([], true));
  el.querySelectorAll('[data-vo]').forEach(x => x.onclick = () => vpOpen(x.dataset.vo));
  el.querySelectorAll('[data-vnok]').forEach(x => x.onclick = () => vpAllOk([B(x.dataset.vnok)]));
  el.querySelectorAll('[data-vnchk]').forEach(x => x.onclick = () => vpCheckDlg(B(x.dataset.vnchk)));
  el.querySelectorAll('[data-vnm]').forEach(x => x.onclick = () => { const r = x.getBoundingClientRect(); vpBoxMenu(B(x.dataset.vnm), r.right - 230, r.bottom + 2); });
  el.querySelectorAll('[data-vnall]').forEach(x => x.onclick = async () => { const g = groups[+x.dataset.vnall]; if (await ask(`Alle ${g.boxes.length} Boxen von „${g.why}“ als vollständig markieren? Nur machen, wenn wirklich nichts verbraucht wurde.`)) vpAllOk(g.boxes); });
  el.querySelectorAll('[data-vnu]').forEach(x => x.onclick = () => { vpTab = 'verbrauch'; vVp(); });
}
