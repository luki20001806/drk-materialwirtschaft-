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
    ${pend.length ? `<h4 style="margin:14px 0 6px">Warten auf Freischaltung (${pend.length})</h4><div class="ulist">${pend.map(row).join('')}</div>` : ''}
    <h4 style="margin:14px 0 6px">Freigeschaltet (${act.length})</h4><div class="ulist">${act.map(row).join('') || '<div class="hint">Noch niemand.</div>'}</div>
    <div class="row" style="margin:14px 0 10px"><label for="simSel" style="margin:0">Ansicht testen als</label><select id="simSel" style="width:auto"><option value="">– aus –</option>${UROLES.map(([k, t]) => `<option value="${k}" ${simRole === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
    <details><summary><b>Rechte je Rolle anpassen</b></summary><p class="hint">Steuert, was die App je Rolle anzeigt und freigibt. Auf dem Server gilt zusätzlich: „Nur lesen“ und nicht Freigeschaltete können nie etwas ändern.</p><div class="scroll"><table class="rmx"><thead><tr><th></th>${UROLES.map(([, t]) => `<th>${t}</th>`).join('')}</tr></thead><tbody>
      ${PERMS.map(([k, t]) => `<tr><td>${t}</td>${UROLES.map(([r]) => `<td><input type="checkbox" class="chk" data-rp="${r}|${k}" ${permsOf(r).includes(k) ? 'checked' : ''} ${r === 'admin' || !ok ? 'disabled' : ''} aria-label="${esc(roleName(r))}: ${t}"></td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <button class="s" id="rpReset" ${ok ? '' : 'disabled'}>Standard wiederherstellen</button></details>`;
  $('simSel').onchange = e => { simRole = e.target.value; try { simRole ? sessionStorage.setItem('kv_simRole', simRole) : sessionStorage.removeItem('kv_simRole'); } catch (_) {} toast(simRole ? `Testansicht: ${roleName(simRole)}` : 'Testansicht beendet'); render(); };
  $('uOut').onclick = () => A.signOut();
  $('uName').onclick = async () => { const n = prompt('Dein Name, wie ihn die anderen sehen:', A.member?.name || ''); if (n && n.trim()) { try { await A.setMyName(n.trim()); toast('Name gespeichert.'); rolesInto(el); } catch (_) { toast('Speichern fehlgeschlagen.'); } } };
  $('uPw').onclick = () => myPw();
  A.onMembers = () => { if (document.body.contains(el)) rolesInto(el); };
  if (!ok) return;
  el.querySelectorAll('[data-urole]').forEach(x => x.onchange = async () => { try { await A.setRole(x.dataset.urole, x.value); toast(x.value === 'neu' ? 'Zugang gesperrt.' : 'Rolle gespeichert.'); } catch (_) { toast('Nur Admins dürfen Rollen vergeben.'); } rolesInto(el); });
  el.querySelectorAll('[data-upw]').forEach(x => x.onclick = async () => { const p = list.find(y => y.user_id === x.dataset.upw), who = p?.name || p?.email || 'die Person';
    const pw = prompt(`Neues Passwort für ${who} (mindestens 8 Zeichen). Teile es der Person mit, sie kann es danach selbst ändern.`, '');
    if (pw == null) return; if (pw.length < 8) { toast('Mindestens 8 Zeichen.'); return; }
    try { await A.setPassword(x.dataset.upw, pw); toast(`Passwort für ${who} gesetzt.`); } catch (e) { toast(/function|schema cache/i.test(e.message || '') ? 'Server noch nicht eingerichtet (SQL-Skript fehlt).' : 'Passwort konnte nicht gesetzt werden.'); } });
  el.querySelectorAll('[data-urm]').forEach(x => x.onclick = async () => { const p = list.find(y => y.user_id === x.dataset.urm);
    if (!await ask(`${p?.name || p?.email || 'Person'} entfernen? Die Person kann sich dann nicht mehr anmelden, bis sie wieder freigeschaltet wird.`)) return;
    try { await A.setRole(x.dataset.urm, 'neu'); toast('Zugang gesperrt.'); } catch (_) { toast('Nur Admins dürfen Personen entfernen.'); } rolesInto(el); });
  el.querySelectorAll('[data-rp]').forEach(x => x.onchange = () => { const [r, k] = x.dataset.rp.split('|'), P = settings.rolePerms || (settings.rolePerms = {}), cur = new Set(permsOf(r)); x.checked ? cur.add(k) : cur.delete(k); P[r] = [...cur]; saveSettings(); });
  $('rpReset').onclick = () => { settings.rolePerms = {}; saveSettings(); rolesInto(el); };
}

async function myPw() {
  const pw = prompt('Dein neues Passwort (mindestens 8 Zeichen):', ''); if (pw == null) return;
  if (pw.length < 8) { toast('Mindestens 8 Zeichen.'); return; }
  try { await APPAUTH.changeMyPassword(pw); toast('Passwort geändert.'); } catch (e) { toast(/different|same/i.test(e.message || '') ? 'Das ist dein bisheriges Passwort.' : 'Passwort konnte nicht geändert werden.'); }
}
