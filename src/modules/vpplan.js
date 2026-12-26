/* ================= Verpflegung: Ampel + Einsatz-Planer (Personen, Dauer, Wetter) ================= */
const AMP = { r: ['nicht einsatzbereit', 'var(--red)'], y: ['eingeschränkt', '#e0a000'], g: ['einsatzbereit', 'var(--ok)'], n: ['nicht angelegt', 'var(--mute)'] };
const vpEmpty = b => b.lines.some(l => l.i.trim() && l.n !== '' && Number(l.n) === 0);
function vpAmp(list) {
  if (!list.length) return 'n';
  if (list.some(b => b.post || vpEmpty(b) || b.lines.some(l => l.i.trim() && lineSt(l) === 'over'))) return 'r';
  return list.some(b => vpBoxSt(b).length) ? 'y' : 'g';
}
const ampDot = (a, big) => `<span class="vadot ${a}${big ? ' big' : ''}" title="${AMP[a][0]}"></span>`;
const vpWagBoxes = w => vpBoxes().filter(b => b.frn.trim() === w.ort);
function vpStufen() {
  const W = typeof EGB_WAGEN !== 'undefined' ? EGB_WAGEN : [];
  return [['Stufe 1', 'EGB 1'], ['Stufe 2', 'EGB 2'], ['Stufe 3', 'Kalt/Warm']].map(([st, n]) => { const L = W.filter(w => w.st === st).flatMap(vpWagBoxes); return { st, n, a: vpAmp(L), L }; });
}
/* ---------- Wetter (Open-Meteo, Bad Urach, ohne Schlüssel) ---------- */
const WX_POS = { lat: 48.4925, lon: 9.3986, name: 'Bad Urach' };
const wxText = c => c == null ? '' : c === 0 ? 'klar' : c <= 3 ? 'bewölkt' : c <= 48 ? 'Nebel' : c <= 57 ? 'Nieselregen' : c <= 67 ? 'Regen' : c <= 77 ? 'Schnee' : c <= 82 ? 'Regenschauer' : c <= 86 ? 'Schneeschauer' : 'Gewitter';
let WX = null, WXerr = '', WXload = null;
const wxFeel = (t, v) => t != null && v != null && t <= 10 && v > 4.8 ? 13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * t * v ** 0.16 : t;
const BS_CODE = { rain: 61, snow: 71, sleet: 66, hail: 96, thunderstorm: 95, fog: 45 };
function wxBrightSky() {   // Deutscher Wetterdienst über Bright Sky, ca. 10 Tage
  const d0 = today(), last = new Date(Date.now() + 11 * 864e5).toISOString().slice(0, 10);
  return fetch(`https://api.brightsky.dev/weather?lat=${WX_POS.lat}&lon=${WX_POS.lon}&date=${d0}&last_date=${last}&tz=Europe/Berlin`).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(j => {
    const W = j.weather || []; if (!W.length) throw 0;
    return { src: 'Deutscher Wetterdienst', time: W.map(x => x.timestamp.slice(0, 16)), temperature_2m: W.map(x => x.temperature), apparent_temperature: W.map(x => wxFeel(x.temperature, x.wind_speed)),
      precipitation_probability: W.map(x => x.precipitation_probability ?? (x.precipitation > 0.2 ? 70 : x.precipitation > 0 ? 40 : 0)), wind_speed_10m: W.map(x => x.wind_gust_speed ?? x.wind_speed),
      weather_code: W.map(x => BS_CODE[x.condition] ?? (x.icon === 'clear-day' || x.icon === 'clear-night' ? 0 : 3)) };
  });
}
function wxOpenMeteo() {   // Ersatzquelle, bis 16 Tage
  return fetch(`https://api.open-meteo.com/v1/forecast?latitude=${WX_POS.lat}&longitude=${WX_POS.lon}&hourly=temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m&forecast_days=16&timezone=Europe%2FBerlin`)
    .then(r => r.ok ? r.json() : Promise.reject(r.status)).then(j => { if (!j.hourly?.time) throw 0; return { src: 'Open-Meteo', ...j.hourly }; });
}
function wxGet() {
  if (WX && Date.now() - WX.t < 30 * 60e3) return Promise.resolve(WX);
  if (WXload) return WXload;
  WXload = wxBrightSky().catch(() => wxOpenMeteo()).then(h => { WX = { t: Date.now(), h }; WXerr = ''; return WX; })
    .catch(() => { WXerr = 'Wetter konnte nicht geladen werden (keine Verbindung?). Bitte Wetter von Hand wählen.'; return null; }).finally(() => WXload = null);
  return WXload;
}
function wxWindow(d, t, h) {
  if (!WX) return null; const H = WX.h, s = `${d}T${(t || '10:00').slice(0, 2)}:00`; let i = H.time.indexOf(s); if (i < 0) return null;
  const n = Math.max(1, Math.ceil(h)), idx = []; for (let k = i; k < Math.min(H.time.length, i + n); k++) idx.push(k);
  const v = k => idx.map(x => H[k][x]).filter(x => x != null);
  const tt = v('temperature_2m'), fa = v('apparent_temperature'), pp = v('precipitation_probability'), wc = v('weather_code'), ws = v('wind_speed_10m');
  return { min: Math.min(...tt), max: Math.max(...tt), feelMin: Math.min(...fa), feelMax: Math.max(...fa), rain: Math.max(0, ...pp), code: Math.max(...wc), wind: Math.max(0, ...ws), part: idx.length < n };
}
/* ---------- Rechenregeln (Richtwerte, im Konzept begründet, anpassbar) ---------- */
const VPP_DEF = { p: 50, d: '', t: '10:00', h: 4, wx: 'auto', meal: 'auto', bt: 'nein', why: '' };
const vppGet = () => {   // alter Einsatz in der Vergangenheit: auf heute, nächste volle Stunde setzen
  let o; try { o = { ...VPP_DEF, ...JSON.parse(localStorage.getItem('kv_vpplan') || '{}') }; } catch (_) { o = { ...VPP_DEF }; }
  if (!o.d || o.d < today()) { o.d = today(); o.t = String((new Date().getHours() + 1) % 24).padStart(2, '0') + ':00'; }
  return o;
};
const vppSet = o => { try { localStorage.setItem('kv_vpplan', JSON.stringify(o)); } catch (_) {} };
const WXK = { hitze: ['Hitze (über 28 °C)', 32], warm: ['Warm (20 bis 28 °C)', 24], mild: ['Mild (10 bis 20 °C)', 15], kalt: ['Kalt (0 bis 10 °C)', 5], frost: ['Frost (unter 0 °C)', -4] };
const tClass = T => T >= 28 ? 'hitze' : T >= 20 ? 'warm' : T >= 10 ? 'mild' : T >= 0 ? 'kalt' : 'frost';
function vppCalc(o, w) {
  const P = Math.max(1, Number(o.p) || 1), H = Math.max(0.5, Number(o.h) || 1);
  const T = o.wx === 'auto' ? (w ? (w.feelMax + w.feelMin) / 2 : 15) : WXK[o.wx][1], tk = o.wx === 'auto' ? tClass(T) : o.wx;
  const rate = { hitze: 0.5, warm: 0.35, mild: 0.25, kalt: 0.2, frost: 0.2 }[tk];          // Liter je Person und Stunde
  const hot = { hitze: 0.05, warm: 0.15, mild: 0.3, kalt: 0.55, frost: 0.7 }[tk];           // Anteil heiß
  const L = P * H * rate, lh = Math.max(P * 0.2, L * hot), lc = Math.max(0, L - lh);
  const [hh, mm] = (o.t || '10:00').split(':').map(Number), s = hh + (mm || 0) / 60, e = s + H;
  const covers = (a, b) => s < b && e > a || s < b + 24 && e > a + 24;
  const meals = [[11.5, 13.5, 'Mittag'], [17.5, 19.5, 'Abend'], [6.5, 8.5, 'Frühstück']].filter(([a, b]) => covers(a, b)).map(x => x[2]);
  const night = covers(22, 30) && H >= 3;
  const meal = o.meal === 'ja' || (o.meal === 'auto' && (H >= 6 || (H >= 3 && meals.length)));
  const st = ['Stufe 1']; if (P > 50) st.push('Stufe 2'); if (meal) st.push('Stufe 3');
  const wagons = (typeof EGB_WAGEN !== 'undefined' ? EGB_WAGEN : []).filter(w => st.includes(w.st) && w.ort !== 'Lager');
  if (meal && (night || P > 50 || H >= 12)) wagons.push(...EGB_WAGEN.filter(w => w.ort === 'Lager'));
  if (H >= 12) wagons.push(...EGB_WAGEN.filter(w => w.st === 'Nachschub'));
  if (o.bt === 'ja') wagons.push(...EGB_WAGEN.filter(w => w.st === 'optional'));
  const hints = [];
  // Richtwert aus dem Konzept: 2 Wasserkocher (V4.3) zusammen ≈ 40 l heißes Wasser pro Stunde, also 20 l in ca. 30 Minuten
  const std = lh / 40, kocher = 2;
  hints.push(`Heißes Wasser: ca. ${Math.ceil(lh)} l insgesamt. Die zwei Wasserkocher schaffen zusammen ca. 40 l pro Stunde (20 l in ca. 30 Minuten)${std > 1 ? `, für alles also gut ${Math.round(std * 2) / 2} Stunden` : ''}. Früh anfangen. Jeder Kocher an einem eigenen Stromkreis, nur Trinkwasser, Kabeltrommel ganz abrollen.`);
  if (H > 4) hints.push('Kaffee nach etwa 4 Stunden frisch ansetzen, Reste nicht stundenlang warmhalten.');
  if (P > 50) hints.push('Über 50 Personen: EGB 2 mitnehmen. Die Getränke aus der Garage reichen für 50, den Rest zukaufen (Getränkehandel, Großmarkt).');
  if (tk === 'hitze' || tk === 'warm') hints.push('Viel trinken lassen: Wasser früh kühl stellen, Ausgabe im Schatten, Durstlöscher bevorzugen.', 'Lebensmittel nicht in der Sonne stehen lassen. Wurst und Milchprodukte kühlen.');
  if (tk === 'kalt' || tk === 'frost') hints.push('Heißgetränke zuerst: Thermobehälter mit heißem Wasser vorwärmen, Zitronentee und Brühe anbieten.', 'Becher mit Deckel nutzen, damit Getränke warm bleiben.');
  if (tk === 'frost') hints.push('Getränke frostfrei transportieren und lagern. Wasserkocher und Kabeltrommel prüfen.');
  if (w && w.rain >= 50) hints.push(`Regen wahrscheinlich (${w.rain} %): Ausgabe unter Dach oder Pavillon planen, Pappbecher und Servietten trocken halten.`);
  if (w && w.wind >= 40) hints.push(`Wind bis ${Math.round(w.wind)} km/h: leichtes Material (Becher, Servietten, Tischdecke) sichern.`);
  if (meal) hints.push('Menükiste W4 wiegt ca. 27 kg: zu zweit heben, bleibt unten auf dem Wagen.');
  if (meal) hints.push(`Essen in der Regel beschaffen (Metzger, Bäcker, Großmarkt), Vorlauf einplanen${meals.length ? ': ' + meals.join(', ') : ''}. Die Menükisten sind die harte Reserve.`);
  if (night) hints.push('Einsatz geht in die Nacht: Leuchten und Kabeltrommel aus der Technikbox einplanen, nachts warme Getränke.');
  if (P > 100) hints.push(`Mehr als 100 Personen: Das Modul ist auf 100 ausgelegt. ${P - 100} Personen über Nachkauf oder Nachbar-Bereitschaft abdecken.`);
  if (o.bt === 'ja') hints.push('Betreuung: Hygienesets und Sofortbekleidung reichen für etwa 20 Betroffene. Größen vorher abfragen, wenn möglich.');
  if (H >= 12) hints.push('Langer Einsatz: Nachschub aus der Reserve im Lager einplanen und Ablösung für die Verpflegung organisieren.');
  return { P, H, T, tk, L, lh, lc, cups: Math.ceil(lh / 0.2), bottles: Math.ceil(lc / 0.5), thermo: Math.ceil(lh / 10), snacks: Math.ceil(P * Math.max(1, Math.round(H / 3))), kocher, meal, meals, night, st, wagons, hints };
}
/* ---------- Oberfläche ---------- */
function vpPlanInto(el) {
  const o = vppGet(); if (!o.d) o.d = today();
  const draw = () => {
    const w = o.wx === 'auto' ? wxWindow(o.d, o.t, o.h) : null, R = vppCalc(o, w), ed = can('vp');
    const ids = R.wagons.flatMap(vpWagBoxes).map(b => b.id), miss = R.wagons.filter(x => !vpWagBoxes(x).length);
    const chip = (k, v, t) => `<button type="button" class="chip ${String(o[k]) === String(v) ? 'on' : ''}" data-pk="${k}" data-pv="${v}">${t}</button>`;
    const amp = vpAmp(R.wagons.flatMap(vpWagBoxes));
    el.innerHTML = `<div class="vplan">
      <section class="card pad vpin"><h3 style="margin-top:0">Einsatz planen</h3>
        <label for="ppW">Einsatz / Dienst (optional)</label><input type="text" id="ppW" value="${esc(o.why)}" placeholder="z. B. Brandeinsatz Hengen">
        <label for="ppP" style="margin-top:10px">Personen zu versorgen</label>
        <div class="pnum"><button type="button" class="s" data-pm="-10">−10</button><input type="text" inputmode="numeric" id="ppP" value="${esc(o.p)}"><button type="button" class="s" data-pm="10">+10</button></div>
        <div class="filters" style="margin:6px 0 10px">${[20, 50, 80, 100, 150].map(n => chip('p', n, n)).join('')}</div>
        <div class="g2"><div><label for="ppD">Datum</label><input type="date" id="ppD" value="${esc(o.d)}"></div><div><label for="ppT">Beginn</label><input type="time" id="ppT" value="${esc(o.t)}" step="3600"></div></div>
        <label>Dauer</label><div class="filters" style="margin:0 0 10px">${[2, 4, 6, 8, 12, 24].map(n => chip('h', n, n + ' Std.')).join('')}</div>
        <label>Wetter</label><div class="filters" style="margin:0 0 6px">${chip('wx', 'auto', 'Vorhersage')}${Object.entries(WXK).map(([k, [t]]) => chip('wx', k, t.split(' (')[0])).join('')}</div>
        <div class="wxbox">${o.wx !== 'auto' ? `<span class="hint">Von Hand: ${WXK[o.wx][0]}</span>` : w ? `<b>${Math.round(w.min)} bis ${Math.round(w.max)} °C</b> · gefühlt ${Math.round(w.feelMin)} bis ${Math.round(w.feelMax)} °C · ${wxText(w.code)} · Regenrisiko ${w.rain} %${w.wind >= 30 ? ` · Wind ${Math.round(w.wind)} km/h` : ''}<br><span class="hint">Vorhersage ${WX_POS.name} für den Einsatzzeitraum${w.part ? ' (nur teilweise verfügbar)' : ''} · Quelle: ${esc(WX.h.src)}</span>` : `<span class="hint">${WXerr || (WX ? 'Für dieses Datum gibt es noch keine Vorhersage (etwa 10 Tage im Voraus). Bitte Wetter von Hand wählen.' : 'Wetter wird geladen …')}</span>`}</div>
        <label style="margin-top:10px">Warme Mahlzeit</label><div class="filters" style="margin:0">${chip('meal', 'auto', 'automatisch')}${chip('meal', 'ja', 'ja')}${chip('meal', 'nein', 'nein')}</div>
        <label style="margin-top:10px">Betreuung von Betroffenen (Hygieneartikel, Sofortbekleidung)</label><div class="filters" style="margin:0">${chip('bt', 'nein', 'nein')}${chip('bt', 'ja', 'ja, mitnehmen')}</div>
      </section>
      <section class="vpout">
        <div class="card vrec"><div class="vrh">${ampDot(amp, 1)}<div><span class="hint">Empfehlung für ${R.P} Personen · ${R.H} Std. · ${WXK[R.tk][0].split(' (')[0]}${o.wx === 'auto' && w ? ` (${Math.round(R.T)} °C gefühlt)` : ''}</span>
          <h3>${R.st.map(s => ({ 'Stufe 1': 'EGB 1', 'Stufe 2': 'EGB 2', 'Stufe 3': 'Kalt/Warm' })[s]).join(' + ')}</h3><span>${ids.length ? `${ids.length} Boxen auf ${R.wagons.length} ${R.wagons.length === 1 ? 'Rollwagen' : 'Rollwagen/Plätzen'}, ${AMP[amp][0]}` : 'Noch keine passenden Boxen angelegt.'}</span></div></div>
          <div class="vwl">${R.wagons.map(x => { const L = vpWagBoxes(x), a = vpAmp(L); return `<div class="vwr">${ampDot(a)}<div class="t"><b>${esc(x.n)}</b><small>${esc(x.ort)} · ${L.length ? `${L.length} ${L.length === 1 ? 'Box' : 'Boxen'} · ${AMP[a][0]}` : 'nicht angelegt'}</small>
            ${(() => { const bad = L.filter(b => vpBoxSt(b).some(y => y[0] !== 'due')), due = L.filter(b => !bad.includes(b) && vpBoxSt(b).length); return bad.map(b => `<small class="vwp" data-vo="${esc(b.id)}">${esc(b.nr)} ${esc(b.title)}: ${esc(vpBoxSt(b).filter(y => y[0] !== 'due').map(y => y[1]).join(', '))}</small>`).join('') + (due.length ? `<small>${due.length === 1 ? 'Eine Box' : due.length + ' Boxen'}: Kontrolle offen</small>` : ''); })()}</div></div>`; }).join('')}
            <div class="vwr">${ampDot('g')}<div class="t"><b>Garage</b><small>Getränke und ${Math.min(4, Math.max(2, R.thermo))} von 4 Thermobehältern</small></div></div></div>
          ${miss.length ? `<p class="hint" style="padding:0 16px">Noch nicht in der App: ${miss.map(x => esc(x.n)).join(', ')}. Unter „Konzept EGB“ mit einem Klick anlegen.</p>` : ''}
          ${ed || ids.length ? `<div class="row" style="padding:0 16px 16px">${ed && ids.length ? '<button class="p" id="ppGo">Diese Boxen sind jetzt im Einsatz</button>' : ''}<button id="ppPdf">Ladeliste als PDF</button></div>` : ''}</div>
        <div class="card pad"><h3 style="margin-top:0">Mengen (Richtwerte)</h3><div class="vqty">
          <div><b>${Math.ceil(R.lc)} l</b><span>Kaltgetränke · ${R.bottles} Flaschen à 0,5 l${R.bottles > 100 ? ` · ${R.bottles - 100} mehr als im Lager` : ''}</span></div>
          <div><b>${Math.ceil(R.lh)} l</b><span>Heißgetränke · ca. ${R.cups} Becher · ${R.thermo} ${R.thermo === 1 ? 'Thermobehälter' : 'Thermobehälter'} à 10 l${R.thermo > 4 ? ' (nur 4 da, nachfüllen)' : ''}</span></div>
          <div><b>${R.snacks}</b><span>Snack-Portionen (etwa eine je Person alle 3 Std.)</span></div>
          <div><b>${R.meal ? R.P * Math.max(1, R.meals.length || Math.floor(R.H / 6)) : 0}</b><span>warme Mahlzeiten${R.meal ? (R.meals.length ? ' · ' + R.meals.join(', ') : '') : ' · nicht nötig'}</span></div></div>
          <p class="hint" style="margin-bottom:0">Gerechnet mit ${{ hitze: 0.5, warm: 0.35, mild: 0.25, kalt: 0.2, frost: 0.2 }[R.tk].toLocaleString('de-DE')} l je Person und Stunde, davon ${Math.round({ hitze: 0.05, warm: 0.15, mild: 0.3, kalt: 0.55, frost: 0.7 }[R.tk] * 100)} % heiß. Mindestens ein Heißgetränk je Person.</p></div>
        ${R.hints.length ? `<div class="card pad"><h3 style="margin-top:0">Hinweise</h3><ul class="egbul">${R.hints.map(h => `<li>${esc(h)}</li>`).join('')}</ul></div>` : ''}
      </section></div>`;
    const save = () => { vppSet(o); draw(); };
    el.querySelectorAll('[data-pk]').forEach(x => x.onclick = () => { o[x.dataset.pk] = isNaN(+x.dataset.pv) ? x.dataset.pv : +x.dataset.pv; save(); });
    el.querySelectorAll('[data-pm]').forEach(x => x.onclick = () => { o.p = Math.max(1, (Number(o.p) || 0) + Number(x.dataset.pm)); save(); });
    $('ppP').onchange = e => { o.p = Math.max(1, Number(e.target.value.replace(/\D/g, '')) || 1); save(); };
    $('ppD').onchange = e => { o.d = e.target.value || today(); save(); };
    $('ppT').onchange = e => { o.t = e.target.value || '10:00'; save(); };
    $('ppW').onchange = e => { o.why = e.target.value.trim(); vppSet(o); };
    el.querySelectorAll('[data-vo]').forEach(x => x.onclick = () => vpOpen(x.dataset.vo));
    $('ppGo') && ($('ppGo').onclick = () => vpPostDlg(ids, true, o.why));
    $('ppPdf') && ($('ppPdf').onclick = () => vppPdf(o, R, w));
  };
  draw();
  if (o.wx === 'auto' && !WX) wxGet().then(() => { if (vpTab === 'plan' && document.body.contains(el)) draw(); });
}
function vppPdf(o, R, w) {
  if (!jsPDFok()) return;
  const rows = [], st = [];
  R.wagons.forEach(x => { const L = vpWagBoxes(x); if (!L.length) { rows.push([x.n, '–', 'nicht in der App angelegt', '']); st.push(''); return; }
    L.forEach(b => { const s = vpBoxSt(b); rows.push([x.n, b.nr, b.title, s.length ? s.map(y => y[1]).join(', ') : 'bereit']); st.push(s.some(y => y[0] === 'post' || y[0] === 'over') ? 'over' : s.length ? 'soon' : ''); }); });
  rows.push(['Garage', '–', `Getränke (${R.bottles} × 0,5 l) und ${Math.min(4, Math.max(2, R.thermo))} Thermobehälter`, '']); st.push('');
  const sub = `${o.why ? o.why + ' · ' : ''}${R.P} Personen · ${fmt(o.d)} ab ${o.t} Uhr · ${R.H} Std. · ${w ? `${Math.round(w.min)} bis ${Math.round(w.max)} °C, ${wxText(w.code)}` : WXK[R.tk][0]} · Heiß ${Math.ceil(R.lh)} l, kalt ${Math.ceil(R.lc)} l, ${R.snacks} Snacks`;
  vpTablePdf('Verpflegung: Ladeliste', sub, [['Rollwagen / Platz', 50], ['Box', 16], ['Inhalt', 66], ['Zustand', 50]], rows, st, `Ladeliste_Verpflegung_${o.d}.pdf`);
}
