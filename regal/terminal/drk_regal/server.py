"""Abgleich mit Supabase. Ereignisse liegen in einer Warteschlange auf der Karte und gehen bei Netzausfall nicht verloren."""
import hashlib
import hmac
import json
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone


with open('/proc/sys/kernel/random/boot_id') as _f:
    BOOT = _f.read().strip()


def real_ts(e):
    """Ereignis zum Senden vorbereiten. Der Pi hat keine Uhr mit Batterie: Stimmte die Uhrzeit beim Ereignis noch nicht,
    wird sie aus der Laufzeit nachgerechnet, solange der Pi nicht neu gestartet wurde."""
    out = {k: v for k, v in e.items() if k not in ('boot', 'lauf')}
    if e.get('boot') == BOOT:
        out['ts'] = iso(time.time() - time.monotonic() + e['lauf'])
    return out


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def save_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def load_json(path, default):
    try:
        with open(path, encoding='utf8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


class Server:
    def __init__(self, cfg, folder):
        self.url = cfg['url'].rstrip('/') + '/rest/v1/rpc/'
        self.key, self.token = cfg['key'], cfg['token']
        self.qfile, self.dfile = os.path.join(folder, 'schlange.json'), os.path.join(folder, 'stand.json')
        self.pfile = os.path.join(folder, 'pins.json')
        self.pins = load_json(self.pfile, {})           # nur für die Anmeldung ohne Netz: Hash der zuletzt richtigen PIN
        self.queue = load_json(self.qfile, [])
        self.data = load_json(self.dfile, {'rev': '', 'boxes': [], 'tags': [], 'people': [], 'name': '', 'karenz': 10})
        if self.data['people'] and not isinstance(self.data['people'][0], dict):
            self.data.update(people=[], rev='')         # Stand einer älteren Version
        self.lock, self.online, self.error, self.wake = threading.RLock(), False, '', threading.Event()

    def add(self, typ, ts, **kw):
        with self.lock:
            self.queue.append({'eid': str(uuid.uuid4()), 't': typ, 'ts': iso(ts), 'boot': BOOT, 'lauf': ts - time.time() + time.monotonic(), **kw})
            save_json(self.qfile, self.queue)
        self.wake.set()

    def call(self, name, body):
        req = urllib.request.Request(self.url + name, json.dumps(body).encode(), {'Content-Type': 'application/json', 'apikey': self.key})
        with urllib.request.urlopen(req, timeout=20 if name == 'regal_sync' else 6) as r:
            return json.load(r)

    @staticmethod
    def pin_hash(pin, salt):
        return hashlib.scrypt(pin.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex()

    def login(self, uid, pin):
        """PIN prüfen, wenn möglich beim Server. Ohne Netz gegen den Hash der letzten erfolgreichen Anmeldung."""
        p = next((x for x in self.data['people'] if x['id'] == uid), None)
        if p is None:
            return {'error': 'Diese Person ist nicht freigeschaltet.'}
        try:
            r = self.call('regal_login', {'p_token': self.token, 'p_uid': uid, 'p_pin': pin})
        except (OSError, ValueError) as e:              # Netz weg oder Server gestört (5xx)
            if isinstance(e, urllib.error.HTTPError) and e.code < 500:
                return {'error': 'Der Server lehnt die Anmeldung ab.'}
            c = self.pins.get(uid)
            if not c or c['stand'] != p.get('stand'):
                return {'error': 'Kein Netz. Ohne Netz geht nur, wer sich hier schon einmal angemeldet hat.'}
            if not hmac.compare_digest(c['hash'], self.pin_hash(pin, c['salt'])):
                return {'error': 'Die PIN stimmt nicht.', 'falsch': True}
            return {'id': uid, 'name': p['name']}
        if 'error' not in r:
            salt = os.urandom(16).hex()
            self.pins[uid] = {'salt': salt, 'hash': self.pin_hash(pin, salt), 'stand': r['stand']}
            save_json(self.pfile, self.pins)
        return r

    def sync(self, status=None):
        with self.lock:
            batch = [real_ts(e) for e in self.queue[:200]]
        try:
            res = self.call('regal_sync', {'p_token': self.token, 'p_events': batch, 'p_status': status, 'p_rev': self.data['rev']})
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors='replace')
            self.online = False
            self.error = 'Schlüssel ungültig. In der App ein neues Terminal anlegen.' if '28000' in txt or 'Unbekanntes Terminal' in txt \
                else 'schema_regal.sql in Supabase noch nicht ausgeführt.' if 'PGRST202' in txt else f'Server meldet Fehler {e.code}'
            return False
        except (OSError, ValueError):
            self.online, self.error = False, 'Keine Verbindung zum Internet'
            return False
        with self.lock:
            done = set(res.get('done') or [])
            if done:
                self.queue = [e for e in self.queue if e['eid'] not in done]
                save_json(self.qfile, self.queue)
            new = {k: res[k] for k in ('boxes', 'tags', 'people', 'einsatz', 'verlauf', 'rev', 'name', 'karenz') if k in res}
            if any(self.data.get(k) != v for k, v in new.items()):
                self.data.update(new)
                save_json(self.dfile, self.data)
        self.online, self.error = True, ''
        return True
