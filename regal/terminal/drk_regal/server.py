"""Abgleich mit Supabase. Ereignisse liegen in einer Warteschlange auf der Karte und gehen bei Netzausfall nicht verloren."""
import json
import os
import threading
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone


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
        self.url = cfg['url'].rstrip('/') + '/rest/v1/rpc/regal_sync'
        self.key, self.token = cfg['key'], cfg['token']
        self.qfile, self.dfile = os.path.join(folder, 'schlange.json'), os.path.join(folder, 'stand.json')
        self.queue = load_json(self.qfile, [])
        self.data = load_json(self.dfile, {'rev': '', 'boxes': [], 'tags': [], 'people': [], 'name': '', 'karenz': 10})
        self.lock, self.online, self.error, self.wake = threading.RLock(), False, '', threading.Event()

    def add(self, typ, ts, **kw):
        with self.lock:
            self.queue.append({'eid': str(uuid.uuid4()), 't': typ, 'ts': iso(ts), **kw})
            save_json(self.qfile, self.queue)
        self.wake.set()

    def sync(self, status=None):
        with self.lock:
            batch = self.queue[:200]
        body = json.dumps({'p_token': self.token, 'p_events': batch, 'p_status': status, 'p_rev': self.data['rev']}).encode()
        req = urllib.request.Request(self.url, body, {'Content-Type': 'application/json', 'apikey': self.key})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                res = json.load(r)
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
            new = {k: res[k] for k in ('boxes', 'tags', 'people', 'rev', 'name', 'karenz') if k in res}
            if any(self.data.get(k) != v for k, v in new.items()):
                self.data.update(new)
                save_json(self.dfile, self.data)
        self.online, self.error = True, ''
        return True
