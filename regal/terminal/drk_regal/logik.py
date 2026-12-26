"""Entscheidet anhand der Funksignale, ob eine Box im Regal steht. Reine Logik ohne Hardware, damit sie testbar ist.

Grundidee: Jede Box wird einmal an ihrem Platz eingelernt (mittlere Signalstärke). Danach gilt:
  draußen  = 3 Minuten nichts gehört, ODER das Signal ist deutlich schwächer als eingelernt und die Box wurde bewegt
  im Regal = Signal wieder etwa so stark wie eingelernt
Ist eine Box länger als die Karenzzeit draußen, gilt sie als benutzt.
"""
from collections import deque
from statistics import median

LOST_S = 180          # so lange nichts gehört = weg
WEAK_DB = 15          # so viel schwächer als eingelernt = vermutlich weg
NEAR_DB = 10          # höchstens so viel schwächer = steht am Platz
WEAK_S = 120          # so lange muss "schwach" anhalten (mit Bewegung)
WEAK_STILL_S = 900    # dasselbe für Tags ohne Bewegungssensor
NEAR_S = 20
LEVEL_S = 45          # Zeitfenster für die mittlere Signalstärke (muss kürzer sein als LOST_S)
MOVED_S = 900         # Bewegung gilt so lange als Anlass
CAL_S = 60            # Dauer des Einlernens
DEAF_S = 120          # gar kein Bluetooth-Signal von irgendwem = Empfänger gestört
MASS_MIN = 4          # verschwinden mindestens so viele Boxen, und zwar alle gleichzeitig, ist eher der Funk gestört ...
DRIFT_S = 86400       # so träge folgt der eingelernte Wert langsamen Änderungen (Batterie, Kälte, umgestellte Nachbarboxen) ...
DRIFT_DB = 6          # ... und höchstens so weit
MASS_S = 900          # ... dann erst nach dieser Zeit melden


class Tag:
    def __init__(self, tag, base=None, inside=None, since=0.0, used=False, cal='', base0=None):
        self.tag, self.base, self.inside, self.since, self.used, self.cal = tag, base, inside, since, used, cal
        self.base0 = base if base0 is None else base0       # Wert vom Einlernen
        self.rx = deque(maxlen=400)     # (Zeit, dBm)
        self.last = None                # zuletzt gehört
        self.moves = None
        self.moved = None               # letzte Bewegung
        self.has_motion = False
        self.moving = False
        self.bat = None
        self.weak_from = self.near_from = None
        self.cal_from = None

    def level(self, now, span):
        v = [r for t, r in self.rx if now - t <= span]
        return median(v) if len(v) >= 3 else None


class Logik:
    def __init__(self, karenz_s=600, start=0.0):
        self.tags, self.karenz_s, self.start = {}, karenz_s, start
        self.heard = start              # letztes Signal von irgendeinem Gerät
        self.unknown = {}               # tag -> (zuletzt, dBm, in Bewegung)
        self.fault, self.deaf = '', False
        self.last_tick = None
        self.alive = None               # Empfänger zuletzt erfolgreich (neu) gestartet

    def assign(self, tag, cal, state=None):
        """Zugeordneten Tag übernehmen. Neuer cal-Zeitstempel = neu einlernen."""
        t = self.tags.get(tag)
        if t is None:
            t = self.tags[tag] = Tag(tag, **(state or {}))
            self.unknown.pop(tag, None)
        if t.cal != cal:
            t.cal, t.cal_from, t.base, t.inside, t.used = cal, None, None, None, False
        return t

    def drop(self, keep):
        for k in [k for k in self.tags if k not in keep]:
            del self.tags[k]

    def signal(self, tag, dbm, now, moves=None, moving=False, bat=None):
        self.heard = now
        if tag is None:
            return
        t = self.tags.get(tag)
        if t is None:
            self.unknown[tag] = (now, dbm, moving)
            return
        t.rx.append((now, dbm)); t.last = now; t.moving = moving
        if bat:
            t.bat = bat
        if moves is not None:
            t.has_motion = True
            if moving or (t.moves is not None and moves != t.moves):
                t.moved = now
            t.moves = moves

    def tick(self, now):
        """Liefert Ereignisse: ('in'|'out'|'used', tag, Zeitpunkt)."""
        ev = []
        dt, self.last_tick = min(5, now - (self.last_tick or now)), now
        for k in [k for k, v in self.unknown.items() if now - v[0] > 60]:
            del self.unknown[k]
        if now - self.heard > DEAF_S:
            # Startet der Empfänger immer wieder sauber und bleibt es trotzdem still, sind die letzten Boxen wirklich weg.
            # Das gilt nur bei wenigen Boxen (zum Beispiel in der Probe). Ein ganzes volles Regal verschwindet nicht lautlos.
            quiet = self.alive is not None and self.alive - self.heard > MASS_S and sum(bool(t.inside) for t in self.tags.values()) < MASS_MIN
            if not quiet:
                self.fault, self.deaf = 'Empfänger hört nichts', True
                return ev
        elif self.deaf:                                         # nach einer Störung allen Tags wieder volle Zeit geben
            self.deaf, self.start = False, now
        lost = {t.tag for t in self.tags.values() if now - max(t.last or 0, self.start) > LOST_S}
        inside = [t for t in self.tags.values() if t.inside]
        mass = len(inside) >= MASS_MIN and all(now - max(t.last or 0, self.start) > 60 for t in inside)
        self.fault = 'Alle Tags gleichzeitig weg, prüfe Funk' if mass else ''
        for t in self.tags.values():
            if t.base is None:                                  # einlernen
                if t.last is not None and now - t.last < 30:
                    t.cal_from = t.cal_from or now
                    lv = t.level(now, CAL_S)
                    if now - t.cal_from >= CAL_S and lv is not None:
                        t.base = t.base0 = lv; self._set(t, True, now, ev)
                else:
                    t.cal_from = None
                continue
            lv = t.level(now, LEVEL_S)
            near = lv is not None and lv >= t.base - NEAR_DB
            weak = lv is not None and lv < t.base - WEAK_DB
            t.near_from = (t.near_from or now) if near else None
            t.weak_from = (t.weak_from or now) if weak else None
            if t.inside and near:
                b = t.base + (lv - t.base) * dt / DRIFT_S
                t.base = min(max(b, t.base0 - DRIFT_DB), t.base0 + DRIFT_DB)
            if t.inside is not False:
                gone = t.tag in lost and (not mass or now - max(t.last or 0, self.start) > MASS_S)
                moved = t.moved is not None and now - t.moved < MOVED_S
                far = weak and now - t.weak_from >= (WEAK_S if t.has_motion else WEAK_STILL_S) and (moved or not t.has_motion)
                if gone or far:
                    self._set(t, False, (t.last or now) if gone else t.weak_from, ev)
                elif t.inside is None and near and now - t.near_from >= NEAR_S:
                    self._set(t, True, now, ev)
            elif near and now - t.near_from >= NEAR_S:
                if not t.used and now - t.since >= self.karenz_s:   # Rückkehr nach der Karenz, aber vor dem nächsten Takt
                    t.used = True; ev.append(('used', t.tag, t.since))
                self._set(t, True, now, ev)
            if t.inside is False and not t.used and now - t.since >= self.karenz_s:
                t.used = True; ev.append(('used', t.tag, t.since))
        return ev

    @staticmethod
    def _set(t, inside, ts, ev):
        t.inside, t.since = inside, ts
        if inside:
            t.used = False
        ev.append(('in' if inside else 'out', t.tag, ts))

    def state(self):
        return {k: dict(base=t.base, base0=t.base0, inside=t.inside, since=t.since, used=t.used, cal=t.cal) for k, t in self.tags.items()}
