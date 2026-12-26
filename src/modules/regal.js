/* ================= Lagerregal: Terminal und Funk-Tags (schema_regal.sql, Gerätecode unter /regal) ================= */
const rgDevs = () => S.regal.filter(r => r.art === 'geraet'), rgTags = () => S.regal.filter(r => r.art === 'tag');
const rgTag = b => S.regal.find(r => r.art === 'tag' && r.box === b.id), rgOut = b => rgTag(b)?.in === false;
const rgOn = d => d.seen && Date.now() - Date.parse(d.seen) < 12 * 6e4;
const rgTime = s => { const d = new Date(s); return isNaN(d) ? '' : (d.toDateString() === new Date().toDateString() ? '' : d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' }) + ' ') + d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }); };
const rgPill = b => { const t = rgTag(b); return !t ? '' : t.in === false ? `<span class="vps rgo">draußen seit ${rgTime(t.since)}</span>` : t.in === true ? '<span class="vps rgi">im Regal</span>' : ''; };
const rgLink = b => (str(settings.appUrl).trim() || location.origin + location.pathname).replace(/#.*$/, '') + '#k-' + b.id;
let rgAll = innerWidth > 800;              // Liste aller Tags aufgeklappt? Auf dem Handy erst auf Wunsch
async function rgAssign(tag, boxId) {
  const isOld = r => r.art === 'tag' && r.box === boxId && r.tag !== tag;
  for (const r of S.regal.filter(isOld)) await del('regal', r.id);
  if (S.regal.some(isOld)) return false;                  // Rolle darf nicht löschen: nie zwei Tags an einer Box
  const ts = new Date().toISOString(); upsert('regal', { id: 't-' + tag, art: 'tag', tag, box: boxId, cal: ts, in: null, since: ts }, 0); return true;
}
function rgInto(el) {
  const ed = can('vp'), adm = window.APPAUTH?.role === 'admin', D = rgDevs(), boxes = vpBoxes(), out = boxes.filter(rgOut), no = boxes.filter(b => !rgTag(b));
  const neu = [...new Map(D.flatMap(d => d.neu || []).filter(n => !rgTags().some(t => t.tag === n.tag)).map(n => [n.tag, n])).values()];
  const weak = boxes.filter(b => { const v = Number(rgTag(b)?.bat); return v && v < 2.6; }), opt = `<option value="">Box wählen …</option>${[...no, ...boxes.filter(rgTag)].map(b => `<option value="${esc(b.id)}">${esc(b.nr)} · ${esc(b.title)}${rgTag(b) ? ' (Tag ersetzen)' : ''}</option>`).join('')}`;
  el.innerHTML = `${D.length ? '' : `<div class="card pad vempty" style="margin-bottom:16px"><h3 style="margin-top:0">Noch kein Regal-Terminal angemeldet</h3><p>Das Terminal hängt am Lagerregal und empfängt die Funk-Tags in den Boxen. Verlässt eine Box das Regal, steht sie hier als „draußen“ und nach der Wartezeit automatisch unter „Nach Einsatz“.</p>${adm ? '' : '<p class="hint" style="margin-bottom:0">Anlegen kann es nur ein Admin.</p>'}</div>`}
    <div class="rgg"><div><section class="card" style="margin-bottom:16px"><div class="pad" style="padding-bottom:4px"><h3 style="margin:0">Draußen (${out.length})</h3></div>${out.sort((a, b) => rgTag(a).since < rgTag(b).since ? 1 : -1).map(b => `<div class="li click" data-ro="${esc(b.id)}"><div class="t" style="white-space:normal"><b>${boxTag(b)}</b><small>seit ${rgTime(rgTag(b).since)} · ${rgTag(b).wer ? esc(rgTag(b).wer) + (rgTag(b).zweck ? ', ' + esc(rgTag(b).zweck) : '') : 'ohne Anmeldung mitgenommen'}${b.post ? ' · nach Einsatz prüfen' : ''}</small></div></div>`).join('') || `<p class="hint pad" style="margin:0">${rgTags().length ? 'Alle Boxen mit Tag stehen im Regal.' : 'Noch keiner Box ist ein Tag zugeordnet.'}</p>`}</section>
    ${D.map(d => `<div class="card pad rgd"><div><h3 style="margin:0">${ampDot(!rgOn(d) ? 'n' : d.ok === false ? 'r' : 'g')} ${esc(d.name)}</h3><span class="hint">${!d.seen ? 'wartet auf die erste Verbindung' : rgOn(d) ? (d.ok === false ? 'verbunden, Empfang gestört' : 'verbunden') : 'keine Verbindung seit ' + rgTime(d.seen) + '. Der Regalstatus kann veraltet sein.'}</span></div>
      <label class="inl">Als benutzt melden nach <select data-rk="${esc(d.id)}" ${ed ? '' : 'disabled'}>${[...new Set([5, 10, 20, 30, 60, Number(d.karenz) || 10])].sort((a, b) => a - b).map(n => `<option value="${n}" ${n === (Number(d.karenz) || 10) ? 'selected' : ''}>${n} min</option>`).join('')}</select></label>
      ${adm ? `<button class="s" data-rx="${esc(d.id)}">Entfernen</button>` : ''}</div>`).join('')}
    <div class="row" style="margin:0">${adm ? `<button class="${D.length ? '' : 'p'}" id="rgNew">Terminal anlegen</button>` : ''}<button id="rgQr" ${boxes.length ? '' : 'disabled'}>QR-Etiketten für alle Boxen drucken</button>${window.APPAUTH?.role && !['neu', 'lesen'].includes(APPAUTH.role) ? '<button id="rgPin">Meine PIN fürs Terminal</button>' : ''}<button id="rgLog">Verlauf</button></div></div>
      <section class="card"><div class="pad" style="padding-bottom:4px"><h3 style="margin:0">Funk-Tags</h3><p class="hint" style="margin:4px 0 0">${boxes.length - no.length} von ${boxes.length} Boxen haben einen Tag.${weak.length ? ` <b style="color:var(--redt)">Batterie wechseln: ${weak.map(b => esc(b.nr)).join(', ')}</b>` : ''}</p></div>
        ${neu.map(n => `<div class="li"><div class="t" style="white-space:normal"><b>Neuer Tag ${esc(n.tag)}</b><small>${n.mv ? 'wird gerade bewegt · ' : ''}Signal ${Math.round(n.db)} dBm</small></div>${ed ? `<select data-rn="${esc(n.tag)}" aria-label="Box für Tag ${esc(n.tag)}">${opt}</select>` : ''}</div>`).join('')}
        ${rgTags().length ? `<details class="rgt" ${rgAll ? 'open' : ''}><summary>Zugeordnete Tags (${rgTags().length})</summary>` : ''}${rgTags().map(t => ({ t, b: boxes.find(b => b.id === t.box) })).sort((a, b) => (a.b?.nr || '').localeCompare(b.b?.nr || '', 'de', { numeric: true })).map(({ t, b }) => `<div class="li"><div class="t"><b>${b ? esc(b.nr) + ' · ' + esc(b.title) : 'Box gelöscht'}</b><small>Tag ${esc(t.tag)}${t.bat ? ` · ${String(t.bat).replace('.', ',')} V` : ''}${t.in == null ? ' · wartet auf Einlernen' : ''}</small></div>${ed ? `${b ? `<button class="s" data-rc="${esc(t.id)}">Neu einlernen</button>` : ''}<button class="s" data-rd="${esc(t.id)}">Lösen</button>` : ''}</div>`).join('') || (neu.length ? '' : '<p class="hint pad" style="margin:0">Batterie in den Tag einlegen und kurz schütteln. Er erscheint dann hier und am Terminal.</p>')}${rgTags().length ? '</details>' : ''}</section></div>`;
  el.querySelector('.rgt')?.addEventListener('toggle', e => { rgAll = e.target.open; });
  { const on = document.querySelector('.vsub .on'), n = on?.parentElement; if (n) n.scrollLeft = on.offsetLeft - (n.clientWidth - on.offsetWidth) / 2; }   // Reiter am Handy ins Bild holen
  el.querySelectorAll('[data-ro]').forEach(x => x.onclick = () => vpOpen(x.dataset.ro));
  el.querySelectorAll('[data-rk]').forEach(x => x.onchange = () => { const d = S.regal.find(r => r.id === x.dataset.rk); d.karenz = Number(x.value); put('regal', d, 0); toast(`Boxen gelten nach ${d.karenz} Minuten draußen als benutzt.`); });
  el.querySelectorAll('[data-rn]').forEach(x => x.onchange = async () => { if (!x.value) return; const b = S.boxes.find(y => y.id === x.value); if (await rgAssign(x.dataset.rn, b.id)) toast(`Tag gehört jetzt zu Box ${b.nr}. Box 1 Minute am Platz stehen lassen.`); render(); });
  el.querySelectorAll('[data-rc]').forEach(x => x.onclick = () => { const t = S.regal.find(r => r.id === x.dataset.rc); Object.assign(t, { cal: new Date().toISOString(), in: null }); put('regal', t, 0); toast('Box 1 Minute am Platz stehen lassen, dann ist sie eingelernt.'); render(); });
  el.querySelectorAll('[data-rd]').forEach(x => x.onclick = async () => { if (await ask('Tag von der Box lösen? Er kann danach neu zugeordnet werden.')) { await del('regal', x.dataset.rd); render(); } });
  el.querySelectorAll('[data-rx]').forEach(x => x.onclick = async () => { if (!await ask('Terminal entfernen? Sein Schlüssel wird sofort ungültig. Die Zuordnung der Tags bleibt.')) return;
    const { error } = await APPAUTH.sb.rpc('regal_weg', { p_id: x.dataset.rx.slice(2) }); if (error) { toast('Entfernen fehlgeschlagen: ' + rgErr(error)); return; } S.regal = S.regal.filter(r => r.id !== x.dataset.rx); local(); render(); });
  $('rgQr').onclick = () => rgQrPdf(boxes);
  $('rgPin') && ($('rgPin').onclick = rgPinDlg); $('rgLog').onclick = rgLogDlg;
  $('rgNew') && ($('rgNew').onclick = rgNewDlg);
}
const rgErr = e => /PGRST20[25]|find the (function|table)/i.test((e.code || '') + e.message) ? 'Bitte zuerst schema_regal.sql in Supabase ausführen.' : e.message;
async function rgPinDlg() {
  const d = $('dlg'), adm = APPAUTH.role === 'admin'; d.onclose = null;
  const M = adm ? (await APPAUTH.sb.from('members').select('user_id,name').order('name')).data || [] : [];
  $('dlgIn').innerHTML = `<div class="hd"><h3>Meine PIN fürs Regal-Terminal</h3><button class="s" id="rpX">Schließen</button></div>
    <div class="bd"><p style="margin-top:0">Mit dieser PIN meldest du dich am Terminal an. So steht im Verlauf, wer welche Box mitgenommen oder geprüft hat.</p>
      <label for="rpA">PIN (4 bis 8 Ziffern)</label><input type="password" id="rpA" inputmode="numeric" maxlength="8" autocomplete="off"><label for="rpB">PIN wiederholen</label><input type="password" id="rpB" inputmode="numeric" maxlength="8" autocomplete="off">
      <p class="hint" id="rpE">Nimm nicht die PIN deiner Bankkarte oder deines Handys.</p>
      ${adm ? `<h3>PIN und NFC-Karte einer Person löschen</h3><div class="row"><select id="rpM"><option value="">Person wählen …</option>${M.map(m => `<option value="${esc(m.user_id)}">${esc(m.name)}</option>`).join('')}</select><button id="rpD">Löschen</button></div>` : ''}</div>
    <div class="ft"><span class="sp"></span><button class="p" id="rpOk">PIN speichern</button></div>`;
  $('rpX').onclick = () => d.close();
  const err = t => { $('rpE').textContent = t; $('rpE').style.color = 'var(--redt)'; };
  $('rpOk').onclick = async () => {
    const a = $('rpA').value; if (!/^\d{4,8}$/.test(a)) return err('Die PIN braucht 4 bis 8 Ziffern.'); if (a !== $('rpB').value) return err('Die beiden Eingaben sind verschieden.');
    const { error } = await APPAUTH.sb.rpc('regal_pin', { p_pin: a }); if (error) return err(rgErr(error)); d.close(); toast('PIN gespeichert. Sie gilt am Terminal in etwa einer Minute.');
  };
  $('rpD') && ($('rpD').onclick = async () => { const u = $('rpM').value; if (!u) return; const { error } = await APPAUTH.sb.rpc('regal_person_weg', { p_uid: u }); error ? err(rgErr(error)) : toast('PIN und Karte gelöscht.'); });
  d.showModal();
}
const RGWAS = { out: 'mitgenommen', in: 'wieder im Regal', check: 'geprüft', assign: 'Tag zugeordnet', claim: 'nachgetragen: mitgenommen' };
async function rgLogDlg() {
  const { data, error } = await APPAUTH.sb.from('regal_log').select('ts,wer,was,nr,txt').order('ts', { ascending: false }).limit(300); if (error) { toast(rgErr(error)); return; }
  const d = $('dlg'); d.onclose = null;
  $('dlgIn').innerHTML = `<div class="hd"><h3>Verlauf Lagerregal</h3><button class="s" id="rlX">Schließen</button></div><div class="bd"><input type="search" id="rlQ" placeholder="Nach Box oder Person suchen" aria-label="Suchen"><div id="rlL" style="margin-top:10px"></div></div>`;
  const show = () => { const q = $('rlQ').value.toLowerCase(); $('rlL').innerHTML = data.filter(l => (l.nr + ' ' + l.wer + ' ' + l.txt).toLowerCase().includes(q)).map(l => `<div class="li"><div class="t" style="white-space:normal"><b>Box ${esc(l.nr)} ${RGWAS[l.was] || esc(l.was)}</b><small>${rgTime(l.ts)}${l.wer ? ' · ' + esc(l.wer) : l.was === 'out' ? ' · ohne Anmeldung' : ''}${l.txt ? ' · ' + esc(l.txt) : l.was === 'check' ? ' · vollständig' : ''}</small></div></div>`).join('') || '<p class="hint">Keine Einträge.</p>'; };
  $('rlQ').oninput = show; $('rlX').onclick = () => d.close(); show(); d.showModal();
}
function rgNewDlg() {
  const d = $('dlg'); d.onclose = null;
  $('dlgIn').innerHTML = `<div class="hd"><h3>Regal-Terminal anlegen</h3><button class="s" id="rnX">Schließen</button></div>
    <div class="bd"><label for="rnN">Name</label><input type="text" id="rnN" value="Lagerregal" maxlength="60"><p class="hint">Danach wird die Datei <b>drk-regal.json</b> heruntergeladen. Sie enthält den Schlüssel des Terminals und gehört auf dessen Speicherkarte (siehe Bauanleitung). Nicht weitergeben. Geht sie verloren, einfach ein neues Terminal anlegen.</p>${rgDevs().length ? '<p><b>Es gibt schon ein Terminal.</b> Es darf immer nur eines laufen, sonst melden beide dieselben Boxen. Bitte das alte danach entfernen.</p>' : ''}</div>
    <div class="ft"><span class="sp"></span><button id="rnNo">Abbrechen</button><button class="p" id="rnOk">Anlegen und Datei laden</button></div>`;
  $('rnX').onclick = $('rnNo').onclick = () => d.close();
  $('rnOk').onclick = async () => {
    $('rnOk').disabled = true;
    const { data, error } = await APPAUTH.sb.rpc('regal_neu', { p_name: $('rnN').value });
    if (error) { $('rnOk').disabled = false; toast(rgErr(error)); return; }
    const C = window.APP_CONFIG, a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify({ url: C.supabaseUrl, key: C.supabaseKey, token: data.token }, null, 2)], { type: 'application/json' })); a.download = 'drk-regal.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    d.close(); toast('Terminal angelegt. Die Datei drk-regal.json liegt in deinen Downloads.');
  };
  d.showModal();
}
/* Etiketten 70 × 37 mm, 24 Stück auf A4 (z. B. Avery Zweckform 3474), mit QR-Code für Terminal und Handy */
function rgQrPdf(list) {
  if (!jsPDFok()) return; if (!window.qrcode) { toast('QR-Bibliothek lädt noch, bitte gleich nochmal.'); return; }
  const pdf = new jspdf.jsPDF({ unit: 'mm', format: 'a4' });
  list.forEach((b, n) => {
    const k = n % 24; if (n && !k) pdf.addPage(); const x = (k % 3) * 70, y = .5 + Math.floor(k / 3) * 37, m = qrMods(rgLink(b)), s = 27 / m.n;
    pdf.setFillColor(20, 20, 20); for (let r = 0; r < m.n; r++) for (let c = 0; c < m.n; c++) if (m.dark(r, c)) pdf.rect(x + 5 + c * s, y + 5 + r * s, s + .02, s + .02, 'F');
    pdf.setFillColor(...boxCol(b)); pdf.rect(x + 35, y + 5, 30, 2.5, 'F');
    pdf.setTextColor(29, 29, 31); pdf.setFont('helvetica', 'bold'); pdf.setFontSize(20); pdf.text(b.nr || '–', x + 35, y + 16);
    pdf.setFont('helvetica', 'normal'); pdf.setFontSize(9); pdf.text(pdf.splitTextToSize(b.title || '', 30).slice(0, 3), x + 35, y + 21);
  });
  emit('QR-Etiketten_Boxen.pdf', pdf.output('blob'));
}
