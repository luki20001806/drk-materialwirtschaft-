/* Verbindet die App mit Supabase: Anmeldung, Datenbank mit Live-Abgleich, Rollen, Kartenablage.
   Stellt dieselbe Schnittstelle bereit, die die App bisher in Claude genutzt hat (claude.use('db') usw.). */
// Schutz gegen Einbetten in fremde Seiten (Klick-Täuschung): Die App läuft nur als eigenes Fenster.
try { if (window.top !== window.self) { window.top.location = window.self.location.href; } } catch (_) { document.documentElement.style.display = 'none'; }
(() => {
  const C = window.APP_CONFIG || {};
  const configured = C.supabaseUrl && !/DEIN-PROJEKT/.test(C.supabaseUrl) && C.supabaseKey && !/DEIN-ANON/.test(C.supabaseKey);
  const sb = configured ? (window.__sbFactory || window.supabase.createClient)(C.supabaseUrl, C.supabaseKey, { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } }) : null;
  const AUTH = window.APPAUTH = { user: null, member: null, role: 'neu', sb, members: [], onMembers: null };
  const ROLES_OK = ['admin', 'bl', 'el', 'wart', 'helfer', 'lesen'];

  /* ---------- Anmeldemaske ---------- */
  const css = `#gate{position:fixed;inset:0;z-index:9999;background:var(--bg,#f3f1ef);display:flex;align-items:center;justify-content:center;padding:20px;font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink,#1d1d1f)}
#gate .gbox{background:var(--card,#fff);border:0;border-radius:20px;padding:30px 28px;width:100%;max-width:380px;box-shadow:0 8px 30px rgba(0,0,0,.08)}
#gate .gh{display:flex;align-items:center;gap:10px;margin-bottom:6px}#gate .gx{width:28px;height:28px;position:relative;flex:none}
#gate .gx:before,#gate .gx:after{content:"";position:absolute;background:#e60005}#gate .gx:before{left:9px;top:0;width:10px;height:28px}#gate .gx:after{top:9px;left:0;height:10px;width:28px}
#gate h2{margin:0;font-size:20px}#gate .gs{color:var(--mute,#6b6662);margin:0 0 18px;font-size:14px}
#gate label{display:block;font-size:13px;color:var(--mute,#6b6662);margin:10px 0 4px}
#gate input{width:100%;box-sizing:border-box;padding:11px 12px;border:1px solid var(--line,#dcd7d2);border-radius:9px;font:inherit;background:var(--bg,#fff);color:inherit}
#gate button{width:100%;margin-top:16px;padding:12px;border:0;border-radius:9px;background:#e60005;color:#fff;font:600 15px inherit;cursor:pointer}
#gate button.l{background:none;color:var(--ink,#1d1d1f);margin-top:8px;padding:8px;font-weight:500}
#gate .gm{margin-top:12px;font-size:14px;min-height:1em}#gate .gm.e{color:#b00004}#gate .gm.o{color:#1f7a3a}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const escH = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const org = () => { try { return escH(JSON.parse(localStorage.getItem('kistenverwaltung_v1') || '{}').settings?.org || 'DRK Bad Urach'); } catch (_) { return 'DRK Bad Urach'; } };
  let gate = null;
  function showGate(mode, msg, err) {
    if (!gate) { gate = document.createElement('div'); gate.id = 'gate'; document.body.appendChild(gate); }
    const head = `<div class="gh"><span class="gx" aria-hidden="true"></span><h2>Materialwirtschaft</h2></div><p class="gs">${org() || 'DRK'}</p>`;
    const m = msg ? `<div class="gm ${err ? 'e' : 'o'}">${escH(msg)}</div>` : '<div class="gm"></div>';
    let h = '';
    if (mode === 'nocfg') h = `<p>Die App ist noch nicht mit dem Server verbunden. In <b>config.js</b> fehlen Project URL und anon key aus Supabase.</p>`;
    else if (mode === 'login') h = `<form id="gF"><label for="gE">E-Mail</label><input id="gE" type="email" autocomplete="username" required>
      <label for="gP">Passwort</label><input id="gP" type="password" autocomplete="current-password" required>
      <button type="submit">Anmelden</button></form>${m}
      <button class="l" id="gReg">Noch kein Zugang? Registrieren</button><button class="l" id="gFor">Passwort vergessen</button>`;
    else if (mode === 'register') h = `<form id="gF"><label for="gN">Vor- und Nachname</label><input id="gN" autocomplete="name" required>
      <label for="gE">E-Mail</label><input id="gE" type="email" autocomplete="username" required>
      <label for="gP">Passwort (mindestens 8 Zeichen)</label><input id="gP" type="password" autocomplete="new-password" minlength="8" required>
      <button type="submit">Registrieren</button></form>${m}<button class="l" id="gBack">Zurück zur Anmeldung</button>`;
    else if (mode === 'forgot') h = `<form id="gF"><label for="gE">E-Mail</label><input id="gE" type="email" autocomplete="username" required>
      <button type="submit">Link zum Zurücksetzen senden</button></form>${m}<button class="l" id="gBack">Zurück zur Anmeldung</button>`;
    else if (mode === 'newpw') h = `<form id="gF"><label for="gP">Neues Passwort (mindestens 8 Zeichen)</label><input id="gP" type="password" autocomplete="new-password" minlength="8" required>
      <button type="submit">Passwort speichern</button></form>${m}`;
    else if (mode === 'wait') h = `<p>Hallo ${esc(AUTH.member?.name || '')}, dein Zugang ist angelegt.</p><p>Eine Administratorin oder ein Administrator muss dich noch <b>freischalten</b> und dir eine Rolle geben. Danach geht es hier automatisch weiter.</p>${m}
      <button id="gRe">Erneut prüfen</button><button class="l" id="gOut">Abmelden</button>`;
    gate.innerHTML = `<div class="gbox">${head}${h}</div>`;
    const $ = id => document.getElementById(id), say = (t, e) => { const g = gate.querySelector('.gm'); if (g) { g.textContent = t; g.className = 'gm ' + (e ? 'e' : 'o'); } };
    $('gReg') && ($('gReg').onclick = () => showGate('register'));
    $('gFor') && ($('gFor').onclick = () => showGate('forgot'));
    $('gBack') && ($('gBack').onclick = () => showGate('login'));
    $('gOut') && ($('gOut').onclick = () => AUTH.signOut());
    $('gRe') && ($('gRe').onclick = () => afterLogin(true));
    $('gF') && ($('gF').onsubmit = async e => {
      e.preventDefault(); const b = gate.querySelector('button[type=submit]'); b.disabled = true; say('Bitte warten …');
      try {
        if (mode === 'login') {
          const { error } = await sb.auth.signInWithPassword({ email: $('gE').value.trim(), password: $('gP').value });
          if (error) throw new Error(/invalid/i.test(error.message) ? 'E-Mail oder Passwort stimmt nicht.' : /confirm/i.test(error.message) ? 'Bitte zuerst den Link in der Bestätigungs-E-Mail anklicken.' : error.message);
          await afterLogin();
        } else if (mode === 'register') {
          const { data, error } = await sb.auth.signUp({ email: $('gE').value.trim(), password: $('gP').value, options: { data: { name: $('gN').value.trim() }, emailRedirectTo: location.origin + location.pathname } });
          if (error) throw new Error(/registered/i.test(error.message) ? 'Diese E-Mail ist schon registriert.' : /rate limit/i.test(error.message) ? 'Gerade können keine Bestätigungs-Mails verschickt werden. Bitte später erneut versuchen oder einem Admin Bescheid geben.' : error.message);
          if (data.session) await afterLogin(); else { say('Fast geschafft: Bitte den Link in der E-Mail anklicken, die wir dir gerade geschickt haben.'); }
        } else if (mode === 'forgot') {
          const { error } = await sb.auth.resetPasswordForEmail($('gE').value.trim(), { redirectTo: location.origin + location.pathname });
          if (error) throw new Error(/rate limit/i.test(error.message) ? 'Gerade können keine Mails verschickt werden. Bitte später erneut versuchen oder einen Admin fragen.' : error.message); say('Wenn die E-Mail bei uns bekannt ist, kommt gleich ein Link zum Zurücksetzen.');
        } else if (mode === 'newpw') {
          const { error } = await sb.auth.updateUser({ password: $('gP').value }); if (error) throw error;
          recovering = false; await afterLogin();
        }
      } catch (x) { say(x.message || 'Das hat nicht geklappt.', true); }
      b.disabled = false;
    });
  }
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  function hideGate() { gate?.remove(); gate = null; }

  /* ---------- Anmeldung und Freischaltung ---------- */
  let resolveReady, recovering = false;
  const ready = new Promise(r => resolveReady = r);
  async function loadMember() {
    const { data } = await sb.from('members').select('*').eq('user_id', AUTH.user.id).maybeSingle();
    AUTH.member = data; AUTH.role = ROLES_OK.includes(data?.role) ? data.role : 'neu';
  }
  async function afterLogin(manual) {
    const { data: { session } } = await sb.auth.getSession();
    if (!session) { showGate('login'); return; }
    AUTH.user = session.user; await loadMember();
    if (AUTH.role === 'neu') { showGate('wait', manual ? 'Noch nicht freigeschaltet.' : '', true); return; }
    hideGate(); resolveReady(); setTimeout(() => AUTH.countPending(), 1500);
  }
  if (!sb) { document.addEventListener('DOMContentLoaded', () => showGate('nocfg')); }
  else {
    sb.auth.onAuthStateChange((ev, session) => {
      if (ev === 'PASSWORD_RECOVERY') { recovering = true; setTimeout(() => showGate('newpw'), 0); }
      if (ev === 'SIGNED_OUT') location.reload();
    });
    const start = () => setTimeout(() => { if (!recovering) afterLogin(); }, 0);
    document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', start) : start();
  }
  AUTH.signOut = async () => { try { localStorage.removeItem('kistenverwaltung_v1'); } catch (_) {} await sb?.auth.signOut(); location.reload(); };

  /* ---------- Mitglieder (Rollen) ---------- */
  AUTH.listMembers = async () => {
    if (AUTH.role === 'admin') { const r = await sb.rpc('admin_members'); if (!r.error) return AUTH.members = r.data || []; }   // mit E-Mail (nur Admin, ab schema_sicherheit.sql)
    const { data, error } = await sb.from('members').select('*').order('name'); if (error) throw error; return AUTH.members = data || [];
  };
  AUTH.pending = 0;
  AUTH.countPending = async () => { if (AUTH.role !== 'admin') { AUTH.pending = 0; return; } const m = await AUTH.listMembers().catch(() => AUTH.members); const n = m.filter(x => x.role === 'neu').length; if (n !== AUTH.pending) { AUTH.pending = n; window.__roleChanged?.(); } };
  AUTH.setRole = async (id, role) => { const { error } = await sb.from('members').update({ role }).eq('user_id', id); if (error) throw error; };
  AUTH.removeMember = async id => { const { error } = await sb.from('members').delete().eq('user_id', id); if (error) throw error; };
  AUTH.setPassword = async (id, pw) => { const { error } = await sb.rpc('admin_set_password', { uid: id, pw }); if (error) throw error; };
  // Gemeinsam genutztes Gerät (z. B. Laptop in der Wache): nach x Minuten ohne Bedienung abmelden. Einstellung gilt nur für dieses Gerät.
  let idleT = 0, idleLast = Date.now();
  AUTH.idleMin = () => Number(localStorage.getItem('kv_autologout') || 0);
  AUTH.setIdleMin = m => { m ? localStorage.setItem('kv_autologout', String(m)) : localStorage.removeItem('kv_autologout'); idleLast = Date.now(); };
  ['pointerdown', 'keydown', 'touchstart', 'wheel'].forEach(ev => addEventListener(ev, () => { idleLast = Date.now(); }, { passive: true, capture: true }));
  clearInterval(idleT); idleT = setInterval(() => { const m = AUTH.idleMin(); if (m && AUTH.user && !document.body.classList.contains('lbmode') && Date.now() - idleLast > m * 60000) { idleLast = Date.now(); AUTH.signOut(); } }, 30000);
  // Änderungsverlauf (nur Admin, ab schema_sicherheit.sql)
  AUTH.history = async (onlyDeleted) => { let q = sb.from('docs_history').select('hid,col,id,op,data,at,by').order('at', { ascending: false }).limit(150); if (onlyDeleted) q = q.eq('op', 'delete'); const { data, error } = await q; if (error) throw error; return data || []; };
  AUTH.restore = async hid => { const { error } = await sb.rpc('restore_doc', { h: hid }); if (error) throw error; };
  AUTH.changeMyPassword = async pw => { const { error } = await sb.auth.updateUser({ password: pw }); if (error) throw error; };
  AUTH.setMyName = async n => { const { error } = await sb.rpc('set_my_name', { n }); if (error) throw error; if (AUTH.member) AUTH.member.name = n; };

  /* ---------- Datenbank wie bisher (Sammlungen + Dokumente), mit Live-Abgleich ---------- */
  const cache = {}; // col -> Map(id -> data)
  const base = {};  // col -> Map(id -> data): letzter bekannter Serverstand (Grundlage fürs Zusammenführen)
  const J = x => JSON.stringify(x);
  function merge3(b, l, r) {
    if (J(l) === J(b)) return r; if (J(r) === J(b) || J(l) === J(r)) return l;
    if (Array.isArray(l) && Array.isArray(r)) {
      const bb = new Set((Array.isArray(b) ? b : []).map(J)), ll = new Set(l.map(J)), rr = new Set(r.map(J));
      const removed = new Set([...bb].filter(x => !ll.has(x)));
      const out = r.filter(x => !removed.has(J(x))); l.forEach(x => { const k = J(x); if (!bb.has(k) && !rr.has(k)) out.push(x); });
      if (out.length && out.every(x => x && typeof x === 'object' && 'ts' in x)) out.sort((a, c) => String(a.ts) < String(c.ts) ? -1 : 1);
      return out;
    }
    if (l && r && typeof l === 'object' && typeof r === 'object' && !Array.isArray(l) && !Array.isArray(r)) {
      const bo = b && typeof b === 'object' && !Array.isArray(b) ? b : {}, o = {};
      new Set([...Object.keys(l), ...Object.keys(r)]).forEach(k => {
        const inL = k in l, inR = k in r, inB = k in bo;
        if (inL && inR) o[k] = merge3(bo[k], l[k], r[k]);
        else if (inL) { if (!inB || J(l[k]) !== J(bo[k])) o[k] = l[k]; }
        else if (inR) { if (!inB || J(r[k]) !== J(bo[k])) o[k] = r[k]; }
      });
      return o;
    }
    return l;
  }
  const dirty = new Set(); // Dokumente mit lokaler, noch nicht gespeicherter Änderung: Grundlage nicht verschieben
  window.__dbDirty = k => dirty.add(k);
  const setBase = (c, id, d) => { if (!dirty.has(c + '/' + id)) (base[c] ||= new Map()).set(id, structuredClone(d)); };
  const colL = {}, docL = {};
  let loaded = null, chan = null;
  const errOf = e => { const x = new Error(e?.message || 'Fehler'); x.code = /row-level|permission|policy/i.test(e?.message || '') ? 'permission_denied' : (e?.code || 'error'); return x; };
  const META = { fromCache: false, hasPendingWrites: false };
  const colSnap = col => { const m = cache[col] || new Map(); return { empty: !m.size, size: m.size, metadata: META, docs: [...m].map(([id, d]) => ({ id, data: () => structuredClone(d) })) }; };
  const docSnap = path => { const [c, id] = path.split('/'), d = cache[c]?.get(id); return { id, exists: !!d, metadata: META, data: () => d ? structuredClone(d) : undefined }; };
  const emit = col => { (colL[col] || []).forEach(f => f(colSnap(col))); Object.keys(docL).filter(p => p.startsWith(col + '/')).forEach(p => docL[p].forEach(f => f(docSnap(p)))); };
  async function loadAll() {
    const all = []; for (let from = 0; ; from += 1000) {
      const { data, error } = await sb.from('docs').select('col,id,data').range(from, from + 999); if (error) throw errOf(error);
      all.push(...data); if (data.length < 1000) break; }
    const seen = new Set(Object.keys(cache)); Object.keys(cache).forEach(c => cache[c] = new Map());
    all.forEach(r => { (cache[r.col] ||= new Map()).set(r.id, r.data); setBase(r.col, r.id, r.data); seen.add(r.col); });
    seen.forEach(emit);
  }
  function ensure() {
    if (loaded) return loaded;
    loaded = loadAll();
    let first = true;
    chan = sb.channel('docs-live').on('postgres_changes', { event: '*', schema: 'public', table: 'docs' }, p => {
      if (p.eventType === 'DELETE') { const o = p.old || {}; cache[o.col]?.delete(o.id); base[o.col]?.delete(o.id); emit(o.col); return; }
      const n = p.new; setBase(n.col, n.id, n.data); (cache[n.col] ||= new Map()).set(n.id, n.data); emit(n.col);
    }).on('postgres_changes', { event: '*', schema: 'public', table: 'members' }, () => { AUTH.onMembers?.(); if (AUTH.user) loadMember().then(() => { window.__roleChanged?.(); AUTH.countPending(); }); })
      .subscribe(s => { if (s === 'SUBSCRIBED') { if (!first) loadAll().catch(() => {}); first = false; } });
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') loadAll().catch(() => {}); });
    window.addEventListener('online', () => loadAll().catch(() => {}));
    return loaded;
  }
  const db = {
    collection: col => ({
      onSnapshot(cb, onErr) { (colL[col] ||= []).push(cb); ensure().then(() => cb(colSnap(col)), e => onErr?.(e)); return () => colL[col] = colL[col].filter(f => f !== cb); }
    }),
    doc: path => {
      const [col, id] = path.split('/');
      return {
        async set(body) {
          (cache[col] ||= new Map()).set(id, structuredClone(body));
          // Gleichzeitige Änderungen zusammenführen: aktuellen Serverstand holen, mit eigener Änderung mischen,
          // nur speichern, wenn der Serverstand sich inzwischen nicht geändert hat (sonst neu versuchen).
          for (let i = 0; i < 6; i++) {
            const { data: row, error: e1 } = await sb.from('docs').select('data,updated_at').eq('col', col).eq('id', id).maybeSingle(); if (e1) throw errOf(e1);
            const bs = base[col]?.get(id), merged = row ? merge3(bs, body, row.data) : body, ts = new Date().toISOString();
            if (row) {
              const { data: upd, error } = await sb.from('docs').update({ data: merged, updated_at: ts }).eq('col', col).eq('id', id).eq('updated_at', row.updated_at).select('id'); if (error) throw errOf(error);
              if (!upd?.length) { await new Promise(r => setTimeout(r, 80 + Math.random() * 200)); continue; }
            } else {
              const { error } = await sb.from('docs').insert({ col, id, data: merged, updated_at: ts });
              if (error) { if (/duplicate|unique|23505/i.test((error.code || '') + error.message)) continue; throw errOf(error); }
            }
            dirty.delete(col + '/' + id); (base[col] ||= new Map()).set(id, structuredClone(merged));
            if (JSON.stringify(merged) !== JSON.stringify(body)) { cache[col].set(id, structuredClone(merged)); setTimeout(() => emit(col), 0); }
            return;
          }
          throw Object.assign(new Error('Konflikt'), { code: 'conflict' });
        },
        async delete() {
          const prev = cache[col]?.get(id); cache[col]?.delete(id);
          const { data, error } = await sb.from('docs').delete().eq('col', col).eq('id', id).select('id'); if (error) throw errOf(error);
          if (!data?.length) {   // nichts gelöscht: entweder gab es den Eintrag nie auf dem Server, oder die Rolle darf nicht löschen
            const { data: still } = await sb.from('docs').select('id').eq('col', col).eq('id', id).maybeSingle();
            if (still) { if (prev !== undefined) cache[col]?.set(id, prev); throw new Error('Löschen dürfen nur Admin, Leitung und Material-/Gerätewart.'); }
          }
        },
        async get() { await ensure(); return docSnap(path); },
        onSnapshot(cb, onErr) { (docL[path] ||= []).push(cb); ensure().then(() => cb(docSnap(path)), e => onErr?.(e)); return () => docL[path] = docL[path].filter(f => f !== cb); }
      };
    }
  };

  /* ---------- Benutzer-Schnittstelle (für die App) ---------- */
  const userNS = {
    id: async () => AUTH.user?.id || '',
    isOwner: async () => AUTH.role === 'admin',
    profiles: async ids => { const m = AUTH.members.length ? AUTH.members : await AUTH.listMembers().catch(() => []); const o = {}; m.forEach(x => { if (ids.includes(x.user_id)) o[x.user_id] = { name: x.name || x.email }; }); return o; }
  };

  /* ---------- Kartenablage ---------- */
  const assets = {
    async upload(blob) {
      const id = (crypto.randomUUID?.() || Date.now().toString(36) + Math.random().toString(36).slice(2)) + '.jpg';
      const { error } = await sb.storage.from(C.bucket || 'assets').upload(id, blob, { contentType: blob.type || 'image/jpeg' });
      if (error) throw errOf(error); return { id };
    }
  };
  window.blobUrl = id => sb ? sb.storage.from(C.bucket || 'assets').getPublicUrl(id).data.publicUrl : '';

  window.claude = {
    use: async name => {
      if (name === 'db') { if (!sb) return null; await ready; return db; }
      if (name === 'user') { if (!sb) return null; await ready; return userNS; }
      if (name === 'assets') { if (!sb) return null; await ready; return assets; }
      return null; // downloads, desktop: im Browser nicht nötig
    }
  };

  /* ---------- Installieren (Home-Bildschirm / PC) ---------- */
  if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js').catch(() => {});
  let deferred = null;
  window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferred = e; const b = document.getElementById('install'); if (b) { b.hidden = false; b.textContent = 'App installieren'; b.onclick = async () => { deferred.prompt(); await deferred.userChoice; deferred = null; b.hidden = true; }; } });
  window.addEventListener('DOMContentLoaded', () => {
    const ios = /iphone|ipad|ipod/i.test(navigator.userAgent) && !navigator.standalone, b = document.getElementById('install');
    if (ios && b) { b.hidden = false; b.textContent = 'Installieren'; b.onclick = () => alertBox('So kommt die App auf den Home-Bildschirm: unten auf das Teilen-Symbol (Quadrat mit Pfeil) tippen, dann „Zum Home-Bildschirm“.'); }
  });
  function alertBox(t) { const d = document.createElement('div'); d.className = 'toast'; d.textContent = t; d.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);max-width:90vw;background:#1d1d1f;color:#fff;padding:12px 16px;border-radius:10px;z-index:9998;font-size:15px'; document.body.appendChild(d); setTimeout(() => d.remove(), 8000); d.onclick = () => d.remove(); }
})();
