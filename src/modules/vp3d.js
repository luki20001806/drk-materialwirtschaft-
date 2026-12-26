/* ================= Verpflegung: Beladung 3D (Rollwagen, Gewicht, Höhe, Schwerpunkt) ================= */
const VP_H = { flach: 120, mittel: 170, hoch: 320 };
const VP_EMPTY = { 'halb|flach': 0.6, 'halb|mittel': 0.8, 'halb|hoch': 1.3, 'ganz|flach': 1.2, 'ganz|mittel': 1.6, 'ganz|hoch': 2.6 };
const VP_DENS = { braun: 0.25, orange: 0.15, grau: 0.1, blau: 0.3, hblau: 0.4, gruen: 0.35, lila: 0.12, tuerkis: 0.1, rot: 0.2 };   // kg je Liter Rauminhalt, grob
const vpCart = () => ({ own: 8, cap: 250, base: 150, maxH: 1600, ...(settings.vpCart || {}) });
const egbOf = b => typeof EGB_BOX !== 'undefined' ? EGB_BOX.find(x => x.k.toLowerCase() === b.nr.trim().toLowerCase()) : null;
function vpDim(b) {
  const e = egbOf(b), f = b.bf || e?.f || 'ganz', h = b.bh || e?.h || 'mittel', mm = VP_H[h] || Number(h) || 170;
  const vol = (f === 'halb' ? 0.4 * 0.3 : 0.6 * 0.4) * mm;   // Liter
  const est = (VP_EMPTY[f + '|' + (VP_H[h] ? h : 'mittel')] || 1.5) + vol * (VP_DENS[b.col] ?? 0.2) * 0.8;
  const kg = b.kg !== '' && !isNaN(Number(String(b.kg).replace(',', '.'))) ? Number(String(b.kg).replace(',', '.')) : null;
  return { f, h, mm, w: f === 'halb' ? 300 : 600, d: 400, kg: kg ?? Math.round(est * 10) / 10, est: kg == null };
}
const kgF = (n, est) => `${est ? '≈ ' : ''}${(Math.round(n * 10) / 10).toLocaleString('de-DE')} kg`;
/* Ebenen eines Standorts: von unten nach oben */
function vpStack(ort) {
  const L = vpBoxes().filter(b => b.frn.trim() === ort);
  if (L.length && L.every(b => b.lv !== '' && b.lv != null)) {
    const g = {}; L.forEach(b => (g[b.lv] = g[b.lv] || []).push(b));
    return Object.keys(g).map(Number).sort((a, b) => a - b).map(k => g[k].sort((a, b) => a.nr.localeCompare(b.nr, 'de', { numeric: true })));
  }
  const used = new Set(), lv = [];
  const w = typeof EGB_WAGEN !== 'undefined' ? EGB_WAGEN.find(x => x.ort === ort) : null;
  (w?.l || []).forEach(row => { const r = row.map(k => L.find(b => b.nr.trim().toLowerCase() === k.toLowerCase())).filter(Boolean); r.forEach(b => used.add(b.id)); if (r.length) lv.push(r); });
  L.filter(b => !used.has(b.id)).sort((a, b) => vpDim(b).kg - vpDim(a).kg).forEach(b => {
    const last = lv.at(-1); if (vpDim(b).f === 'halb' && last && last.length === 1 && vpDim(last[0]).f === 'halb' && !w) last.push(b); else lv.push([b]);
  });
  return lv;
}
function vpSaveStack(ort, lv) {
  lv.filter(r => r.length).forEach((r, i) => r.forEach(b => { if (b.lv !== i || b.frn.trim() !== ort) { b.lv = i; b.frn = ort; put('boxes', b, 0); } }));
}
function vpStats(lv) {
  const c = vpCart(); let y = c.base, kg = c.own, mom = c.own * c.base / 2; const warn = [], rows = [];
  lv.forEach((r, i) => {
    const D = r.map(vpDim), h = Math.max(...D.map(d => d.mm)), k = D.reduce((s, d) => s + d.kg, 0), est = D.some(d => d.est);
    const area = D.reduce((s, d) => s + (d.f === 'halb' ? 1 : 2), 0);
    rows.push({ i, y, h, kg: k, est, r, area }); mom += k * (y + h / 2); kg += k; y += h;
    if (area > 2) warn.push(['r', `Ebene ${i + 1} ist zu voll: Auf eine Ebene passen eine ganze oder zwei halbe Boxen.`]);
  });
  rows.forEach((x, i) => { const up = rows[i + 1]; if (up && up.kg > x.kg + 2) warn.push(['y', `Ebene ${i + 2} ist schwerer als Ebene ${i + 1}. Schwere Boxen gehören nach unten.`]); });
  rows.forEach(x => { if (x.area === 1 && x !== rows.at(-1)) warn.push(['y', `Ebene ${x.i + 1}: eine halbe Box allein trägt die Ebene darüber schlecht. Zweite halbe Box daneben oder ganz nach oben.`]); });
  const cog = kg ? mom / kg : 0;
  if (y > c.maxH) warn.push(['y', `Gesamthöhe ${(y / 10).toFixed(0)} cm: über ${c.maxH / 10} cm schlechte Sicht beim Schieben und Kippgefahr.`]);
  if (kg > c.cap) warn.push(['r', `${Math.round(kg)} kg: mehr als die Tragkraft des Rollwagens (${c.cap} kg).`]);
  if (y > 0 && cog > y * 0.55) warn.push(['y', `Schwerpunkt liegt hoch (${(cog / 10).toFixed(0)} cm). Schwere Boxen nach unten.`]);
  return { H: y, kg, cog, rows, warn, est: rows.some(r => r.est) };
}
/* ---------- 3D (reines CSS, keine Bibliothek) ---------- */
function cub(w, h, d, x, y, z, cls, inner = {}, attr = '', sty = '') {
  const f = (fw, fh, t, c, html = '') => `<div class="f3 ${c}" style="width:${fw}px;height:${fh}px;margin:${-fh / 2}px 0 0 ${-fw / 2}px;transform:${t}">${html}</div>`;
  return `<div class="c3 ${cls}" ${attr} style="transform:translate3d(${x}px,${-y}px,${z}px);${sty}">
    ${f(w, h, `translateZ(${d / 2}px)`, 'fr', inner.fr)}${f(w, h, `rotateY(180deg) translateZ(${d / 2}px)`, 'bk', inner.bk)}
    ${f(d, h, `rotateY(90deg) translateZ(${w / 2}px)`, 'rt', inner.rt)}${f(d, h, `rotateY(-90deg) translateZ(${w / 2}px)`, 'lt', inner.lt)}
    ${f(w, d, `rotateX(90deg) translateZ(${h / 2}px)`, 'tp')}${f(w, d, `rotateX(-90deg) translateZ(${h / 2}px)`, 'bt')}</div>`;
}
const V3 = { ang: -32, tilt: -18, ort: '', sel: '' };
function vp3dScene(lv, st, k) {
  const c = vpCart(); let html = '';
  const plate = 24, wh = c.base - plate;
  html += cub(620 * k, plate * k, 420 * k, 0, (wh + plate / 2) * k, 0, 'cart');
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => html += cub(50 * k, wh * k, 50 * k, sx * 255 * k, wh / 2 * k, sz * 160 * k, 'wheel'));
  st.rows.forEach(row => {
    let x0 = -300;
    row.r.forEach(b => {
      const D = vpDim(b), cx = D.f === 'halb' ? x0 + 150 : 0; if (D.f === 'halb') x0 += 300;
      const lab = `<div class="lab3"><b>${esc(b.nr)}</b><span>${esc(b.title)}</span></div>`;
      html += cub(D.w * k - 2, D.mm * k - 1, D.d * k - 2, cx * k, (row.y + D.mm / 2) * k, 0, 'box3' + (V3.sel === b.id ? ' sel' : '') + (b.post ? ' post' : ''), { fr: lab, bk: lab, rt: lab.replace('<span>', '<span hidden>'), lt: lab.replace('<span>', '<span hidden>') }, `data-b3="${esc(b.id)}"`, `--c:${rgb(boxCol(b))}`);
    });
  });
  return html;
}
function vp3dInto(el) {
  const W = vpOrte().filter(g => g.o !== 'Ohne Standort'), ed = can('vp');
  if (!W.length) { el.innerHTML = '<div class="card pad vempty"><h3 style="margin-top:0">Noch keine Boxen</h3><p style="margin-bottom:0">Leg zuerst Boxen an, zum Beispiel unter Wissen → Konzept EGB.</p></div>'; return; }
  if (!W.some(g => g.o === V3.ort)) V3.ort = W[0].o;
  const draw = () => {
    const g = W.find(x => x.o === V3.ort) || W[0], lv = vpStack(g.o), st = vpStats(lv), c = vpCart();
    const ph = matchMedia('(max-width:700px)').matches, sw = Math.max(280, (el.clientWidth || 800) - (ph ? 26 : 420)), k = Math.min(0.42, ((ph ? 420 : 520) - 120) / Math.max(st.H + 150, 900), sw * 0.42 / 620), sel = S.boxes.find(b => b.id === V3.sel && b.vp);
    const all = W.map(x => ({ x, s: vpStats(vpStack(x.o)) }));
    el.innerHTML = `<div class="v3grid">
      <section class="card v3card"><div class="v3top"><div class="filters v3w" style="margin:0">${W.map(x => `<button class="chip ${x === g ? 'on' : ''}" data-w3="${esc(x.o)}">${esc(x.n || x.o)}</button>`).join('')}</div></div>
        <div class="v3scene" id="v3s"><div class="v3root" id="v3r" style="transform:rotateX(${V3.tilt}deg) rotateY(${V3.ang}deg)">${vp3dScene(lv, st, k)}
          <div class="v3floor" style="width:${900 * k}px;height:${700 * k}px;margin:${-350 * k}px 0 0 ${-450 * k}px"></div></div>
          <div class="v3rule"><b>${(st.H / 10).toFixed(0)} cm</b><span>Höhe</span></div><div class="v3kg ${st.kg > c.cap ? 'bad' : ''}"><b>${kgF(st.kg, st.est)}</b><span>Gesamtgewicht</span></div>
          <div class="v3ctl"><button class="s" data-rot="-30" aria-label="nach links drehen">⟲</button><button class="s" data-rot="0">Vorne</button><button class="s" data-rot="30" aria-label="nach rechts drehen">⟳</button></div>
          <span class="hint v3tip">Ziehen zum Drehen · Box antippen zum Auswählen</span></div>
        <div class="v3facts"><div><b>${lv.flat().length}</b><span>Boxen</span></div><div><b>${lv.length}</b><span>Ebenen</span></div><div><b>${kgF(st.kg, st.est)}</b><span>von ${c.cap} kg Tragkraft</span></div><div><b>${(st.cog / 10).toFixed(0)} cm</b><span>Schwerpunkt</span></div></div>
        ${st.warn.length ? `<div class="v3warn">${st.warn.map(([l, t]) => `<div class="${l}">${ampDot(l)}<span>${esc(t)}</span></div>`).join('')}</div>` : '<div class="v3warn"><div class="g">' + ampDot('g') + '<span>Gut beladen: schwer unten, Höhe und Gewicht im Rahmen.</span></div></div>'}
      </section>
      <aside class="v3side">
        ${sel ? (() => { const D = vpDim(sel); return `<div class="card pad v3sel" style="--c:${rgb(boxCol(sel))}"><div class="row" style="margin:0 0 8px"><b style="flex:1">Box ${esc(sel.nr)} · ${esc(sel.title)}</b><button class="s" id="v3x" aria-label="Auswahl aufheben">×</button></div>
          <div class="hint" style="margin-bottom:8px">${D.f === 'halb' ? 'Halbe' : 'Ganze'} Eurobox, ${D.mm} mm hoch · ${kgF(D.kg, D.est)}${D.est ? ' geschätzt' : ' gewogen'}</div>
          ${ed ? `<div class="g3 v3f"><div><label for="v3F">Größe</label><select id="v3F"><option value="ganz" ${D.f === 'ganz' ? 'selected' : ''}>ganz 600×400</option><option value="halb" ${D.f === 'halb' ? 'selected' : ''}>halb 400×300</option></select></div>
            <div><label for="v3H">Höhe</label><select id="v3H">${Object.entries(VP_H).map(([n, mm]) => `<option value="${n}" ${D.h === n ? 'selected' : ''}>${n} ${mm} mm</option>`).join('')}</select></div>
            <div><label for="v3K">Gewogen (kg)</label><input type="text" inputmode="decimal" id="v3K" value="${esc(sel.kg)}" placeholder="${String(D.kg).replace('.', ',')}"></div></div>
            <div class="row" style="margin-top:8px"><button data-mv="1">Ebene höher</button><button data-mv="-1">Ebene tiefer</button><button id="v3own">Eigene Ebene</button><button id="v3open">Box öffnen</button></div>
            <label for="v3to" style="margin-top:8px">Auf anderen Rollwagen / Standort</label><select id="v3to"><option value="">… auswählen</option>${W.filter(x => x !== g).map(x => `<option value="${esc(x.o)}">${esc(x.n || x.o)}</option>`).join('')}</select>` : ''}</div>`; })() : ''}
        <div class="card pad"><div class="row" style="margin:0 0 8px"><h3 style="margin:0;flex:1">Ebenen</h3>${ed ? '<button class="s" id="v3sort" title="Schwere Ebenen nach unten">Schwer nach unten</button>' : ''}</div>
          <p class="hint" style="margin-top:0">${ed ? 'Box ziehen und auf einer Ebene ablegen, oder antippen und unten auswählen. Oben ist oben.' : 'Oben ist oben.'}</p>
          ${ed ? '<div class="v3lv drop new" data-lv="new">+ neue Ebene ganz oben</div>' : ''}
          ${[...st.rows].reverse().map(x => `<div class="v3lv drop" data-lv="${x.i}"><div class="v3lh"><b>Ebene ${x.i + 1}</b><span class="hint">${x.h} mm · ${kgF(x.kg, x.est)}</span></div><div class="v3chips">${x.r.map(b => { const D = vpDim(b); return `<button class="v3chip ${V3.sel === b.id ? 'on' : ''}" ${ed ? 'draggable="true"' : ''} data-c3b="${esc(b.id)}" style="--c:${rgb(boxCol(b))}"><b>${esc(b.nr)}</b> ${esc(b.title)}<small>${D.f} · ${D.h} · ${kgF(D.kg, D.est)}</small></button>`; }).join('')}</div></div>`).join('')}
        </div>
        <div class="card"><div class="pad" style="padding-bottom:4px"><h3 style="margin:0">Alle Rollwagen</h3></div>${all.map(({ x, s }) => `<div class="li click v3all ${x === g ? 'on' : ''}" data-w3="${esc(x.o)}"><div class="t"><b>${esc(x.n || x.o)}</b><small>${vpStack(x.o).flat().length} Boxen · ${(s.H / 10).toFixed(0)} cm · ${kgF(s.kg, s.est)}</small></div>${ampDot(s.warn.some(w => w[0] === 'r') ? 'r' : s.warn.length ? 'y' : 'g')}</div>`).join('')}
          <p class="hint pad" style="margin:0">Gewichte mit ≈ sind aus Größe und Inhalt geschätzt. Einmal wiegen und eintragen macht es genau. Rollwagen: ${c.base} mm Unterbau, ${c.own} kg, ${c.cap} kg Tragkraft${ed ? ' · <a href="#" id="v3cart">ändern</a>' : ''}.</p></div>
      </aside></div>`;
    bind(g, lv);
  };
  const move = (id, toLv, ort) => {   // toLv: Index, 'new' oder 'own'
    const g = W.find(x => x.o === (ort || V3.ort)), b = S.boxes.find(x => x.id === id); if (!b || !g) return;
    const srcOrt = b.frn.trim(), src = vpStack(srcOrt).map(r => r.filter(x => x.id !== id)).filter(r => r.length);
    if (srcOrt !== g.o) vpSaveStack(srcOrt, src);
    const lv = srcOrt === g.o ? src : vpStack(g.o);
    if (toLv === 'new' || toLv == null) lv.push([b]);
    else if (toLv === 'own') { const i = vpStack(g.o).findIndex(r => r.some(x => x.id === id)); lv.splice(Math.max(0, i) + 1, 0, [b]); }
    else { const i = Math.max(0, Math.min(lv.length, Number(toLv))); if (lv[i]) lv[i].push(b); else lv.push([b]); }
    vpSaveStack(g.o, lv); V3.sel = id; if (ort) V3.ort = ort; draw();
  };
  const bind = (g, lv) => {
    el.querySelectorAll('[data-w3]').forEach(x => x.onclick = () => { V3.ort = x.dataset.w3; V3.sel = ''; draw(); });
    el.querySelectorAll('[data-rot]').forEach(x => x.onclick = () => { const v = Number(x.dataset.rot); V3.ang = v ? V3.ang + v : -32; V3.tilt = -18; $('v3r').style.transform = `rotateX(${V3.tilt}deg) rotateY(${V3.ang}deg)`; });
    const sc = $('v3s'); let dn = null;
    sc.onpointerdown = e => { if (e.target.closest('.v3ctl')) return; dn = { x: e.clientX, y: e.clientY, a: V3.ang, t: V3.tilt, mv: false }; sc.setPointerCapture?.(e.pointerId); };
    sc.onpointermove = e => { if (!dn) return; const dx = e.clientX - dn.x, dy = e.clientY - dn.y; if (Math.abs(dx) + Math.abs(dy) > 5) dn.mv = true; if (!dn.mv) return; V3.ang = dn.a + dx * 0.5; V3.tilt = Math.max(-60, Math.min(0, dn.t - dy * 0.3)); $('v3r').style.transform = `rotateX(${V3.tilt}deg) rotateY(${V3.ang}deg)`; };
    sc.onpointerup = e => { const was = dn; dn = null; if (was && !was.mv) { const t = document.elementFromPoint(e.clientX, e.clientY)?.closest('[data-b3]'); V3.sel = t ? (V3.sel === t.dataset.b3 ? '' : t.dataset.b3) : ''; draw(); } };
    el.querySelectorAll('[data-c3b]').forEach(x => {
      x.onclick = () => { V3.sel = V3.sel === x.dataset.c3b ? '' : x.dataset.c3b; draw(); };
      x.ondragstart = e => { e.dataTransfer.setData('text/plain', x.dataset.c3b); e.dataTransfer.effectAllowed = 'move'; };
    });
    el.querySelectorAll('.drop').forEach(z => { z.ondragover = e => { e.preventDefault(); z.classList.add('over'); }; z.ondragleave = () => z.classList.remove('over'); z.ondrop = e => { e.preventDefault(); const id = e.dataTransfer.getData('text/plain'); if (id) move(id, z.dataset.lv); }; });
    el.querySelectorAll('.v3w [data-w3]').forEach(z => { z.ondragover = e => e.preventDefault(); z.ondrop = e => { e.preventDefault(); const id = e.dataTransfer.getData('text/plain'); if (id) { move(id, 'new', z.dataset.w3); toast('Box auf ' + z.textContent + ' gestellt.'); } }; });
    $('v3x') && ($('v3x').onclick = () => { V3.sel = ''; draw(); });
    const sel = S.boxes.find(b => b.id === V3.sel);
    if (sel && $('v3F')) {
      $('v3F').onchange = e => { sel.bf = e.target.value; put('boxes', sel, 0); setTimeout(draw, 0); };
      $('v3H').onchange = e => { sel.bh = e.target.value; put('boxes', sel, 0); setTimeout(draw, 0); };
      $('v3K').onchange = e => { const v = e.target.value.replace(/[^\d,.]/g, ''); if (v === sel.kg) return; sel.kg = v; put('boxes', sel, 0); setTimeout(draw, 0); };
      el.querySelectorAll('[data-mv]').forEach(x => x.onclick = () => {
        const L = vpStack(g.o), i = L.findIndex(r => r.some(b => b.id === sel.id)), j = i + Number(x.dataset.mv); if (j < 0 || j >= L.length) { toast(j < 0 ? 'Schon ganz unten.' : 'Schon ganz oben.'); return; }
        [L[i], L[j]] = [L[j], L[i]]; vpSaveStack(g.o, L); draw();
      });
      $('v3own').onclick = () => move(sel.id, 'own');
      $('v3open').onclick = () => vpOpen(sel.id);
      $('v3to').onchange = e => { if (e.target.value) { move(sel.id, 'new', e.target.value); toast('Box umgestellt. Ihr Standort ist jetzt dieser Rollwagen.'); } };
    }
    $('v3sort') && ($('v3sort').onclick = () => { const L = vpStack(g.o).sort((a, b) => b.reduce((s, x) => s + vpDim(x).kg, 0) - a.reduce((s, x) => s + vpDim(x).kg, 0)); vpSaveStack(g.o, L); toast('Sortiert: schwere Ebenen unten.'); draw(); });
    $('v3cart') && ($('v3cart').onclick = e => { e.preventDefault(); vpCartDlg(draw); });
  };
  draw();
}
function vpCartDlg(after) {
  const d = $('dlg'), c = vpCart(); d.onclose = null;
  $('dlgIn').innerHTML = `<div class="hd"><h3>Rollwagen</h3><button class="s" id="ctX">Schließen</button></div><div class="bd"><p class="hint" style="margin-top:0">Gilt für alle Rollwagen. Werte stehen meist auf dem Typenschild.</p>
    <div class="g2"><div><label for="ctB">Höhe Unterbau (mm)</label><input type="text" inputmode="numeric" id="ctB" value="${c.base}"></div><div><label for="ctO">Eigengewicht (kg)</label><input type="text" inputmode="numeric" id="ctO" value="${c.own}"></div>
    <div><label for="ctC">Tragkraft (kg)</label><input type="text" inputmode="numeric" id="ctC" value="${c.cap}"></div><div><label for="ctM">Warnen ab Höhe (mm)</label><input type="text" inputmode="numeric" id="ctM" value="${c.maxH}"></div></div></div>
    <div class="ft"><span class="sp"></span><button class="p" id="ctOk">Speichern</button></div>`;
  $('ctX').onclick = () => d.close();
  $('ctOk').onclick = () => { const n = id => Math.max(0, Number($(id).value.replace(/\D/g, '')) || 0); settings.vpCart = { base: n('ctB'), own: n('ctO'), cap: n('ctC') || 250, maxH: n('ctM') || 1600 }; saveSettings(); d.close(); after(); };
  d.showModal();
}
