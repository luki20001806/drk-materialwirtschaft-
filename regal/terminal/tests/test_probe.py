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
