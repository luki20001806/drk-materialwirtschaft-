/* ================= Verpflegung: Einsatz-Stützhilfe (Ablauf, Essen nach Wetter, Bezugsquellen) ================= */
const VP_SRC_DEF = [
  { id: 'mock', typ: 'metzger', n: 'Metzgerei Mock', ort: 'Bad Urach', tel: '', vl: 24, auf: '', note: 'Würstchen, Leberkäse, Gulaschsuppe, Frikadellen' },
  { id: 'beck', typ: 'baecker', n: 'Bäckerei Beckabeck', ort: 'Römerstein', tel: '', vl: 24, auf: '', note: 'Brötchen, belegte Brötchen, Brezeln' },
  { id: 'veit', typ: 'baecker', n: 'Bäckerhaus Veit (Backstube)', ort: 'Bempflingen', tel: '', vl: 24, auf: '', note: 'große Mengen Backwaren' },
  { id: 'keim', typ: 'baecker', n: 'Bäckerei Keim (Backstube)', ort: 'Mittelstadt', tel: '', vl: 24, auf: '', note: 'große Mengen Backwaren' },
  { id: 'gross', typ: 'gross', n: 'Großmarkt Metro / Selgros', ort: '', tel: '', vl: 24, auf: '', note: 'Großpackungen, Getränke, Eintopf in Dosen' },
  { id: 'rewe', typ: 'super', n: 'Rewe', ort: '', tel: '', vl: 0, auf: 'bis 22 Uhr, freitags bis 23 Uhr', note: 'kurzfristig: Obst, Brot, Aufschnitt' },
  { id: 'lidl', typ: 'super', n: 'Lidl', ort: '', tel: '', vl: 0, auf: 'bis 22 Uhr', note: 'kurzfristig' },
  { id: 'aldi', typ: 'super', n: 'Aldi', ort: '', tel: '', vl: 0, auf: 'bis 20 Uhr', note: 'kurzfristig' },
  { id: 'getr', typ: 'getraenke', n: 'Getränkehandel', ort: '', tel: '', vl: 0, auf: '', note: 'Wasser, Durstlöscher in Kisten' }];
const VP_TYP = { metzger: 'Metzger', baecker: 'Bäcker', gross: 'Großmarkt', super: 'Supermarkt', getraenke: 'Getränke', sonst: 'Sonstiges' };
const vpSrc = () => Array.isArray(settings.vpSrc) && settings.vpSrc.length ? settings.vpSrc : VP_SRC_DEF;
/* Essen: je Mahlzeit und Wetter, Mengen je Person */
const VP_MEALS = {
  Frühstück: { all: [['Brötchen mit Butter, Marmelade, Wurst, Käse', [['Brötchen', 2, 'Stück', 'baecker'], ['Aufschnitt Wurst und Käse', 60, 'g', 'metzger'], ['Butter, Marmelade', 1, 'Portion', 'super']]]],
    kalt: [['Dazu heißer Tee und Kaffee, Brühe', []]], hitze: [['Dazu Obst und Wasser statt Kaffee', [['Obst (Äpfel, Bananen)', 1, 'Stück', 'super']]]] },
  Mittag: {
    frost: [['Gulaschsuppe mit Brötchen', [['Gulaschsuppe', 0.5, 'l', 'metzger'], ['Brötchen', 1, 'Stück', 'baecker']]], ['Linsen- oder Erbseneintopf mit Würstchen', [['Eintopf', 0.5, 'l', 'gross'], ['Wiener Würstchen', 1, 'Paar', 'metzger']]]],
    kalt: [['Gulaschsuppe mit Brötchen', [['Gulaschsuppe', 0.5, 'l', 'metzger'], ['Brötchen', 1, 'Stück', 'baecker']]], ['Würstchen mit Brötchen und Senf', [['Wiener Würstchen', 2, 'Paar', 'metzger'], ['Brötchen', 1, 'Stück', 'baecker'], ['Senf', 1, 'Portion', 'super']]]],
    mild: [['Leberkäsbrötchen', [['Leberkäse', 150, 'g', 'metzger'], ['Brötchen', 1.5, 'Stück', 'baecker']]], ['Chili con Carne mit Brot', [['Chili con Carne', 0.4, 'l', 'metzger'], ['Brot', 1, 'Scheibe', 'baecker']]]],
    warm: [['Belegte Brötchen und Nudelsalat', [['Belegte Brötchen', 2, 'Stück', 'baecker'], ['Nudelsalat', 200, 'g', 'metzger']]], ['Frikadellen mit Kartoffelsalat', [['Frikadellen', 2, 'Stück', 'metzger'], ['Kartoffelsalat (ohne Mayonnaise)', 250, 'g', 'metzger']]]],
    hitze: [['Belegte Brötchen, Obst, Gemüsesticks', [['Belegte Brötchen', 2, 'Stück', 'baecker'], ['Obst', 1, 'Stück', 'super'], ['Gurken, Paprika, Möhren', 100, 'g', 'super']]], ['Wraps und Melone', [['Wraps', 2, 'Stück', 'gross'], ['Wassermelone', 250, 'g', 'super']]]] },
  Nacht: { all: [['Heiße Brühe und Kekse', [['Brühe (Rezeptkarte)', 0.25, 'l', 'gross'], ['Kekse', 3, 'Stück', 'super']]]], hitze: [['Obst und Müsliriegel', [['Obst', 1, 'Stück', 'super'], ['Müsliriegel', 1, 'Stück', 'super']]]] }};
VP_MEALS.Abend = VP_MEALS.Mittag;
function vpMealOpts(m, tk) { const M = VP_MEALS[m], sp = M[tk] || M[tk === 'frost' ? 'kalt' : tk === 'hitze' ? 'warm' : tk] || M.mild || []; return M.all && !(m === 'Nacht' && tk === 'hitze') ? [...M.all, ...sp] : [...sp, ...(M.all || [])]; }
const vhm = t => `${String(Math.floor(((t % 24) + 24) % 24)).padStart(2, '0')}:${String(Math.round((t % 1) * 60)).padStart(2, '0')}`;
const vdayOf = (d, t) => { const x = pd(d); x.setDate(x.getDate() + Math.floor(t / 24)); return x; };
function vpTimeline(o, R) {
  const [hh, mm] = (o.t || '10:00').split(':').map(Number), s = hh + (mm || 0) / 60, e = s + R.H, out = [];
  const at = (t, k, h, txt, extra = {}) => out.push({ t, k, h, txt, ...extra });
  at(s, 'start', 'Alarmierung: Rollwagen laden', `Laut Einsatz-Planer ${R.wagons.map(w => w.n).join(', ')}. Dazu Getränke und Thermobehälter aus der Garage. Wagen im Fahrzeug mit Gurt sichern. Ziel: in 20 Minuten abfahrbereit.${R.tk === 'kalt' || R.tk === 'frost' ? ' Wasserkocher anwerfen, Thermobehälter mit heißem Wasser vorwärmen.' : ''}`, { go: 'plan' });
  at(s + 0.5, 'start', 'Ausgabestelle aufbauen', `Tisch, Ausgabe getrennt von Müll. ${R.tk === 'hitze' || R.tk === 'warm' ? 'Im Schatten aufbauen.' : 'Windgeschützt und möglichst unter Dach.'} Hände waschen oder desinfizieren, Handschuhe an. Heißgetränke ansetzen (Rezeptkarten liegen in den Boxen). Nur Trinkwasser, je Stromkreis nur ein Heizgerät, Kabeltrommel ganz abrollen. Ein Wasserkocher schafft ca. 20 l pro Stunde.`);
  at(s + 0.75, 'info', 'Lage melden', 'Kurz an die Einsatzleitung: Verpflegung steht, wie viele Personen, wo die Ausgabe ist.');
  for (let t = s + 2; t < e - 0.5; t += 2) at(t, 'loop', 'Runde machen', 'Getränke nachfüllen, Thermobehälter prüfen (heiß halten), Müll leeren, Bestand im Blick: was geht zur Neige?');
  for (let t = s + 4.5; t < e - 0.5; t += 4) at(t, 'loop', 'Kaffee frisch ansetzen', 'Kaffee steht seit etwa 4 Stunden: Reste weggießen, Thermobehälter ausspülen, frisch ansetzen.');
  const meals = []; for (let day = 0; day * 24 < e; day++) [[7.5, 'Frühstück'], [12.5, 'Mittag'], [18.5, 'Abend'], [2, 'Nacht']].forEach(([t0, n]) => { const t = t0 + day * 24; if (t > s + 1.5 && t < e - 0.25 && (n !== 'Nacht' || R.H >= 8)) meals.push([t, n]); });
  meals.forEach(([t, n]) => {
    const opts = vpMealOpts(n, R.tk), typ = opts[0]?.[1]?.[0]?.[3], src = vpSrc().filter(x => x.typ === typ), vl = src.length ? Math.min(...src.map(x => Number(x.vl) || 0)) : 0;
    if (n !== 'Nacht') {
      const order = t - Math.max(vl, 2);
      if (order < s) at(s + 0.25, 'meal', `${n}: sofort klären`, `Bis ${vhm(t)} Uhr reicht die Zeit nicht für eine Bestellung mit Vorlauf. Kurzfristig: Supermarkt oder Großmarkt selbst holen, sonst harte Reserve (Menükisten Kalt/Warm).`, { meal: n, mt: t });
      else at(order, 'call', `${n} bestellen`, `Für ${R.P} Personen um ${vhm(t)} Uhr. Vorschlag unten bei „Essen“. Anrufen: ${src.map(x => x.n).join(', ') || 'Bezugsquelle'}.`, { meal: n, mt: t, typ });
      at(t - 0.5, 'meal', `${n} annehmen und ausgeben`, 'Warmes über 65 °C halten, Kaltes kühl. Was länger als 2 Stunden offen steht, wegwerfen. Allergene: Schild an die Ausgabe.', { meal: n, mt: t });
    } else at(t, 'meal', 'Nachtversorgung', 'Heiße Brühe oder Tee, Kekse. Licht an der Ausgabe, auf Ablösung achten.', { meal: n, mt: t });
  });
  if (R.H >= 6) for (let t = s + 6; t < e - 1; t += 6) at(t, 'info', 'Ablösung Verpflegungstrupp', 'Nach etwa 6 Stunden ablösen lassen. Übergabe: Bestand, offene Bestellungen, nächste Mahlzeit.');
  if (R.H >= 12) at(s + 10, 'call', 'Nachschub organisieren', 'Reserve im Lager holen lassen. Getränke beim Getränkehandel oder Großmarkt nachbestellen.');
  at(e - 0.5, 'end', 'Abbau', 'Reste entsorgen, Thermobehälter spülen, Boxen schließen.');
  at(e, 'end', 'Zurück: Boxen auf die Kontrollliste', 'In der App: Einsatz → „Diese Boxen sind jetzt im Einsatz“ oder Lager → Nach Einsatz. Dann jede Box prüfen, Fehlendes kommt auf die Einkaufsliste.', { go: 'nach' });
  return { list: out.sort((a, b) => a.t - b.t), meals };
}
const VP_RULES = [['Hygiene', 'Vor der Ausgabe Hände waschen oder desinfizieren, Handschuhe tragen, lange Haare zusammenbinden. Wer Durchfall, Erbrechen oder offene Wunden an den Händen hat, gibt kein Essen aus.'],
  ['Heiß und kalt', 'Warmes Essen über 65 °C halten, Kaltes unter 7 °C. Nichts länger als 2 Stunden ungekühlt stehen lassen. Im Zweifel wegwerfen.'],
  ['Ausgabe', 'Eine Person gibt aus, eine kümmert sich um Nachschub und Müll. Nichts mit bloßen Händen anfassen, Zange oder Kelle nutzen.'],
  ['Allergene', 'Ein Schild an die Ausgabe: was drin ist (z. B. Gluten, Milch, Ei, Nüsse, Schwein). Bei Nachfragen lieber nachsehen als raten.'],
  ['Getränke', 'Bei Hitze alle 30 bis 60 Minuten aktiv Wasser anbieten, bei Kälte heiße Getränke. Einsatzkräfte vergessen das Trinken.'],
  ['Wenn etwas fehlt', 'Nicht improvisieren, sondern Einsatzleitung oder Verpflegungsführer fragen. Bezugsquellen stehen unten mit Telefonnummer.']];
function vpHilfeInto(el) {
  const o = vppGet(); if (!o.d) o.d = today();
  const done = (() => { try { return JSON.parse(localStorage.getItem('kv_vphelp') || '{}'); } catch (_) { return {}; } })();
  const key = `${o.d}|${o.t}|${o.p}|${o.h}`;
  const draw = () => {
    const w = o.wx === 'auto' ? wxWindow(o.d, o.t, o.h) : null, R = vppCalc(o, w), T = vpTimeline(o, R), ed = can('vp');
    const now = new Date(), [hh, mm] = (o.t || '10:00').split(':').map(Number), base = pd(o.d); base.setHours(hh, mm || 0, 0, 0);
    const nowT = (now - base) / 36e5 + hh + (mm || 0) / 60, dn = done[key] || {};
    const next = T.list.find((x, i) => !dn[i] && x.t >= nowT - 0.5);
    const when = t => `${Math.floor(t / 24) ? vdayOf(o.d, t).toLocaleDateString('de-DE', { weekday: 'short' }) + ' ' : ''}${vhm(t)}`;
    el.innerHTML = `<div class="card pad vhh"><div><span class="hint">Einsatz aus „Einsatz planen“</span><h3 style="margin:2px 0">${esc(o.why || 'Einsatz')} · ${R.P} Personen · ${fmt(o.d)} ab ${esc(o.t)} Uhr · ${R.H} Std.</h3>
        <span>${w ? `${Math.round(w.min)} bis ${Math.round(w.max)} °C, ${wxText(w.code)}` : WXK[R.tk][0]} · ${R.st.map(x => ({ 'Stufe 1': 'EGB 1', 'Stufe 2': 'EGB 2', 'Stufe 3': 'Kalt/Warm' })[x]).join(' + ')}</span></div>
        <button id="vhEdit">Eckdaten ändern</button></div>
      ${!next && T.list.length && nowT > T.list.at(-1).t ? `<div class="card vnext done"><span class="hint">Einsatz vorbei</span><h3>Alles abgearbeitet oder Zeit abgelaufen</h3><p>Für einen neuen Einsatz oben „Eckdaten ändern“.</p></div>` : ''}
      ${next ? `<div class="card vnext"><span class="hint">${nowT >= T.list[0].t && nowT <= R.H + hh + 1 ? 'Als Nächstes' : 'Erster Schritt'} · ${when(next.t)} Uhr</span><h3>${esc(next.h)}</h3><p>${esc(next.txt)}</p></div>` : ''}
      <div class="vhgrid"><section class="card"><div class="pad" style="padding-bottom:6px"><h3 style="margin:0">Ablauf</h3><span class="hint">Abhaken, was erledigt ist. Wird auf diesem Gerät gemerkt.</span></div>
        ${T.list.map((x, i) => `<label class="vstep ${x.k} ${dn[i] ? 'done' : ''} ${x === next ? 'now' : ''}"><input type="checkbox" class="chk" data-st="${i}" ${dn[i] ? 'checked' : ''}><span class="vtm">${when(x.t)}</span><span class="vtx"><b>${esc(x.h)}</b><small>${esc(x.txt)}</small>${x.go ? `<a href="#" data-go2="${x.go}">${x.go === 'plan' ? 'Zum Einsatz-Planer' : 'Zur Kontrollliste'}</a>` : ''}</span></label>`).join('')}</section>
      <aside class="vhside">
        <div class="card pad"><h3 style="margin-top:0">Essen</h3>${T.meals.filter(m => m[1] !== 'Nacht').length ? '' : '<p class="hint" style="margin:0 0 8px">Im Zeitraum keine Mahlzeit. Snacks und Getränke aus dem Modul reichen.</p>'}
          ${T.meals.map(([t, n]) => { const op = vpMealOpts(n, R.tk); return `<div class="vmeal"><div class="row" style="margin:0"><b style="flex:1">${n} · ${when(t)} Uhr</b></div>${op.map(([title, items], j) => `<div class="vopt ${j ? '' : 'best'}"><b>${j ? 'oder' : 'Vorschlag'}: ${esc(title)}</b>${items.length ? `<ul>${items.map(([it, q, u, typ]) => { const tot = q * R.P; return `<li>${esc(it)}: <b>${u === 'g' && tot >= 1000 ? (Math.ceil(tot / 100) / 10).toLocaleString('de-DE') + ' kg' : (Math.ceil(tot * 10) / 10).toLocaleString('de-DE') + ' ' + u}</b> <span class="hint">· ${VP_TYP[typ]}</span></li>`; }).join('')}</ul>` : ''}</div>`).join('')}</div>`; }).join('')}
          <p class="hint" style="margin-bottom:0">Vorschläge passen zum Wetter (${WXK[R.tk][0].split(' (')[0]}). Mengen für ${R.P} Personen, aufgerundet. Harte Reserve: Menükisten auf Kalt/Warm 1.</p></div>
        <div class="card"><div class="pad" style="padding-bottom:4px;display:flex;gap:8px;align-items:center"><h3 style="margin:0;flex:1">Wo anrufen</h3>${ed ? '<button class="s" id="vhSrc">Bearbeiten</button>' : ''}</div>
          ${vpSrc().map(x => `<div class="li vsrc"><div class="t" style="white-space:normal"><b>${esc(x.n)}${x.ort ? ' · ' + esc(x.ort) : ''}</b><small>${esc(VP_TYP[x.typ] || '')}${Number(x.vl) ? ` · Vorlauf ${x.vl} Std.` : ''}${x.auf ? ' · ' + esc(x.auf) : ''}${x.note ? ' · ' + esc(x.note) : ''}</small></div>${x.tel ? `<a class="btn s p" href="tel:${esc(x.tel.replace(/[^\d+]/g, ''))}">${esc(x.tel)}</a>` : '<span class="hint">keine Nummer</span>'}</div>`).join('')}</div>
        <div class="card pad"><h3 style="margin-top:0">Für neue Helfer</h3>${VP_RULES.map(([h, t]) => `<details class="vrule"><summary>${esc(h)}</summary><p>${esc(t)}</p></details>`).join('')}</div>
      </aside></div>
      <p class="hint">Die Stützhilfe arbeitet mit festen Regeln aus eurem Konzept, dem Wetter und der Uhrzeit. Sie ersetzt nicht die Absprache mit der Einsatzleitung.</p>`;
    $('vhEdit').onclick = () => { vpTab = 'plan'; vVp(); };
    el.querySelectorAll('[data-go2]').forEach(a => a.onclick = e => { e.preventDefault(); vpTab = a.dataset.go2; vVp(); });
    el.querySelectorAll('[data-st]').forEach(c => c.onchange = () => { const m = done[key] = done[key] || {}; if (c.checked) m[c.dataset.st] = 1; else delete m[c.dataset.st]; try { localStorage.setItem('kv_vphelp', JSON.stringify({ [key]: m })); } catch (_) {} draw(); });
    $('vhSrc') && ($('vhSrc').onclick = () => vpSrcDlg(draw));
  };
  draw();
  if (o.wx === 'auto' && !WX) wxGet().then(() => { if (vpTab === 'hilfe' && document.body.contains(el)) draw(); });
}
function vpSrcDlg(after) {
  const d = $('dlg'); d.onclose = null; const L = vpSrc().map(x => ({ ...x }));
  const row = (x, i) => `<div class="vsrow"><div class="g3"><div><label>Name</label><input type="text" data-s="${i}|n" value="${esc(x.n)}"></div><div><label>Ort</label><input type="text" data-s="${i}|ort" value="${esc(x.ort)}"></div><div><label>Telefon</label><input type="tel" data-s="${i}|tel" value="${esc(x.tel)}" placeholder="07125 …"></div></div>
    <div class="g3"><div><label>Art</label><select data-s="${i}|typ">${Object.entries(VP_TYP).map(([k, t]) => `<option value="${k}" ${x.typ === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div><div><label>Vorlauf (Std.)</label><input type="text" inputmode="numeric" data-s="${i}|vl" value="${esc(x.vl)}"></div><div><label>Öffnungszeiten</label><input type="text" data-s="${i}|auf" value="${esc(x.auf)}"></div></div>
    <div class="row" style="margin:0"><input type="text" data-s="${i}|note" value="${esc(x.note)}" placeholder="Was gibt es dort?" style="flex:1"><button class="s d" data-sdel="${i}">Entfernen</button></div></div>`;
  const draw = () => {
    $('dlgIn').innerHTML = `<div class="hd"><h3>Bezugsquellen</h3><button class="s" id="sqX">Schließen</button></div><div class="bd"><p class="hint" style="margin-top:0">Telefonnummer eintragen, dann kann man am Handy direkt anrufen. Der Vorlauf bestimmt, wann die Stützhilfe ans Bestellen erinnert. Die 24 Std. stammen aus eurem Konzept, bitte mit den Betrieben abklären.</p>${L.map(row).join('')}<button id="sqAdd">+ Bezugsquelle</button></div>
      <div class="ft"><span class="sp"></span><button id="sqNo">Abbrechen</button><button class="p" id="sqOk">Speichern</button></div>`;
    $('sqX').onclick = $('sqNo').onclick = () => d.close();
    d.querySelectorAll('[data-s]').forEach(x => x.oninput = x.onchange = () => { const [i, k] = x.dataset.s.split('|'); L[+i][k] = x.value; });
    d.querySelectorAll('[data-sdel]').forEach(x => x.onclick = () => { L.splice(+x.dataset.sdel, 1); draw(); });
    $('sqAdd').onclick = () => { L.push({ id: uid(), typ: 'sonst', n: '', ort: '', tel: '', vl: 0, auf: '', note: '' }); draw(); };
    $('sqOk').onclick = () => { settings.vpSrc = L.filter(x => x.n.trim()).map(x => ({ ...x, vl: Number(String(x.vl).replace(/\D/g, '')) || 0 })); saveSettings(); d.close(); toast('Bezugsquellen gespeichert.'); after(); };
  };
  draw(); d.showModal();
}
