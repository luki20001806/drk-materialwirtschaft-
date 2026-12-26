"""Erzeugt beide Platinen (KiCad 7): Bauteile, Netze, Leiterbahnen (einfacher Rasterrouter), Masseflächen, Prüfung (DRC), Gerber.
Aufruf: /usr/bin/python3 bau.py"""
import heapq, math, os, subprocess, sys, shutil, csv, re
import pcbnew as K
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = '/usr/share/kicad/footprints/'
mm = K.FromMM; V = lambda x, y: K.VECTOR2I(mm(x), mm(y)); OX, OY = 100, 100
G = .25                                                  # Raster


class Board:
    def __init__(s, name, w, h, title, r=2):
        s.name, s.w, s.h = name, w, h; s.b = K.BOARD(); s.nets = {}; s.bom = []; s.fail = []
        ds = s.b.GetDesignSettings(); ds.m_TrackMinWidth = mm(.2); ds.m_ViasMinSize = mm(.6); ds.m_MinThroughDrill = mm(.3); ds.m_CopperEdgeClearance = mm(.3); ds.m_MinClearance = mm(.2)
        s.b.GetTitleBlock().SetTitle(title); s.b.GetTitleBlock().SetRevision('1.0')
        a = [(r, 0, w - r, 0), (w, r, w, h - r), (w - r, h, r, h), (0, h - r, 0, r)]
        for x1, y1, x2, y2 in a:
            g = K.PCB_SHAPE(s.b); g.SetShape(K.SHAPE_T_SEGMENT); g.SetStart(V(OX + x1, OY + y1)); g.SetEnd(V(OX + x2, OY + y2)); g.SetLayer(K.Edge_Cuts); g.SetWidth(mm(.1)); s.b.Add(g)
        q = r * (1 - math.sqrt(.5))
        for p in [((0, r), (q, q), (r, 0)), ((w - r, 0), (w - q, q), (w, r)), ((w, h - r), (w - q, h - q), (w - r, h)), ((r, h), (q, h - q), (0, h - r))]:
            g = K.PCB_SHAPE(s.b); g.SetShape(K.SHAPE_T_ARC); g.SetArcGeometry(*[V(OX + x, OY + y) for x, y in p]); g.SetLayer(K.Edge_Cuts); g.SetWidth(mm(.1)); s.b.Add(g)

    def net(s, n):
        if n not in s.nets: s.nets[n] = K.NETINFO_ITEM(s.b, n); s.b.Add(s.nets[n])
        return s.nets[n]

    def add(s, lib, fp, ref, val, x, y, rot=0, pins=None, part='', side='', refpos=None):
        f = K.FootprintLoad(LIB + lib + '.pretty', fp) if isinstance(fp, str) else fp
        f.SetReference(ref); f.SetValue(val); f.SetPosition(V(OX + x, OY + y)); f.SetOrientationDegrees(rot); s.b.Add(f)
        for p in f.Pads():
            n = (pins or {}).get(p.GetNumber())
            if n: p.SetNet(s.net(n))
        f.Value().SetVisible(False); t = f.Reference(); t.SetTextSize(V(.9, .9)); t.SetTextThickness(mm(.15))
        if refpos: t.SetPosition(V(OX + refpos[0], OY + refpos[1])); t.SetTextAngleDegrees(0)
        else: t.SetVisible(False)
        if part: s.bom.append((ref, val, part, x, y, rot))
        return f

    def text(s, t, x, y, size=1, layer=K.F_SilkS, just=0, rot=0):
        g = K.PCB_TEXT(s.b); g.SetText(t); g.SetPosition(V(OX + x, OY + y)); g.SetTextSize(V(size, size)); g.SetTextThickness(mm(max(.15, size * .16))); g.SetLayer(layer); g.SetTextAngleDegrees(rot)
        g.SetHorizJustify([K.GR_TEXT_H_ALIGN_LEFT, K.GR_TEXT_H_ALIGN_CENTER, K.GR_TEXT_H_ALIGN_RIGHT][just + 1]); g.SetMirrored(layer == K.B_SilkS); s.b.Add(g)

    def hole(s, x, y, d):
        s.add('MountingHole', f'MountingHole_{d}mm', f'H{int(x)}{int(y)}', '', x, y)

    def route(s, widths, order=None, skip=('GND',), keep=()):
        """A*-Router auf zwei Lagen. widths: Netz -> Bahnbreite."""
        nx, ny = int(s.w / G) + 1, int(s.h / G) + 1; pads = []; CL = .22
        for f in s.b.GetFootprints():
            for p in f.Pads():
                bb = p.GetBoundingBox(); L = [l for l, k in enumerate((K.F_Cu, K.B_Cu)) if p.IsOnLayer(k)] or [0, 1]
                c = p.GetPosition(); pads.append((p.GetNetname(), K.ToMM(bb.GetLeft()) - OX, K.ToMM(bb.GetTop()) - OY, K.ToMM(bb.GetRight()) - OX, K.ToMM(bb.GetBottom()) - OY, L, K.ToMM(c.x) - OX, K.ToMM(c.y) - OY))
        tracks = []                                      # (net, layer, x1,y1,x2,y2, w) ; via: layer = -1
        def blocked(net, w):
            B = [bytearray(nx * ny), bytearray(nx * ny)]; VB = bytearray(nx * ny); vr = .35
            def rect(M, x1, y1, x2, y2, m):
                for j in range(max(0, math.ceil((y1 - m) / G)), min(ny - 1, math.floor((y2 + m) / G)) + 1):
                    for i in range(max(0, math.ceil((x1 - m) / G)), min(nx - 1, math.floor((x2 + m) / G)) + 1): M[j * nx + i] = 1
            def seg(M, x1, y1, x2, y2, m):
                for j in range(max(0, math.ceil((min(y1, y2) - m) / G)), min(ny - 1, math.floor((max(y1, y2) + m) / G)) + 1):
                    for i in range(max(0, math.ceil((min(x1, x2) - m) / G)), min(nx - 1, math.floor((max(x1, x2) + m) / G)) + 1):
                        px, py = i * G, j * G; dx, dy = x2 - x1, y2 - y1; t = 0 if dx == dy == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
                        if math.hypot(px - x1 - t * dx, py - y1 - t * dy) < m: M[j * nx + i] = 1
            for M, m in ((B[0], .4 + w / 2), (B[1], .4 + w / 2), (VB, .4 + vr)):
                for j in range(ny):
                    for i in range(nx):
                        if min(i, nx - 1 - i, j, ny - 1 - j) * G < m: M[j * nx + i] = 1
                for r in keep: rect(M, *r, 0)
            for n, x1, y1, x2, y2, L, *_ in pads:
                rect(VB, x1, y1, x2, y2, CL + vr if n != net else vr - .1)
                if n != net:
                    for l in L: rect(B[l], x1, y1, x2, y2, CL + w / 2)
            for n, l, x1, y1, x2, y2, tw in tracks:
                if n == net: continue
                for k in ((0, 1) if l < 0 else (l,)): seg(B[k], x1, y1, x2, y2, CL + w / 2 + tw / 2)
                seg(VB, x1, y1, x2, y2, CL + vr + tw / 2)
            return B, VB
        names = order or sorted({p[0] for p in pads if p[0] and p[0] not in skip})
        for net in names:
            P = [p for p in pads if p[0] == net]; w = widths.get(net, .3)
            if len(P) < 2: continue
            B, VB = blocked(net, w)
            def cells(p): return [(l, round(p[7] / G) * nx + round(p[6] / G)) for l in p[5]]
            done, todo = [P[0]], P[1:]; tree = set(cells(P[0]))
            while todo:
                goal = {c: p for p in todo for c in cells(p)}; gx = [(c[1] % nx, c[1] // nx) for c in goal]
                hf = lambda c: min(abs(c % nx - a) + abs(c // nx - b) for a, b in gx) * .8
                dist = {c: 0 for c in tree}; prev = {}; H = [(hf(c[1]), c) for c in tree]; heapq.heapify(H); end = None; seen = set()
                while H:
                    _, c = heapq.heappop(H)
                    if c in seen: continue
                    seen.add(c)
                    if c in goal: end = c; break
                    l, i = c; x, y = i % nx, i // nx
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            if not (dx or dy) or not (0 <= x + dx < nx and 0 <= y + dy < ny): continue
                            n = (l, i + dx + dy * nx)
                            if B[l][n[1]] and n not in goal: continue
                            d = dist[c] + math.hypot(dx, dy) + (.6 if c in prev and i - prev[c][1] != dx + dy * nx else 0)
                            if d < dist.get(n, 1e9): dist[n] = d; prev[n] = c; heapq.heappush(H, (d + hf(n[1]), n))
                    n = (1 - l, i)
                    if not VB[i] and not B[1 - l][i] and dist[c] + 12 < dist.get(n, 1e9): dist[n] = dist[c] + 12; prev[n] = c; heapq.heappush(H, (dist[n] + hf(i), n))
                if end is None: s.fail.append(net); break
                path = [end]
                while path[-1] in prev: path.append(prev[path[-1]])
                path.reverse(); tree |= set(path); hit = goal[end]; todo.remove(hit); tree |= set(cells(hit))
                pts = [(l, (i % nx) * G, (i // nx) * G) for l, i in path]
                start = next((p for p in P if path[0] in cells(p)), None)
                if start: pts.insert(0, (pts[0][0], start[6], start[7]))
                pts.append((pts[-1][0], hit[6], hit[7]))
                k = 0
                while k < len(pts) - 1:
                    a, m = pts[k], k + 1
                    if pts[m][0] != a[0]: tracks.append((net, -1, a[1], a[2], a[1], a[2], .7)); k = m; continue
                    while m + 1 < len(pts) and pts[m + 1][0] == a[0] and abs((pts[m][1] - a[1]) * (pts[m + 1][2] - a[2]) - (pts[m][2] - a[2]) * (pts[m + 1][1] - a[1])) < 1e-6: m += 1
                    if (a[1], a[2]) != (pts[m][1], pts[m][2]): tracks.append((net, a[0], a[1], a[2], pts[m][1], pts[m][2], w))
                    k = m
        for n, l, x1, y1, x2, y2, w in tracks:
            if l < 0: s.via(x1, y1, n)
            else:
                t = K.PCB_TRACK(s.b); t.SetStart(V(OX + x1, OY + y1)); t.SetEnd(V(OX + x2, OY + y2)); t.SetWidth(mm(w)); t.SetLayer((K.F_Cu, K.B_Cu)[l]); t.SetNet(s.nets[n]); s.b.Add(t)

    def via(s, x, y, n='GND'):
        v = K.PCB_VIA(s.b); v.SetPosition(V(OX + x, OY + y)); v.SetWidth(mm(.7)); v.SetDrill(mm(.35)); v.SetNet(s.net(n)); s.b.Add(v)

    def pour(s, y0=0):
        for l in (K.F_Cu, K.B_Cu):
            z = K.ZONE(s.b); z.SetLayer(l); z.SetNet(s.net('GND')); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.5)); z.SetPadConnection(K.ZONE_CONNECTION_THERMAL)
            o = z.Outline(); o.NewOutline()
            for x, y in ((.4, max(.4, y0)), (s.w - .4, max(.4, y0)), (s.w - .4, s.h - .4), (.4, s.h - .4)): o.Append(V(OX + x, OY + y))
            s.b.Add(z)

    def out(s):
        d = os.path.join(HERE, s.name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d + '/gerber'); f = f'{d}/{s.name}.kicad_pcb'
        K.SaveBoard(f, s.b); b = K.LoadBoard(f); b.BuildConnectivity(); K.ZONE_FILLER(b).Fill(b.Zones()); K.SaveBoard(f, b); rpt = f'/tmp/{s.name}.rpt'; K.WriteDRCReport(b, rpt, K.EDA_UNITS_MILLIMETRES, True); r = open(rpt).read()
        for c in (['pcb', 'export', 'gerbers', '-l', 'F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,F.Paste,Edge.Cuts', '-o', d + '/gerber/', f], ['pcb', 'export', 'drill', '-o', d + '/gerber/', f],
                  ['pcb', 'export', 'svg', '-l', 'F.Cu,F.Mask,F.SilkS,Edge.Cuts', '--page-size-mode', '2', '-o', f'/tmp/{s.name}_F.svg', f], ['pcb', 'export', 'svg', '-l', 'B.Cu,B.SilkS,Edge.Cuts', '--page-size-mode', '2', '-o', f'/tmp/{s.name}_B.svg', f],
                  ['pcb', 'export', 'step', '--subst-models', '--force', '-o', f'/tmp/{s.name}.step', f]):
            subprocess.run(['kicad-cli', *c], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        shutil.make_archive(f'{d}/{s.name}_Gerber', 'zip', d + '/gerber'); shutil.rmtree(d + '/gerber')
        with open(f'{d}/{s.name}_Stueckliste.csv', 'w', newline='', encoding='utf8') as fh: w = csv.writer(fh, delimiter=';'); w.writerow(['Kürzel', 'Wert', 'Bauteil', 'X mm', 'Y mm', 'Drehung']); w.writerows(s.bom)
        print(s.name, 'nicht verlegt:', s.fail, '|', ' '.join(re.findall(r'\*\* Found .*', r))); print('\n'.join(re.findall(r'^\[.*(?:\n    .*){1,3}', r, re.M)[:14]))


def tag():
    b = Board('kisten-tag', 29, 71, 'DRK Kisten-Tag')
    b.add('RF_Module', 'E73-2G4M04S', 'U1', 'E73-2G4M04S1B', 14, 14.7, 0, {**{str(i): 'GND' for i in (0, 1, 2, 15, 42, 43)}, '16': 'VCC', '18': 'BEWEGUNG', '37': 'SWCLK', '38': 'SWDIO'}, 'Funkmodul Ebyte E73-2G4M04S1B (nRF52832)')
    b.add('Capacitor_SMD', 'C_1210_3225Metric_Pad1.33x2.70mm_HandSolder', 'C1', '100 µF', 4.0, 33.9, 90, {'1': 'VCC', '2': 'GND'}, 'Keramikkondensator 100 µF 6,3 V X5R, 1210', refpos=(6.4, 37.2))
    b.add('Capacitor_SMD', 'C_0805_2012Metric_Pad1.18x1.45mm_HandSolder', 'C2', '100 nF', 8.6, 32.2, 90, {'1': 'VCC', '2': 'GND'}, 'Keramikkondensator 100 nF, 0805', refpos=(8.6, 35))
    sw = K.FOOTPRINT(b.b); sw.SetFPID(K.LIB_ID('drk', 'SW-18010P'))
    for n, x in (('1', 0), ('2', 2.54), ('2', 13.0)):
        p = K.PAD(sw); p.SetNumber(n); p.SetShape(K.PAD_SHAPE_CIRCLE); p.SetAttribute(K.PAD_ATTRIB_PTH); p.SetLayerSet(p.PTHMask()); p.SetSize(V(1.9, 1.9)); p.SetDrillSize(V(1.0, 1.0)); p.SetPos0(V(x, 0)); p.SetPosition(V(x, 0)); sw.Add(p)
    b.add('', sw, 'SW1', 'SW-18010P', 12.3, 33, 0, {'1': 'BEWEGUNG', '2': 'GND'}, 'Erschütterungsschalter SW-18010P (Feder, bedrahtet)')
    b.add('Connector_PinHeader_2.54mm', 'PinHeader_1x04_P2.54mm_Vertical', 'J1', 'SWD', 26.7, 17.6, 0, {'1': 'VCC', '2': 'SWDIO', '3': 'SWCLK', '4': 'GND'})
    b.add('Battery', 'BatteryHolder_Keystone_1058_1x2032', 'BT1', 'CR2032', 14, 53.2, 90, {'1': 'VCC', '2': 'GND'}, 'Batteriehalter Keystone 1058 (CR2032)')
    b.route({'VCC': .4, 'BEWEGUNG': .3, 'SWDIO': .25, 'SWCLK': .25}, ['BEWEGUNG', 'SWCLK', 'SWDIO', 'VCC'], keep=[(0, 0, 29, 6.6), (6.4, 0, 21.6, 27.8)])
    for x, y in ((2, 40), (27, 40), (2, 66), (27, 66), (2, 12), (14, 20), (10, 16), (18, 16), (14, 12), (18.5, 24), (27, 10)): b.via(x, y)
    b.text('DRK Kisten-Tag 1.0', 14, 40, 1.3, K.B_SilkS); b.text('CR2032, Plus nach oben', 14, 44, 1, K.B_SilkS); b.text('J1: 3V3  IO  CLK  GND', 14, 48, 1, K.B_SilkS); b.text('Zum Programmieren', 14, 53, 1, K.B_SilkS); b.text('Batterie herausnehmen!', 14, 55.5, 1, K.B_SilkS)
    b.text('SW1', 19, 36.6, .9); b.text('CR2032', 14, 53.2, 1.2); b.text('+', 18, 68.2, 1.6); b.text('-', 19.6, 38.6, 1.6)
    b.pour(6.8); b.out()


def terminal():
    b = Board('terminal-board', 65, 56, 'DRK Regal-Terminal', 3)
    for x, y in ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)): b.add('MountingHole', 'MountingHole_2.7mm_M2.5', f'H{int(x)}{int(y)}', '', x, y)
    pi = {**{str(i): 'GND' for i in (6, 9, 14, 20, 25, 30, 34, 39)}, '1': '3V3', '17': '3V3', '2': '5V', '4': '5V', '3': 'SDA', '5': 'SCL', '11': 'ROT', '13': 'GELB', '15': 'GRUEN', '12': 'SUMMER', '16': 'TASTER', '22': 'SWDIO', '23': 'SWCLK'}
    b.add('Connector_PinHeader_2.54mm', 'PinHeader_2x20_P2.54mm_Vertical', 'J1', 'Raspberry Pi', 8.37, 4.77, 90, pi, 'Buchsenleiste 2×20, RM 2,54 mm, 8,5 mm hoch (von UNTEN bestücken)')
    x = lambda s, v: s + v
    b.add('Connector_JST', 'JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical', 'J2', 'Lampen', 9.7, 50, 0, {'1': 'GND', '2': 'L_ROT', '3': 'L_GELB', '4': 'L_GRUEN'}, 'JST XH 4-polig, stehend')
    b.add('Connector_JST', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 'J5', 'Taster', 23.2, 50, 0, {'1': 'TASTER', '2': 'GND'}, 'JST XH 2-polig, stehend')
    b.add('Connector_JST', 'JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical', 'J3', 'NFC', 31.7, 50, 0, {'1': 'GND', '2': '3V3', '3': 'SDA', '4': 'SCL'}, 'JST XH 4-polig, stehend')
    b.add('Connector_PinHeader_2.54mm', 'PinHeader_1x04_P2.54mm_Vertical', 'J6', 'Tag flashen', 47, 50, 90, {'1': '3V3', '2': 'F_IO', '3': 'F_CLK', '4': 'GND'}, 'Stiftleiste 1×4, RM 2,54 mm')
    b.add('Connector_PinHeader_2.54mm', 'PinHeader_1x03_P2.54mm_Vertical', 'J4', 'Display 5 V', 61, 14, 0, {'1': '5V', '2': '5V', '3': 'GND'}, 'Stiftleiste 1×3, RM 2,54 mm')
    R = 'R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal'
    for ref, val, xx, yy, a, c in (('R1', '330 Ω', 6, 40, 'ROT', 'L_ROT'), ('R2', '330 Ω', 6, 36, 'GELB', 'L_GELB'), ('R3', '330 Ω', 6, 32, 'GRUEN', 'L_GRUEN'), ('R4', '1 kΩ', 22, 27, 'SUMMER', 'BASIS'), ('R5', '100 Ω', 47, 41, 'SWDIO', 'F_IO'), ('R6', '100 Ω', 47, 37, 'SWCLK', 'F_CLK')):
        b.add('Resistor_THT', R, ref, val, xx, yy, 0, {'1': a, '2': c}, f'Widerstand {val}, ¼ W', refpos=(xx + 5.08, yy))
    b.add('Package_TO_SOT_THT', 'TO-92_Inline', 'Q1', 'BC337', 24, 34, 0, {'1': 'SUM_K', '2': 'BASIS', '3': 'GND'}, 'Transistor BC337-40', refpos=(25.3, 38.2))
    b.add('Diode_THT', 'D_DO-35_SOD27_P7.62mm_Horizontal', 'D1', '1N4148', 22, 22, 0, {'1': '3V3', '2': 'SUM_K'}, 'Diode 1N4148', refpos=(25.8, 19.6))
    b.add('Buzzer_Beeper', 'Buzzer_12x9.5RM7.6', 'BZ1', 'Summer', 36, 33, 0, {'1': '3V3', '2': 'SUM_K'}, 'Aktiver Summer 3 V, Ø 12 mm, RM 7,6 mm (z. B. TMB12A03)')
    b.add('Capacitor_THT', 'CP_Radial_D6.3mm_P2.50mm', 'C1', '100 µF', 52, 17, 0, {'1': '5V', '2': 'GND'}, 'Elko 100 µF 16 V, RM 2,5 mm', refpos=(53.2, 21.5))
    b.route({'5V': 1.2, '3V3': .5}, ['5V', 'SDA', 'SCL', 'L_ROT', 'L_GELB', 'L_GRUEN', 'F_IO', 'F_CLK', 'BASIS', 'SUM_K', 'ROT', 'GELB', 'GRUEN', 'SUMMER', 'SWDIO', 'SWCLK', 'TASTER', '3V3'])
    for t, xx, yy in (('LAMPEN', 12.7, 44.9), ('TASTER', 24.2, 44.9), ('NFC', 34.7, 44.9), ('TAG FLASHEN', 51, 46.3), ('SUMMER', 39.8, 25.4)): b.text(t, xx, yy, 1)
    b.text('- R G Gn', 12.7, 54.6, .8); b.text('G V D C', 34.7, 54.6, .8); b.text('3V3 IO CK G', 51, 53.2, .8); b.text('DISPLAY', 57.4, 11.4, .9) ; b.text('5V', 58.4, 14, .8); b.text('5V', 58.4, 16.5, .8); b.text('GND', 57.9, 19.1, .8)
    b.text('DRK Regal-Terminal 1.0', 32, 14, 1.3); b.text('Pin 1', 8.4, 9.6, .8); b.text('Buchsenleiste J1 auf DIESER Seite', 32, 14, 1.2, K.B_SilkS)
    b.pour(); b.out()


if __name__ == '__main__': tag(); terminal()
