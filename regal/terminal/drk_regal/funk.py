"""Bluetooth-Empfang: eigene DRK-Kisten-Tags und fertige iBeacons."""
import asyncio
import logging

log = logging.getLogger('funk')
OWN, APPLE = 0xFFFF, 0x004C


def decode(mfr):
    """Herstellerdaten -> (Tag-Nummer, Bewegungszähler, in Bewegung, Batterie in Volt) oder None."""
    d = mfr.get(OWN)
    if d and len(d) >= 11 and d[:2] == b'DR' and d[2] == 1:
        return d[3:7].hex().upper(), int.from_bytes(d[8:10], 'little'), bool(d[10] & 1), round(d[7] * .02, 2) or None
    d = mfr.get(APPLE)
    if d and len(d) >= 23 and d[:2] == b'\x02\x15':
        return 'IB-' + (d[14:18] + d[18:22]).hex().upper(), None, False, None
    return None


async def run(on_signal, stop, is_deaf, on_start):
    """Dauerhaft lauschen. Hört der Empfänger nichts mehr, wird er neu gestartet."""
    from bleak import BleakScanner

    def cb(_dev, adv):
        r = decode(adv.manufacturer_data)
        on_signal(*(r or (None, None, False, None)), adv.rssi)
    while not stop.is_set():
        try:
            async with BleakScanner(cb, bluez={'filters': {'DuplicateData': True, 'Transport': 'le'}}):
                on_start()
                for n in range(1800):                   # nach 30 Minuten vorsorglich neu starten
                    await asyncio.sleep(1)
                    if stop.is_set() or n > 30 and is_deaf():      # nach jedem Neustart erst eine halbe Minute lauschen
                        break
        except Exception as e:                          # z. B. Bluetooth noch nicht bereit
            log.warning('Bluetooth: %s', e)
        await asyncio.sleep(5)
