"""Sample tissue maps for the three tissues, and the renderers that turn a tile grid into pixels.

These layouts are illustrations for art direction. They are drawn by simple geometry,
not produced by the simulation, and carry no biological result.
"""
import math
import random
import pal
import tiles
import cells
import ui
from pal import P
from px import Canvas

LUMEN, EPI, BM, STROMA, VESSEL, LYMPH, FAT, MUSCLE, AIR = range(9)
STRUCT_NAMES = ['lumen', 'epithelium', 'basement membrane', 'stroma', 'vessel', 'lymphatic', 'fat', 'muscle', 'air']
EPI_KINDS = ('stem', 'progenitor', 'differentiated', 'barrier')
IMMUNE_KEY = {'cd8': 'cd8', 'nk': 'nk', 'macrophage': 'mac', 'treg': 'treg', 'dendritic': 'dc', 'neutrophil': 'neu'}


class World:
    def __init__(s, W=256, H=160, fill=STROMA):
        s.W, s.H = W, H
        s.st = [[fill] * W for _ in range(H)]
        s.occ = {}          # (x, y) -> (kind, state, packing, clone)
        s.closed = set()    # vessel tiles squeezed shut
        s.muscle_v = set()  # muscle tiles whose fibres run down the page
        s.focus = (W // 2, H // 2)

    def inb(s, x, y):
        return 0 <= x < s.W and 0 <= y < s.H

    def get(s, x, y):
        return s.st[y][x] if s.inb(x, y) else None

    def put(s, x, y, kind, state='resting', packing=2, clone=0):
        if s.inb(x, y):
            s.occ[(x, y)] = (kind, state, packing, clone)


def seg_dist(px_, py_, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px_ - x1) * dx + (py_ - y1) * dy) / L2))
    return math.hypot(px_ - (x1 + t * dx), py_ - (y1 + t * dy))


def walk(w, r, x, y, steps, kind, ok, straight=0.75, bias=None):
    """4-connected wandering line of vessel or lymphatic tiles."""
    dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    d = r.randrange(4) if bias is None else bias
    for _ in range(steps):
        if not w.inb(x, y) or not ok(x, y):
            break
        w.st[y][x] = kind
        w.occ.pop((x, y), None)
        if r.random() > straight:
            d = (d + r.choice([1, 3])) % 4
            if bias is not None and r.random() < 0.6:
                d = bias
        x, y = x + dirs[d][0], y + dirs[d][1]


def sprinkle(w, r, where, table):
    """table: list of (probability, kind, state, packing)."""
    for y in range(w.H):
        for x in range(w.W):
            if (x, y) in w.occ or not where(x, y):
                continue
            u = r.random()
            acc = 0
            for p, kind, state, pk in table:
                acc += p
                if u < acc:
                    w.put(x, y, kind, state, pk)
                    break


# ------------------------------------------------------------------ breast

def breast(stage='healthy', seed=7):
    r = random.Random(seed)
    w = World(fill=FAT)
    shapes = [(-10, 78, 62, 80, 4.6), (62, 80, 104, 56, 3.8), (62, 80, 110, 104, 3.8),
              (104, 56, 132, 46, 3.2), (110, 104, 138, 112, 3.2), (104, 56, 128, 72, 2.8)]
    hubs = [(132, 46), (138, 112), (128, 72)]
    acini = []
    tries = 0
    while len(acini) < 30 and tries < 4000:
        tries += 1
        x, y = r.uniform(140, 236), r.uniform(18, 142)
        if ((x - 186) / 52) ** 2 + ((y - 80) / 64) ** 2 > 1:
            continue
        if any(math.hypot(x - a[0], y - a[1]) < 15 for a in acini):
            continue
        acini.append((x, y, r.uniform(4.0, 5.6)))
    for (x, y, rad) in acini:
        shapes.append((x, y, x, y, rad))
        hx, hy = min(hubs, key=lambda h: math.hypot(h[0] - x, h[1] - y))
        shapes.append((hx, hy, x, y, 1.7))
    lesion = None
    if stage != 'healthy':
        lesion = 2
        x1, y1, x2, y2, _ = shapes[2]
        shapes[2] = (x1 + 8, y1 + 4, x2 - 4, y2 - 2, 11.5)
    dist = {}
    for y in range(w.H):
        for x in range(w.W):
            best, bi = 1e9, -1
            for i, (x1, y1, x2, y2, rad) in enumerate(shapes):
                d = seg_dist(x, y, x1, y1, x2, y2) - rad
                if d < best:
                    best, bi = d, i
            dist[(x, y)] = (best, bi)
            n = math.sin(x * 0.07 + 1) * math.cos(y * 0.09) + math.sin((x + y) * 0.05)
            if best < -2.2:
                w.st[y][x] = LUMEN
            elif best < -0.2:
                w.st[y][x] = EPI
                w.put(x, y, 'progenitor' if r.random() < 0.18 else 'differentiated', 'resting', 2)
            elif best < 0.8:
                w.st[y][x] = EPI
                w.put(x, y, 'barrier', 'resting', 2)
            elif best < 2.3:
                w.st[y][x] = BM
            elif best < 7.0 + 2.5 * n or n > 1.25:
                w.st[y][x] = STROMA
            else:
                w.st[y][x] = FAT
    far = lambda x, y: dist[(x, y)][0] > 3.2 and w.st[y][x] in (STROMA, FAT)
    starts = [(x, y) for y in range(w.H) for x in range(w.W) if w.st[y][x] == STROMA and dist[(x, y)][0] > 3]
    for _ in range(46):
        x, y = r.choice(starts)
        walk(w, r, x, y, r.randrange(30, 90), VESSEL, far)
    for _ in range(9):
        x, y = r.choice(starts)
        walk(w, r, x, y, r.randrange(20, 50), LYMPH, lambda x, y: far(x, y) and w.st[y][x] != VESSEL)
    sprinkle(w, r, lambda x, y: w.st[y][x] == STROMA,
             [(0.035, 'fibroblast', 'resting', 1), (0.004, 'macrophage_repair', 'patrolling', 1), (0.003, 'cd8', 'patrolling', 1)])
    if lesion is not None:
        x1, y1, x2, y2, rad = shapes[lesion]
        w.focus = (int((x1 + x2) / 2), int((y1 + y2) / 2))
        for (x, y), (d, bi) in dist.items():
            if bi != lesion:
                # immune cells and activated fibroblasts gather outside the wall
                continue
            if d < -7.6:
                w.st[y][x] = EPI
                w.put(x, y, 'debris', 'resting', r.choice([2, 3, 4]))
            elif d < -0.2:
                w.st[y][x] = EPI
                t = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / ((x2 - x1) ** 2 + (y2 - y1) ** 2)
                clone = 2 if t > 0.62 else 1
                if d < -6.6:
                    w.put(x, y, 'progenitor', 'dying', 3, clone)
                else:
                    state = 'dividing' if r.random() < 0.12 else 'resting'
                    w.put(x, y, 'progenitor', state, r.choice([3, 4, 4]), clone)
            elif 2.3 < d < 7.5 and w.st[y][x] == STROMA:
                u = r.random()
                if u < 0.07:
                    w.put(x, y, 'cd8', r.choice(['patrolling', 'primed', 'exhausted']), 1)
                elif u < 0.10:
                    w.put(x, y, 'macrophage_repair', 'patrolling', 1)
                elif u < 0.12:
                    w.put(x, y, 'treg', 'patrolling', 1)
                elif u < 0.19:
                    w.put(x, y, 'fibroblast', 'activated', 1)
        if stage == 'invasive':
            # a tongue of cells through a gap in the wall, heading for the nearest vessel
            gx, gy = int(x2 + 2), int(y2 + 9)
            for y in range(gy - 14, gy + 15):
                for x in range(gx - 14, gx + 15):
                    if not w.inb(x, y):
                        continue
                    dd = math.hypot((x - gx) / 1.25, y - gy) + 2.0 * math.sin(x * 0.9) * math.cos(y * 0.7)
                    if dd < 9 and dist[(x, y)][0] > -1:
                        w.st[y][x] = STROMA
                        w.closed.discard((x, y))
                        w.put(x, y, 'progenitor', 'migrating' if dd > 6 else r.choice(['resting', 'dividing', 'resting']),
                              r.choice([2, 3, 4]), 3)
            walk(w, r, gx + 12, gy - 8, 34, VESSEL, lambda x, y: w.st[y][x] in (STROMA, FAT) and (x, y) not in w.occ, 0.8, 1)
            w.focus = (gx - 6, gy - 6)
    return w


# ------------------------------------------------------------------ colon

def colon(stage='healthy', seed=11):
    r = random.Random(seed)
    w = World(fill=STROMA)
    top, depth, mm0, mm1, mp0, mp1 = 24, 21, 48, 51, 116, 150
    wav = lambda x: int(round(1.5 * math.sin(x / 19.0)))
    polyp = lambda x: 0
    span = None
    if stage == 'contained':
        span = (98, 150)
        polyp = lambda x: int(round(11 * max(0, 1 - ((x - 124) / 27.0) ** 2) ** 0.6))
    lesions = []
    if stage == 'invasive':
        lesions = [(104, 12, 'cold'), (152, 13, 'hot')]
    for y in range(w.H):
        for x in range(w.W):
            o = wav(x)
            t = top + o - polyp(x)
            if y < t:
                w.st[y][x] = LUMEN
            elif mm0 + o <= y < mm1 + o:
                w.st[y][x] = MUSCLE
            elif mp0 + o <= y < mp1 + o:
                w.st[y][x] = MUSCLE
                if y < (mp0 + mp1) // 2 + o:
                    w.muscle_v.add((x, y))
            elif y >= mp1 + o:
                w.st[y][x] = FAT if (math.sin(x * 0.11) + math.cos(y * 0.6)) > 0.2 else STROMA
            elif y >= mm1 + o:
                n = math.sin(x * 0.045 + 2) * math.cos(y * 0.07) + 0.6 * math.sin((x - y) * 0.06)
                w.st[y][x] = FAT if n > 0.95 else STROMA
    # crypts
    x0 = 3
    while x0 < w.W - 5:
        o = wav(x0 + 2)
        t = top + o - polyp(x0 + 2)
        base = top + o + depth
        inside = span is not None and span[0] <= x0 <= span[1]
        clone = 0
        if inside:
            clone = 2 if x0 > 132 else 1
        for y in range(t, base + 1):
            for k in range(5):
                x = x0 + k
                if not w.inb(x, y):
                    continue
                is_lumen = (k == 2 and y < base - 1)
                if is_lumen and not (inside and r.random() < 0.45):
                    w.st[y][x] = LUMEN
                    continue
                w.st[y][x] = EPI
                frac = (base - y) / max(1, base - t)
                if clone:
                    w.put(x, y, 'progenitor', 'dividing' if r.random() < 0.1 else 'resting', r.choice([3, 4, 4]), clone)
                elif frac < 0.1:
                    w.put(x, y, 'stem', 'resting', 2)
                elif frac < 0.4:
                    w.put(x, y, 'progenitor', 'dividing' if r.random() < 0.08 else 'resting', 2)
                else:
                    w.put(x, y, 'differentiated', 'resting', 2)
        # surface lining between this crypt and the next
        for x in range(x0 + 5, min(w.W, x0 + 8)):
            tt = top + wav(x) - polyp(x)
            w.st[tt][x] = EPI
            w.put(x, tt, 'progenitor' if inside else 'differentiated', 'resting', 4 if inside else 2, clone)
            if inside and r.random() < 0.6:
                for y in range(tt + 1, tt + r.randrange(4, 14)):
                    w.st[y][x] = EPI
                    w.put(x, y, 'progenitor', 'resting', r.choice([3, 4]), clone)
        x0 += 8
    lam = lambda x, y: w.st[y][x] == STROMA and y < mm0 + wav(x)
    sub = lambda x, y: w.st[y][x] in (STROMA, FAT) and mm1 + wav(x) + 2 < y < mp0 + wav(x) - 2
    for x in range(6, w.W, 8):
        if r.random() < 0.7:
            walk(w, r, x + r.choice([0, 1]), top + wav(x) + r.randrange(3, 9), r.randrange(6, 14), VESSEL, lam, 0.95, 1)
    for _ in range(14):
        walk(w, r, r.randrange(w.W), r.randrange(mm1 + 6, mp0 - 6), r.randrange(40, 110), VESSEL, sub, 0.82, r.choice([0, 2]))
    for _ in range(6):
        walk(w, r, r.randrange(w.W), r.randrange(mm1 + 4, mp0 - 6), r.randrange(30, 70), LYMPH, sub, 0.8, r.choice([0, 2]))
    sprinkle(w, r, lam, [(0.05, 'fibroblast', 'resting', 1), (0.03, 'macrophage_inflammatory', 'patrolling', 1),
                         (0.02, 'cd8', 'patrolling', 1), (0.01, 'treg', 'patrolling', 1), (0.008, 'dendritic', 'patrolling', 1)])
    sprinkle(w, r, sub, [(0.03, 'fibroblast', 'resting', 1), (0.003, 'macrophage_repair', 'patrolling', 1)])
    w.focus = (124, 34)
    for (cx, rad, temper) in lesions:
        cy = mm0 + 2
        clone = 1 if temper == 'cold' else 2
        for y in range(top - 8, cy + rad + 12):
            for x in range(cx - rad - 12, cx + rad + 13):
                if not w.inb(x, y):
                    continue
                dd = math.hypot((x - cx) / 1.15, (y - (cy - 6)) / 1.35) + 1.6 * math.sin(x * 0.8) * math.cos(y * 0.9)
                if dd < rad and y >= top + wav(x) - 5:
                    w.st[y][x] = STROMA if y > top + wav(x) + depth else EPI
                    w.closed.discard((x, y))
                    core = dd < rad * 0.28
                    if core:
                        w.put(x, y, 'debris', 'resting', r.choice([2, 3]))
                    else:
                        edge = dd > rad - 2.5
                        w.put(x, y, 'progenitor', 'migrating' if edge and r.random() < 0.5 else ('dividing' if r.random() < 0.1 else 'resting'),
                              r.choice([3, 4, 4]), clone)
                elif dd < rad + 7 and w.st[y][x] == STROMA and (x, y) not in w.occ:
                    u = r.random()
                    if temper == 'hot':
                        if u < 0.30:
                            w.put(x, y, 'cd8', r.choice(['primed', 'killing', 'patrolling']), 1)
                        elif u < 0.36:
                            w.put(x, y, 'dendritic', 'primed', 1)
                    else:
                        if u < 0.04:
                            w.put(x, y, 'cd8', 'exhausted', 1)
                        elif u < 0.12:
                            w.put(x, y, 'fibroblast', 'activated', 1)
        if temper == 'hot':
            for _ in range(60):
                a, d = r.random() * 6.28, r.random() * rad * 0.9
                x, y = int(cx + d * math.cos(a) * 1.15), int(cy - 6 + d * math.sin(a) * 1.35)
                if w.occ.get((x, y), ('',))[0] == 'progenitor':
                    w.put(x, y, 'cd8', 'killing', 1)
    if lesions:
        w.focus = (128, 50)
    return w


# ------------------------------------------------------------------ lung

def lung(stage='healthy', seed=5):
    r = random.Random(seed)
    w = World(fill=AIR)
    sp = 9
    seeds = {}
    for gy in range(-1, w.H // sp + 2):
        for gx in range(-1, w.W // sp + 2):
            seeds[(gx, gy)] = (gx * sp + r.uniform(1.5, sp - 1.5), gy * sp + r.uniform(1.5, sp - 1.5))
    aw = (-8, 66, 104, 80, 9.0)
    branches = [(104, 80, 128, 62, 5.5), (104, 80, 130, 98, 5.5)]
    for y in range(w.H):
        for x in range(w.W):
            gx, gy = x // sp, y // sp
            ds = sorted(math.hypot(x - sx, y - sy) for (kx, ky), (sx, sy) in
                        ((k, seeds[k]) for k in ((gx + a, gy + b) for a in (-1, 0, 1) for b in (-1, 0, 1)) if k in seeds))
            wall = ds[1] - ds[0] < 1.25
            d = seg_dist(x, y, *aw[:4]) - aw[4]
            db = min(seg_dist(x, y, *b[:4]) - b[4] for b in branches)
            if d < -3 or db < -1.5:
                w.st[y][x] = AIR
            elif d < -1.45 and db >= -1.5:
                w.st[y][x] = EPI
                w.put(x, y, 'barrier' if d > -2.3 else 'differentiated', 'resting', 2)
            elif d < 0 and db >= 0:
                w.st[y][x] = BM
            elif d < 1.6 and db >= 0.5:
                w.st[y][x] = MUSCLE
            elif d < 4.2 and db >= 1.5:
                w.st[y][x] = STROMA
            elif wall:
                u = r.random()
                if u < 0.30:
                    w.st[y][x] = VESSEL
                else:
                    w.st[y][x] = EPI
                    w.put(x, y, 'progenitor' if u < 0.42 else 'differentiated', 'resting', 1)
            else:
                w.st[y][x] = AIR
    # an arteriole running beside the airway
    for x in range(0, 112):
        y = int(66 + (80 - 66) * (x + 8) / 112 - 12)
        if w.inb(x, y) and w.st[y][x] == STROMA:
            w.st[y][x] = VESSEL; w.occ.pop((x, y), None)
        if w.inb(x, y + 1) and w.st[y + 1][x] == STROMA and x % 9 == 0:
            w.st[y + 1][x] = VESSEL
    sprinkle(w, r, lambda x, y: w.st[y][x] == AIR and seg_dist(x, y, *aw[:4]) - aw[4] > 3,
             [(0.006, 'macrophage_inflammatory', 'patrolling', 1)])
    sprinkle(w, r, lambda x, y: w.st[y][x] == STROMA, [(0.05, 'fibroblast', 'resting', 1)])
    w.focus = (120, 80)
    if stage == 'contained':
        for y in range(w.H):
            for x in range(40, 86):
                d = seg_dist(x, y, *aw[:4]) - aw[4]
                if -6.0 < d < -1.45:
                    w.st[y][x] = EPI
                    w.put(x, y, 'progenitor', 'dividing' if r.random() < 0.1 else 'resting', 4, 1 if x < 70 else 2)
                elif 0.5 < d < 4 and w.st[y][x] == STROMA and r.random() < 0.12:
                    w.put(x, y, 'cd8', r.choice(['patrolling', 'primed']), 1)
        w.focus = (62, 74)
    if stage == 'invasive':
        cx, cy, rad = 176, 74, 24
        for y in range(cy - rad - 8, cy + rad + 9):
            for x in range(cx - rad - 8, cx + rad + 9):
                if not w.inb(x, y):
                    continue
                dd = math.hypot(x - cx, (y - cy) * 1.1) + 2.2 * math.sin(x * 0.55) * math.cos(y * 0.6)
                if dd < rad:
                    was_vessel = w.st[y][x] == VESSEL
                    if was_vessel and dd > rad * 0.45:
                        continue
                    if was_vessel:
                        w.closed.add((x, y))
                        continue
                    w.st[y][x] = EPI
                    if dd < rad * 0.22:
                        w.put(x, y, 'debris', 'resting', r.choice([2, 3]))
                    else:
                        clone = 2 if (x - cx) + (y - cy) * 0.6 > 6 else 1
                        w.put(x, y, 'progenitor', 'dividing' if r.random() < 0.1 else ('migrating' if dd > rad - 3 and r.random() < 0.4 else 'resting'),
                              r.choice([3, 4, 4]), clone)
                elif dd < rad + 6 and (x, y) in w.occ and w.occ[(x, y)][0] in ('differentiated', 'progenitor') and r.random() < 0.3:
                    side_hot = (x - cx) + (y - cy) * 0.6 <= 6
                    w.put(x, y, 'cd8', 'killing' if side_hot else 'exhausted', 1)
        w.focus = (cx, cy)
    return w


GENERATORS = {'breast': breast, 'colorectal': colon, 'lung': lung}


# ------------------------------------------------------------------ fields (for layer art only)

def vessel_distance(w):
    """Steps to the nearest open vessel (or air, in lung), by breadth-first search."""
    INF = 10 ** 6
    d = [[INF] * w.W for _ in range(w.H)]
    q = []
    for y in range(w.H):
        for x in range(w.W):
            s = w.st[y][x]
            if (s == VESSEL and (x, y) not in w.closed) or s == AIR:
                d[y][x] = 0
                q.append((x, y))
    i = 0
    while i < len(q):
        x, y = q[i]; i += 1
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            xx, yy = x + a, y + b
            if 0 <= xx < w.W and 0 <= yy < w.H and d[yy][xx] > d[y][x] + 1:
                d[yy][xx] = d[y][x] + 1
                q.append((xx, yy))
    return d


def demo_field(w, L):
    """An illustrative 0..1 field for a layer view. Geometry only."""
    vd = vessel_distance(w)
    crowd = [[0.0] * w.W for _ in range(w.H)]
    for (x, y), (kind, state, pk, clone) in w.occ.items():
        if clone:
            crowd[y][x] = pk / 4
    # blur crowding a little
    for _ in range(3):
        nxt = [[0.0] * w.W for _ in range(w.H)]
        for y in range(w.H):
            for x in range(w.W):
                s, n = 0.0, 0
                for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                    if 0 <= x + a < w.W and 0 <= y + b < w.H:
                        s += crowd[y + b][x + a]; n += 1
                nxt[y][x] = s / n
        crowd = nxt
    imm = [[0.0] * w.W for _ in range(w.H)]
    for (x, y), (kind, state, pk, clone) in w.occ.items():
        if kind.split('_')[0] in IMMUNE_KEY:
            for b in range(-4, 5):
                for a in range(-4, 5):
                    if 0 <= x + a < w.W and 0 <= y + b < w.H:
                        imm[y + b][x + a] += max(0, 1 - math.hypot(a, b) / 4.5) * 0.45
    f = [[0.0] * w.W for _ in range(w.H)]
    for y in range(w.H):
        for x in range(w.W):
            ox = max(0.0, 1 - vd[y][x] / 8.0)
            if L == 'oxygen':
                v = ox
            elif L == 'nutrients':
                v = max(0.0, 1 - vd[y][x] / 10.0) * (1 - 0.5 * crowd[y][x])
            elif L == 'acidity':
                v = crowd[y][x] * (1 - ox) * 1.6
            elif L == 'pressure':
                v = crowd[y][x] * 1.25
            elif L == 'supply':
                v = max(0.0, 1 - vd[y][x] / 3.0)
            elif L == 'angio':
                v = crowd[y][x] * (1 - ox) * 1.3 + 0.15 * (1 - ox) * (crowd[y][x] > 0.05)
            elif L == 'growth':
                v = 0.25 + 0.5 * (w.st[y][x] == EPI) + 0.3 * crowd[y][x]
            elif L == 'inflam':
                v = imm[y][x] * 0.6 + crowd[y][x] * 0.5
            else:
                v = imm[y][x]
            f[y][x] = max(0.0, min(1.0, v))
    return f


# ------------------------------------------------------------------ renderers

def _h(x, y, k=0):
    return ((x * 73856093) ^ (y * 19349663) ^ (k * 83492791)) & 0xffff


def map_pixels(w, view='structure'):
    """The whole map at 2 pixels a tile."""
    c = Canvas(w.W * 2, w.H * 2)
    field = demo_field(w, view) if view in pal.LAYERS else None
    grey = view == 'clone'
    for y in range(w.H):
        for x in range(w.W):
            s = w.st[y][x]
            o = w.occ.get((x, y))
            if field is not None:
                for b in range(2):
                    for a in range(2):
                        c.set(x * 2 + a, y * 2 + b, ui.dither_index(view, field[y][x], x * 2 + a, y * 2 + b))
                if s in (BM,):
                    c.set(x * 2, y * 2, P('black'))
                continue
            h = _h(x, y)
            if s == LUMEN:
                px4 = [P('grey15')] * 4 if grey else [P('eos0')] * 4
            elif s == AIR:
                px4 = [P('grey15')] * 4 if grey else [P('air0')] * 4
            elif s == EPI:
                px4 = [P('grey14')] * 4 if grey else [P('eos1')] * 4
            elif s == BM:
                px4 = [P('grey7')] * 4 if grey else [P('bm'), P('eos5'), P('eos5'), P('bm')]
            elif s == STROMA:
                a_, b_ = (P('grey13'), P('grey12')) if grey else (P('eos1'), P('eos2'))
                px4 = [a_, b_ if h % 3 == 0 else a_, b_ if h % 5 == 0 else a_, a_]
            elif s == VESSEL:
                if grey:
                    px4 = [P('grey9')] * 4
                elif (x, y) in w.closed:
                    px4 = [P('blood3')] * 4
                else:
                    px4 = [P('blood1'), P('blood0') if h % 2 else P('blood1'), P('blood1'), P('blood2') if h % 3 == 0 else P('blood1')]
            elif s == LYMPH:
                px4 = [P('grey11')] * 4 if grey else [P('lymph1'), P('lymph0'), P('lymph0'), P('lymph1')]
            elif s == FAT:
                a_, b_ = (P('grey14'), P('grey13')) if grey else (P('fat0'), P('eos2'))
                px4 = [a_, a_, a_, b_ if h % 7 == 0 else a_]
            else:  # muscle
                if grey:
                    px4 = [P('grey11'), P('grey11'), P('grey10'), P('grey10')]
                elif (x, y) in w.muscle_v:
                    px4 = [P('mus1'), P('mus0'), P('mus1'), P('mus0')]
                else:
                    px4 = [P('mus0'), P('mus0'), P('mus1'), P('mus2') if h % 9 == 0 else P('mus1')]
            if o:
                kind, state, pk, clone = o
                base = kind.split('_')[0]
                if kind in EPI_KINDS:
                    if grey:
                        if clone:
                            m, dk = pal.clone(clone - 1), pal.clone(clone - 1, '_d')
                        else:
                            m, dk = P('eos2'), P('eos3')
                    else:
                        m, dk = (P('eos5'), P('eos7')) if kind == 'barrier' else (P('eos4'), P('hem4') if kind == 'stem' else P('hem3'))
                        if state == 'dying':
                            m, dk = P('eos7'), P('hem6')
                        if state == 'senescent':
                            m = P('sen_l')
                    order = [0, 3, 1, 2]
                    px4 = [m] * 4
                    for k in range(min(4, pk)):
                        px4[order[k]] = dk
                    if grey and state == 'dividing':
                        px4[2] = pal.clone(clone - 1, '_l') if clone else P('white')
                elif base in IMMUNE_KEY:
                    key = IMMUNE_KEY[base]
                    col = P('exh') if state == 'exhausted' else P(key)
                    if kind == 'macrophage_repair' and state != 'exhausted':
                        col = P('rep')
                    if grey:
                        col = P('grey6')
                    px4 = [col, P(key + '_d') if not grey else col, col, px4[3]]
                    if state == 'killing' and not grey:
                        px4[3] = P('flash')
                elif kind == 'debris':
                    px4 = ([P('grey9'), P('grey7'), P('grey7'), P('grey9')] if grey else
                           [P('nec0'), P('nec1') if h % 2 else P('nec0'), P('eos3') if h % 3 == 0 else P('nec0'), P('nec1')])
                elif kind == 'fibroblast':
                    px4 = list(px4)
                    px4[h % 4] = (P('grey8') if grey else (P('caf') if state == 'activated' else P('hem3')))
            c.set(x * 2, y * 2, px4[0]); c.set(x * 2 + 1, y * 2, px4[1])
            c.set(x * 2, y * 2 + 1, px4[2]); c.set(x * 2 + 1, y * 2 + 1, px4[3])
    return c


_TILE_CACHE, _CELL_CACHE = {}, {}


def edit_pixels(w, x0, y0, cols, rows, S=16, view='structure'):
    """A zoomed region drawn with the real tiles and sprites."""
    if S not in _TILE_CACHE:
        _TILE_CACHE[S] = tiles.all_tiles(S)
        _CELL_CACHE[S] = {k: v[0] for k, v in cells.all_cells(S).items()}
    T, C = _TILE_CACHE[S], _CELL_CACHE[S]
    slots = [P(cells.TINT[k]) for k in ('dark', 'mid', 'light')]
    c = Canvas(cols * S, rows * S)
    for j in range(rows):
        for i in range(cols):
            x, y = x0 + i, y0 + j
            if not w.inb(x, y):
                continue
            s = w.st[y][x]
            px_, py_ = i * S, j * S

            def mask(kind):
                m = 0
                for bit, (a, b) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))):
                    if w.get(x + a, y + b) == kind:
                        m |= bit
                return m
            if s == LUMEN:
                c.blit(T[f'lumen_{_h(x, y) % 4}'], px_, py_)
            elif s == AIR:
                c.blit(T[f'air_{_h(x, y) % 2}'], px_, py_)
            elif s == EPI:
                c.blit(T[f'epi_{(x + y) % 2}'], px_, py_)
            elif s == FAT:
                c.blit(T[f'fat_{x % 4}_{y % 4}'], px_, py_)
            elif s == MUSCLE:
                c.blit(T[f"muscle_{'v' if (x, y) in w.muscle_v else 'h'}_{x % 2}_{y % 2}"], px_, py_)
            else:
                c.blit(T[f'stroma_{x % 4}_{y % 4}'], px_, py_)
                if s == BM:
                    c.blit(T[f'membrane_{mask(BM):02d}'], px_, py_)
                elif s == VESSEL:
                    st = 'closed' if (x, y) in w.closed else 'open'
                    c.blit(T[f'vessel_{st}_{mask(VESSEL):02d}'], px_, py_)
                elif s == LYMPH:
                    c.blit(T[f'lymphatic_{mask(LYMPH):02d}'], px_, py_)
            o = w.occ.get((x, y))
            if o:
                kind, state, pk, clone = o
                if kind in EPI_KINDS:
                    sp = C[f'epi_{kind}_{state}_{pk}']
                    if view == 'clone' and clone:
                        sp = sp.remap({slots[0]: pal.clone(clone - 1, '_d'), slots[1]: pal.clone(clone - 1),
                                       slots[2]: pal.clone(clone - 1, '_l')})
                elif kind == 'debris':
                    sp = C[f'debris_{pk}']
                elif kind == 'fibroblast':
                    sp = C[f'fibroblast_{state}']
                else:
                    sp = C[f'{kind}_{state}']
                c.blit(sp, px_, py_)
    return c
