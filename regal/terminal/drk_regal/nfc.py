"""NFC-Leser PN532 über I2C (Schalter auf dem Modul: 1 = ON, 2 = OFF). Liest nur die Seriennummer des Aufklebers."""
import fcntl
import logging
import os
import time

log = logging.getLogger('nfc')
I2C_SLAVE, ADDR = 0x0703, 0x24


def frame(data):
    body = bytes([0xD4]) + bytes(data)
    return bytes([0, 0, 0xFF, len(body), -len(body) & 0xFF]) + body + bytes([-sum(body) & 0xFF, 0])


def parse(buf):
    """Antwortrahmen prüfen, Nutzdaten ab dem Befehlsbyte zurückgeben."""
    i = buf.find(b'\x00\xff')
    if i < 0 or len(buf) < i + 4:
        return None
    n = buf[i + 2]
    body = buf[i + 4:i + 4 + n]
    if (n + buf[i + 3]) & 0xFF or len(body) != n or len(buf) <= i + 4 + n or (sum(body) + buf[i + 4 + n]) & 0xFF or body[:1] != b'\xd5':
        return None
    return bytes(body[1:])


class PN532:
    def __init__(self, bus='/dev/i2c-1'):
        self.fd = os.open(bus, os.O_RDWR)
        fcntl.ioctl(self.fd, I2C_SLAVE, ADDR)
        self.wake()

    def wake(self):
        try:
            os.write(self.fd, b'\x00')
        except OSError:
            pass
        time.sleep(.02)
        if self.call([0x14, 1, 20, 0]) is None:         # SAMConfiguration: normaler Betrieb
            raise OSError('PN532 antwortet nicht')
        self.call([0x32, 5, 0xFF, 1, 1])                # nur kurz suchen, nicht endlos

    def _read(self, n, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                r = os.read(self.fd, n + 1)
                if r and r[0] & 1:
                    return r[1:]
            except OSError:
                pass
            time.sleep(.01)
        return None

    def call(self, cmd, timeout=.5):
        os.write(self.fd, frame(cmd))
        ack = self._read(6, .1)
        if ack is None or ack[:6] != b'\x00\x00\xff\x00\xff\x00':
            return None
        r = self._read(40, timeout)
        p = parse(r) if r else None
        return p if p and p[0] == cmd[0] + 1 else None

    def uid(self):
        r = self.call([0x4A, 1, 0])                     # InListPassiveTarget, 106 kbit/s Typ A
        if not r or len(r) < 7 or r[1] < 1:
            return None
        return r[7:7 + r[6]].hex().upper() or None


def run(on_uid, stop):
    """Eigener Thread. Ohne Leser einfach still bleiben und jede Minute neu versuchen."""
    dev, last, gone = None, None, 0
    while not stop.is_set():
        try:
            dev = dev or PN532()
            u = dev.uid()
            if u and u != last:
                on_uid(u)
            gone = 0 if u else gone + 1
            last = u or (last if gone < 4 else None)
            time.sleep(.25)
        except OSError as e:
            if dev:
                log.warning('NFC: %s', e)
                try:
                    os.close(dev.fd)
                except OSError:
                    pass
            dev = None
            stop.wait(60)
