"""Probebetrieb: ersetzt die Datenbank durch eine Datei auf dem Gerät. App und Website bleiben unberührt.

Verhält sich wie regal_sync und regal_login in schema_regal.sql, nur mit Beispielboxen und zwei Testpersonen."""
import os
import re
import time

from .server import Server, load_json, save_json

LEUTE = {'p1': ('Test Eins', '4711'), 'p2': ('Test Zwei', '8462')}


class Probe(Server):
    def __init__(self, folder):
        super().__init__({'url': '', 'key': '', 'token': ''}, folder)
        self.file = os.path.join(folder, 'probe.json')
        self.db = load_json(self.file, None) or {'n': 0, 'tags': {}, 'karten': {}, 'log': [], 'boxes': load_json(os.path.join(os.path.dirname(__file__), 'probe_boxen.json'), [])}

    def call(self, name, d):
        if name == 'regal_login':
            p = LEUTE.get(d['p_uid'])
            return {'id': d['p_uid'], 'name': p[0], 'stand': '1'} if p and p[1] == d['p_pin'] else {'error': 'Die PIN stimmt nicht.'}
        for e in d['p_events']:
            try:
                self.event(e)
            except (KeyError, ValueError, TypeError, IndexError):
                pass
        if d['p_events']:
            self.db['n'] += 1
            self.db['log'] = self.db['log'][:500]
            save_json(self.file, self.db)
        r = {'rev': str(self.db['n']), 'done': [e['eid'] for e in d['p_events']], 'name': 'Probebetrieb', 'karenz': 10}
        if r['rev'] != d['p_rev']:
            r.update(boxes=self.db['boxes'], tags=list(self.db['tags'].values()), einsatz='', verlauf=self.db['log'][:60],
                     people=[{'id': k, 'name': v[0], 'pin': True, 'karte': self.db['karten'].get(k), 'stand': '1'} for k, v in LEUTE.items()])
        return r

    def log(self, ts, wer, was, box, txt=''):
        self.db['log'].insert(0, {'ts': ts, 'wer': wer, 'was': was, 'nr': box['nr'], 'txt': txt})

    def event(self, e):
        k, ts, wer, tags = e['t'], e['ts'], LEUTE.get(e.get('uid'), ('',))[0], self.db['tags']
        if k == 'karte':
            self.db['karten'] = {p: c for p, c in self.db['karten'].items() if c != e['karte']} | {e['uid']: e['karte']}
            return
        t = tags.get(e.get('tag'))
        if k in ('in', 'out', 'used') and not t:
            return
        box = next(b for b in self.db['boxes'] if b['id'] == (t['box'] if k in ('in', 'out', 'used') else e['box']))
        if k in ('in', 'out'):
            if k == 'out' or t['in'] is False:
                self.log(ts, wer if k == 'out' else '', k, box, e.get('zweck', '') if k == 'out' else '')
            t.update({'in': k == 'in', 'since': ts, 'wer': wer if k == 'out' else '', 'zweck': e.get('zweck', '') if k == 'out' else ''})
        elif k == 'used' and not box['post']:
            box['post'] = {'why': e.get('zweck') or t.get('zweck') or 'Regal verlassen', 'd': time.strftime('%Y-%m-%d'), 'by': wer or 'Regal'}
        elif k == 'claim':
            t = next(x for x in tags.values() if x['box'] == box['id'])
            t.update(wer=wer, zweck=e.get('zweck', ''))
            self.log(ts, wer, k, box, e.get('zweck', ''))
        elif k == 'assign':
            if e['art'] == 'tag':
                self.db['tags'] = tags = {x: v for x, v in tags.items() if v['box'] != box['id'] or v['art'] != 'tag'}
            tags[e['tag']] = {'art': e['art'], 'tag': e['tag'], 'box': box['id'], 'cal': ts, 'in': None, 'since': ts}
            self.log(ts, wer, k, box, 'NFC-Aufkleber' if e['art'] == 'nfc' else 'Funk-Tag ' + e['tag'])
        elif k == 'check':
            fehlt = []
            for i, n in e['ist'].items():
                z = box['lines'][int(i)]
                soll = int((re.search(r'(?:^|\s)(\d+)', z['q'] or '') or [0, 0])[1])
                z['n'] = '' if n >= soll else str(n)
                if n < soll:
                    fehlt.append(f"{z['i']} {n} statt {soll}")
            box['post'] = None
            self.log(ts, wer, k, box, ', '.join(fehlt))
