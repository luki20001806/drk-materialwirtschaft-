"""Probebetrieb: ein ganzer Durchlauf ohne Datenbank und ohne Netz."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from drk_regal.main import Terminal


def test_probe(tmp_path):
    t = Terminal({'probe': True}, str(tmp_path))
    assert t.srv.sync() and len(t.srv.data['boxes']) > 30
    box = t.srv.data['boxes'][0]['id']
    assert t.action('/api/assign', {'box': box, 'tag': 'AA'})['login']
    assert 'error' in t.action('/api/login', {'uid': 'p1', 'pin': '1111'})
    assert t.action('/api/login', {'uid': 'p1', 'pin': '4711'}) == {'ok': True}
    t.action('/api/assign', {'box': box, 'tag': 'AA'}); t.srv.sync(); t.take_tags()
    t.report('in', 'AA', time.time())
    t.action('/api/take', {'zweck': 'Einsatz'})
    t.report('out', 'AA', time.time()); t.report('used', 'AA', time.time()); t.srv.sync()
    b = t.srv.data['boxes'][0]
    assert b['post'] == {**b['post'], 'why': 'Einsatz', 'by': 'Test Eins'} and t.srv.data['tags'][0]['wer'] == 'Test Eins'
    t.action('/api/check', {'box': box, 'ist': {'0': 0}}); t.srv.sync()
    b = t.srv.data['boxes'][0]
    assert b['post'] is None and b['lines'][0]['n'] == '0' and [x['was'] for x in t.srv.data['verlauf']] == ['check', 'out', 'assign']
    assert '0 statt' in t.srv.data['verlauf'][0]['txt'] and not t.srv.queue
    assert len(Terminal({'probe': True}, str(tmp_path)).srv.db['log']) == 3     # übersteht einen Neustart


def anmelden(t, uid):
    assert t.action('/api/login', {'uid': uid, 'pin': {'p1': '4711', 'p2': '8462'}[uid]}) == {'ok': True}


def test_zwei_personen_nehmen_boxen(tmp_path):
    t = Terminal({'probe': True}, str(tmp_path)); t.srv.sync(); b = [x['id'] for x in t.srv.data['boxes'][:4]]; anmelden(t, 'p1')
    for i in range(4): t.action('/api/assign', {'box': b[i], 'tag': f'T{i}'})
    t.srv.sync(); t.take_tags(); now = time.time()
    t.action('/api/take', {'zweck': 'Einsatz'}); t.action('/api/takebox', {'box': b[0]}); t.takes[0]['start'] = now - 300
    anmelden(t, 'p2'); t.action('/api/take', {'zweck': 'Übung'}); t.takes[1]['start'] = now - 100
    assert t.take_for(b[0], now - 50)['uid'] == 'p1'        # gescannt: eindeutig
    assert t.take_for(b[1], now - 200)['uid'] == 'p1'       # weg, bevor die zweite Person kam, aber erst später bemerkt
    assert t.take_for(b[2], now - 50)['uid'] == 'p2'
    assert t.take_for(b[3], now - 350)['uid'] == 'p1' and t.take_for(b[3], now - 900) is None
    anmelden(t, 'p1'); t.action('/api/takeend', {}); assert len(t.takes) == 2       # fremdes Mitnehmen bleibt
    anmelden(t, 'p2'); t.action('/api/takeend', {}); assert len(t.takes) == 1


def test_uhrzeit_wird_nachgerechnet():
    from drk_regal import server
    e = {'eid': 'x', 't': 'out', 'ts': '1970-01-01T00:00:00.000Z', 'boot': server.BOOT, 'lauf': time.monotonic() - 60}
    r = server.real_ts(e); assert abs(server.datetime.fromisoformat(r['ts'].replace('Z', '+00:00')).timestamp() - time.time() + 60) < 1 and set(r) == {'eid', 't', 'ts'}
    assert server.real_ts({**e, 'boot': 'alt'})['ts'].startswith('1970')


def test_handy_taugt_nicht_als_karte(tmp_path):
    t = Terminal({'probe': True}, str(tmp_path)); t.srv.sync(); anmelden(t, 'p1')
    assert 'Handy' in t.action('/api/karte', {'karte': '08A1B2C3'})['error'] and t.action('/api/karte', {'karte': '04A1B2C3D4E5F6'}) == {'ok': True}
