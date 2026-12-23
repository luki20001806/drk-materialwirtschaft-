"""DRK Regal-Terminal: Empfänger, Abgleich und Anzeige in einem Programm."""
import asyncio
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
from .server import Server, load_json, save_json

VERSION = '1.0'
WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'www')
log = logging.getLogger('regal')


class Terminal:
    def __init__(self, cfg, folder):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.stop, self.lock = folder, threading.Event(), threading.RLock()
        self.srv = Server(cfg, folder)
        self.sfile = os.path.join(folder, 'tags.json')
        self.saved = load_json(self.sfile, {})
        # Die Logik rechnet mit der Laufzeituhr: Stellt sich die Uhrzeit nach dem Start um, gibt es keinen Fehlalarm.
        self.logik = Logik(start=time.monotonic())
        self.scan = None                                # letzter NFC-Treffer für die Anzeige
        self.scan_n = 0
        self.hw = Hw(self.button)
        self.last_status, self.last_sent = 0, None
        self.take_tags()

    @staticmethod
    def wall(m):
        return round(time.time() - time.monotonic() + m, 1)

    @staticmethod
    def mono(w):
        return w - time.time() + time.monotonic()

    # ---- Funk ----
    def on_signal(self, tag, moves, moving, bat, dbm):
        with self.lock:
            self.logik.signal(tag, dbm, time.monotonic(), moves, moving, bat)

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
                self.srv.add(typ, self.wall(ts), tag=tag)
            st = self.logik.state()
            if ev or st.keys() != self.saved.keys() or any((v['base'], v['cal']) != (self.saved[k]['base'], self.saved[k]['cal']) for k, v in st.items()):
                self.saved = {k: {**v, 'since': self.wall(v['since'])} for k, v in st.items()}
                save_json(self.sfile, self.saved)
        if any(e[0] == 'out' for e in ev):
            self.hw.beep(2)
        elif any(e[0] == 'in' for e in ev):
            self.hw.beep(1)
        s = self.summary()
        self.hw.lamp('r' if self.logik.fault or s['post'] else 'y' if s['out'] or not self.srv.online else 'g')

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
                out.append({**b, 'tag': t['tag'] if t else '', 'in': s.inside if s else None, 'since': self.wall(s.since) if s else 0,
                            'cal': bool(s and s.base is None), 'bat': s.bat if s else None, 'pending': any(e['t'] == 'check' and e['box'] == b['id'] for e in self.srv.queue)})
            return out

    def summary(self):
        b = self.boxes()
        return {'out': sum(x['in'] is False for x in b), 'in': sum(x['in'] is True for x in b), 'post': sum(bool(x.get('post')) for x in b), 'all': len(b)}

    def state(self):
        with self.lock:
            return {'name': self.srv.data.get('name') or 'Lagerregal', 'online': self.srv.online, 'error': self.srv.error, 'fault': self.logik.fault,
                    'queue': len(self.srv.queue), 'boxes': self.boxes(), 'people': self.srv.data['people'], 'now': time.time(),
                    'nfc': {t['tag']: t['box'] for t in self.srv.data['tags'] if t.get('art') == 'nfc'},
                    'neu': self.status()['neu'], 'scan': self.scan, 'scanN': self.scan_n}

    def on_uid(self, uid):
        self.scan, self.scan_n = uid, self.scan_n + 1
        self.hw.beep()

    def button(self):
        self.scan, self.scan_n = 'HOME', self.scan_n + 1

    def action(self, path, d):
        box = next((b for b in self.srv.data['boxes'] if b['id'] == d.get('box')), None)
        if box is None:
            return {'error': 'Box nicht gefunden'}
        now = time.time()
        with self.srv.lock:
            if path == '/api/check':
                ist = {str(int(k)): max(0, int(v)) for k, v in (d.get('ist') or {}).items()}
                names = {k: box['lines'][int(k)]['i'] for k in ist if int(k) < len(box['lines'])}
                for k, v in ist.items():                # Anzeige sofort aktualisieren, auch ohne Netz
                    if k in names:
                        q = (re.search(r'(?:^|\s)(\d+)', str(box['lines'][int(k)].get('q') or '')) or [0, 0])[1]
                        box['lines'][int(k)]['n'] = '' if v >= int(q) else str(v)
                box['post'] = None
                self.srv.add('check', now, box=box['id'], ist=ist, names=names, by=str(d.get('by') or '')[:60])
            elif path == '/api/assign':
                tag = str(d.get('tag') or '')[:40]
                if not tag:
                    return {'error': 'Kein Tag'}
                self.srv.add('assign', now, box=box['id'], tag=tag, art='nfc' if d.get('art') == 'nfc' else 'tag')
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

            def do_GET(self):
                if self.path == '/api/state':
                    return self.send(200, json.dumps(term.state(), ensure_ascii=False).encode())
                if self.path.split('?')[0] == '/':
                    with open(os.path.join(WWW, 'index.html'), 'rb') as f:
                        return self.send(200, f.read(), 'text/html')
                self.send(404, b'{}')

            def do_POST(self):
                # Nur JSON von der eigenen Seite annehmen, damit keine fremde Webseite hier etwas auslösen kann
                if self.headers.get('Content-Type') != 'application/json' or int(self.headers.get('Content-Length') or 0) > 20000:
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
        asyncio.run(funk.run(self.on_signal, self.stop, self.is_deaf))


def main():
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
    path = os.environ.get('DRK_REGAL_CONFIG', '/etc/drk-regal.json')
    cfg = load_json(path, None)
    if not cfg or not all(cfg.get(k) for k in ('url', 'key', 'token')):
        sys.exit(f'{path} fehlt oder ist unvollständig. Datei in der App unter Verpflegung > Regal herunterladen.')
    Terminal(cfg, os.environ.get('DRK_REGAL_DATA', '/var/lib/drk-regal')).run()


if __name__ == '__main__':
    main()
