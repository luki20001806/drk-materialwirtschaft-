"""Durchlauf Funk -> Terminal -> Datenbank. Braucht lokales Postgres mit schema.sql und schema_regal.sql.
Aufruf: python3 tests/integration.py <dsn> <egb.json> [Sekunden weiterlaufen]"""
import atexit, json, os, random, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import psycopg2
from drk_regal import logik, main
DSN, EGB = sys.argv[1:3]
PORT = int(os.environ.get('PORT', 8080))            # belegt PORT und PORT + 19
logik.CAL_S, logik.LOST_S, logik.NEAR_S, logik.DEAF_S, logik.LEVEL_S = 3, 4, 1, 6, 3
db = psycopg2.connect(DSN); db.autocommit = True; q = db.cursor()
def one(s, *a): q.execute(s, a); r = q.fetchone(); return r and r[0]
q.execute("truncate docs, regal_geraete cascade; truncate auth.users cascade")
uid = one("insert into auth.users(email, raw_user_meta_data) values('a@x', '{\"name\":\"Anna Beispiel\"}') returning id")
q.execute("insert into auth.users(email, raw_user_meta_data) values('b@x', '{\"name\":\"Ben Muster\"}'), ('c@x', '{\"name\":\"Cem Test\"}')"); q.execute("update members set role='helfer' where role='neu'")
ORT = [('V4', 'Rollwagen EGB 1 Technik'), ('V', 'Rollwagen EGB 1 Verpflegung'), ('E', 'Rollwagen EGB 2'), ('W1', 'Rollwagen Kalt/Warm 2'), ('W', 'Rollwagen Kalt/Warm 1'), ('R', 'Lager Reserve'), ('B', 'Rollwagen Betreuung')]
COL = {'res': 'tuerkis'}
boxes = json.load(open(EGB))
for n, b in enumerate(boxes):
    q.execute("insert into docs(col,id,data) values('boxes',%s,%s)", (f'mkbox{n:02d}ab', json.dumps(dict(nr=b['k'], title=b['n'], vp=True, frn=next(o for p, o in ORT if b['k'].startswith(p)), col=COL.get(b['c'], b['c']), post=None, ev=[], lines=[dict(i=i, q=m, n='', m='') for i, m in b['l']]))))
q.execute("insert into docs(col,id,data) values('boxes','kiste1','{\"nr\":\"1\",\"vp\":false}')")

def rpc(user, sql, *a):
    c = psycopg2.connect(DSN)
    with c, c.cursor() as k:
        k.execute("select set_config('app.uid', %s, true)", (str(user) if user else '',)); k.execute(f"set local role {'authenticated' if user else 'anon'}"); k.execute(sql, a); return k.fetchone()[0]
def denied(f):
    try: f(); return False
    except psycopg2.Error: return True
assert denied(lambda: rpc(None, "select regal_neu('x')")), 'anon darf kein Terminal anlegen'
helfer = one("select user_id from members where role='helfer' limit 1"); assert denied(lambda: rpc(helfer, "select regal_neu('x')"))
assert denied(lambda: rpc(None, "select regal_event('x','{}')")); assert denied(lambda: rpc(uid, "select regal_event('x','{}')"))
assert denied(lambda: rpc(None, "select count(*) from docs")); assert denied(lambda: rpc(uid, "select token_hash from regal_geraete"))
assert denied(lambda: rpc(None, "select regal_sync('falsch')")); assert denied(lambda: rpc(None, "select regal_sync(null)"))
dev = rpc(uid, "select regal_neu('Lagerregal Box 1')"); print('Rechte ok')

stub = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), 'server_stub.py'), DSN, str(PORT + 19)]); time.sleep(1)
atexit.register(lambda: stub.kill()); tmp = tempfile.mkdtemp(); T = main.Terminal({'url': f'http://127.0.0.1:{PORT + 19}', 'key': 'k', 'token': dev['token']}, tmp)
T.serve(PORT)
for f in (T.sync_loop, T.tick_loop): threading.Thread(target=f, daemon=True).start()
sig = {f'A1B2C3{n:02X}': [-62 - n % 15, 0, False] for n in range(len(boxes) + 1)}
def air():
    while True:
        time.sleep(.25); T.on_signal(None, None, False, None, -90)
        for k, v in list(sig.items()):
            if v[0]: T.on_signal(k, v[1], v[2], 2.4 if k.endswith('04') else 3.0, v[0] + random.gauss(0, 2))
threading.Thread(target=air, daemon=True).start()
def wait(f, s=15, what=''):
    e = time.time() + s
    while time.time() < e:
        if f(): return
        time.sleep(.1)
    raise SystemExit('FEHLT: ' + what)
def http(p, d=None, ct='application/json'):
    r = urllib.request.Request(f'http://127.0.0.1:{PORT}' + p, json.dumps(d).encode() if d is not None else None, {'Content-Type': ct})
    try: return json.load(urllib.request.urlopen(r))
    except urllib.error.HTTPError as e: return {'code': e.code}
box = lambda i: one("select data from docs where col='boxes' and id=%s", f'mkbox{i:02d}ab')
tag = lambda i: one("select data from docs where col='regal' and id=%s", f't-A1B2C3{i:02X}')
wait(lambda: len(T.srv.data['boxes']) == len(boxes), what='Boxen geladen'); assert [p['name'] for p in T.srv.data['people']] == ['Anna Beispiel', 'Ben Muster', 'Cem Test'] and not T.srv.data['people'][0]['pin']
U = {p['name'].split()[0]: p['id'] for p in T.srv.data['people']}
assert http('/api/assign', dict(box='mkbox00ab', tag='A1B2C300'))['code'] == 400, 'ohne Anmeldung geht nichts'
for bad in ('123', '1234', '7777', '9876', 'abcd', "1' or"): assert denied(lambda: rpc(U['Ben'], "select regal_pin(%s)", bad)), bad
assert denied(lambda: rpc(None, "select regal_pin('4711')")) and denied(lambda: rpc(U['Ben'], "select 1 from regal_personen")) and denied(lambda: rpc(U['Ben'], "insert into regal_log(ts, was) values(now(), 'x') returning 1")) and denied(lambda: rpc(U['Ben'], "select regal_person_weg(%s)", U['Cem']))
rpc(U['Anna'], "select regal_pin('4711')"); rpc(U['Ben'], "select regal_pin('80215')"); T.srv.wake.set(); wait(lambda: sum(bool(p['pin']) for p in T.srv.data['people']) == 2, 20, 'PIN am Terminal bekannt')
LOGIN = lambda n, p: http('/api/login', dict(uid=U[n], pin=p)); OUT = lambda: http('/api/logout', {})
assert LOGIN('Cem', '1111')['code'] == 400 and LOGIN('Ben', '80216')['code'] == 400 and not http('/api/state')['user']
for _ in range(4): LOGIN('Ben', '0000')
assert LOGIN('Ben', '80215')['code'] == 400, 'gesperrt nach 5 Fehlversuchen'; q.execute("update regal_personen set gesperrt_bis = null")
assert denied(lambda: rpc(None, "select regal_login('falsch', %s, '4711')", U['Anna']))
assert LOGIN('Ben', '80215')['ok'] and http('/api/state')['user']['name'] == 'Ben Muster'; OUT(); assert LOGIN('Anna', '4711')['ok']; print('Anmeldung ok')
assert http('/api/assign', dict(box='mkbox00ab', tag='A1B2C300'), ct='text/plain') == {'code': 400}
try: urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}/api/state', headers={'Host': 'fremd.example'})); raise SystemExit('FEHLT: fremder Hostname abgewiesen')
except urllib.error.HTTPError as e: assert e.code == 403
for n in range(len(boxes)): assert http('/api/assign', dict(box=f'mkbox{n:02d}ab', tag=f'A1B2C3{n:02X}'))['ok']
wait(lambda: tag(len(boxes) - 1) and tag(len(boxes) - 1).get('in') is True and tag(0)['in'] is True, 40, 'eingelernt'); print('Zuordnen und Einlernen ok')
wait(lambda: any(n['tag'] == f'A1B2C3{len(boxes):02X}' for n in (one("select data->'neu' from docs where id like 'g-%%'") or [])), 20, 'neuer Tag in App')
q.execute("update docs set data = data || '{\"karenz\":0.05}' where id like 'g-%%'")
q.execute("insert into docs(col,id,data) values('missions','m1','{\"active\":true,\"name\":\"Hochwasser Ermstal\"}')")
# Anna nimmt die Boxen 3, 4, 5 mit, Box 3 davon gescannt
assert http('/api/take', dict(zweck='Dienst oder Übung'))['ok'] and http('/api/takebox', dict(box='mkbox03ab'))['ok']; OUT()
back = [sig[f'A1B2C3{n:02X}'][0] for n in (3, 4, 5)]
for n in (3, 4, 5): sig[f'A1B2C3{n:02X}'][:2] = [None, 1]
time.sleep(1); wait(lambda: all(box(n)['post'] for n in (3, 4, 5)), 40, 'post'); b = box(3)
assert b['post']['why'] == 'Hochwasser Ermstal' and b['ev'][-1]['by'] == 'Anna Beispiel' and b['post']['by'] == 'Anna Beispiel (Regal)' and tag(3)['wer'] == 'Anna Beispiel' and tag(3)['in'] is False and not box(6)['post']; print('Verlassen -> automatisch prüfen, mit Name ok')
# Ohne Anmeldung mitgenommen, danach nachgetragen. Auffüllen löst keine Prüfung aus.
T.takes = []; sig['A1B2C307'][0], b7 = None, sig['A1B2C307'][0]; wait(lambda: tag(7)['in'] is False, 20, 'Box 7 weg'); assert tag(7)['wer'] == '' and LOGIN('Ben', '80215')['ok']
assert http('/api/claim', dict(box='mkbox07ab', zweck='Einsatz'))['ok'] and http('/api/claim', dict(box='mkbox07ab', zweck='x'))['code'] == 400; wait(lambda: tag(7)['wer'] == 'Ben Muster', 15, 'nachgetragen')
sig['A1B2C307'][0] = b7
assert http('/api/take', dict(zweck='Auffüllen oder umräumen', still=True))['ok']; sig['A1B2C308'][0], b8 = None, sig['A1B2C308'][0]; wait(lambda: tag(8)['in'] is False, 20, 'Box 8 weg'); time.sleep(6); assert not box(8)['post'], 'Auffüllen darf keine Prüfung auslösen'; sig['A1B2C308'][0] = b8; T.takes = []
wait(lambda: tag(8)['in'] is True and tag(7)['in'] is True, 20, 'zurück'); print('Nachtragen und Auffüllen ok')
# NFC-Karte: anlernen, abmelden, mit Karte anmelden
assert http('/api/karte', dict(karte='04AABBCC'))['ok']; wait(lambda: any(p.get('karte') for p in T.srv.data['people']), 15, 'Karte'); OUT(); n0 = T.scan_n; T.on_uid('04AABBCC'); assert T.scan_n == n0 and http('/api/state')['user']['name'] == 'Ben Muster'; print('NFC-Karte ok')
# Vergessene Box: ganzer Rollwagen weg bis auf eine
main.FORGET_S = 1; W = [n for n, x in enumerate(boxes) if x['k'].startswith('E')]; bw = {n: sig[f'A1B2C3{n:02X}'][0] for n in W}
for n in W[1:]: sig[f'A1B2C3{n:02X}'][0] = None
wait(lambda: http('/api/state')['vergessen'], 25, 'vergessene Box'); v = http('/api/state')['vergessen']; assert v[0]['frn'] == 'Rollwagen EGB 2' and v[0]['nrs'] == [boxes[W[0]]['k']], v
http('/api/gesehen', dict(key=v[0]['key'])); assert not http('/api/state')['vergessen']
for n in W: sig[f'A1B2C3{n:02X}'][0] = bw[n]
print('Vergessene Box ok')
sig['A1B2C303'][0] = back[0]; wait(lambda: tag(3)['in'] is True, 20, 'zurück'); assert box(3)['post'], 'bleibt nach Rückkehr auf der Liste'
stub.kill(); stub.wait()
assert LOGIN('Anna', '4712')['code'] == 400 and LOGIN('Anna', '4711')['ok'] and LOGIN('Ben', '80215')['ok'], 'Anmeldung ohne Netz'
assert http('/api/check', dict(box='mkbox03ab', ist={'0': 0}))['ok']; T.srv.wake.set(); wait(lambda: not T.srv.online, 10, 'offline'); assert sum(e['t'] == 'check' for e in T.srv.queue) == 1 and box(3)['post']
assert not next(x for x in http('/api/state')['boxes'] if x['id'] == 'mkbox03ab')['post']
stub = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), 'server_stub.py'), DSN, str(PORT + 19)])
time.sleep(1); T.srv.wake.set(); wait(lambda: not box(3)['post'], 25, 'nachgeliefert'); b = box(3)
assert b['lines'][0]['n'] == '0' and b['chkBy'] == 'Ben Muster' and b['ev'][-1]['t'] == 'Nach Einsatz kontrolliert, Fehlendes auf Einkaufsliste · Hochwasser Ermstal', b; print('Offline-Kontrolle nachgeliefert ok')
q.execute("update docs set data = jsonb_set(data, '{lines,1,n}', '\"0 Pkg\"') where id='mkbox05ab'")          # alter Eintrag mit Text darf die Kontrolle nicht verhindern
rpc(None, "select regal_sync(%s, %s)", dev['token'], json.dumps([{'eid': '44444444-4444-4444-4444-444444444444', 't': 'check', 'ts': '2026-12-24T00:00:00Z', 'box': 'mkbox05ab', 'ist': {}, 'names': {}, 'uid': U['Cem']}])); assert box(5)['chkBy'] == 'Cem Test'
n = len(box(3)['ev']); ev = {'eid': '11111111-1111-1111-1111-111111111111', 't': 'check', 'ts': '2026-12-24T00:00:00Z', 'box': 'mkbox04ab', 'ist': {}, 'names': {}, 'uid': U['Cem'], 'by': 'gelogen'}
fake = {**ev, 'eid': '33333333-3333-3333-3333-333333333333', 'uid': None, 'by': 'Anna Beispiel'}
for _ in range(2): rpc(None, "select regal_sync(%s, %s)", dev['token'], json.dumps([ev, fake, {'eid': '22222222-2222-2222-2222-222222222222', 't': 'check', 'ts': 'kaputt'}]))
assert [e['by'] for e in box(4)['ev']].count('Cem Test') == 1 and not any(e['by'] in ('gelogen',) for e in box(4)['ev']) and len([e for e in box(4)['ev'] if 'ontrolliert' in e['t']]) == 1, box(4)['ev']
L = rpc(U['Cem'], "select jsonb_agg(l order by id) from regal_log l"); assert {'out', 'in', 'check', 'assign', 'claim'} <= {x['was'] for x in L} and any(x['was'] == 'check' and x['wer'] == 'Ben Muster' and '0 statt' in x['txt'] for x in L); print('Doppelte und kaputte Ereignisse ok')
rev = T.srv.data['rev']; assert 'boxes' not in rpc(None, "select regal_sync(%s,'[]',null,%s)", dev['token'], rpc(None, "select regal_sync(%s)", dev['token'])['rev']); print('Sparsamer Abgleich ok')
q.execute("insert into auth.users(email, raw_user_meta_data) values('n@x', '{\"name\":\"Neu\"}') returning id"); neu = q.fetchone()[0]; assert rpc(neu, "select count(*) from regal_log") == 0 and denied(lambda: rpc(neu, "select regal_pin('4711')")); print('Verlauf und Rechte ok')
if one("select 1 from pg_trigger where tgname='docs_log'"):                   # zusammen mit schema_sicherheit.sql
    T.last_status = 0; T.srv.wake.set(); time.sleep(2); rpc(None, "select regal_sync(%s)", dev['token'])
    assert one("select count(*) from docs_history where col='regal' and op='update'") == 0, 'Terminal-Meldungen füllen den Änderungsverlauf nicht'
    assert one("select count(*) from docs_history where col='boxes' and id='mkbox03ab' and by=%s", U['Ben']) >= 1, 'Kontrolle am Terminal steht mit Namen im Änderungsverlauf'
    assert str(one("select updated_by from docs where id='mkbox03ab'")) == U['Ben']
    weg = "with x as (delete from docs where col='regal' and id='t-A1B2C309' returning 1) select count(*) from x"
    assert rpc(U['Ben'], weg) == 0; q.execute("update members set role='wart' where user_id=%s", (U['Ben'],)); assert rpc(U['Ben'], weg) == 1, 'Gerätewart darf Tags lösen'
    assert one("select count(*) from docs_history where col='regal' and op='delete' and id='t-A1B2C309'") == 1
    assert rpc(uid, "select count(*) from admin_members()") == 4 and denied(lambda: rpc(U['Cem'], "select count(*) from admin_members()"))
    before = one("select count(*) from docs_history"); assert before; print('Zusammen mit schema_sicherheit.sql ok')
rpc(uid, "select regal_weg(%s)", dev['id']); assert denied(lambda: rpc(None, "select regal_sync(%s)", dev['token'])), 'entferntes Terminal hat keinen Zugang'
OUT(); print('ALLES OK', flush=True)
if len(sys.argv) > 3: time.sleep(float(sys.argv[3]))
stub.kill()
