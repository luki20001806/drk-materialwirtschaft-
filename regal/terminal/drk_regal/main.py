"""DRK Regal-Terminal: Empfänger, Abgleich und Anzeige in einem Programm."""
import asyncio
import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import funk, nfc
from .hw import Hw
from .logik import Logik
from .probe import Probe
from .server import Server, load_json, save_json

VERSION = '1.2'
TAKE_S = 900            # so lange nach "Boxen mitnehmen" zählen verschwindende Boxen zu dieser Person
TAKE_BOX_S = 3600       # gescannte Boxen: großzügiger, weil eindeutig
USER_S = 600            # spätestens dann wird abgemeldet (der Bildschirm meldet nach 2 Minuten Ruhe ab)
FORGET_S = 90           # so lange nach der letzten Abfahrt warten, bevor eine vergessene Box gemeldet wird
RANDOM_UID = 'Das geht nur mit einer NFC-Karte oder einem Anhänger, nicht mit Handy oder Bankkarte.'
WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'www')
log = logging.getLogger('regal')


class Terminal:
    def __init__(self, cfg, folder):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.stop, self.lock = folder, threading.Event(), threading.RLock()
        self.srv = Probe(folder) if cfg.get('probe') else Server(cfg, folder)
        self.sfile = os.path.join(folder, 'tags.json')
        self.saved = load_json(self.sfile, {})
        # Die Logik rechnet mit der Laufzeituhr: Stellt sich die Uhrzeit nach dem Start um, gibt es keinen Fehlalarm.
        self.logik = Logik(start=time.monotonic())
        self.scan = None                                # letzter NFC-Treffer für die Anzeige
        self.scan_n = 0
        self.hw = Hw(self.button)
        self.last_status, self.last_sent = 0, None
        self.user, self.user_t = None, 0                # angemeldete Person {id, name}
        self.wrong = {}                                 # Person -> (Fehlversuche, Zeit) für die Anmeldung ohne Netz
        self.takes = []                                 # "Boxen mitnehmen" der letzten Stunde, das neueste hinten
        self.tfile = os.path.join(folder, 'fahrten.json')
        self.trips = load_json(self.tfile, {})          # Tag -> {uid, wer, zweck, still}: wer hat die Box
        self.told, self.seen_ok = set(), set()          # vergessene Boxen: schon gepiept / weggetippt
        self.take_tags()

    @staticmethod
    def wall(m):
        return round(time.time() - time.monotonic() + m, 1)

    @staticmethod
    def mono(w):
        return w - time.time() + time.monotonic()

    @property
    def take(self):
        """Laufendes "Boxen mitnehmen" oder None."""
        return self.takes[-1] if self.takes and time.time() - self.takes[-1]['start'] < TAKE_S else None

    def take_for(self, box, ts):
        """Wer hat diese Box mitgenommen? Gescannte Boxen sind eindeutig, sonst zählt, wer zuletzt vor der Abfahrt angetippt hat."""
        for k in reversed(self.takes):
            if box in k['boxes'] and -120 <= ts - k['start'] <= TAKE_BOX_S:
                return k
        before = [k for k in self.takes if 0 <= ts - k['start'] <= TAKE_S]
        after = [k for k in self.takes if -120 <= ts - k['start'] < 0]      # Box schon in der Hand, dann erst angetippt
        return before[-1] if before else after[0] if after else None

    # ---- Funk ----
    def on_signal(self, tag, moves, moving, bat, dbm):
        with self.lock:
            self.logik.signal(tag, dbm, time.monotonic(), moves, moving, bat)

    def on_radio(self):
        with self.lock:
            self.logik.alive = time.monotonic()

    def is_deaf(self):
        return self.logik.fault == 'Empfänger hört nichts'

    def take_tags(self):
        with self.lock:
            ids = set()
            for t in self.srv.data['tags']:
                if t.get('art') == 'tag':
                    ids.add(t['tag'])
                    st = self.saved.get(t['tag'])
                    st = {**st, 'since': self.mono(st['since'])} if st and st.get('cal') == (t.get('cal') or '') else None
                    self.logik.assign(t['tag'], t.get('cal') or '', st)
            self.logik.drop(ids)
            self.logik.karenz_s = max(.02, float(self.srv.data.get('karenz') or 10)) * 60

    def tick(self):
        with self.lock:
            ev = self.logik.tick(time.monotonic())
            for typ, tag, ts in ev:
                log.info('%s %s', typ, tag)
                self.report(typ, tag, self.wall(ts))
            st = self.logik.state()
            if ev or st.keys() != self.saved.keys() or any(v['cal'] != self.saved[k]['cal'] or v['base0'] != self.saved[k].get('base0') or abs((v['base'] or 0) - (self.saved[k]['base'] or 0)) > 1 for k, v in st.items()):
                self.saved = {k: {**v, 'since': self.wall(v['since'])} for k, v in st.items()}
                save_json(self.sfile, self.saved)
        if any(e[0] == 'out' for e in ev):
            self.hw.beep(2)
        elif any(e[0] == 'in' for e in ev):
            self.hw.beep(1)
        keys = {f['key'] for f in self.forgotten()}
        if keys - self.told:
            self.hw.beep(4, .25)
        self.told, self.seen_ok = keys, self.seen_ok & keys     # bei der nächsten Fahrt wieder melden
        s = self.summary()
        self.hw.lamp('r' if self.logik.fault or s['post'] else 'y' if s['out'] or not self.srv.online else 'g')

    def report(self, typ, tag, ts):
        """Bewegung melden und, wenn bekannt, der Person zuordnen, die die Box mitgenommen hat."""
        trip = self.trips.get(tag) or {}
        if typ == 'out':
            box = next((t['box'] for t in self.srv.data['tags'] if t['tag'] == tag), None)
            k = self.take_for(box, ts)
            trip = {x: k[x] for x in ('uid', 'wer', 'zweck', 'still')} if k else {}
            self.trips[tag] = trip
        elif typ == 'used' and trip.get('still'):
            return                                      # nur aufgefüllt oder umgeräumt: keine Prüfung nötig
        elif typ == 'in':
            self.trips.pop(tag, None)
            trip = {}
        save_json(self.tfile, self.trips)
        self.srv.add(typ, ts, tag=tag, **({'uid': trip['uid'], 'zweck': trip['zweck']} if trip else {}))

    def forgotten(self):
        """Rollwagen ist weg, aber einzelne Boxen davon stehen noch im Regal."""
        now, groups, out = time.time(), {}, []
        for b in self.boxes():
            if b['tag'] and re.search('rollwagen', b.get('frn') or '', re.I):
                groups.setdefault(b['frn'], []).append(b)
        for frn, bs in groups.items():
            gone, rest = [b for b in bs if b['in'] is False], [b for b in bs if b['in']]
            if len(gone) < 2 or not rest or len(gone) < .6 * len(bs) or any(b['still'] for b in gone):
                continue
            if FORGET_S <= now - max(b['since'] for b in gone) <= 3600:
                out.append({'key': frn + '|' + ','.join(sorted(b['nr'] for b in rest)), 'frn': frn, 'nrs': [b['nr'] for b in rest]})
        return out

    # ---- Anmeldung ----
    def login(self, uid, pin):
        n, t = self.wrong.get(uid, (0, 0))
        if n >= 5 and time.monotonic() - t < 300:
            return {'error': 'Zu viele falsche Versuche. Bitte 5 Minuten warten.'}
        r = self.srv.login(uid, pin)                    # kann einige Sekunden dauern, deshalb ohne Sperre
        if 'error' in r:
            if r.get('falsch'):
                self.wrong[uid] = ((0 if n >= 5 else n) + 1, time.monotonic())
            return {'error': r['error']}
        self.wrong.pop(uid, None)
        self.user, self.user_t = {'id': r['id'], 'name': r['name']}, time.monotonic()
        self.hw.beep()
        return {'ok': True}

    def who(self):
        if self.user and time.monotonic() - self.user_t > USER_S:
            self.user = None
        return self.user

    # ---- Abgleich ----
    def status(self):
        with self.lock:
            neu = [{'tag': k, 'db': v[1], 'mv': v[2]} for k, v in sorted(self.logik.unknown.items(), key=lambda x: -x[1][1]) if v[1] > -75][:8]
            return {'ok': not self.logik.fault, 'ver': VERSION, 'neu': neu,
                    'bat': {k: round(t.bat, 1) for k, t in self.logik.tags.items() if t.bat}}

    def sync_loop(self):
        while not self.stop.is_set():
            st = self.status()
            key = json.dumps([st['ok'], sorted(n['tag'] for n in st['neu']), st['bat']])
            send = key != self.last_sent or time.time() - self.last_status > 300
            try:
                if self.srv.sync(st if send else None):
                    if send:
                        self.last_status, self.last_sent = time.time(), key
                    self.take_tags()
            except Exception:
                log.exception('Abgleich')
                self.srv.online = False
            if not self.srv.queue or not self.srv.online:
                self.srv.wake.wait(15)
            self.srv.wake.clear()

    # ---- Anzeige ----
    def boxes(self):
        with self.lock, self.srv.lock:
            by = {t['box']: t for t in self.srv.data['tags'] if t.get('art') == 'tag'}
            out = []
            for b in self.srv.data['boxes']:
                t = by.get(b['id']); s = self.logik.tags.get(t['tag']) if t else None
                trip = (self.trips.get(t['tag']) or {}) if t else {}
                out.append({**b, 'tag': t['tag'] if t else '', 'in': s.inside if s else None, 'since': self.wall(s.since) if s else 0,
                            'cal': bool(s and s.base is None), 'bat': s.bat if s else None,
                            'wer': trip.get('wer') or (t or {}).get('wer') or '', 'zweck': trip.get('zweck') or (t or {}).get('zweck') or '', 'still': bool(trip.get('still')), 'pending': any(e['t'] == 'check' and e['box'] == b['id'] for e in self.srv.queue)})
            return out

    def summary(self):
        b = self.boxes()
        return {'out': sum(x['in'] is False for x in b), 'in': sum(x['in'] is True for x in b), 'post': sum(bool(x.get('post')) for x in b), 'all': len(b)}

    def state(self):
        with self.lock:
            take = self.take
            return {'name': self.srv.data.get('name') or 'Lagerregal', 'online': self.srv.online, 'error': self.srv.error, 'fault': self.logik.fault,
                    'queue': len(self.srv.queue), 'boxes': self.boxes(), 'now': time.time(),
                    'people': [{'id': p['id'], 'name': p['name'], 'pin': p.get('pin'), 'karte': bool(p.get('karte'))} for p in self.srv.data['people']],
                    'user': self.who(), 'einsatz': self.srv.data.get('einsatz') or '', 'verlauf': self.srv.data.get('verlauf') or [] if self.user else [],
                    'take': {**take, 'boxes': sorted(take['boxes'])} if take else None, 'vergessen': [f for f in self.forgotten() if f['key'] not in self.seen_ok],
                    'nfc': {t['tag']: t['box'] for t in self.srv.data['tags'] if t.get('art') == 'nfc'},
                    'neu': self.status()['neu'], 'scan': self.scan, 'scanN': self.scan_n}

    @staticmethod
    def card(uid):
        return hashlib.sha256(('drk-regal:' + uid.upper()).encode()).hexdigest()

    @staticmethod
    def random_uid(uid):
        """Handys und Bankkarten zeigen bei jedem Anhalten eine andere, zufällige Nummer: 4 Byte, beginnend mit 08."""
        return len(uid) == 8 and uid.startswith('08')

    def on_uid(self, uid):
        p = next((p for p in self.srv.data['people'] if p.get('karte') == self.card(uid)), None)
        if p:                                           # Karte einer Person: anmelden, geht auch ohne Netz
            self.user, self.user_t = {'id': p['id'], 'name': p['name']}, time.monotonic()
            return self.hw.beep(2)
        self.scan, self.scan_n = uid, self.scan_n + 1
        self.hw.beep()

    def button(self):
        self.scan, self.scan_n = 'HOME', self.scan_n + 1

    def action(self, path, d):
        if path == '/api/login':
            return self.login(str(d.get('uid') or ''), str(d.get('pin') or '')[:12])
        if path == '/api/logout':
            self.user = None
            return {'ok': True}
        if path == '/api/gesehen':
            self.seen_ok.add(str(d.get('key') or '')[:400])
            return {'ok': True}
        user, now = self.who(), time.time()
        if not user:
            return {'error': 'Bitte zuerst anmelden', 'login': True}
        self.user_t = time.monotonic()
        by = {'uid': user['id']}
        if path == '/api/take':
            self.takes = [k for k in self.takes if now - k['start'] < TAKE_BOX_S + 600] + [
                {'uid': user['id'], 'wer': user['name'], 'zweck': str(d.get('zweck') or '')[:80], 'still': bool(d.get('still')), 'start': now, 'boxes': set()}]
            return {'ok': True}
        if path == '/api/takeend':                      # Abbrechen: nur das eigene
            if self.take and self.take['uid'] == user['id']:
                self.takes.pop()
            return {'ok': True}
        if path == '/api/karte':
            uid = str(d.get('karte') or '')[:40]
            if not uid or any(t['tag'] == uid for t in self.srv.data['tags']):
                return {'error': 'Dieser Aufkleber gehört zu einer Box'}
            if self.random_uid(uid):
                return {'error': RANDOM_UID}
            self.srv.add('karte', now, karte=self.card(uid), **by)
            return {'ok': True}
        box = next((b for b in self.srv.data['boxes'] if b['id'] == d.get('box')), None)
        if box is None:
            return {'error': 'Box nicht gefunden'}
        if path == '/api/takebox':
            take = self.take
            if not take or take['uid'] != user['id']:
                return {'error': 'Zeit abgelaufen. Bitte neu beginnen.'}
            take['boxes'] ^= {box['id']}
            self.hw.beep()
            return {'ok': True}
        with self.lock, self.srv.lock:
            tag = next((t['tag'] for t in self.srv.data['tags'] if t.get('art') == 'tag' and t['box'] == box['id']), None)
            if path == '/api/check':
                ist = {str(int(k)): max(0, int(v)) for k, v in (d.get('ist') or {}).items()}
                names = {k: box['lines'][int(k)]['i'] for k in ist if int(k) < len(box['lines'])}
                for k, v in ist.items():                # Anzeige sofort aktualisieren, auch ohne Netz
                    if k in names:
                        q = (re.search(r'(?:^|\s)(\d+)', str(box['lines'][int(k)].get('q') or '')) or [0, 0])[1]
                        box['lines'][int(k)]['n'] = '' if v >= int(q) else str(v)
                box['post'] = None
                self.srv.add('check', now, box=box['id'], ist=ist, names=names, **by)
            elif path == '/api/claim':
                if not tag or self.logik.tags.get(tag) is None or self.logik.tags[tag].inside is not False:
                    return {'error': 'Die Box steht im Regal'}
                if (self.trips.get(tag) or {}).get('uid'):
                    return {'error': 'Die Box ist schon jemandem zugeordnet'}
                zweck = str(d.get('zweck') or '')[:80]
                self.trips[tag] = {'uid': user['id'], 'wer': user['name'], 'zweck': zweck, 'still': bool(d.get('still'))}
                save_json(self.tfile, self.trips)
                self.srv.add('claim', now, box=box['id'], zweck=zweck, **by)
            elif path == '/api/assign':
                new = str(d.get('tag') or '')[:40]
                if not new:
                    return {'error': 'Kein Tag'}
                if d.get('art') == 'nfc' and self.random_uid(new):
                    return {'error': RANDOM_UID}
                self.srv.add('assign', now, box=box['id'], tag=new, art='nfc' if d.get('art') == 'nfc' else 'tag', **by)
            else:
                return {'error': 'unbekannt'}
        self.hw.beep()
        return {'ok': True}

    def serve(self, port):
        term = self

        class H(BaseHTTPRequestHandler):
            def send(self, code, body, typ='application/json'):
                self.send_response(code); self.send_header('Content-Type', typ + '; charset=utf-8')
                self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body)))
                self.end_headers(); self.wfile.write(body)

            def own(self):
                """Nur Aufrufe direkt auf diesem Gerät: Eine fremde Webseite kommt sonst über einen umgebogenen Namen an Namen und Boxen."""
                return (self.headers.get('Host') or '').split(':')[0] in ('127.0.0.1', 'localhost')

            def do_GET(self):
                if not self.own():
                    return self.send(403, b'{}')
                if self.path == '/api/state':
                    return self.send(200, json.dumps(term.state(), ensure_ascii=False).encode())
                if self.path.split('?')[0] == '/':
                    with open(os.path.join(WWW, 'index.html'), 'rb') as f:
                        return self.send(200, f.read(), 'text/html')
                self.send(404, b'{}')

            def do_POST(self):
                # Nur JSON von der eigenen Seite annehmen, damit keine fremde Webseite hier etwas auslösen kann
                if not self.own() or self.headers.get('Content-Type') != 'application/json' or int(self.headers.get('Content-Length') or 0) > 20000:
                    return self.send(400, b'{}')
                try:
                    r = term.action(self.path, json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                except (ValueError, KeyError, TypeError, AttributeError):
                    r = {'error': 'Ungültige Eingabe'}
                self.send(200 if 'ok' in r else 400, json.dumps(r, ensure_ascii=False).encode())

            def log_message(self, *a):
                pass
        self.http = ThreadingHTTPServer(('127.0.0.1', port), H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def tick_loop(self):
        while not self.stop.wait(1):
            try:
                self.tick()
            except Exception:
                log.exception('Takt')

    def run(self, port=8080):
        self.serve(port)
        for f in (self.sync_loop, self.tick_loop, lambda: nfc.run(self.on_uid, self.stop)):
            threading.Thread(target=f, daemon=True).start()
        asyncio.run(funk.run(self.on_signal, self.stop, self.is_deaf, self.on_radio))


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
    path = os.environ.get('DRK_REGAL_CONFIG', '/etc/drk-regal.json')
    cfg = load_json(path, None)
    if not cfg or not (cfg.get('probe') or all(cfg.get(k) for k in ('url', 'key', 'token'))):
        sys.exit(f'{path} fehlt oder ist unvollständig. Datei in der App unter Verpflegung, Lagerregal herunterladen.')
    Terminal(cfg, os.environ.get('DRK_REGAL_DATA', '/var/lib/drk-regal' + ('/probe' if cfg.get('probe') else ''))).run()


if __name__ == '__main__':
    main()
