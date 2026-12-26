async function rolesInto(el) {
  if (!el) return;
  const A = window.APPAUTH, ok = can('users') && !simRole;
  let list = []; try { list = await A.listMembers(); } catch (_) {}
  if (!document.body.contains(el)) return;
  const pend = list.filter(x => x.role === 'neu'), act = list.filter(x => x.role !== 'neu');
  const roleSel = (x, withNew) => `<select data-urole="${esc(x.user_id)}" ${ok && x.user_id !== me.id ? '' : 'disabled'} aria-label="Rolle">${(withNew ? [['neu', 'Nicht freigeschaltet'], ...UROLES] : UROLES).map(([k, t]) => `<option value="${k}" ${x.role === k ? 'selected' : ''}>${t}</option>`).join('')}</select>`;
  const row = x => `<div class="urow"><b>${esc(x.name || x.email)}</b><span class="hint">${esc(x.email || '')}</span><span class="sp"></span>${roleSel(x, x.role === 'neu')}
      ${ok && x.user_id !== me.id ? `<button class="s" data-upw="${esc(x.user_id)}">Passwort</button>` : ''}
      <button class="s" data-urm="${esc(x.user_id)}" ${ok && x.user_id !== me.id ? '' : 'disabled'} aria-label="Entfernen">×</button></div>`;
  el.innerHTML = `<h3>Benutzer & Rollen</h3>
    <p class="hint">Neue Helferinnen und Helfer registrieren sich selbst mit E-Mail und Passwort über die Anmeldeseite der App. Danach erscheinen sie hier unter „Warten auf Freischaltung“ und können erst etwas sehen, wenn ihr ihnen eine Rolle gebt. Die Rechte werden auf dem Server geprüft: „Nur lesen“ kann nichts ändern.</p>
    <div class="row" style="margin-bottom:10px"><span>Angemeldet als <b>${esc(A.member?.name || A.user?.email || '')}</b> · Rolle: <b>${esc(roleName(myRole()))}</b></span><span class="sp"></span>
      <button class="s" id="uName">Namen ändern</button><button class="s" id="uPw">Mein Passwort ändern</button><button class="s" id="uOut">Abmelden</button></div>
    <div class="row" style="margin:-2px 0 12px"><label for="uIdle" style="margin:0">Auf diesem Gerät automatisch abmelden</label><select id="uIdle" style="width:auto">${[[0, 'nie'], [15, 'nach 15 Min. ohne Bedienung'], [30, 'nach 30 Min. ohne Bedienung'], [60, 'nach 1 Std. ohne Bedienung']].map(([m, t]) => `<option value="${m}" ${A.idleMin?.() === m ? 'selected' : ''}>${t}</option>`).join('')}</select><span class="hint">Für gemeinsam genutzte Geräte wie den Laptop in der Wache. Das Lagebild am Fernseher bleibt angemeldet.</span></div>
    ${pend.length ? `<h4 style="margin:14px 0 6px">Warten auf Freischaltung (${pend.length})</h4><div class="ulist">${pend.map(row).join('')}</div>` : ''}
    <h4 style="margin:14px 0 6px">Freigeschaltet (${act.length})</h4><div class="ulist">${act.map(row).join('') || '<div class="hint">Noch niemand.</div>'}</div>
    <div class="row" style="margin:14px 0 10px"><label for="simSel" style="margin:0">Ansicht testen als</label><select id="simSel" style="width:auto"><option value="">– aus –</option>${UROLES.map(([k, t]) => `<option value="${k}" ${simRole === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
    <details><summary><b>Rechte je Rolle anpassen</b></summary><p class="hint">Steuert, was die App je Rolle anzeigt und freigibt. Auf dem Server gilt zusätzlich: „Nur lesen“ und nicht Freigeschaltete können nie etwas ändern.</p><div class="scroll"><table class="rmx"><thead><tr><th></th>${UROLES.map(([, t]) => `<th>${t}</th>`).join('')}</tr></thead><tbody>
      ${PERMS.map(([k, t]) => `<tr><td>${t}</td>${UROLES.map(([r]) => `<td><input type="checkbox" class="chk" data-rp="${r}|${k}" ${permsOf(r).includes(k) ? 'checked' : ''} ${r === 'admin' || !ok ? 'disabled' : ''} aria-label="${esc(roleName(r))}: ${t}"></td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <button class="s" id="rpReset" ${ok ? '' : 'disabled'}>Standard wiederherstellen</button></details>`
    + (ok ? `<details id="histBox"><summary><b>Änderungsverlauf und Gelöschtes wiederherstellen</b></summary><div id="histIn" class="hint">Wird geladen …</div></details>` : '');
  $('simSel').onchange = e => { simRole = e.target.value; try { simRole ? sessionStorage.setItem('kv_simRole', simRole) : sessionStorage.removeItem('kv_simRole'); } catch (_) {} toast(simRole ? `Testansicht: ${roleName(simRole)}` : 'Testansicht beendet'); render(); };
  $('uOut').onclick = () => A.signOut();
  $('uIdle').onchange = e => { A.setIdleMin?.(Number(e.target.value)); toast(Number(e.target.value) ? 'Automatische Abmeldung für dieses Gerät eingeschaltet.' : 'Automatische Abmeldung aus.'); };
  $('uName').onclick = async () => { const n = prompt('Dein Name, wie ihn die anderen sehen:', A.member?.name || ''); if (n && n.trim().length > 60) { toast('Bitte höchstens 60 Zeichen.'); return; } if (n && n.trim()) { try { await A.setMyName(n.trim()); toast('Name gespeichert.'); rolesInto(el); } catch (_) { toast('Speichern fehlgeschlagen.'); } } };
  $('uPw').onclick = () => myPw();
  A.onMembers = () => { if (document.body.contains(el)) rolesInto(el); };
  if (!ok) return;
  el.querySelectorAll('[data-urole]').forEach(x => x.onchange = async () => { try { await A.setRole(x.dataset.urole, x.value); toast(x.value === 'neu' ? 'Zugang gesperrt.' : 'Rolle gespeichert.'); } catch (e) { toast(/mindestens einen Admin/.test(e.message || '') ? 'Es muss immer mindestens einen Admin geben.' : 'Nur Admins dürfen Rollen vergeben.'); } rolesInto(el); });
  el.querySelectorAll('[data-upw]').forEach(x => x.onclick = async () => { const p = list.find(y => y.user_id === x.dataset.upw), who = p?.name || p?.email || 'die Person';
    const pw = prompt(`Neues Passwort für ${who} (mindestens 8 Zeichen). Teile es der Person mit, sie kann es danach selbst ändern.`, '');
    if (pw == null) return; if (pw.length < 8) { toast('Mindestens 8 Zeichen.'); return; }
    try { await A.setPassword(x.dataset.upw, pw); toast(`Passwort für ${who} gesetzt.`); } catch (e) { toast(/function|schema cache/i.test(e.message || '') ? 'Server noch nicht eingerichtet (SQL-Skript fehlt).' : 'Passwort konnte nicht gesetzt werden.'); } });
  el.querySelectorAll('[data-urm]').forEach(x => x.onclick = async () => { const p = list.find(y => y.user_id === x.dataset.urm);
    if (!await ask(`${p?.name || p?.email || 'Person'} entfernen? Die Person kann sich dann nicht mehr anmelden, bis sie wieder freigeschaltet wird.`)) return;
    try { await A.setRole(x.dataset.urm, 'neu'); toast('Zugang gesperrt.'); } catch (e) { toast(/mindestens einen Admin/.test(e.message || '') ? 'Es muss immer mindestens einen Admin geben.' : 'Nur Admins dürfen Personen entfernen.'); } rolesInto(el); });
  el.querySelectorAll('[data-rp]').forEach(x => x.onchange = () => { const [r, k] = x.dataset.rp.split('|'), P = settings.rolePerms || (settings.rolePerms = {}), cur = new Set(permsOf(r)); x.checked ? cur.add(k) : cur.delete(k); P[r] = [...cur]; saveSettings(); });
  $('rpReset').onclick = () => { settings.rolePerms = {}; saveSettings(); rolesInto(el); };
  $('histBox').ontoggle = e => { if (e.target.open) histInto($('histIn'), list); };
}

const HCOL = { boxes: 'Kiste/Box', items: 'Material/Gerät', vehicles: 'Fahrzeug', protocols: 'Prüfprotokoll', templates: 'Vorlage', reports: 'Mängelmeldung', retired: 'Ausgemustert', recipes: 'Rezept', missions: 'Einsatz', settings: 'Einstellungen' };
let histDel = true;
async function histInto(el, people) {
  const who = id => { const p = (people || []).find(x => x.user_id === id); return p ? (p.name || p.email) : 'unbekannt'; };
  const label = r => { const d = r.data || {}; return [d.nr, d.name || d.title || d.t || d.place].filter(Boolean).join(' · ') || r.id; };
  let rows;
  try { rows = await APPAUTH.history(histDel); }
  catch (e) { el.innerHTML = '<p>Der Verlauf ist noch nicht eingerichtet. Dafür muss einmal das Skript <b>schema_sicherheit.sql</b> in Supabase ausgeführt werden (SQL Editor).</p>'; return; }
  el.innerHTML = `<p>Die App merkt sich jede Änderung und jedes Löschen 60 Tage lang. Nur Admins sehen diese Liste.</p>
    <div class="row" style="margin:6px 0"><label class="row" style="gap:6px;margin:0"><input type="checkbox" id="histOnly" ${histDel ? 'checked' : ''}> nur Gelöschtes</label></div>
    <div class="ulist">${rows.map(r => `<div class="urow"><b>${esc(HCOL[r.col] || r.col)}: ${esc(label(r))}</b><span class="hint">${r.op === 'delete' ? 'gelöscht' : 'geändert'} am ${esc(new Date(r.at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }))} von ${esc(who(r.by))}</span><span class="sp"></span><button class="s" data-hres="${r.hid}">${r.op === 'delete' ? 'Wiederherstellen' : 'Diesen Stand zurückholen'}</button></div>`).join('') || '<div class="hint">Keine Einträge.</div>'}</div>`;
  $('histOnly').onchange = e => { histDel = e.target.checked; histInto(el, people); };
  el.querySelectorAll('[data-hres]').forEach(b => b.onclick = async () => {
    const r = rows.find(x => String(x.hid) === b.dataset.hres);
    if (!await ask(`${HCOL[r.col] || r.col} „${label(r)}“ auf den Stand vom ${new Date(r.at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })} zurücksetzen?`)) return;
    try { await APPAUTH.restore(r.hid); toast('Wiederhergestellt. Die Anzeige aktualisiert sich gleich.'); histInto(el, people); } catch (e) { toast('Wiederherstellen fehlgeschlagen.'); }
  });
}

async function myPw() {
  const pw = prompt('Dein neues Passwort (mindestens 8 Zeichen):', ''); if (pw == null) return;
  if (pw.length < 8) { toast('Mindestens 8 Zeichen.'); return; }
  try { await APPAUTH.changeMyPassword(pw); toast('Passwort geändert.'); } catch (e) { toast(/different|same/i.test(e.message || '') ? 'Das ist dein bisheriges Passwort.' : 'Passwort konnte nicht geändert werden.'); }
}
