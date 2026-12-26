import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from drk_regal import funk, nfc
from drk_regal.logik import Logik


class Sim:
    """36 Boxen mit schwankendem Signal (Standardabweichung 5 dB), Zeit im Sekundentakt."""
    def __init__(self, n=36, seed=1, start=1000):
        self.r = random.Random(seed); self.t = start; self.l = Logik(600, start); self.ev = []
        self.db = {f'T{i}': -60 - i % 20 for i in range(n)}; self.moves = dict.fromkeys(self.db, 0)
        for k in self.db: self.l.assign(k, 'c1')

    def run(self, s, moving=(), foreign=True):
        for _ in range(int(s)):
            self.t += 1
            if foreign: self.l.signal(None, -80, self.t)
            for k, d in self.db.items():
                if d is None or self.r.random() > (.7 if k in moving else .25): continue
                self.l.signal(k, d + self.r.gauss(0, 5), self.t, self.moves[k], k in moving, 3.0)
            self.ev += [(e[0], e[1]) for e in self.l.tick(self.t)]
        out, self.ev = self.ev, []
        return out


def test_einlernen_und_drei_stunden_ruhe():
    s = Sim()
    e = s.run(120); assert sorted(e) == sorted(('in', k) for k in s.db)
    assert s.run(3 * 3600) == []

def test_box_faehrt_weg_und_kommt_zurueck():
    s = Sim(); s.run(120); d = s.db['T3']
    s.moves['T3'] += 1; s.run(20, ('T3',)); s.db['T3'] = None
    e = s.run(300); assert e == [('out', 'T3')]
    assert s.run(600) == [('used', 'T3')]
    assert s.run(3600) == []
    s.db['T3'] = d; assert s.run(120) == [('in', 'T3')]
    assert s.run(3600) == []

def test_box_steht_schwach_hoerbar_im_fahrzeug():
    s = Sim(); s.run(120); s.moves['T5'] += 1; s.db['T5'] -= 25; s.run(5, ('T5',))
    assert s.run(400) == [('out', 'T5')]

def test_jemand_steht_davor_ohne_bewegung_der_box():
    s = Sim(); s.run(120); s.db['T5'] -= 25
    assert s.run(1800) == []

def test_kurz_herausgenommen_zaehlt_nicht_als_benutzt():
    s = Sim(); s.run(120); d = s.db['T1']; s.db['T1'] = None; s.moves['T1'] += 1
    assert s.run(400) == [('out', 'T1')]
    s.db['T1'] = d; assert s.run(300) == [('in', 'T1')]

def test_empfaenger_gestoert_meldet_nichts():
    s = Sim(); s.run(120); k = dict(s.db); s.db = dict.fromkeys(s.db)
    assert s.run(1800, foreign=False) == []; assert s.l.fault
    s.db = k; assert s.run(200) == []; assert not s.l.fault

def test_alle_gleichzeitig_weg_erst_nach_15_minuten():
    s = Sim(); s.run(120); s.db = dict.fromkeys(s.db)
    assert s.run(600) == []; assert s.l.fault
    assert len([e for e in s.run(600) if e[0] == 'out']) == 36

def test_ganzer_rollwagen_weg():
    s = Sim(); s.run(120)
    for i in range(6): s.db[f'T{i}'] = None; s.moves[f'T{i}'] += 1
    assert sorted(s.run(300)) == [('out', f'T{i}') for i in range(6)]

def test_neustart_waehrend_box_draussen():
    s = Sim(); s.run(120); s.db['T2'] = None; s.moves['T2'] += 1; s.run(300)
    st = s.l.state(); s.l = Logik(600, s.t)
    for k, v in st.items(): s.l.assign(k, 'c1', v)
    assert s.run(900) == [('used', 'T2')]

def test_paket_aus_dem_chip_simulator():
    raw = bytes.fromhex('4452 01 00000000 00 0100 01')          # aufgezeichnet aus der Firmware im Emulator (nach der Firmen-Kennung)
    assert funk.decode({0xFFFF: raw}) == ('00000000', 1, True, None)
    assert funk.decode({0xFFFF: bytes.fromhex('445201A1B2C3D4960000 00')}) == ('A1B2C3D4', 0, False, 3.0)
    ib = bytes.fromhex('0215' + '00112233445566778899AABBCCDDEEFF' + '00010002' + 'C5')
    assert funk.decode({0x004C: ib}) == ('IB-CCDDEEFF00010002', None, False, None)
    assert funk.decode({0x004C: b'\x10\x05abc'}) is None

def test_nfc_rahmen():
    assert nfc.frame([0x4A, 1, 0]) == bytes.fromhex('0000FF04FCD44A0100E100')
    body = bytes.fromhex('D54B0101004400 07 04A1B2C3D4E5F6'.replace(' ', '')); f = b'\0\0\xff' + bytes([len(body), -len(body) & 255]) + body + bytes([-sum(body) & 255, 0])
    p = nfc.parse(f + b'\0' * 8); assert p[7:7 + p[6]].hex().upper() == '04A1B2C3D4E5F6'
    assert nfc.parse(f[:-3] + b'\x01\x02\x03') is None

def test_alle_drei_boxen_der_probe_weg_und_kein_fremdes_signal():
    s = Sim(3); s.run(120); s.db = dict.fromkeys(s.db); s.l.alive = 0
    assert s.run(600, foreign=False) == []; assert s.l.fault          # könnte auch der Empfänger sein
    for _ in range(12): s.l.alive = s.t; s.run(30, foreign=False)
    assert s.l.fault == '' and all(t.inside is False for t in s.l.tags.values())

def test_volles_regal_verschwindet_nicht_lautlos():
    s = Sim(); s.run(120); s.db = dict.fromkeys(s.db)
    for _ in range(60): s.l.alive = s.t; assert s.run(30, foreign=False) == []
    assert s.l.fault

def test_langsame_aenderung_wird_mitgelernt():
    s = Sim(4); s.run(120); b = s.l.tags['T1'].base0
    for _ in range(40): s.db['T1'] -= .3; assert s.run(7200) == []          # 12 dB schwächer über gut 3 Tage
    assert b - 6 <= s.l.tags['T1'].base < b - 5
    s.moves['T1'] += 1; s.db['T1'] = None; assert ('out', 'T1') in s.run(300)

def test_alter_speicherstand_ohne_base0():
    l = Logik(600, 0); l.assign('A', 'c', dict(base=-60, inside=True, since=0, used=False, cal='c')); assert l.tags['A'].base0 == -60
