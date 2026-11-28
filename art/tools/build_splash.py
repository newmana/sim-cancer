"""The opening picture: a duct painted as a strip of tissue over a time ruler.

A trunk enters from the left and forks. One branch stays orderly; in the other a single
lineage has taken over and filled the channel. A playhead sits at the fork.

Unlike the sprites, this picture is painted: every pixel gets a material (a dark-to-light
run of palette colours) and a brightness, and ordered dither picks between neighbouring
colours. The result stays inside the master palette. It is an illustration drawn from
simple geometry, not output of the simulation, and shows no biological result.

Needs numpy as well as pillow.
"""
import numpy as np
from PIL import Image, ImageDraw
import pal
from pal import P
from px import Canvas, preview, text_w

W, H = 640, 480
TE = 26.0    # thickness of the lining
BAR = 7.0    # thickness of the flat outer cell layer
MEM = 2.6    # thickness of the membrane line
EDGE = TE + BAR + MEM
rng = np.random.default_rng(1990)

YY, XX = np.mgrid[0:H, 0:W]
X = XX.astype(np.float32)
Y = YY.astype(np.float32)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32)
TH = (BAYER[YY & 3, XX & 3] + 0.5) / 16.0


def run(*names):
    return np.array([P(n) for n in names], np.uint8)


def layer_run(name, lo=11, hi=0):
    step = -1 if lo > hi else 1
    return run(*[f'{name}{k}' for k in range(lo, hi + step, step)])


BG = run('oxygen0', 'hem6', 'hem5', 'hem4', 'hem3', 'hem2')
CYT = layer_run('angio', 11, 2)
NUC = layer_run('immune')
GOLD = layer_run('inflam')
GREEN = layer_run('growth')
LIME = layer_run('acidity')
GHOST = layer_run('pressure')
RED = layer_run('supply')
MEMBRANE = run('bm_dk', 'bm', 'eos5', 'eos3')
TEAL = run('oxygen0', 'nk_d', 'nk', 'nk_l')
WARM = run('oxygen0', 'hem6', 'supply11', 'inflam11', 'supply10', 'inflam10')
MATS = [CYT, GOLD, GREEN, LIME, GHOST]

img = np.full((H, W), P('oxygen0'), np.uint8)


def put(mask, ramp, v):
    k = np.clip(np.floor(np.clip(v, 0, 1) * (len(ramp) - 1) + TH), 0, len(ramp) - 1).astype(np.intp)
    img[mask] = ramp[k][mask]


def put_px(ys, xs, ramp, v):
    k = np.clip(np.floor(np.clip(v, 0, 1) * (len(ramp) - 1) + TH[ys, xs]), 0, len(ramp) - 1).astype(np.intp)
    img[ys, xs] = ramp[k]


# ---------------------------------------------------------------- noise

def smooth_noise(cell, seed):
    r = np.random.default_rng(seed)
    g = r.random((H // cell + 3, W // cell + 3)).astype(np.float32)
    fx, fy = X / cell, Y / cell
    ix, iy = fx.astype(np.intp), fy.astype(np.intp)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    return (g[iy, ix] * (1 - tx) + g[iy, ix + 1] * tx) * (1 - ty) + (g[iy + 1, ix] * (1 - tx) + g[iy + 1, ix + 1] * tx) * ty


def fbm(cell, seed, octaves=3):
    v, amp, tot = 0, 1.0, 0.0
    for o in range(octaves):
        v = v + amp * smooth_noise(max(2, cell >> o), seed + o * 17)
        tot += amp
        amp *= 0.5
    return v / tot


N1, N2, N3 = fbm(48, 11), fbm(20, 23), fbm(96, 5)
GRAIN = np.random.default_rng(3).random((H, W)).astype(np.float32)

# ---------------------------------------------------------------- the duct

def bezier(p, n=500):
    p = np.array(p, np.float64)
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]


def resample(pts, step):
    seg = np.hypot(*np.diff(pts, axis=0).T)
    arc = np.concatenate([[0], np.cumsum(seg)])
    a = np.linspace(0, arc[-1], int(arc[-1] // step) + 1)
    return np.stack([np.interp(a, arc, pts[:, 0]), np.interp(a, arc, pts[:, 1])], 1), a / arc[-1], arc[-1]


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


TRUNK, UPPER, LOWER = 0, 1, 2
FORK = (296, 284)
CURVES = [
    [(-40, 300), (70, 268), (180, 298), FORK],
    [FORK, (352, 258), (450, 204), (690, 178)],
    [FORK, (350, 312), (440, 352), (690, 346)],
]
RADIUS = [
    lambda u: 20 + 0 * u,
    lambda u: 20 - 3 * u,
    lambda u: 20 + 13 * smoothstep(0.10, 0.45, u) + 1.5 * np.sin(u * 19),
]
branches = []
for curve, rad in zip(CURVES, RADIUS):
    pts, u, length = resample(bezier(curve), 3.0)
    branches.append(dict(pts=pts, u=u, r=rad(u), length=length))

S = np.full((H, W), 1e9, np.float32)   # signed distance to the inner surface of the duct
BR = np.zeros((H, W), np.int8)         # which branch is nearest
U = np.zeros((H, W), np.float32)       # how far along that branch, 0 to 1
for b, br in enumerate(branches):
    for (px_, py_), r, u in zip(br['pts'], br['r'], br['u']):
        d = np.hypot(X - px_, Y - py_) - r
        m = d < S
        S[m] = d[m]
        BR[m] = b
        U[m] = u
# Inside the duct, measure depth from the outer surface instead. Where two branches part,
# this gives the wall between them its full thickness and a rounded tip.
within = S < EDGE
rim = ~within & (np.roll(within, 1, 0) | np.roll(within, -1, 0) | np.roll(within, 1, 1) | np.roll(within, -1, 1))
rim_y, rim_x = (a.astype(np.float32) for a in np.nonzero(rim))
in_y, in_x = np.nonzero(within)
depth = np.empty(len(in_x), np.float32)
for a in range(0, len(in_x), 4000):
    d2 = (in_x[a:a + 4000, None] - rim_x[None, :]) ** 2 + (in_y[a:a + 4000, None] - rim_y[None, :]) ** 2
    depth[a:a + 4000] = np.sqrt(d2.min(axis=1))
S[in_y, in_x] = EDGE - (depth - 0.5)
SO = np.clip(S - EDGE, 0, None)        # distance outside the membrane
GY, GX = np.gradient(S)
GN = np.maximum(np.hypot(GX, GY), 1e-6)
GX, GY = GX / GN, GY / GN

lumen = S < 0
lining = (S >= 0) & (S < TE)
barrier = (S >= TE) & (S < TE + BAR)
membrane = (S >= TE + BAR) & (S < EDGE)
outside = S >= EDGE

# light: brightest around the fork, dark behind the title and under the ruler
LIGHT = (1 - 0.5 * np.clip(np.hypot((X - 390) / 430, (Y - 285) / 310), 0, 1) ** 2) \
    * (0.28 + 0.72 * smoothstep(92, 170, Y)) * (0.3 + 0.7 * smoothstep(456, 418, Y))


def inside(x, y):
    return 0 <= x < W and 0 <= y < H


def darts(mask, mind, existing=(), limit=60000):
    """Scatter points on the mask, no two closer than mind, keeping clear of existing points."""
    grid = {}

    def key(x, y):
        return int(x // mind), int(y // mind)

    def near(x, y):
        kx, ky = key(x, y)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for (qx, qy) in grid.get((kx + a, ky + b), ()):
                    if (qx - x) ** 2 + (qy - y) ** 2 < mind * mind:
                        return True
        return False

    for (x, y) in existing:
        grid.setdefault(key(x, y), []).append((x, y))
    ys, xs = np.nonzero(mask)
    out = []
    for k in rng.permutation(len(xs))[:limit]:
        x, y = float(xs[k]), float(ys[k])
        if not near(x, y):
            grid.setdefault(key(x, y), []).append((x, y))
            out.append((x, y))
    return out


def voronoi(mask, seeds):
    """For each pixel of the mask: nearest seed, second nearest, distance, distance to the shared wall."""
    ys, xs = np.nonzero(mask)
    sd = np.asarray(seeds, np.float32)
    n = len(xs)
    i1, i2 = np.empty(n, np.intp), np.empty(n, np.intp)
    d1, d2 = np.empty(n, np.float32), np.empty(n, np.float32)
    for a in range(0, n, 20000):
        px_ = xs[a:a + 20000, None].astype(np.float32)
        py_ = ys[a:a + 20000, None].astype(np.float32)
        D = (px_ - sd[None, :, 0]) ** 2 + (py_ - sd[None, :, 1]) ** 2
        idx = np.argpartition(D, 1, axis=1)[:, :2]
        da = np.take_along_axis(D, idx, 1)
        sw = da[:, 0] > da[:, 1]
        idx[sw] = idx[sw][:, ::-1]
        da[sw] = da[sw][:, ::-1]
        i1[a:a + 20000], i2[a:a + 20000] = idx[:, 0], idx[:, 1]
        d1[a:a + 20000], d2[a:a + 20000] = np.sqrt(da[:, 0]), np.sqrt(da[:, 1])
    gap = np.hypot(sd[i1, 0] - sd[i2, 0], sd[i1, 1] - sd[i2, 1])
    wall = (d2 ** 2 - d1 ** 2) / (2 * np.maximum(gap, 1e-3))
    return ys, xs, i1, i2, d1, wall


def along_walls(offset, spacing, jitter, tol):
    """Seeds at a fixed depth in the wall, evenly spaced along both sides of every branch."""
    out = []
    for b, br in enumerate(branches):
        pts, r = br['pts'], br['r']
        tan = np.gradient(pts, axis=0)
        tan /= np.hypot(tan[:, 0], tan[:, 1])[:, None]
        for side in (-1, 1):
            nxt = rng.uniform(0, spacing)
            for i in range(len(pts)):
                arc = i * 3.0
                if arc < nxt:
                    continue
                nxt = arc + spacing + rng.uniform(-jitter, jitter)
                nx_, ny_ = -tan[i, 1] * side, tan[i, 0] * side
                x = pts[i, 0] + nx_ * (r[i] + offset)
                y = pts[i, 1] + ny_ * (r[i] + offset)
                if not (-24 <= x < W + 24):
                    continue
                if inside(x, y):
                    if abs(S[int(y), int(x)] - offset) > tol:
                        continue   # the fork: this spot belongs to another branch
                    nx_, ny_ = GX[int(y), int(x)], GY[int(y), int(x)]
                out.append((x, y, nx_, ny_, b, br['u'][i]))
    return out


# ---------------------------------------------------------------- background tissue

so = SO
fibre = (0.5 + 0.5 * np.cos(so * 0.46 + 7.0 * N1)) ** 8
bundle = (0.5 + 0.5 * np.cos(X * 0.035 + Y * 0.11 + 9 * N3 + 3 * N1)) ** 10
v = 0.06 + 0.10 * N3 + 0.05 * N2 + 0.40 * fibre * np.exp(-so / 60.0) + 0.16 * bundle * np.clip(so / 80, 0, 1)
put(np.ones((H, W), bool), BG, v * LIGHT)
# a warm cast in the tissue around the branch that changed
warm = outside & (BR == LOWER) & (U > 0.2)
heat = np.exp(-so / 16.0) * smoothstep(0.2, 0.34, U) * (0.75 + 0.5 * N2)
put(warm & (heat > 0.16), WARM, heat * 0.9 * LIGHT)

# fat: big empty cells with thin walls, in the left-hand corners
fat_bias = np.maximum((1 - X / 300) * (1 - Y / 250), (1 - X / 330) * (Y - 340) / 140) + 0.35 * N3
fat_seeds = darts(np.ones((H, W), bool), 30)
fat_on = np.array([fat_bias[int(y), int(x)] > 0.42 and SO[int(y), int(x)] > 30 for x, y in fat_seeds])
ys, xs, i1, i2, d1, wall = voronoi(SO > 14, fat_seeds)
is_wall = (wall < 1.3) & (fat_on[i1] | fat_on[i2])
body = fat_on[i1] & ~is_wall
fx = np.array([p[0] for p in fat_seeds], np.float32)
fy = np.array([p[1] for p in fat_seeds], np.float32)
gloss = np.clip((-(xs - fx[i1]) - (ys - fy[i1])) / 22.0, 0, 1) * ((wall > 2.5) & (wall < 7))
lp = LIGHT[ys, xs]
put_px(ys[body], xs[body], BG, ((0.03 + 0.16 * gloss) * lp)[body])
put_px(ys[is_wall], xs[is_wall], BG, (0.62 * lp)[is_wall])
FAT = np.zeros((H, W), bool)
FAT[ys[fat_on[i1]], xs[fat_on[i1]]] = True


def stamp(cx, cy, reach, paint):
    """Calls paint with the pixels around (cx, cy) and their offsets from it."""
    x0, x1 = max(0, int(cx - reach)), min(W, int(cx + reach) + 2)
    y0, y1 = max(0, int(cy - reach)), min(H, int(cy + reach) + 2)
    if x0 >= x1 or y0 >= y1:
        return
    ys_, xs_ = np.mgrid[y0:y1, x0:x1]
    ys_, xs_ = ys_.ravel(), xs_.ravel()
    paint(ys_, xs_, xs_ - cx, ys_ - cy)


# stromal cells: thin dim nuclei lying along the fibres
for (x, y) in darts(outside & (SO > 8) & (SO < 150) & ~FAT, 34)[:34]:
    tx_, ty_ = -GY[int(y), int(x)], GX[int(y), int(x)]

    def paint(ys_, xs_, dx, dy, tx_=tx_, ty_=ty_):
        a, b = dx * tx_ + dy * ty_, -dx * ty_ + dy * tx_
        m = (a / 5.5) ** 2 + (b / 1.6) ** 2 < 1
        put_px(ys_[m], xs_[m], NUC, 0.27 * LIGHT[ys_[m], xs_[m]])
    stamp(x, y, 8, paint)

# small vessels, cut across
for (vx, vy, vr) in [(118, 394, 14), (252, 384, 10), (66, 168, 11)]:
    if SO[vy, vx] < vr + 5:
        continue
    cells = [(rng.uniform(-vr + 7, vr - 7), rng.uniform(-vr + 7, vr - 7)) for _ in range(3 + vr // 5)]

    def paint(ys_, xs_, dx, dy, vr=vr, cells=cells):
        d = np.hypot(dx, dy)
        lp_ = LIGHT[ys_, xs_]
        v_ = np.where(d > vr - 3.4, 0.50 - 0.12 * (dx + dy) / vr, 0.10)
        v_ = np.where(d > vr - 1.0, 0.16, v_)
        for (ox, oy) in cells:
            dd = np.hypot(dx - ox, dy - oy)
            v_ = np.where((dd < 3.3) & (d < vr - 3.4), np.where(dd < 1.0, 0.5, 0.74), v_)
        m = d <= vr
        put_px(ys_[m], xs_[m], RED, (v_ * lp_)[m])
    stamp(vx, vy, vr + 1, paint)

# ---------------------------------------------------------------- the wall of the duct

put(lumen, BG, (0.02 + 0.06 * N2) * LIGHT)
put(membrane, MEMBRANE, (0.42 + 0.3 * N2 + 0.2 * GRAIN) * LIGHT)

# flat outer cells
flat = along_walls(TE + BAR / 2, 30, 3, 2.5)
ys, xs, i1, i2, d1, wall = voronoi(barrier, [(p[0], p[1]) for p in flat])
fa = np.array(flat, np.float32)
dx, dy = xs - fa[i1, 0], ys - fa[i1, 1]
a = dx * fa[i1, 2] + dy * fa[i1, 3]
b = -dx * fa[i1, 3] + dy * fa[i1, 2]
lp = LIGHT[ys, xs]
v = np.where(wall < 0.9, 0.08, 0.30 + 0.06 * (GRAIN[ys, xs] - 0.5))
put_px(ys, xs, CYT, v * lp)
m = (a / 2.2) ** 2 + (b / 6.5) ** 2 < 1
put_px(ys[m], xs[m], NUC, (0.42 * lp)[m])

# the lining: tall cells in order, and one lineage that has stopped keeping order
seeds = along_walls(TE / 2, 17.5, 2.4, 4.5)
# where order is lost: further along the walls than down the middle of the channel
zone = (BR == LOWER) & (U > 0.24 + 0.17 * np.clip(-S / 18, 0, 1) + 0.07 * (N2 - 0.5)) & (S < TE)
seeds = [p for p in seeds if not (p[4] == LOWER and p[5] > 0.24)]
taken = [(p[0], p[1]) for p in seeds]
for (x, y) in darts(lining & (np.abs(S - TE / 2) < 5) & ~zone, 15, taken):   # fill the fork
    seeds.append((x, y, GX[int(y), int(x)], GY[int(y), int(x)], int(BR[int(y), int(x)]), float(U[int(y), int(x)])))
n_tall = len(seeds)
taken = [(p[0], p[1]) for p in seeds]
loose = darts(zone, 13.5, taken)
for (x, y) in loose:
    seeds.append((x, y, 1.0, 0.0, LOWER, float(U[int(y), int(x)])))
sa = np.array(seeds, np.float32)
n = len(seeds)
tall = np.arange(n) < n_tall
mat = np.zeros(n, np.intp)
mat[~tall] = 1
mat[tall & (sa[:, 4] == LOWER) & (sa[:, 5] > 0.10 + rng.uniform(-0.03, 0.03, n))] = 1


def nearest(x, y, k, want_tall=True):
    d = np.hypot(sa[:, 0] - x, sa[:, 1] - y) + np.where(tall == want_tall, 0, 1e6)
    return np.argsort(d)[:k]


def wall_point(b, u, side):
    br = branches[b]
    i = int(u * (len(br['pts']) - 1))
    t = br['pts'][min(i + 1, len(br['pts']) - 1)] - br['pts'][max(i - 1, 0)]
    t /= np.hypot(*t)
    return br['pts'][i, 0] - t[1] * side * (br['r'][i] + TE / 2), br['pts'][i, 1] + t[0] * side * (br['r'][i] + TE / 2)


# three small lineages that went nowhere
mat[nearest(*wall_point(TRUNK, 0.36, -1), 2)] = 2
mat[nearest(*wall_point(UPPER, 0.62, -1), 3)] = 3
mat[nearest(*wall_point(TRUNK, 0.74, 1), 1)] = 4

bright = rng.uniform(-0.05, 0.05, n).astype(np.float32)
# nuclei: tall cells carry a long nucleus toward the outer side; loose cells a round one of any size
ncx = sa[:, 0] + np.where(tall, sa[:, 2] * 2.5, rng.uniform(-1.5, 1.5, n))
ncy = sa[:, 1] + np.where(tall, sa[:, 3] * 2.5, rng.uniform(-1.5, 1.5, n))
round_r = rng.uniform(3.3, 5.6, n)
ra = np.where(tall, rng.uniform(5.6, 6.6, n), round_r).astype(np.float32)
rb = np.where(tall, rng.uniform(4.0, 4.7, n), round_r * rng.uniform(0.85, 1.0, n)).astype(np.float32)

ys, xs, i1, i2, d1, wall = voronoi(lining | (lumen & (BR == LOWER)), [(p[0], p[1]) for p in seeds])
sx = S[ys, xs]
is_cell = (sx >= 0) | (~tall[i1] & (d1 < 12.6))   # in the channel, a loose cell is a round blob
free = (sx < 0) & is_cell                       # loose cells standing in the channel
lp = LIGHT[ys, xs]
dx, dy = xs - sa[i1, 0], ys - sa[i1, 1]
v = 0.40 + 0.22 * (1 - np.clip(sx / TE, 0, 1)) + bright[i1] + 0.07 * (GRAIN[ys, xs] - 0.5)
v += 0.12 * np.clip((-dx - dy) / 14.0, -1, 1)
v = np.where(tall[i1], v, v + 0.06)
v = np.where(tall[i1] & (sx < 2.2), v + 0.22, v)             # the bright inner surface
v = np.where(free & (d1 > 10.4), v + 0.16, v)                # rim of a loose cell
edge = (wall < 1.05) | (free & (d1 > 11.6)) | (sx > TE - 0.9)
v = np.where(edge, 0.09, v)
ndx, ndy = xs - ncx[i1], ys - ncy[i1]
na = ndx * sa[i1, 2] + ndy * sa[i1, 3]
nb = -ndx * sa[i1, 3] + ndy * sa[i1, 2]
rho = (na / ra[i1]) ** 2 + (nb / rb[i1]) ** 2
nucleus = (rho < 1) & ~edge & is_cell
vn = 0.50 + 0.28 * (1 - rho) + 0.16 * np.clip((-ndx - ndy) / (ra[i1] + rb[i1]), -1, 1)
vn = np.where(rho > 0.70, 0.27, vn)
for k, ramp in enumerate(MATS):
    sel = is_cell & ~nucleus & (mat[i1] == k)
    put_px(ys[sel], xs[sel], ramp, (v * lp)[sel])
put_px(ys[nucleus], xs[nucleus], NUC, (vn * lp)[nucleus])


def round_cell(cx, cy, r, ramp, body=0.6, nuc=NUC, nuc_r=0.46, nuc_v=0.6):
    def paint(ys_, xs_, dx, dy):
        d = np.hypot(dx, dy)
        lp_ = LIGHT[ys_, xs_]
        v_ = body + 0.25 * np.clip((-dx - dy) / (2 * r), -1, 1)
        v_ = np.where(d > r - 1.1, 0.12, v_)
        m = d <= r
        put_px(ys_[m], xs_[m], ramp, (v_ * lp_)[m])
        dn = np.hypot(dx - 0.7, dy - 0.7)
        m = dn <= r * nuc_r
        put_px(ys_[m], xs_[m], nuc, ((nuc_v + 0.2 * np.clip((-dx - dy) / r, -1, 1)) * lp_)[m])
    stamp(cx, cy, r + 1, paint)


# one cell of a small lineage, shed and adrift in the channel
i = int(0.47 * (len(branches[TRUNK]['pts']) - 1))
round_cell(branches[TRUNK]['pts'][i, 0], branches[TRUNK]['pts'][i, 1] - 4, 7.6, GREEN)

for u_, off in ((0.20, -6), (0.13, 5)):
    i = int(u_ * (len(branches[LOWER]['pts']) - 1))
    gx_, gy_ = branches[LOWER]['pts'][i]
    if S[int(gy_ + off), int(gx_)] < -8.5:
        round_cell(gx_, gy_ + off, 6.4, GOLD, body=0.66)

# wandering cells, gathered around the branch that changed
near_change = outside & (SO > 8) & (SO < 46) & (BR == LOWER) & (U > 0.22) & (Y < 418)
elsewhere = outside & (SO > 9) & (SO < 110) & ~FAT & (Y > 120) & (Y < 418)
rovers = darts(near_change, 15)[:15]
rovers += darts(elsewhere, 46, rovers)[:9]
for (x, y) in rovers:
    round_cell(x, y, 5.6, TEAL, body=0.72, nuc=TEAL, nuc_r=0.55, nuc_v=0.34)

img[img == 0] = P('black')
c = Canvas(W, H)
c.d[:] = img.tobytes()

# ---------------------------------------------------------------- the ruler and the playhead

RY = 428
YEAR0, PER_YEAR = 32, 6.4


def year_x(yr):
    return YEAR0 + int(round(yr * PER_YEAR))


c.rect(year_x(0) - 4, RY - 1, year_x(90) - year_x(0) + 9, 10, P('black'))
c.rect(year_x(0) - 3, RY, year_x(90) - year_x(0) + 7, 8, P('paper'))
for yr in range(91):
    h = 5 if yr % 10 == 0 else (3 if yr % 5 == 0 else 1)
    c.vline(year_x(yr), RY + 8 - h, h, P('dark') if yr % 10 == 0 else P('shadow'))
for yr in range(0, 91, 10):
    t = str(yr)
    c.text(year_x(yr) - text_w(t) // 2 + 1, RY + 12, t, P('grey9'))
PH = year_x(41)
c.vline(PH, 124, RY + 9 - 124, P('alert'))
c.vline(PH + 1, 124, RY + 9 - 124, P('black'))
for k in range(5):
    c.hline(PH - 4 + k, 118 + k, 10 - 2 * k, P('alert'))
c.hline(PH - 4, 117, 10, P('black'))

img = np.frombuffer(bytes(c.d), np.uint8).reshape(H, W).copy()

# ---------------------------------------------------------------- the lettering

SS = 4
WIDTH = {'S': .74, 'I': .22, 'M': 1.0, 'C': .78, 'A': .90, 'N': .82, 'E': .64, 'R': .78}


def glyph(ch, cap, t):
    """One capital, cap pixels tall with strokes t wide, as a mask."""
    th = t * 0.92
    w = int(round(cap * WIDTH[ch]))
    im = Image.new('L', (w * SS, cap * SS), 0)
    d = ImageDraw.Draw(im)

    def R(x0, y0, x1, y1, f=255):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], fill=f)

    def RR(x0, y0, x1, y1, r, f=255):
        d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=max(1, r) * SS, fill=f)

    def PG(pts, f=255):
        d.polygon([(x * SS, y * SS) for x, y in pts], fill=f)

    if ch == 'I':
        R(0, 0, w, cap)
    elif ch == 'E':
        R(0, 0, t, cap); R(0, 0, w, th); R(0, (cap - th) / 2, w * 0.88, (cap + th) / 2); R(0, cap - th, w, cap)
    elif ch == 'C':
        RR(0, 0, w + 4, cap, w * 0.46); RR(t, th, w + 4 - t, cap - th, w * 0.46 - t, 0)
        R(w * 0.58, cap * 0.33, w + 5, cap * 0.67, 0)
    elif ch == 'S':
        # two bowls sharing the middle bar: the upper one open to the right, the lower one to the left
        m, r = cap / 2, cap * 0.27
        lower = Image.new('L', im.size, 0)
        upper, d = im, ImageDraw.Draw(im)
        RR(0, 0, w, m + th / 2, r); RR(t, th, w - t, m - th / 2, r - t, 0)
        R(w - t - 0.5, cap * 0.31, w + 1, m + th / 2 + 1, 0)
        d = ImageDraw.Draw(lower)
        RR(0, m - th / 2, w, cap, r); RR(t, m + th / 2, w - t, cap - th, r - t, 0)
        R(-1, m - th / 2 - 1, t + 0.5, cap * 0.69, 0)
        im = Image.fromarray(np.maximum(np.asarray(upper), np.asarray(lower)))
    elif ch == 'M':
        v, k = cap * 0.74, t * 0.56
        R(0, 0, t, cap); R(w - t, 0, w, cap)
        PG([(0, 0), (t * 1.12, 0), (w / 2 + k, v), (w / 2 - k, v)])
        PG([(w, 0), (w - t * 1.12, 0), (w / 2 - k, v), (w / 2 + k, v)])
    elif ch == 'R':
        yb = cap * 0.57
        RR(-14, 0, w, yb, yb * 0.5); RR(t - 14, th, w - t, yb - th, yb * 0.5 - th, 0)
        PG([(t + 3, yb - th), (t + 3 + t * 1.25, yb - th), (w, cap), (w - t * 1.25, cap)])
        R(0, 0, t, cap)
    elif ch == 'N':
        R(0, 0, t, cap); R(w - t, 0, w, cap); PG([(0, 0), (t * 1.2, 0), (w, cap), (w - t * 1.2, cap)])
    elif ch == 'A':
        ax, tt = cap * 0.125, t * 1.10
        y0, y1 = cap * 0.60, cap * 0.60 + th * 0.9

        def xl(y):
            return (w / 2 - ax) * (1 - y / cap) + tt
        PG([(0, cap), (w / 2 - ax, 0), (w / 2 + ax, 0), (w, cap)])
        meet = cap * (1 - (w / 2 - tt) / (w / 2 - ax))
        PG([(w / 2, meet), (w - xl(y0), y0), (xl(y0), y0)], 0)
        PG([(xl(y1), y1), (w - xl(y1), y1), (w - xl(cap), cap), (xl(cap), cap)], 0)
    return np.asarray(im.resize((w, cap), Image.BOX)) >= 128


def shift(m, dx, dy):
    o = np.zeros_like(m)
    h, w = m.shape
    o[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = m[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)]
    return o


def grow(m, r):
    o = m.copy()
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            if a * a + b * b <= r * r + 1:
                o |= shift(m, a, b)
    return o


# The name is one word in two sizes: the S and the C stand at full height, the rest as small
# capitals on the same baseline, so it reads as SimCancer.
TEXT = 'SIMCANCER'
TALL = {0, 3}
BIG, SMALL = (74, 14.0), (57, 12.0)
LETTER_GAP, TOP = 6, 12
glyphs = [glyph(ch, *(BIG if i in TALL else SMALL)) for i, ch in enumerate(TEXT)]
total = sum(g.shape[1] for g in glyphs) + LETTER_GAP * (len(TEXT) - 1)
M = np.zeros((H, W), bool)
x = (W - total) // 2
BASE = TOP + BIG[0]
cell_at = None
for i, g in enumerate(glyphs):
    M[BASE - g.shape[0]:BASE, x:x + g.shape[1]] |= g
    if i == 3:
        cell_at = (x + g.shape[1] * 0.50, BASE - g.shape[0] / 2 - 0.5)
    x += g.shape[1] + LETTER_GAP

img[grow(shift(M, 4, 4), 1)] = P('black')
img[grow(M, 2)] = P('black')
LETTER = run('oxygen4', 'oxygen5', 'oxygen6', 'oxygen7', 'oxygen8', 'oxygen9', 'oxygen10', 'oxygen11')
put(M, LETTER, 1.0 - 0.86 * (Y - TOP) / BIG[0])
img[M & ~shift(M, 0, 1)] = P('white')                       # lit from above
low = M & ~shift(M, 0, -1)
img[low] = P('oxygen3')
img[M & ~shift(M, -1, 0) & ~low] = P('oxygen4')
# the C of Cancer is a cell: give it a nucleus
def paint(ys_, xs_, dx, dy):
    rho = (dx / 7.5) ** 2 + (dy / 10.5) ** 2
    v_ = np.where(rho > 0.74, 0.30, 0.52 + 0.26 * (1 - rho) + 0.16 * np.clip((-dx - dy) / 17, -1, 1))
    m = rho < 1
    put_px(ys_[m], xs_[m], NUC, v_[m])
stamp(cell_at[0], cell_at[1], 12, paint)
c.d[:] = img.tobytes()

assert 0 not in set(c.d), 'the splash must be opaque'
if __name__ == '__main__':
    c.save('title/splash.png', transparent=False)
    preview(c, 'preview/splash.png', 1)
    used = len(set(c.d))
    print('splash', W, 'x', H, used, 'colours; seeds', n, 'tall', n_tall, 'loose', len(loose))
