"""Structure tiles: lumen, epithelium bed, basement membrane, stroma, vessel, lymphatic, fat, muscle, air.

Each generator works at any tile size S (8 and 16 are shipped).
Connected structures (membrane, vessel, lymphatic) come as 16 autotile variants,
indexed by a 4-bit mask of which neighbours are the same structure: N=1, E=2, S=4, W=8.
Large textures (stroma, fat, muscle) are seamless blocks cut into tiles, picked by (x mod n, y mod n).
"""
import math
import random
from pal import P
from px import Canvas

N, E, S_, W = 1, 2, 4, 8


def _rng(*key):
    return random.Random('|'.join(map(str, key)))


def lumen(S, v):
    c = Canvas(S, S, P('eos0'))
    r = _rng('lumen', S, v)
    for _ in range(S // 5):
        c.set(r.randrange(S), r.randrange(S), P('eos1'))
    return c


def air(S, v):
    c = Canvas(S, S, P('air0'))
    r = _rng('air', S, v)
    for _ in range(S // 8):
        c.set(r.randrange(S), r.randrange(S), P('air1'))
    return c


def epi_bed(S, v):
    """Where epithelium sits when no cell group occupies the tile."""
    c = Canvas(S, S, P('eos1'))
    for y in range(S):
        for x in range(S):
            if (x + y * 2 + v) % 5 == 0:
                c.set(x, y, P('eos2'))
    return c


def stroma_block(S, n=4):
    """Seamless n x n tile block of pale tissue crossed by wavy collagen fibres."""
    Wd = S * n
    c = Canvas(Wd, Wd, P('eos1'))
    r = _rng('stroma', S)
    step = max(3, S // 4)
    for k in range(Wd // step):
        y0 = k * step + r.randrange(step)
        amp = r.choice([1, 1.5, 2, 2.5]) * S / 16 + 0.5
        per = r.choice([1, 2, 2, 4])
        ph = r.random() * 6.28
        col = r.choice([P('eos2'), P('eos2'), P('eos3'), P('eos3'), P('eos4')])
        x0 = r.randrange(Wd)
        length = r.randrange(Wd // 2, Wd)
        for i in range(length):
            x = (x0 + i) % Wd
            y = int(round(y0 + amp * math.sin(ph + 2 * math.pi * per * x / Wd))) % Wd
            c.set(x, y, col)
    return c


def fat_block(S, n=4):
    """Seamless block of fat cells: large clear rounds with thin pink walls."""
    Wd = S * n
    c = Canvas(Wd, Wd, P('fat0'))
    # staggered centres, two cells across the block
    cell = Wd / 2
    cents = []
    for j in range(-1, 4):
        for i in range(-1, 4):
            cents.append((i * cell + (cell / 2 if j % 2 else 0), j * cell * 0.86))
    per_y = cell * 0.86 * 2
    for y in range(Wd):
        for x in range(Wd):
            yy = y * (per_y / Wd)  # squash so the pattern tiles vertically
            ds = sorted(math.hypot(x - cx, yy - cy) for cx, cy in cents)
            if ds[1] - ds[0] < 1.0 * (S / 16) + 0.45:
                c.set(x, y, P('eos3'))
            elif ds[0] > cell * 0.36 and (x * 7 + y * 3) % 11 == 0:
                c.set(x, y, P('fat1'))
    # a crescent nucleus on a few walls
    r = _rng('fatn', S)
    for _ in range(n):
        x, y = r.randrange(Wd), r.randrange(Wd)
        for k in range(20):
            if c.get(x, y) == P('eos3'):
                c.set(x, y, P('hem3')); c.set((x + 1) % Wd, y, P('hem3'))
                break
            x = (x + 1) % Wd
    return c


def muscle_block(S, n=2):
    """Seamless block of smooth muscle: wavy bands with long nuclei."""
    Wd = S * n
    c = Canvas(Wd, Wd, P('mus0'))
    band = max(2, S // 4)
    for y in range(Wd):
        for x in range(Wd):
            yy = y + (S / 16) * 1.5 * math.sin(2 * math.pi * x / Wd * 2)
            k = int(yy // band) % 4
            c.set(x, y, [P('mus0'), P('mus1'), P('mus0'), P('mus2')][k] if (int(yy) % band) == 0 else
                  [P('mus0'), P('mus0'), P('mus1'), P('mus1')][k])
    r = _rng('mus', S)
    for _ in range(n * n * 2):
        x, y = r.randrange(Wd), r.randrange(Wd)
        for i in range(max(2, S // 4)):
            c.set((x + i) % Wd, y, P('hem4'))
    return c


def cut(block, S):
    n = block.w // S
    return {(i, j): block.crop(i * S, j * S, S, S) for j in range(n) for i in range(n)}


def _tube_shape(S, mask, half):
    """Boolean grid of a tube with arms toward the masked neighbours."""
    lo = S // 2 - half
    hi = S // 2 + half  # exclusive
    g = [[False] * S for _ in range(S)]
    if mask == 0:
        cx = cy = (S - 1) / 2
        rad = half + S / 16
        for y in range(S):
            for x in range(S):
                g[y][x] = math.hypot(x - cx, y - cy) <= rad
        return g
    for y in range(S):
        for x in range(S):
            inx, iny = lo <= x < hi, lo <= y < hi
            if inx and iny:
                g[y][x] = True
            if mask & N and inx and y < hi:
                g[y][x] = True
            if mask & S_ and inx and y >= lo:
                g[y][x] = True
            if mask & W and iny and x < hi:
                g[y][x] = True
            if mask & E and iny and x >= lo:
                g[y][x] = True
    return g


def _tube(S, mask, half, wall, fill, back, speck=None, key='t'):
    c = Canvas(S, S, back)
    g = _tube_shape(S, mask, half)
    r = _rng(key, S, mask)

    def inside(x, y):
        if 0 <= x < S and 0 <= y < S:
            return g[y][x]
        return True
    for y in range(S):
        for x in range(S):
            if not g[y][x]:
                continue
            edge = any(not inside(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if edge:
                c.set(x, y, wall)
            else:
                col = fill
                if speck and r.random() < speck[1]:
                    col = r.choice(speck[0])
                c.set(x, y, col)
    return c


def vessel(S, mask, state='open'):
    """Blood vessel: purple wall, red lumen. 'closed' is squeezed shut by pressure."""
    if state == 'open':
        return _tube(S, mask, max(2, S * 3 // 16), P('hem4'), P('blood1'), 0,
                     ([P('blood0'), P('blood0'), P('blood2')], 0.35), 'vo')
    return _tube(S, mask, max(1, S // 8), P('hem5'), P('blood3'), 0, None, 'vc')


def lymphatic(S, mask):
    """Lymphatic: thin pale wall, clear lumen."""
    return _tube(S, mask, max(2, S * 3 // 16), P('hem2'), P('lymph0'), 0, ([P('lymph1')], 0.25), 'ly')


def membrane(S, mask):
    """Basement membrane: a crisp magenta line. Drawn over a transparent ground."""
    half = 1 if S <= 8 else 2
    c = Canvas(S, S)
    g = _tube_shape(S, mask, half)

    def inside(x, y):
        return g[y][x] if 0 <= x < S and 0 <= y < S else True
    for y in range(S):
        for x in range(S):
            if g[y][x]:
                edge = any(not inside(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                c.set(x, y, P('bm') if (edge and S > 8) else P('bm_dk'))
    return c


def vessel_leak(S):
    """Overlay: red cells escaping a leaky vessel."""
    c = Canvas(S, S)
    r = _rng('leak', S)
    for _ in range(S // 2):
        a = r.random() * 6.28
        d = S * (0.32 + 0.16 * r.random())
        c.set(int(S / 2 + d * math.cos(a)), int(S / 2 + d * math.sin(a)), r.choice([P('blood0'), P('blood1')]))
    return c


def vessel_sprout(S, direction):
    """Overlay: a sprouting tip growing toward one side."""
    c = Canvas(S, S)
    m = S // 2
    L = S // 2
    for i in range(L):
        wd = max(1, (L - i) * (S // 8 + 1) // L)
        for k in range(-wd, wd + 1):
            c.set(m + k if True else 0, m - i, P('blood0') if abs(k) < wd else P('hem4'))
    c.set(m, m - L, P('hem4'))
    c.set(m - 1, m - L - 1 if m - L - 1 >= 0 else 0, P('hem3'))
    c.set(m + 1, m - L - 1 if m - L - 1 >= 0 else 0, P('hem3'))
    for _ in range({'N': 0, 'E': 1, 'S': 2, 'W': 3}[direction]):
        c = c.rot90()
    return c


def all_tiles(S):
    """name -> Canvas for every structure tile at size S."""
    t = {}
    for v in range(4):
        t[f'lumen_{v}'] = lumen(S, v)
    for v in range(2):
        t[f'air_{v}'] = air(S, v)
        t[f'epi_{v}'] = epi_bed(S, v)
    for (i, j), cv in cut(stroma_block(S), S).items():
        t[f'stroma_{i}_{j}'] = cv
    for (i, j), cv in cut(fat_block(S), S).items():
        t[f'fat_{i}_{j}'] = cv
    mb = muscle_block(S)
    for (i, j), cv in cut(mb, S).items():
        t[f'muscle_h_{i}_{j}'] = cv
    for (i, j), cv in cut(mb.rot90(), S).items():
        t[f'muscle_v_{i}_{j}'] = cv
    for m in range(16):
        t[f'membrane_{m:02d}'] = membrane(S, m)
        t[f'vessel_open_{m:02d}'] = vessel(S, m, 'open')
        t[f'vessel_closed_{m:02d}'] = vessel(S, m, 'closed')
        t[f'lymphatic_{m:02d}'] = lymphatic(S, m)
    t['vessel_leak'] = vessel_leak(S)
    for d in 'NESW':
        t[f'vessel_sprout_{d}'] = vessel_sprout(S, d)
    return t
