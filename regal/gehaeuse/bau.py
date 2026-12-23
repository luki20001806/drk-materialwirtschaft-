"""Gehäuse für Regal-Terminal und Kisten-Tag. Erzeugt je Teil STL (zum Drucken) und STEP.

Aufruf: python3 bau.py      (braucht cadquery)
Alle Maße in mm. Terminal: x nach rechts, y nach oben (Blick von vorne), z nach HINTEN,
z = 0 ist die Vorderseite.
"""
import os
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------- Terminal ----------
W, H, R = 190, 212, 8                  # Außenmaß Front
PLATE = 4                              # Frontplatte
BACK = 47                              # Rückseite außen
WALL = 3
GLASS_W, GLASS_H, GLASS_R = 120.24, 189.32, 8   # Raspberry Pi Touch Display 2, 7 Zoll
GX, GY = 63, (H - GLASS_H) / 2         # linke untere Glasecke
BODY_W, BODY_H = 99.71, 168.55         # Körper hinter dem Glas
BODY_X, BODY_TOP = 10.265, 6.45        # Abstand Körper zu Glaskante, seitlich und oben
RECESS = 1.4                           # Glas-Vertiefung
CX = GX + GLASS_W / 2
BODY_CY = GY + GLASS_H - BODY_TOP - BODY_H / 2
SCREWS = [(x, y) for y in (6, H - 6) for x in (9, 95, 181)]
PX = 31                                # Mitte Bedienfeld links
LEDS = [(191, 'PRÜFEN'), (177, 'DRAUSSEN'), (163, 'ALLES DA')]
BTN_Y, NFC_Y = 132, 78
NFC_SCREWS = [(PX, NFC_Y - 28), (PX, NFC_Y + 28)]
VESA = [(95 + a, 106 + b) for a in (-37.5, 37.5) for b in (-37.5, 37.5)]


def rbox(x, y, z, w, h, d, r=0):
    b = cq.Workplane('XY', origin=(x + w / 2, y + h / 2, z)).rect(w, h).extrude(d)
    return b.edges('|Z').fillet(r) if r else b


def cyl(x, y, z, d, h):
    return cq.Workplane('XY', origin=(x, y, z)).circle(d / 2).extrude(h)


def text(t, x, y, size, depth=.6, halign='center'):
    """Vertiefte Schrift in der Vorderseite (z = 0), von vorne lesbar (parts() spiegelt z beim Ausgeben)."""
    return cq.Workplane('XY', origin=(x, y, -.01)).text(t, size, depth, font='DejaVu Sans', kind='bold', halign=halign, valign='center')


def plate():
    p = rbox(0, 0, 0, W, H, PLATE, R).faces('<Z').edges().chamfer(1)
    p = p.cut(rbox(GX - .4, GY - .4, -1, GLASS_W + .8, GLASS_H + .8, 1 + RECESS, GLASS_R))
    p = p.cut(rbox(CX - BODY_W / 2 - .9, BODY_CY - BODY_H / 2 - .9, -1, BODY_W + 1.8, BODY_H + 1.8, 9, 2))
    for x, y in SCREWS:                # M3 Senkkopf
        p = p.cut(cyl(x, y, -1, 3.4, 9)).cut(cq.Workplane('XY', origin=(x, y, -.01)).circle(3.2).workplane(offset=1.8).circle(1.6).loft())
    for y, t in LEDS:
        p = p.cut(cyl(13, y, -1, 5.2, 9)).cut(text(t, 21, y, 4.6, halign='left'))
    p = p.cut(cyl(PX, BTN_Y, -1, 16.2, 9)).cut(text('ÜBERSICHT', PX, BTN_Y - 15, 4.6))
    ring = rbox(PX - 22, NFC_Y - 21, -.01, 44, 42, .61, 5).cut(rbox(PX - 21, NFC_Y - 20, -1, 42, 40, 3, 4))
    p = p.cut(ring).cut(text('NFC', PX, NFC_Y + 5, 9)).cut(text('hier anhalten', PX, NFC_Y - 8, 3.8))
    for x, y in NFC_SCREWS: p = p.cut(cyl(x, y, .9, 4.0, 9))       # M3-Einpressmutter, 3 mm lang
    return p


def shell():
    d = BACK - PLATE
    s = rbox(0, 0, PLATE, W, H, d, R).faces('>Z').edges().chamfer(1.5)
    s = s.cut(rbox(WALL, WALL, PLATE - 1, W - 2 * WALL, H - 2 * WALL, d - WALL + 1, R - WALL))
    inner = rbox(.5, .5, PLATE, W - 1, H - 1, d - 1, R)
    for x, y in SCREWS:                # Schraubdome, mit der Wand verbunden
        dome = cyl(x, y, PLATE, 9, d - 1).union(rbox(x - 4.5, 0 if y < 50 else y, PLATE, 9, 6, d - 1))
        s = s.union(dome.intersect(inner)).cut(cyl(x, y, PLATE - 1, 4.1, 8)).cut(cyl(x, y, PLATE - 1, 3.4, 16))
    for x, y in VESA:                  # M4-Muttern innen
        s = s.union(cyl(x, y, BACK - WALL - 2.5, 14, 3)).cut(cyl(x, y, 0, 4.5, 99))
        s = s.cut(cq.Workplane('XY', origin=(x, y, BACK - WALL - 2.6)).polygon(6, 7.2 / .8660254).extrude(3.4))
    for y in range(40, 180, 9):        # Lüftung seitlich
        for x in (-1, W - WALL - 1): s = s.cut(rbox(x, y, 20, WALL + 2, 3, 18))
    for x in range(62, 132, 9): s = s.cut(rbox(x, -1, 20, 3, WALL + 2, 18))         # Lüftung unten
    s = s.cut(rbox(145, -1, PLATE - 1, 13, WALL + 2, 13)).cut(rbox(161, -1, PLATE - 1, 9, WALL + 2, 9))   # Netzkabel, Scannerkabel
    for x in (151.5, 165.5):           # Bügel für Kabelbinder (Zugentlastung)
        s = s.union(rbox(x - 5, 14, BACK - WALL - 6, 10, 5, 6.5).cut(rbox(x - 3, 13, BACK - WALL - 3, 6, 7, 3)))
    return s


def bar():
    """Haltebügel: sitzt quer hinter dem Display und klemmt es gegen die Frontplatte. 2 Stück."""
    foot, t = 9.4 - PLATE - .4, 5      # 0,4 mm Luft für ein Stück Moosgummi oder Filz
    b = rbox(-59, -6, 0, 118, 12, t, 2)
    for x in (-59, 52.2): b = b.union(rbox(x, -6, t - .01, 6.8, 12, foot, 1.5))
    for x in (-35.355, 35.355): b = b.cut(cq.Workplane('XY', origin=(x, 0, -1)).slot2D(8, 3.4).extrude(9))
    return b


def nfc():
    """Klammer hinter der NFC-Platine (43 x 41 mm)."""
    b = rbox(-23, -32, 0, 46, 64, 6, 2)
    b = b.cut(rbox(-21.9, -21, 1.8, 43.8, 42, 9)).cut(rbox(-16, -15, -1, 32, 30, 9, 2))
    b = b.cut(rbox(-24, -14, 1.8, 48, 28, 9))              # Kabel seitlich heraus
    for y in (-28, 28): b = b.cut(cyl(0, y, -1, 3.4, 9)).cut(cyl(0, y, -1, 6.2, 3))
    return b


def post():
    """Regalhalter: Platte am VESA-Bild, hinten zwei Rinnen für Schlauchschellen oder Kabelbinder um den Regalpfosten."""
    b = rbox(-46, -46, 0, 92, 92, 7, 5)
    for x in (-37.5, 37.5):
        for y in (-37.5, 37.5):
            b = b.cut(cyl(x, y, -1, 4.5, 9)).cut(cq.Workplane('XY', origin=(x, y, 7.01)).circle(4.6).workplane(offset=-2.5).circle(2.25).loft())
    for y in (-22, 22):                # waagerechtes Band, läuft vorne in einer Nut
        b = b.cut(rbox(-30, y - 7, -1, 60, 14, 3.2))
        for x in (-30, 26): b = b.cut(rbox(x, y - 7, -1, 4, 14, 9))
    # flache V-Rinne, damit der Halter auch an runden Pfosten gerade sitzt
    return b.cut(cq.Workplane('XZ', origin=(0, 50, 0)).polyline([(-12, 7.01), (12, 7.01), (0, 4.2)]).close().extrude(100))


# ---------- Kisten-Tag ----------
TW, TH, TP = 29, 71, 1.6               # Platine
C = .4                                 # Luft rundum
TWL = 1.8
OW, OH = TW + 2 * (C + TWL), TH + 2 * (C + 9)      # außen, an beiden Enden je 9 mm für Schraube und Kabelbinder
PCB_Z, TOPH = 4.2, 6.6                 # Unterseite Platine, Bauteilhöhe
BASE_H = PCB_Z + TP + TOPH


def tag_cuts(p, z, h):
    for s in (-1, 1):
        for x in (-10.5, 10.5): p = p.cut(rbox(x - 3, s * (OH / 2 - 4) - 1.25, z, 6, 2.5, h, 1))     # Kabelbinder
    return p


def tag_base():
    b = rbox(-OW / 2, -OH / 2, 0, OW, OH, BASE_H, 4).faces('<Z').edges().chamfer(.6)
    b = b.cut(rbox(-TW / 2 - C, -TH / 2 - C, 1.6, TW + 2 * C, TH + 2 * C, 30, 1.5))
    for sx in (-1, 1):                 # Auflagen an den Ecken und in der Mitte
        for y, h in ((-TH / 2 - C, 3), (TH / 2 + C - 3, 3), (-8, 5)):
            w = 3.2 if h == 3 else 1.4
            b = b.union(rbox(sx * (TW / 2 + C) - (w if sx > 0 else 0), y, 1.5, w, h, PCB_Z - 1.5))
    for s in (-1, 1): b = b.cut(cyl(0, s * (OH / 2 - 4.4), BASE_H - 9, 2.1, 20))
    return tag_cuts(b, -1, 30)


def tag_lid():
    b = rbox(-OW / 2, -OH / 2, 0, OW, OH, 2, 4).faces('<Z').edges().chamfer(.6)
    lip = rbox(-TW / 2 - C + .25, -TH / 2 - C + .25, 1.9, TW + 2 * C - .5, TH + 2 * C - .5, 1.3, 1.3)
    b = b.union(lip.cut(rbox(-TW / 2 - C + 1.45, -TH / 2 - C + 1.45, 1, TW + 2 * C - 2.9, TH + 2 * C - 2.9, 5, .8)))
    for sx in (-1, 1):                 # Stempel halten die Platine unten
        for sy in (-1, 1): b = b.union(rbox(sx * (TW / 2 - .1) - (2 if sx > 0 else 0), sy * (TH / 2 - .1) - (2.6 if sy > 0 else 0), 1.9, 2, 2.6, TOPH + .1 - .15))
    for s in (-1, 1): b = b.cut(cyl(0, s * (OH / 2 - 4.4), -1, 2.8, 9)).cut(cyl(0, s * (OH / 2 - 4.4), -1, 5, 1.9))
    t = cq.Workplane('XY', origin=(0, 0, -.01)).text('DRK', 9, .5, font='DejaVu Sans', kind='bold').translate((0, 14, 0)).union(
        cq.Workplane('XY', origin=(0, -6, -.01)).text('CR2032', 4.2, .5, font='DejaVu Sans', kind='bold'))
    return tag_cuts(b.cut(t.mirror('YZ')), -1, 20)


def parts():
    # Terminal-Koordinaten sind linkshändig (z nach hinten): beim Ausgeben einmal spiegeln.
    flip = lambda p: p.mirror('XY')
    return {
        'terminal-front': (flip(plate()).translate((0, 0, PLATE)), 1),
        'terminal-rueckteil': (flip(shell()).translate((0, 0, BACK)), 1),
        'terminal-haltebuegel': (bar(), 2),
        'terminal-nfc-klammer': (nfc(), 1),
        'terminal-regalhalter': (post(), 1),
        'tag-unterteil': (tag_base(), 1),
        'tag-deckel': (tag_lid(), 1),
    }


if __name__ == '__main__':
    os.makedirs(f'{HERE}/stl', exist_ok=True); os.makedirs(f'{HERE}/step', exist_ok=True)
    for n, (p, k) in parts().items():
        v = p.val(); bb = v.BoundingBox()
        cq.exporters.export(p, f'{HERE}/stl/{n}.stl', tolerance=.05, angularTolerance=.2)
        cq.exporters.export(p, f'{HERE}/step/{n}.step')
        print(f'{n:24} {k}x  {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f}  Körper {len(p.solids().vals())}  gültig {v.isValid()}  {v.Volume() / 1000:.0f} cm³  zmin {bb.zmin:.2f}')
