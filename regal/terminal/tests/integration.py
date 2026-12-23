"""Durchlauf Funk -> Terminal -> Datenbank. Braucht lokales Postgres mit schema.sql und schema_regal.sql.
Aufruf: python3 tests/integration.py <dsn> <egb.json> [Sekunden weiterlaufen]"""
import atexit, json, os, random, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import psycopg2
from drk_regal import logik, main
DSN, EGB = sys.argv[1:3]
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

stub = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), 'server_stub.py'), DSN, '8099']); time.sleep(1)
atexit.register(lambda: stub.kill()); tmp = tempfile.mkdtemp(); T = main.Terminal({'url': 'http://127.0.0.1:8099', 'key': 'k', 'token': dev['token']}, tmp)
T.serve(8080)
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
    r = urllib.request.Request('http://127.0.0.1:8080' + p, json.dumps(d).encode() if d is not None else None, {'Content-Type': ct})
    try: return json.load(urllib.request.urlopen(r))
    except urllib.error.HTTPError as e: return {'code': e.code}
box = lambda i: one("select data from docs where col='boxes' and id=%s", f'mkbox{i:02d}ab')
tag = lambda i: one("select data from docs where col='regal' and id=%s", f't-A1B2C3{i:02X}')
wait(lambda: len(T.srv.data['boxes']) == len(boxes), what='Boxen geladen'); assert T.srv.data['people'] == ['Anna Beispiel', 'Ben Muster', 'Cem Test']
assert http('/api/assign', dict(box='mkbox00ab', tag='A1B2C300'), ct='text/plain') == {'code': 400}
for n in range(len(boxes)): assert http('/api/assign', dict(box=f'mkbox{n:02d}ab', tag=f'A1B2C3{n:02X}'))['ok']
wait(lambda: tag(len(boxes) - 1) and tag(len(boxes) - 1).get('in') is True and tag(0)['in'] is True, 40, 'eingelernt'); print('Zuordnen und Einlernen ok')
wait(lambda: any(n['tag'] == f'A1B2C3{len(boxes):02X}' for n in (one("select data->'neu' from docs where id like 'g-%%'") or [])), 20, 'neuer Tag in App')
q.execute("update docs set data = data || '{\"karenz\":0.05}' where id like 'g-%%'")
q.execute("insert into docs(col,id,data) values('missions','m1','{\"active\":true,\"name\":\"Hochwasser Ermstal\"}')")
back = [sig[f'A1B2C3{n:02X}'][0] for n in (3, 4, 5)]
for n in (3, 4, 5): sig[f'A1B2C3{n:02X}'][:2] = [None, 1]
time.sleep(1); wait(lambda: all(box(n)['post'] for n in (3, 4, 5)), 40, 'post'); b = box(3)
assert b['post']['why'] == 'Hochwasser Ermstal' and b['ev'][-1]['by'] == 'Regal' and tag(3)['in'] is False and not box(6)['post']; print('Verlassen -> automatisch prüfen ok')
sig['A1B2C303'][0] = back[0]; wait(lambda: tag(3)['in'] is True, 20, 'zurück'); assert box(3)['post'], 'bleibt nach Rückkehr auf der Liste'
stub.kill(); stub.wait()
assert http('/api/check', dict(box='mkbox03ab', ist={'0': 0}, by='Ben Muster'))['ok']; T.srv.wake.set(); wait(lambda: not T.srv.online, 10, 'offline'); assert len(T.srv.queue) == 1 and box(3)['post']
assert not next(x for x in http('/api/state')['boxes'] if x['id'] == 'mkbox03ab')['post']
stub = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), 'server_stub.py'), DSN, '8099'])
time.sleep(1); T.srv.wake.set(); wait(lambda: not box(3)['post'], 25, 'nachgeliefert'); b = box(3)
assert b['lines'][0]['n'] == '0' and b['chkBy'] == 'Ben Muster' and b['ev'][-1]['t'] == 'Nach Einsatz kontrolliert, Fehlendes auf Einkaufsliste · Hochwasser Ermstal', b; print('Offline-Kontrolle nachgeliefert ok')
n = len(box(3)['ev']); ev = {'eid': '11111111-1111-1111-1111-111111111111', 't': 'check', 'ts': '2026-12-24T00:00:00Z', 'box': 'mkbox04ab', 'ist': {}, 'names': {}, 'by': 'x'}
for _ in range(2): rpc(None, "select regal_sync(%s, %s)", dev['token'], json.dumps([ev, {'eid': '22222222-2222-2222-2222-222222222222', 't': 'check', 'ts': 'kaputt'}]))
assert sum(e['by'] == 'x' for e in box(4)['ev']) == 1; print('Doppelte und kaputte Ereignisse ok')
rev = T.srv.data['rev']; assert 'boxes' not in rpc(None, "select regal_sync(%s,'[]',null,%s)", dev['token'], rpc(None, "select regal_sync(%s)", dev['token'])['rev']); print('Sparsamer Abgleich ok')
print('ALLES OK', flush=True)
if len(sys.argv) > 3: time.sleep(float(sys.argv[3]))
stub.kill()
