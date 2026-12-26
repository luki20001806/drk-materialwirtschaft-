# Baut ../index.html aus base.html (ursprüngliche Claude-App) und den Modulen in modules/.
# Jeder Schritt prüft, dass die Textstelle genau einmal vorkommt, sonst bricht der Bau ab.
import os, re, sys
D = os.path.dirname(os.path.abspath(__file__))
mod = lambda n: open(os.path.join(D, 'modules', n), encoding='utf8').read()
src = open(os.path.join(D, 'base.html'), encoding='utf8').read()
roles = mod('roles_srv.js')
def R(a, b, n=1):
    global src
    assert src.count(a) == n, (src.count(a), a[:70]); src = src.replace(a, b)
def rep(old, new, cnt=1):
    global src
    n = src.count(old)
    if n != cnt: sys.exit(f'pattern count {n}: {old[:80]}')
    src = src.replace(old, new)
# head
src = re.sub(r'<meta name="claude:search"[^>]*>\n', '', src)
rep('<script type="application/json" id="claude-artifacts-manifest">{"permissions": []}</script>\n',
    '<link rel="manifest" href="manifest.webmanifest">\n<link rel="icon" href="icon-192.png">\n<link rel="apple-touch-icon" href="icon-180.png">\n<meta name="theme-color" content="#e60005">\n<meta name="apple-mobile-web-app-title" content="DRK Material">\n')
rep('<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>',
    '<script src="vendor/supabase.js"></script>\n<script src="config.js"></script>\n<script src="shim.js"></script>\n<script src="vendor/jspdf.umd.min.js"></script>')
# Bibliotheken liegen im Repo (vendor/): kein fremder Server kann Code einschleusen, und PDFs gehen auch offline
rep('<script src="https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js"></script>', '<script src="vendor/qrcode.js"></script>')
rep("const B = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/';", "const B = 'vendor/';")
# Sicherheitsregeln für den Browser (Content-Security-Policy): Skripte nur von hier, Daten nur zu Supabase und den Wetterdiensten
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob: https://*.supabase.co; font-src 'self' data:; worker-src 'self' blob:; "
       "connect-src 'self' https://*.supabase.co wss://*.supabase.co https://api.brightsky.dev https://api.open-meteo.com; "
       "frame-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'")
rep('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="' + CSP + '">\n<meta name="referrer" content="strict-origin-when-cross-origin">')
rep('<button class="s" id="install" hidden>Als Desktop-App installieren</button>',
    '<button class="s" id="install" hidden>App installieren</button><button class="s" id="logout" title="Abmelden">Abmelden</button>')
# map blobs
rep("id ? '/_blob/' + id : ''", "id ? blobUrl(id) : ''")
# downloads: echter Download statt neuem Tab
rep("else { const u = URL.createObjectURL(data instanceof Blob ? data : new Blob([data])); window.open(u, '_blank') || toast('Download ist in dieser Ansicht nicht verfügbar.'); }",
    "else { const u = URL.createObjectURL(data instanceof Blob ? data : new Blob([data])), a = document.createElement('a'); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 60000); }")
# App-Adresse
rep("const appUrl = () => (settings.appUrl || APP_URL).replace(/#.*$/, '');", "const appUrl = () => (settings.appUrl || (location.origin + location.pathname)).replace(/#.*$/, '');")
# Rollen vom Server
rep("return settings.members?.[me.id]?.role || settings.defRole || 'helfer'; }", "return window.APPAUTH ? APPAUTH.role : (settings.members?.[me.id]?.role || settings.defRole || 'helfer'); }")
rep("  if (!userNS || !me.id || me.owner || noAccess) return; const M", "  if (window.APPAUTH || !userNS || !me.id || me.owner || noAccess) return; const M")
rep("  me.ready = true; if (settingsLive) ensureMember(); render();\n}",
    "  me.ready = true; if (settingsLive) ensureMember(); render();\n  window.__roleChanged = () => { me.owner = APPAUTH.role === 'admin'; render(); };\n  $('logout').onclick = () => APPAUTH.signOut();\n}")
a = src.index('async function rolesInto(el) {'); b = src.index('/* ================= Lagebild (Fernseher)')
src = src[:a] + roles + '\n' + src[b:]
# Texte, die Claude erwähnen
rep("'Zum Melden ist eine Anmeldung bei Claude nötig.'", "'Zum Melden ist eine Anmeldung in der App nötig.'")
rep("dafür braucht man ein Claude-Konto.", "dafür braucht man einen Zugang zur App.")
rep("Melden ohne Claude-Konto: Google-Formular", "Melden ohne App-Zugang: Google-Formular")
if 'Claude' in src: print('WARN Claude left at', [src.count('\n',0,m.start())+1 for m in re.finditer('Claude', src)])

print('built', len(src))
# Vorlagen erst nach dem ersten Abgleich hochladen (sonst überschreibt ein neues Gerät geänderte Vorlagen)
for a, b in [("RCP_SEED.forEach(x => upsert('recipes', normRcp(JSON.parse(JSON.stringify(x))), 0))", "RCP_SEED.forEach(x => S.recipes.push(normRcp(JSON.parse(JSON.stringify(x)))))"),
             ("TPL_SEED.forEach(x => upsert('templates', normTpl(JSON.parse(JSON.stringify(x))), 0))", "TPL_SEED.forEach(x => S.templates.push(normTpl(JSON.parse(JSON.stringify(x)))))")]:
    assert src.count(a) == 1, a; src = src.replace(a, b)
print('seed patch ok')
assert src.count('  #install{display:none}\n') == 1
src = src.replace('  #install{display:none}\n', '  #install{font-size:13px;padding:6px 10px}\n')
print('install btn ok')
a = "  if ((ro || simRole) && view !== 'lagebild')"
assert src.count(a) == 1
src = src.replace(a, "  if (window.APPAUTH?.pending && APPAUTH.role === 'admin' && !simRole && view !== 'lagebild' && view !== 'einstellungen') main.insertAdjacentHTML('afterbegin', `<div class=\"robar\"><b>${APPAUTH.pending} ${APPAUTH.pending === 1 ? 'Person wartet' : 'Personen warten'} auf Freischaltung.</b> <a href=\"#einstellungen\">Jetzt freischalten</a></div>`);\n" + a)
print('pending banner ok')
a = '<span id="store">'
assert src.count(a) == 1
src = src.replace(a, '<span id="hello"></span>' + a)
a = '#store{font-size:13px;color:var(--mute)}'
assert src.count(a) == 1
src = src.replace(a, a + '\n#hello{margin-left:auto;font-size:15px;font-weight:600}#hello:empty{display:none}#hello+#store{margin-left:0}')
a = "  window.__roleChanged = () => { me.owner = APPAUTH.role === 'admin'; render(); };"
assert src.count(a) == 1
src = src.replace(a, "  const hello = () => { const n = (APPAUTH.member?.name || '').trim().split(/\\s+/)[0]; $('hello').textContent = n ? `Willkommen, ${n}` : ''; };\n  hello();\n  window.__roleChanged = () => { me.owner = APPAUTH.role === 'admin'; hello(); render(); };")
a = "toast('Name gespeichert.'); rolesInto(el);"
assert src.count(a) == 1
src = src.replace(a, "toast('Name gespeichert.'); window.__roleChanged?.(); rolesInto(el);")
print('hello ok')
a = '  #install{font-size:13px;padding:6px 10px}\n'
assert src.count(a) == 1
src = src.replace(a, '  #install,#logout{font-size:13px;padding:6px 10px;min-height:0}\n  #hello{order:5;flex-basis:100%;margin:-4px 0 0;font-size:14px;color:var(--mute);font-weight:500}\n  .brand{min-width:0}.brand .org{white-space:nowrap;border:0}.brand .org+h1{display:none}\n')
print('mobile hdr ok')
bn = mod('bnav.js')
a = '/* ================= Lagebild (Fernseher)'
src = src.replace(a, bn + '\n' + a, 1)
a = "function applyPerms() {\n"
assert src.count(a) == 1
src = src.replace(a, a + "  queueMicrotask(() => { try { bnav(); } catch (_) {} });\n")
a = 'placeholder="${esc(APP_URL)}"'
assert src.count(a) == 1
src = src.replace(a, 'placeholder="${esc(location.origin + location.pathname)}"')
css = '''
#bnav,#bsheet{display:none}
@media(max-width:700px){
  #nav,#install,#logout{display:none!important}
  .top{padding-bottom:8px}#hello{order:0;flex-basis:auto;margin:0 0 0 auto;font-size:13px}
  body{padding-bottom:calc(64px + env(safe-area-inset-bottom))}
  header{border-bottom:3px solid var(--red)}
  #bnav{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:50;background:var(--card);border-top:1px solid var(--line);padding:4px 4px env(safe-area-inset-bottom);box-shadow:0 -2px 12px rgba(0,0,0,.06)}
  #bnav a,#bnav button{flex:1;display:flex;flex-direction:column;align-items:center;gap:2px;padding:6px 2px 7px;color:var(--mute);text-decoration:none;font:600 11px/1.1 inherit;background:none;border:0;border-radius:10px;position:relative;min-height:54px;justify-content:center}
  #bnav svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  #bnav [href="#einsaetze"] svg,#bnav #bmore svg circle{fill:currentColor;stroke:none}
  #bnav [href="#einsaetze"] svg path{fill:currentColor;stroke:none}
  #bnav .on{color:var(--red)}
  #bnav a.ops{color:var(--red)}#bnav a.ops.on{background:var(--soft)}
  #bnav .c,#bnav .live{position:absolute;top:2px;left:calc(50% + 6px);background:var(--red);color:#fff;border-radius:9px;font-size:10px;padding:1px 5px;line-height:1.3}
  #bnav .live{font-size:9px;text-transform:uppercase}
  #bnav .dot{position:absolute;top:8px;left:calc(50% + 8px);width:8px;height:8px;border-radius:50%;background:var(--red)}
  #bsheet:not([hidden]){display:flex;position:fixed;inset:0;z-index:60;background:rgba(0,0,0,.35);align-items:flex-end}
  #bsheet .bs{background:var(--card);width:100%;border-radius:16px 16px 0 0;padding:8px 16px calc(16px + env(safe-area-inset-bottom));max-height:85vh;overflow:auto}
  #bsheet .bsh{display:flex;align-items:center;justify-content:space-between;padding:8px 0 10px;border-bottom:1px solid var(--line)}
  #bsheet a{display:flex;align-items:center;gap:8px;padding:15px 4px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none;font-size:17px;font-weight:600}
  #bsheet a.on{color:var(--red)}#bsheet a em{margin-left:auto;color:var(--mute);font-style:normal;font-size:22px}
  #bsheet a .c{background:var(--red);color:#fff;border-radius:10px;font-size:12px;padding:1px 7px}
  #bsheet .bsf{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}#bsheet .bsf button{flex:1 1 40%}
  body.lbmode #bnav{display:none}body.lbmode{padding-bottom:0}
  #bnav[hidden]{display:none!important}
  #msg{bottom:calc(76px + env(safe-area-inset-bottom))!important}
}
'''
a = '</style>\n</head>'
assert src.count(a) == 1
src = src.replace(a, css + a)
print('bnav ok')
a = "  const k = col + '/' + o.id; clearTimeout(pend[k]);"
assert src.count(a) == 1
src = src.replace(a, "  const k = col + '/' + o.id; window.__dbDirty?.(k); clearTimeout(pend[k]);")
print('dirty ok')
# ===== Verpflegungskonzept EGB im Reiter Verpflegung (Luki 23.12.) =====
ej = mod('egb.js')
R("grau: ['Grau', [85, 79, 74]] };", "grau: ['Grau', [85, 79, 74]], tuerkis: ['Türkis (Reserve)', [0, 131, 143]] };")
R("  const TABS = [['boxen', `Boxen (${boxes.length})`],", "  const TABS = [['konzept', 'Konzept EGB'], ['boxen', `Boxen (${boxes.length})`],")
R("  if (vpTab === 'rezepte') { rcpInto(el); return; }", "  if (vpTab === 'rezepte') { rcpInto(el); return; }\n  if (vpTab === 'konzept') { egbInto(el); return; }")
a = '/* ================= Lagebild (Fernseher)'
src = src.replace(a, ej + '\n' + a, 1)
css = '''
.egbhero{border-top:4px solid var(--red)}
.egbst{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.egbst>div{display:flex;gap:10px;align-items:flex-start;background:var(--bg);border-radius:8px;padding:10px}
.egbst b{flex:none;width:30px;height:30px;border-radius:50%;background:var(--red);color:#fff;display:flex;align-items:center;justify-content:center}.egbst strong{display:block}.egbst span{font-size:14px;color:var(--mute)}.egbst strong{color:var(--ink)}
.egbbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:12px;padding-top:12px;border-top:1px solid var(--line)}
.egbgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;margin-top:16px}
.egbwh{display:flex;gap:8px;align-items:center}.egbwh h3{margin:0;flex:1;font-size:17px}
.egblv{display:flex;gap:6px;margin-bottom:6px}
.egbb{flex:1;min-width:0;display:flex;flex-direction:column;align-items:flex-start;gap:1px;text-align:left;border:1px solid var(--line);border-left:6px solid var(--c);border-radius:6px;padding:7px 9px;background:var(--card);position:relative;min-height:0}
.egbb b{font-size:13px}.egbb span{font-size:13px;color:var(--ink);font-weight:normal;line-height:1.25}.egbb i{position:absolute;top:5px;right:7px;font-style:normal;font-size:11px;color:var(--bad,#b00004);font-weight:bold}.egbb i.ok{color:var(--ok)}
.egbul{margin:6px 0 0;padding-left:18px}.egbul li{margin:4px 0}
.egbleg{display:flex;gap:14px;flex-wrap:wrap}.egbleg span{display:flex;gap:6px;align-items:center}.egbleg i,.egbdot{width:16px;height:16px;border-radius:4px;display:inline-block;vertical-align:middle;margin-right:4px}
.egbt{width:100%;border-collapse:collapse}.egbt td{padding:6px 4px;border-bottom:1px solid var(--line)}.egbt td:last-child{text-align:right;white-space:nowrap;color:var(--mute)}
@media(max-width:700px){.egbst{grid-template-columns:minmax(0,1fr)}.egbgrid{grid-template-columns:minmax(0,1fr)}}
'''
R('</style>\n</head>', css + '</style>\n</head>')
print('egb ok')
# ===== Verpflegung neu: Übersicht nach Standort, Kontextmenü, Nach-Einsatz-Kontrolle (Luki 23.12.) =====
vj = mod('vpneu.js')
R("every: Number(b.every) || 3, use: Array.isArray(b.use) ? b.use : [],", "every: Number(b.every) || 3, use: Array.isArray(b.use) ? b.use : [], post: b.post && typeof b.post === 'object' ? { why: str(b.post.why), d: str(b.post.d), by: str(b.post.by) } : null, ev: Array.isArray(b.ev) ? b.ev : [],")
R("function vVp() {", "function vVpOld() {")
R("  $('main').innerHTML = `\n    <div class=\"head\"><h2>Verpflegung</h2><label", "  (VP_EMBED ? document.createElement('div') : $('main')).innerHTML = `\n    <div class=\"head\"><h2>Verpflegung</h2><label")
R("  $('vpPdf').onclick = () => mhdPdf();", "  if (!VP_EMBED) { $('vpPdf').onclick = () => mhdPdf();")
R("$('vpRcp').onclick = () => { vpTab = 'rezepte'; vVp(); };", "$('vpRcp').onclick = () => { vpTab = 'rezepte'; vVp(); }; }")
R("  $('vpDays').onchange = e =>", "  if (!VP_EMBED) $('vpDays').onchange = e =>")
R("  const open = id => { curBox = id; vpTab = 'boxen'; vVp(); };", "  const open = id => vpOpen(id);")
R("d.close(); vpTab = 'boxen'; render();", "d.close(); vpTab = 'box'; render();")
R("b.chk = today(); b.chkBy = by;", "b.chk = today(); b.chkBy = by; if (b.post) { vpEv(b, 'Nach Einsatz kontrolliert' + (b.lines.some(l => l.i.trim() && needOf(l)) ? ', Fehlendes auf Einkaufsliste' : ': vollständig') + ' · ' + b.post.why, by); b.post = null; } else vpEv(b, 'Kontrolle', by);")
R("nv = vpAlerts().length +", "nv = vpBoxes().filter(b => b.post).length + vpAlerts().length +")
a = '/* ================= Lagebild (Fernseher)'
src = src.replace(a, vj + '\n' + a, 1)
css = '''
.vstat{display:flex;align-items:stretch;gap:0;margin-bottom:16px;overflow:hidden;border-left:5px solid #d68a00}.vstat.ok{border-left-color:var(--ok)}
.vsum{flex:1 1 220px;padding:12px 16px;display:flex;flex-direction:column;justify-content:center}.vsum b{font-size:17px}.vstat.ok .vsum b{color:var(--ok)}.vsum span{color:var(--mute);font-size:14px}
.vseg{flex:0 1 128px;border:0;justify-content:center;align-items:flex-start;color:inherit;border-left:1px solid var(--line);border-radius:0;background:none;padding:10px 12px;text-align:left;display:flex;flex-direction:column;gap:0;min-height:0}
.vseg b{font-size:24px;line-height:1.1}.vseg span{font-size:13px;color:var(--mute);font-weight:normal}.vseg.zero b{color:var(--mute);opacity:.55}
.vseg.post b,.vseg.over b{color:var(--red)}.vseg.need b,.vseg.soon b{color:#c26a00}.vseg.due b{color:var(--ink)}
.vtn{display:inline-block;min-width:20px;padding:0 6px;border-radius:10px;background:var(--line);color:var(--ink);font-size:12px;line-height:20px;text-align:center}.vtn.r{background:var(--red);color:#fff}
.vtool{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:14px}.vtool input{flex:1 1 240px;max-width:360px}.vtip{margin-left:auto}
.vgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:16px;align-items:start}
.vort{overflow:hidden}.voh{display:flex;gap:10px;align-items:center;padding:12px 14px;border-bottom:1px solid var(--line);-webkit-user-select:none;user-select:none}.voh>div{flex:1;min-width:0}.voh h3{margin:0;font-size:17px}
.vboxes{padding:10px;display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.vbx{position:relative;border:1px solid var(--line);border-left:7px solid var(--c);border-radius:8px;padding:8px 28px 8px 10px;background:var(--card);cursor:pointer;display:flex;flex-direction:column;gap:6px;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;transition:box-shadow .12s}
.vbx:hover{box-shadow:0 2px 10px rgba(0,0,0,.12)}.vbx:focus-visible{outline:2px solid var(--red);outline-offset:2px}
.vbx.st-post{background:var(--soft);border-color:var(--red);border-left-color:var(--c)}.vbx.sel{outline:3px solid var(--red);outline-offset:-1px}
.vbt b{display:block;font-size:15px}.vbt span{font-size:13px;line-height:1.25;display:block}
.vbs{display:flex;gap:4px;flex-wrap:wrap}
.vps{display:inline-block;font-size:12px;font-weight:bold;padding:1px 8px;border-radius:10px;white-space:nowrap;background:var(--line);color:var(--ink)}
.vps.ok{background:var(--okb,#e3f3e8);color:var(--ok)}.vps.post,.vps.over{background:var(--red);color:#fff}.vps.need,.vps.soon{background:#fff1d6;color:#8a4b00}.vps.due{background:var(--line);color:var(--ink)}
.vdots{border:0!important;background:none!important;font-size:20px;line-height:1;padding:2px 8px!important;color:var(--mute);min-height:0}
.vbx .vdots{position:absolute;top:2px;right:0}.vdots:hover{color:var(--ink)}
.vck{position:absolute;top:6px;right:6px;width:20px;height:20px;border:2px solid var(--line);border-radius:5px;display:flex;align-items:center;justify-content:center;font-weight:bold;color:#fff}.vbx.sel .vck{background:var(--red);border-color:var(--red)}
.vselbar{position:sticky;top:8px;z-index:20;display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:10px 14px;margin-bottom:12px;border:2px solid var(--red)}
#vpcm{position:fixed;z-index:200;min-width:230px;max-width:300px;background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 28px rgba(0,0,0,.22);padding:6px;display:flex;flex-direction:column}
#vpcm .cmh{padding:6px 10px 8px;font-weight:bold;font-size:14px;border-bottom:1px solid var(--line);margin-bottom:4px}
#vpcm button{border:0;background:none;text-align:left;align-items:flex-start;justify-content:flex-start;color:inherit;padding:9px 10px;border-radius:6px;font-weight:normal;display:flex;flex-direction:column;min-height:0}#vpcm button:hover,#vpcm button:focus{background:var(--bg)}
#vpcm button.acc{color:var(--red)}#vpcm button small{color:var(--mute);font-size:12px}#vpcm hr{border:0;border-top:1px solid var(--line);margin:4px 0}
#vpcm.sheet{left:0;right:0;bottom:0;top:auto;max-width:none;border-radius:14px 14px 0 0;padding:8px 8px calc(12px + env(safe-area-inset-bottom))}#vpcm.sheet button{padding:13px 12px;font-size:16px}
.vdh{display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:14px 16px;border-left:8px solid var(--c);margin-bottom:14px}
.vdt{display:flex;gap:14px;align-items:center;flex:1 1 280px}.vdt h3{margin:0}.vdn{font-size:26px;font-weight:bold;min-width:54px}.vda{flex:1 1 100%;margin:0}
.vpost{background:var(--soft);border:1px solid var(--red);border-radius:8px;padding:10px 14px;margin-bottom:14px}.vpost span{color:var(--mute);font-size:14px}
.vdgrid{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px;align-items:start}
.vnach{margin-bottom:14px;overflow:hidden}.vnh{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:12px 14px;border-bottom:1px solid var(--line)}.vnh>div{flex:1 1 220px}.vnh h3{margin:0}
.vnr{display:flex;gap:8px;align-items:center;padding:8px 12px 8px 10px;border-bottom:1px solid var(--line);border-left:6px solid var(--c)}.vnr:last-child{border-bottom:0}
.vnt{flex:1;display:flex;gap:12px;align-items:center;cursor:pointer;min-width:0}.vnt b{min-width:44px}.vnt span{display:flex;flex-direction:column}.vnt small{color:var(--mute);font-size:12px}
.vempty{text-align:left}
.popk{display:flex;flex-direction:column;gap:10px;max-height:46vh;overflow:auto}.pogh{display:flex;gap:8px;align-items:center;margin-bottom:4px;font-weight:normal}
.pob{display:flex;flex-wrap:wrap;gap:6px}.pob button{border:1px solid var(--line);border-left:5px solid var(--c);background:var(--card);font-weight:normal;font-size:13px;padding:5px 9px;min-height:0}.pob button.on{background:var(--soft);border-color:var(--red);border-left-color:var(--c);font-weight:bold}
.ugl{margin-top:8px}.vlb{font-size:13px;font-weight:bold;color:var(--mute);margin:8px 0 6px}.vnr .vdots{align-self:center;display:flex;align-items:center}
@media(max-width:900px){.vdgrid{grid-template-columns:minmax(0,1fr)}}
@media(max-width:700px){.vstat{flex-wrap:wrap}.vsum{flex:1 1 100%;padding:10px 12px}.vseg{flex:1 1 20%;border-top:1px solid var(--line);padding:8px 6px}.vseg b{font-size:20px}.vseg span{font-size:11px;line-height:1.15}
  .vgrid{grid-template-columns:minmax(0,1fr)}.vboxes{grid-template-columns:repeat(2,minmax(0,1fr))}.vtip{margin-left:0;flex:1 1 100%}.vnr{flex-wrap:wrap}.vnt{flex:1 1 100%}.vnr button{flex:1}.vnr .vdots{flex:0}
  .head #vpMore{flex:0 0 auto;padding:8px 14px}.head #vpEin,.head #vpNew{flex:1 1 auto}.vselbar{top:4px}}
'''
R('</style>\n</head>', css + '</style>\n</head>')
print('vpneu ok')
R("e.matches('[data-vt],", "e.matches('.vpin input,.vpin button,#ppPdf,.vdots,#vpMore,[data-bf],[data-vgo],#vdBack,#vpBk2,[data-vt],")
print('ro ok')
R(".lb{color:var(--ink);height:100vh;", "main>.lb{color:var(--ink);height:100vh;")
R(".lb{height:auto;min-height:100vh;overflow:visible}", "main>.lb{height:auto;min-height:100vh;overflow:visible}")
print('lb ok')
# ===== Verpflegung: Ampel + Einsatz-Planer (Luki 23.12.) =====
pj = mod('vpplan.js')
a = '/* ================= Lagebild (Fernseher)'
src = src.replace(a, pj + '\n' + a, 1)
css = '''
.vadot{display:inline-block;width:12px;height:12px;min-width:12px;border-radius:50%;flex:none;vertical-align:middle;box-shadow:inset 0 0 0 1px rgba(0,0,0,.15);padding:0;margin:0}.vadot.big{width:26px;height:26px;min-width:26px}
.vadot.r{background:var(--red)}.vadot.y{background:#e0a000}.vadot.g{background:var(--ok)}.vadot.n{background:var(--line)}
.vamp{display:inline-flex;gap:6px;align-items:center;font-size:13px;font-weight:bold;white-space:nowrap}.vamp.r{color:var(--red)}.vamp.y{color:#9a6a00}.vamp.g{color:var(--ok)}.vamp.n{color:var(--mute)}
.vstat.amp-r{border-left-color:var(--red)}.vstat.amp-y{border-left-color:#e0a000}.vstat.amp-g{border-left-color:var(--ok)}
.vstu{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:6px;font-size:13px;font-weight:bold}.vstu span{display:inline-flex;gap:6px;align-items:center}
.vplan{display:grid;grid-template-columns:minmax(300px,380px) minmax(0,1fr);gap:16px;align-items:start}.vpout{display:flex;flex-direction:column;gap:16px}
.vpin label{margin-top:4px}.vpin input[type=time]{width:100%;box-sizing:border-box;min-height:46px;font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)}.pnum{display:flex;gap:6px;align-items:center}.pnum input{text-align:center;font-size:22px;font-weight:bold;max-width:110px}
.wxbox{background:var(--bg);border-radius:8px;padding:10px 12px;font-size:14px;line-height:1.45}
.vrec{overflow:hidden}.vrh{display:flex;gap:14px;align-items:center;padding:16px;border-bottom:1px solid var(--line)}.vrh h3{margin:2px 0;font-size:22px}
.vwl{padding:6px 0}.vwr{display:flex;gap:12px;align-items:flex-start;padding:8px 16px}.vwr .vadot{margin-top:4px}.vwr .t{display:flex;flex-direction:column}.vwr small{color:var(--mute)}.vwp{cursor:pointer;color:var(--red)!important}
.vqty{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.vqty>div{background:var(--bg);border-radius:8px;padding:10px 12px;display:flex;flex-direction:column}.vqty b{font-size:24px}.vqty span{font-size:13px;color:var(--mute)}
@media(max-width:900px){.vplan{grid-template-columns:minmax(0,1fr)}}
@media(max-width:700px){.vqty{grid-template-columns:minmax(0,1fr)}}
'''
R('</style>\n</head>', css + '</style>\n</head>')
print('plan ok')
# ===== Verpflegung: 3 Bereiche, Beladung 3D, Stützhilfe (Luki 23.12.) =====
R("post: b.post && typeof b.post === 'object'", "lv: b.lv === '' || b.lv == null || isNaN(Number(b.lv)) ? '' : Number(b.lv), kg: str(b.kg), bf: str(b.bf), bh: str(b.bh), post: b.post && typeof b.post === 'object'")
R("e.matches('.vpin input,", "e.matches('[data-varea],[data-bmode],.v3scene,.v3scene *,[data-w3],.v3chip,#v3x,#vhEdit,[data-st],[data-go2],.vpin input,")
a = '/* ================= Lagebild (Fernseher)'
src = src.replace(a, mod('vp3d.js') + '\n' + mod('vphilfe.js') + '\n' + a, 1)
css = '''
.varea{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:14px}
.varea button{display:flex;flex-direction:column;align-items:flex-start;gap:2px;text-align:left;padding:12px 16px;border:1px solid var(--line);border-radius:10px;background:var(--card);font-weight:normal;min-height:0;color:inherit}
.varea button b{font-size:17px;display:flex;gap:8px;align-items:center}.varea button span{font-size:13px;color:var(--mute)}
.varea button.on{border:2px solid var(--red);padding:11px 15px;box-shadow:0 2px 10px rgba(230,0,5,.12)}.varea button.on b{color:var(--red)}
.vsub{margin-bottom:14px}
.v3grid{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:16px;align-items:start}.v3card{overflow:hidden}
.v3top{padding:10px 12px;border-bottom:1px solid var(--line)}.v3w{flex-wrap:wrap}
.v3scene{position:relative;height:520px;perspective:1500px;perspective-origin:50% 35%;overflow:hidden;background:radial-gradient(ellipse at 50% 85%,light-dark(#e4e1dd,#2b2c30),light-dark(#f7f6f4,#1b1c1f) 70%);cursor:grab;touch-action:none;-webkit-user-select:none;user-select:none}
.v3scene:active{cursor:grabbing}
.v3root{position:absolute;left:50%;top:84%;width:0;height:0;transform-style:preserve-3d}
.c3{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}
.f3{position:absolute;left:0;top:0;box-sizing:border-box;backface-visibility:visible}
.v3floor{position:absolute;left:0;top:0;transform:rotateX(90deg);background:radial-gradient(closest-side,rgba(0,0,0,.18),transparent);pointer-events:none}
.cart .f3{background:#5d6166;border:1px solid #474a4e}.cart .tp{background:#6c7075}.wheel .f3{background:#222;border-radius:3px}
.box3 .f3{background:#c9cdd1;border:1px solid #9aa0a6;cursor:pointer}.box3 .tp{background:#d6d9dc}.box3 .bt{background:#aeb3b8}
.box3 .fr,.box3 .bk,.box3 .lt,.box3 .rt{border-top:7px solid var(--c)}.box3 .lt,.box3 .rt{background:#b9bdc2}
.box3.sel .f3{outline:3px solid var(--red);outline-offset:-3px;background:#f3d6d6}.box3.sel .tp{background:#f6e0e0}
.box3.post .fr{background:#f4d4d4}
.lab3{position:absolute;left:50%;top:52%;transform:translate(-50%,-50%);background:#fff;color:#111;border-left:5px solid var(--c);padding:2px 6px;font-size:11px;line-height:1.15;max-width:86%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;box-shadow:0 1px 2px rgba(0,0,0,.2)}
.lab3 b{font-size:12px;margin-right:4px}.lab3 span{font-size:10px}
.v3rule,.v3kg{position:absolute;top:12px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 10px;display:flex;flex-direction:column;line-height:1.2}.v3rule{left:12px}.v3kg{right:12px;text-align:right}
.v3rule b,.v3kg b{font-size:18px}.v3rule span,.v3kg span{font-size:12px;color:var(--mute)}.v3kg.bad b{color:var(--red)}
.v3ctl{position:absolute;left:12px;bottom:12px;display:flex;gap:6px}.v3tip{position:absolute;right:12px;bottom:14px}
.v3facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--line)}.v3facts>div{padding:10px 14px;border-right:1px solid var(--line);display:flex;flex-direction:column}.v3facts>div:last-child{border-right:0}
.v3facts b{font-size:18px}.v3facts span{font-size:12px;color:var(--mute)}
.v3warn{border-top:1px solid var(--line);padding:8px 14px}.v3warn>div{display:flex;gap:8px;align-items:flex-start;padding:4px 0;font-size:14px}.v3warn .vadot{margin-top:4px}
.v3side{display:flex;flex-direction:column;gap:16px}.v3sel{border-left:6px solid var(--c)}.v3f label{margin-top:0}
.v3lv{border:1px solid var(--line);border-radius:8px;padding:8px;margin-bottom:8px;background:var(--bg)}.v3lv.new{border-style:dashed;text-align:center;color:var(--mute);font-size:14px;background:none}.v3lv.over{border-color:var(--red);background:var(--soft)}
.v3lh{display:flex;gap:8px;align-items:baseline;margin-bottom:6px}.v3chips{display:flex;gap:6px;flex-wrap:wrap}
.v3chip{display:flex;flex-direction:column;align-items:flex-start;text-align:left;border:1px solid var(--line);border-left:6px solid var(--c);background:var(--card);font-weight:normal;font-size:14px;padding:6px 10px;min-height:0;flex:1 1 150px;color:inherit;cursor:grab}
.v3chip small{font-size:12px;color:var(--mute)}.v3chip.on{outline:2px solid var(--red)}
.v3all.on{background:var(--bg)}.v3all .vadot{margin-left:8px}
.vhh{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:14px}.vhh>div{flex:1 1 300px}
.vnext{border-left:6px solid var(--red);padding:14px 18px;margin-bottom:14px}.vnext h3{margin:2px 0 4px;font-size:20px}.vnext p{margin:0}
.vhgrid{display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:16px;align-items:start}.vhside{display:flex;flex-direction:column;gap:16px}
.vstep{display:grid;grid-template-columns:24px 76px minmax(0,1fr);gap:10px;align-items:start;padding:10px 16px;border-top:1px solid var(--line);font-weight:normal;margin:0;cursor:pointer}
.vstep .vtm{font-weight:bold;font-variant-numeric:tabular-nums;color:var(--mute)}.vstep .vtx{display:flex;flex-direction:column}.vstep small{color:var(--mute);font-size:14px}.vstep a{font-size:14px;margin-top:2px}
.vstep.call .vtm,.vstep.call b{color:var(--red)}.vstep.meal .vtm{color:#c26a00}.vstep.now{background:var(--soft)}.vstep.done{opacity:.5}.vstep.done b{text-decoration:line-through}
.vmeal{border-top:1px solid var(--line);padding:10px 0}.vmeal:first-of-type{border-top:0;padding-top:0}.vopt{margin-top:6px;font-size:14px}.vopt.best{background:var(--bg);border-radius:8px;padding:8px 10px}.vopt ul{margin:4px 0 0;padding-left:18px}
.vsrc .btn{white-space:nowrap}.vrule{border-top:1px solid var(--line);padding:8px 0}.vrule summary{font-weight:bold;cursor:pointer}.vrule p{margin:6px 0 0;font-size:14px}
.vsrow{border:1px solid var(--line);border-radius:8px;padding:10px;margin-bottom:10px}
@media(max-width:1000px){.v3grid,.vhgrid{grid-template-columns:minmax(0,1fr)}}
@media(max-width:700px){.varea{gap:6px}.varea button{padding:8px 10px}.varea button.on{padding:7px 9px}.varea button b{font-size:15px}.varea button span{display:none}
  .v3scene{height:420px}.v3w{flex-wrap:nowrap!important;overflow-x:auto}.v3w .chip{flex:none}.v3facts{grid-template-columns:repeat(2,minmax(0,1fr))}.v3facts>div:nth-child(2){border-right:0}.v3tip{display:none}
  .vstep{grid-template-columns:22px 56px minmax(0,1fr);padding:10px 12px;gap:8px}}
'''
R('</style>\n</head>', css + '</style>\n</head>')
print('3d ok')

# Lange Überfälligkeit lesbar: "seit 8 Mon. fällig" statt "seit 245 T. fällig"
R("${d < 0 ? `seit ${-d} T. fällig` :", "${d < 0 ? `seit ${-d < 60 ? -d + ' T.' : -d < 730 ? Math.round(-d / 30.4) + ' Mon.' : Math.round(-d / 365) + ' J.'} fällig` :")
# Sicherung: zeigen, wann auf diesem Gerät zuletzt gesichert wurde (Supabase kostenlos hat keine automatische Sicherung)
R('<p class="hint">Alles wird automatisch gespeichert. Eine Sicherung als Datei schadet trotzdem nicht, z. B. vor größeren Änderungen.</p>',
  '<p class="hint">Alles wird automatisch auf dem Server gespeichert. Der kostenlose Server macht aber keine eigenen Sicherungen. Deshalb bitte etwa einmal im Monat eine Sicherung herunterladen und z. B. im Vereins-Laufwerk ablegen.</p>${(() => { const l = localStorage.getItem(\'kv_lastBak\'), d = l ? Math.floor((Date.now() - new Date(l)) / 864e5) : null; return `<p class="pill ${d == null || d > 30 ? \'soon\' : \'ok\'}" id="sBakAge" style="margin:0 0 10px">${d == null ? \'Auf diesem Gerät noch nie gesichert\' : d === 0 ? \'Heute gesichert\' : `Zuletzt gesichert vor ${d} ${d === 1 ? \'Tag\' : \'Tagen\'}`}</p>`; })()}')
R("  $('sBak').onclick = () => saveFile(`materialwirtschaft_${today()}.json`, JSON.stringify({ settings, ...S }, null, 2));",
  "  $('sBak').onclick = () => { saveFile(`materialwirtschaft_${today()}.json`, JSON.stringify({ settings, ...S }, null, 2)); try { localStorage.setItem('kv_lastBak', new Date().toISOString()); } catch (_) {} const p = $('sBakAge'); if (p) { p.className = 'pill ok'; p.textContent = 'Heute gesichert'; } };")
# Löschen, das der Server ablehnt (Rolle darf nicht löschen): Eintrag wieder anzeigen und Grund nennen
R("  S[col] = S[col].filter(x => x.id !== id); local();\n  if (db) try { await db.doc(k).delete(); } catch (e) { toast('Löschen fehlgeschlagen.'); }",
  "  const old = S[col].find(x => x.id === id); S[col] = S[col].filter(x => x.id !== id); local();\n  if (db) try { await db.doc(k).delete(); } catch (e) { toast(/dürfen nur/.test(e?.message || '') ? e.message : 'Löschen fehlgeschlagen.'); if (old && !S[col].some(x => x.id === id)) { S[col].push(old); local(); render(); } }")
R('<title>DRK- Materialwirtschaft</title>', '<title>DRK Materialwirtschaft</title>')
# ===== Lagerregal: Terminal, Funk-Tags, QR-Etiketten (Server: schema_regal.sql, Gerät: regal/) =====
R("missions: [] };", "missions: [], regal: [] };", 2)
R("'recipes', 'missions'];", "'recipes', 'missions', 'regal'];")
R("missions: m => normMis(m) };", "missions: m => normMis(m), regal: r => ({ ...r }) };")
R("settings: 'Einstellungen' };", "settings: 'Einstellungen', regal: 'Lagerregal' };")
R("  else if (h.startsWith('fz-')) {", "  else if (h.startsWith('k-')) { const id = h.slice(2); view = 'verpflegung'; curBox = id; vpTab = 'box'; vpWant = S.boxes.some(b => b.id === id) ? '' : id; }\n  else if (h.startsWith('fz-')) {")
R("const vpSel = new Set();", "let vpWant = ''; /* per QR-Code geöffnete Box, die noch geladen wird */\nconst vpSel = new Set();")
R("  if (vpTab === 'box' && !boxes.some(b => b.id === curBox)) vpTab = 'boxen';", "  if (vpWant && boxes.some(b => b.id === vpWant)) { curBox = vpWant; vpTab = 'box'; vpWant = ''; }\n  if (vpTab === 'box' && !boxes.some(b => b.id === curBox)) vpTab = 'boxen';")
R("['bestand', 'Bestand & MHD', over.length + soon.length]]]", "['bestand', 'Bestand & MHD', over.length + soon.length], ['regal', 'Lagerregal', boxes.filter(rgOut).length]]]")
R("  if (vpTab === 'plan') {", "  if (vpTab === 'regal') { rgInto(el); tabs(); return; }\n  if (vpTab === 'plan') {")
R("<div class=\"vbs\">${st.length ? st.slice(0, 2).map(vpPill).join('') : '<span class=\"vps ok\">✓ bereit</span>'}</div>", "<div class=\"vbs\">${st.length ? st.slice(0, 2).map(vpPill).join('') : rgOut(b) ? '' : '<span class=\"vps ok\">✓ bereit</span>'}${rgOut(b) ? rgPill(b) : ''}</div>")
R("<div class=\"vbs\">${st.length ? st.map(vpPill).join('') : '<span class=\"vps ok\">✓ einsatzbereit</span>'}</div>", "<div class=\"vbs\">${st.length ? st.map(vpPill).join('') : '<span class=\"vps ok\">✓ einsatzbereit</span>'}${rgPill(b)}</div>")
R("<small>${esc(b.frn)}</small></span></div>\n        ${ed ? `<button class=\"s\" data-vnok", "<small>${esc(b.frn)}${rgTag(b) ? (rgOut(b) ? ' · noch draußen' : rgTag(b).in ? ' · wieder im Regal' : '') : ''}</small></span></div>\n        ${ed ? `<button class=\"s\" data-vnok")
R("const needOf = l => { const s = lineSt(l), soll = Number(l.q) || 0,", "const qNum = q => Number(String(q ?? '').match(/(?:^|\\s)(\\d+)/)?.[1] || 0);\nconst needOf = l => { const s = lineSt(l), soll = qNum(l.q),")
R("Number(l.n) >= Number(l.q) ? '' : l.n", "Number(l.n) >= qNum(l.q) ? '' : l.n")
R("have = l.n === '' ? Number(l.q) || 0 : Number(l.n) || 0;", "have = l.n === '' ? qNum(l.q) : Number(l.n) || 0;", 2)
R('const q = Number(l.q) || 0; e.soll += q;', 'const q = qNum(l.q); e.soll += q;', 1)
R('Number(l.n) < Number(l.q)', 'Number(l.n) < qNum(l.q)', 2)
R("e.matches('[data-varea],", "e.matches('#rgQr,#rgPin,#rgLog,[data-ro],[data-varea],")
a = '/* ================= Lagebild (Fernseher)'
assert src.count(a) == 1
src = src.replace(a, mod('regal.js') + '\n' + a, 1)
R('</style>\n</head>', mod('regal.css') + '</style>\n</head>')
print('regal ok')
# Erscheinungsbild zuletzt, damit es die älteren Regeln überschreibt
R('</style>\n</head>', mod('design.css') + '</style>\n</head>')
open(os.path.join(D, '..', 'index.html'), 'w', encoding='utf8').write(src); print('fertig:', len(src), 'Zeichen')
