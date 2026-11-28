"""Portraits for the changes a lineage can carry: one 144 x 144 picture for each.

They are painted the way the opening picture is: every pixel gets a material (a dark-to-light
run of palette colours) and a brightness, and ordered dither picks between neighbouring colours.
Shapes are distance fields, so one routine shades and outlines all of them. Every picture is
laid out in a 96-unit square and painted at 1.5 pixels to the unit; change K to repaint the set
at another size.

Each picture is an emblem for what the change does, drawn from simple geometry. The colours
follow the opening picture: ordinary cells are magenta, the lineage that has changed is gold,
nuclei are blue. None of these is a micrograph and none shows a result of the simulation.

Needs numpy as well as pillow.
"""
import json
import os
import numpy as np
import pal
from pal import P
from px import Canvas, OUT, preview

S = 96                     # the square every picture is laid out in, in units
K = 1.5                    # pixels to the unit
PXN = int(round(S * K))    # so each picture is 144 pixels square
YY, XX = np.mgrid[0:PXN, 0:PXN]
X = (XX / K).astype(np.float32)
Y = (YY / K).astype(np.float32)
DOT = max(1, int(round(K)))
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32)
TH = (BAYER[YY & 3, XX & 3] + 0.5) / 16.0
ALL = np.ones((PXN, PXN), bool)


def run(*names):
    return np.array([P(n) for n in names], np.uint8)


def layer_run(name, lo=11, hi=0):
    step = -1 if lo > hi else 1
    return run(*[f'{name}{k}' for k in range(lo, hi + step, step)])


# materials, dark to light
BG = run('oxygen0', 'hem6', 'hem5', 'hem4', 'hem3')
CYT = layer_run('angio', 11, 2)
NUC = layer_run('immune')
GOLD = layer_run('inflam')
GREEN = layer_run('growth')
LIME = layer_run('acidity')
GHOST = layer_run('pressure')
RED = layer_run('supply')
AMBER = layer_run('nutrients')
STEEL = run(*[f'grey{k}' for k in range(1, 16)])
MEMBRANE = run('bm_dk', 'bm', 'eos5', 'eos3')
# halos start in the background's own colours, so their edges do not show
HALO_GOLD = run('oxygen0', 'hem6', 'hem5', 'supply11', 'inflam11', 'supply10', 'inflam10', 'inflam9')
HALO_PINK = run('oxygen0', 'hem6', 'hem5', 'angio11', 'angio10', 'angio9', 'angio8')
HALO_GREEN = run('oxygen0', 'hem6', 'growth11', 'growth10', 'growth9', 'growth8')
HALO_BLUE = run('oxygen0', 'hem6', 'immune11', 'immune10', 'immune9', 'immune8')
HALO_LIME = run('oxygen0', 'hem6', 'acidity11', 'acidity10', 'acidity9', 'acidity8')
HALO_RED = run('oxygen0', 'hem6', 'supply11', 'supply10', 'supply9', 'supply8', 'supply7')
INK = 'oxygen0'


class Pic:
    def __init__(self):
        self.img = np.full((PXN, PXN), P(INK), np.uint8)

    def put(self, mask, ramp, v):
        v = np.broadcast_to(np.asarray(v, np.float32), (PXN, PXN))
        k = np.clip(np.floor(np.clip(v, 0, 1) * (len(ramp) - 1) + TH), 0, len(ramp) - 1).astype(np.intp)
        self.img[mask] = ramp[k][mask]

    def flat(self, mask, name):
        self.img[mask] = P(name)

    def dot(self, x, y, name):
        """A speck at (x, y) in units: one pixel, or a small block at larger sizes."""
        x, y = int(round(x * K)), int(round(y * K))
        self.img[max(0, y):max(0, y + DOT), max(0, x):max(0, x + DOT)] = P(name)

    def canvas(self):
        c = Canvas(PXN, PXN)
        self.img[self.img == 0] = P('black')
        c.d[:] = self.img.tobytes()
        return c


# ---------------------------------------------------------------- noise

def smooth_noise(cell, seed):
    r = np.random.default_rng(seed)
    g = r.random((S // cell + 3, S // cell + 3)).astype(np.float32)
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


# ---------------------------------------------------------------- distance fields (negative inside)

def disc(cx, cy, r):
    return np.hypot(X - cx, Y - cy) - r


def ell(cx, cy, rx, ry, rot=0.0):
    c, s = np.cos(rot), np.sin(rot)
    a = (X - cx) * c + (Y - cy) * s
    b = -(X - cx) * s + (Y - cy) * c
    return (np.hypot(a / rx, b / ry) - 1) * min(rx, ry)


def seg(x0, y0, x1, y1, r=0.0):
    px_, py_ = X - x0, Y - y0
    dx, dy = x1 - x0, y1 - y0
    t = np.clip((px_ * dx + py_ * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
    return np.hypot(px_ - t * dx, py_ - t * dy) - r


def line(pts, r):
    d = np.full((PXN, PXN), 1e9, np.float32)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = np.minimum(d, seg(x0, y0, x1, y1, r))
    return d


def box(cx, cy, hw, hh, rot=0.0, rad=0.0):
    c, s = np.cos(rot), np.sin(rot)
    a = np.abs((X - cx) * c + (Y - cy) * s) - hw + rad
    b = np.abs(-(X - cx) * s + (Y - cy) * c) - hh + rad
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - rad


def poly(pts):
    d = np.full((PXN, PXN), 1e9, np.float32)
    inside = np.zeros((PXN, PXN), bool)
    n = len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        d = np.minimum(d, seg(x0, y0, x1, y1))
        if y0 != y1:
            inside ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return np.where(inside, -d, d)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def turn(pts, cx, cy, ang):
    c, s = np.cos(ang), np.sin(ang)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


# ---------------------------------------------------------------- painting

def backdrop(p, seed, cx=48, cy=48, lo=0.08, hi=0.34, fibres=0.0, ramp=BG, reach=62):
    n1, n2 = fbm(40, seed), fbm(14, seed + 7)
    light = 1 - np.clip(np.hypot((X - cx) / reach, (Y - cy) / reach), 0, 1) ** 2
    v = lo + (hi - lo) * light * (0.55 + 0.45 * n1) + 0.06 * (n2 - 0.5)
    if fibres:
        v = v + fibres * (0.5 + 0.5 * np.cos(Y * 0.55 + 7 * n1 + X * 0.10)) ** 8
    p.put(ALL, ramp, v)
    return v


def glow(p, cx, cy, r, ramp, strength=1.0, floor=0.2, mask=None):
    v = strength * np.exp(-(np.hypot(X - cx, Y - cy) / r) ** 2)
    m = v > floor
    if mask is not None:
        m &= mask
    p.put(m, ramp, v)


def solid(p, d, ramp, base=0.62, lit=0.24, bevel=6.0, rim=0.08, rim_w=1.1, add=0.0, outline=0.0, mask=None):
    """Fills a shape, lit from the upper left and rounded off toward its edge, with a dark rim."""
    if outline:
        m = (d > 0) & (d <= outline)
        p.flat(m if mask is None else m & mask, INK)
    gy, gx = np.gradient(d)
    n = np.maximum(np.hypot(gx, gy), 1e-6)
    facing = (-gx - gy) / (n * 1.4142)
    v = base + lit * facing * np.clip(1 + d / bevel, 0, 1) + add
    if rim_w > 0:
        v = np.where(d > -rim_w, rim, v)
    m = d <= 0
    p.put(m if mask is None else m & mask, ramp, v)


def stroke(p, d, ramp, v=0.9, outline=1.0):
    """A thin shape: one flat tone over a dark edge, so it reads against anything."""
    if outline:
        p.flat((d > 0) & (d <= outline), INK)
    p.put(d <= 0, ramp, v)


def cell(p, cx, cy, r, ramp=CYT, nuc=NUC, ry=None, rot=0.0, nr=0.44, body=0.62, noff=(0.5, 0.5), nuc_v=0.56, outline=0.0):
    ry = r if ry is None else ry
    solid(p, ell(cx, cy, r, ry, rot), ramp, base=body, bevel=min(r, ry), outline=outline)
    if nuc is not None:
        solid(p, ell(cx + noff[0], cy + noff[1], r * nr, ry * nr, rot), nuc, base=nuc_v, bevel=min(r, ry) * nr, rim=0.27, rim_w=0.9)


def spark(p, cx, cy, r, name='white'):
    for k in range(-r, r + 1):
        p.dot(cx + k, cy, name)
        p.dot(cx, cy + k, name)
    for k in range(-(r // 2), r // 2 + 1):
        p.dot(cx + k, cy + k, name)
        p.dot(cx + k, cy - k, name)


def dashes(d, half=0.8, n=3):
    """The outline of a shape, broken into dashes."""
    n = max(1, int(round(n * K)))
    return (np.abs(d) <= half) & (((XX // n) + (YY // n)) % 2 == 0)


def helix(p, x0, y0, x1, y1, amp, wave, r=1.8, a=GHOST, b=GHOST, rung=GHOST, phase=0.0, skip=None,
          v_front=0.8, v_back=0.4, mark=None):
    """A double helix along a line. Returns the middle of each rung. `skip` leaves a break in it."""
    L = float(np.hypot(x1 - x0, y1 - y0))
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    t = np.linspace(0, L, int(L * 3))
    ph = 2 * np.pi * t / wave + phase
    keep = np.ones(len(t), bool)
    if skip:
        keep &= ~((t > skip[0]) & (t < skip[1]))

    def strand(sign, front):
        sel = keep & ((np.cos(ph) * sign > 0) == front)
        d = np.full((PXN, PXN), 1e9, np.float32)
        for tt, pp in zip(t[sel], ph[sel]):
            off = amp * np.sin(pp) * sign
            d = np.minimum(d, np.hypot(X - (x0 + ux * tt + nx * off), Y - (y0 + uy * tt + ny * off)) - r)
        return d

    for sign, ramp in ((1, a), (-1, b)):
        stroke(p, strand(sign, False), ramp, v_back, outline=0.8)
    mids = []
    k = 0
    for tt in np.arange(wave / 12, L, wave / 6):
        pp = 2 * np.pi * tt / wave + phase
        if abs(np.sin(pp)) < 0.45 or (skip and skip[0] - 1 < tt < skip[1] + 1):
            continue
        off = amp * np.sin(pp)
        ax, ay = x0 + ux * tt, y0 + uy * tt
        d = seg(ax + nx * off, ay + ny * off, ax - nx * off, ay - ny * off, 0.7)
        if mark and mark[0] == k:
            stroke(p, seg(ax + nx * off, ay + ny * off, ax - nx * off, ay - ny * off, 1.3), mark[1], 0.85, outline=0.8)
        else:
            p.put(d <= 0, rung, 0.5)
        mids.append((ax, ay))
        k += 1
    for sign, ramp in ((1, a), (-1, b)):
        stroke(p, strand(sign, True), ramp, v_front, outline=0.8)
    return mids


def receptor(p, bx, by, ang, size, ramp=CYT, v=0.95, r=1.1):
    """A Y-shaped receptor standing on a surface. Returns where its arms part."""
    ux, uy = np.cos(ang), np.sin(ang)
    fx, fy = bx + ux * size * 0.55, by + uy * size * 0.55
    d = seg(bx, by, fx, fy, r)
    for s in (-1, 1):
        a2 = ang + s * 0.62
        d = np.minimum(d, seg(fx, fy, fx + np.cos(a2) * size * 0.5, fy + np.sin(a2) * size * 0.5, r))
    stroke(p, d, ramp, v)
    return fx, fy


def bolt(p, cx, cy, h, lean=0.0):
    """A lightning bolt, top centre at (cx, cy), running down h pixels."""
    k = h / 36.0
    pts = [(5, 0), (-6, 17), (1, 17), (-5, 36), (10, 13), (3, 13), (9, 0)]
    pts = [(cx + x * k + lean * y * k, cy + y * k) for x, y in pts]
    d = poly(pts)
    p.flat((d > 0) & (d <= 1.6), INK)
    p.put((d > 0) & (d <= 0.9), GOLD, 0.62)
    p.put(d <= 0, GOLD, 0.84 + 0.16 * (1 - (Y - cy) / h))


def wall(p, y0, hole=None, seed=3, x_from=0, x_to=S):
    """The layer round a duct, running across the picture: flat cells over a membrane line.

    `hole` is (centre, half-width): a ragged gap. Returns the mask of the gap.
    """
    n = fbm(6, seed, 2)
    gap = np.zeros((PXN, PXN), bool)
    if hole:
        gap = np.abs(X - hole[0]) < hole[1] + 3.5 * (n - 0.5) + 1.5 * np.sin(Y * 1.3)
    band = (Y >= y0) & (Y < y0 + 15) & (X >= x_from) & (X < x_to) & ~gap
    # flat cells, each a low ellipse, with a dark seam between neighbours
    for cx in range(x_from - 4, x_to + 12, 17):
        d = ell(cx, y0 + 5.5, 9.4, 5.6)
        solid(p, d, CYT, base=0.5, bevel=5, lit=0.2, mask=band & (Y < y0 + 11))
        solid(p, ell(cx + 0.5, y0 + 5.5, 4.6, 2.0), NUC, base=0.5, bevel=2, rim=0.25, rim_w=0.8, mask=band & (Y < y0 + 11))
    mem = band & (Y >= y0 + 11)
    p.put(mem, MEMBRANE, 0.25 + 0.5 * ((Y - y0 - 11) < 2) + 0.2 * n)
    return gap


def lining(p, base_y, height, centres, width=14, ramp=CYT, skip=()):
    """Tall cells standing in a row on a membrane line at base_y."""
    for k, cx in enumerate(centres):
        if k in skip:
            continue
        d = box(cx, base_y - height / 2, width / 2, height / 2, rad=3.0)
        solid(p, d, ramp, base=0.6, bevel=5, lit=0.22)
        solid(p, ell(cx + 0.3, base_y - height * 0.36, width * 0.27, height * 0.2), NUC, base=0.55, bevel=3, rim=0.27, rim_w=0.9)
    p.put((Y >= base_y) & (Y < base_y + 3), MEMBRANE, 0.3 + 0.5 * (Y < base_y + 1.5))


# ---------------------------------------------------------------- the pictures

def passenger():
    """A stretch of DNA with one letter changed, and nothing else different."""
    p = Pic()
    backdrop(p, 1, lo=0.07, hi=0.36)
    glow(p, 48, 48, 32, HALO_BLUE, 0.62)
    mids = helix(p, 10, 90, 86, 6, amp=11, wave=36, r=2.0, a=GHOST, b=GHOST, rung=GHOST, mark=(7, AMBER))
    mx, my = mids[7]
    spark(p, int(mx) + 15, int(my) - 9, 3, 'nutrients2')
    return p


def cell_interior(p, seed, glow_at=None):
    """Looking out from inside a cell: its membrane across the top, its nucleus rising at the foot."""
    R, mcx, mcy = 110.0, 48.0, 134.0
    dist = np.hypot(X - mcx, Y - mcy)
    backdrop(p, seed, cy=8, lo=0.05, hi=0.2)
    n = fbm(18, seed + 3)
    p.put(dist < R, BG, 0.2 + 0.2 * n + 0.14 * np.exp(-((Y - 52) / 26) ** 2))
    if glow_at:
        glow(p, glow_at[0], glow_at[1], glow_at[2], HALO_GOLD, 0.95, mask=dist < R)
    band = np.abs(dist - R)
    p.put(band < 3.2, MEMBRANE, np.where(band < 1.0, 0.1, np.where(dist > R, 0.95, 0.6)))
    # the nucleus
    dn = disc(48, 124, 44)
    solid(p, dn, NUC, base=0.42, bevel=10, lit=0.2, rim=0.2, add=0.12 * (fbm(7, seed + 9) - 0.5))
    return lambda x: mcy - np.sqrt(R * R - (x - mcx) ** 2)   # where the membrane is at x


def pik3ca():
    """An empty receptor, and beneath it the relay firing all the same."""
    p = Pic()
    mem = cell_interior(p, 2, (50, 44, 24))
    # a receptor with nothing bound: only a dotted ring where the signal would sit
    bx = 24
    stroke(p, seg(bx, mem(bx) + 5, bx, mem(bx) - 2, 1.5), GHOST, 0.74)
    fx, fy = receptor(p, bx, mem(bx) - 2, -np.pi / 2, 16, GHOST, 0.8, r=1.5)
    p.flat(dashes(disc(fx, fy - 8.5, 3.4), 0.75, 2), 'pressure2')
    # the relay: two lobes locked against the membrane
    solid(p, smin(disc(45, 37, 8.5), disc(56, 40, 6.5), 4), GOLD, base=0.74, bevel=7, rim=0.3, outline=1.0)
    for x in (34, 39, 62, 67):
        p.dot(x, mem(x) + 3, 'inflam2')
        p.dot(x + 1, mem(x) + 3, 'inflam2')
        p.dot(x, mem(x) + 4, 'inflam4')
        p.dot(x + 1, mem(x) + 4, 'inflam4')
    bolt(p, 48, 47, 33)
    spark(p, 44, 81, 3, 'inflam1')
    return p


def pten():
    """The same pathway with its off switch missing: only an outline where it belongs."""
    p = Pic()
    mem = cell_interior(p, 3, (60, 46, 24))
    # the signal, unreset, strung along the membrane
    for x in range(8, 92, 6):
        d = disc(x, mem(x) + 4.2, 1.7)
        p.flat((d > 0) & (d <= 0.9), INK)
        p.put(d <= 0, GOLD, 0.86)
    # where the enzyme should be
    gone = ell(31, 50, 15, 11, -0.2)
    p.put(gone <= 0, BG, 0.1 + 0.08 * fbm(9, 4))
    p.flat(dashes(gone, 0.9, 3), 'pressure2')
    for a, b in (((25, 45), (37, 55)), ((37, 45), (25, 55))):
        p.flat(seg(a[0], a[1], b[0], b[1], 0.6) <= 0, 'pressure5')
    bolt(p, 60, 36, 44)
    spark(p, 55, 81, 3, 'inflam1')
    return p


def erbb2():
    """A cell bristling with far too many receptors, pairing up and signalling on their own."""
    p = Pic()
    backdrop(p, 4, lo=0.05, hi=0.3)
    glow(p, 48, 48, 40, HALO_PINK, 1.0)
    r = 21.0
    lit = []
    for k in range(11):
        a0 = 2 * np.pi * k / 11 + 0.2
        for s in (-1, 1):
            a = a0 + s * 0.13
            receptor(p, 48 + np.cos(a) * (r - 2), 48 + np.sin(a) * (r - 2), a + s * 0.1, 19, CYT, 0.98, r=1.2)
        lit.append(a0)
    cell(p, 48, 48, r, ramp=GOLD, body=0.66, nr=0.46, outline=1.0)
    for a0 in lit:
        x, y = 48 + np.cos(a0) * (r - 3.5), 48 + np.sin(a0) * (r - 3.5)
        p.dot(x, y, 'white')
        p.dot(x + 1, y, 'inflam1')
        p.dot(x, y + 1, 'inflam1')
    return p


def ccnd1():
    """The cell cycle as a wheel, its gate standing open, and a cell in the middle dividing."""
    p = Pic()
    backdrop(p, 5, lo=0.05, hi=0.3)
    glow(p, 48, 48, 30, HALO_GREEN, 0.7)
    ang = np.arctan2(Y - 48, X - 48)
    rr = np.hypot(X - 48, Y - 48)
    turn_ = ((ang + np.pi / 2) % (2 * np.pi)) / (2 * np.pi)   # 0 at the top, rising clockwise
    ring = np.abs(rr - 33) - 4.6
    arc = np.maximum(ring, (0.09 - turn_) * 60)               # leave the gateway open at the top
    arc = np.maximum(arc, (turn_ - 0.93) * 60)
    solid(p, arc, GREEN, base=0.38, bevel=4, lit=0.2, rim=0.1, add=0.42 * turn_, outline=1.0)
    # four phases, parted by fine seams
    for f in (0.36, 0.60, 0.80):
        a = f * 2 * np.pi - np.pi / 2
        p.flat((seg(48 + np.cos(a) * 28, 48 + np.sin(a) * 28, 48 + np.cos(a) * 38, 48 + np.sin(a) * 38, 0.7) <= 0), INK)
    # the arrowhead, arriving back at the gate
    head = turn([(0, -10), (13, 0), (0, 10)], 48 + np.cos(-np.pi / 2 - 0.44) * 33, 48 + np.sin(-np.pi / 2 - 0.44) * 33, -0.44)
    solid(p, poly(head), GREEN, base=0.86, bevel=4, lit=0.12, rim=0.12, outline=1.0)
    # the gate: two posts, and the bar swung up out of the way
    post = 2 * np.pi * 0.10 - np.pi / 2
    px_, py_ = 48 + np.cos(post) * 33, 48 + np.sin(post) * 33
    stroke(p, seg(px_ - 4, py_ - 6, px_ + 5, py_ + 6, 1.6), STEEL, 0.75)
    hx, hy = px_ + 5, py_ + 6
    bar = seg(hx, hy, hx + 17, hy - 9, 1.9)
    p.flat((bar > 0) & (bar <= 1.0), INK)
    along = ((X - hx) * 0.88 + (Y - hy) * -0.47)
    p.img[(bar <= 0) & ((along // 4) % 2 == 0)] = P('white')
    p.img[(bar <= 0) & ((along // 4) % 2 == 1)] = P('blood1')
    # a cell pinching in two
    body = smin(disc(40, 53, 10.5), disc(56, 44, 10.5), 5)
    solid(p, body, GOLD, base=0.66, bevel=9, outline=1.0)
    for cx, cy in ((40, 53), (56, 44)):
        solid(p, ell(cx, cy, 4.6, 4.6), NUC, base=0.56, bevel=4, rim=0.27, rim_w=0.9)
    return p


def myc():
    """An oversized cell: a swollen nucleus, outsized nucleoli, and cytoplasm packed with new machinery."""
    p = Pic()
    backdrop(p, 6, lo=0.05, hi=0.3)
    glow(p, 48, 48, 46, HALO_GOLD, 0.9)
    body = ell(48, 49, 43, 42)
    solid(p, body, GOLD, base=0.52, bevel=30, lit=0.16, outline=1.0, add=0.1 * (fbm(10, 6) - 0.5))
    rng = np.random.default_rng(60)
    rr = np.hypot((X - 47) / 25.0, (Y - 50) / 23.0)
    # ribosomes, thick round the nucleus and thinning toward the edge of the cell
    for _ in range(1500):
        x, y = rng.integers(0, PXN), rng.integers(0, PXN)
        if body[y, x] < -3.5 and rr[y, x] > 1.04 and rng.random() < np.exp(-(rr[y, x] - 1) * 1.6):
            p.dot(x / K, y / K, 'nutrients0' if rng.random() < 0.5 else 'inflam2')
    # messages leaving the nucleus
    for a in (-2.55, -1.5, -0.45, 0.5, 1.55, 2.6):
        pts = []
        for k in range(6):
            d = 24 + k * 2.8
            w = np.sin(k * 1.6 + a) * 1.5
            pts.append((47 + np.cos(a) * d - np.sin(a) * w, 50 + np.sin(a) * d * 0.94 + np.cos(a) * w))
        stroke(p, line(pts, 0.55), GOLD, 1.0, outline=0.8)
    dn = ell(47, 50, 25, 23)
    solid(p, dn, NUC, base=0.5, bevel=11, lit=0.22, rim=0.16, rim_w=1.5, add=0.14 * (fbm(6, 8) - 0.5), outline=1.0)
    for cx, cy, r in ((38, 45, 7.2), (56, 43, 5.4), (50, 60, 6.4)):
        solid(p, disc(cx, cy, r), AMBER, base=0.74, bevel=r, lit=0.2, rim=0.22, rim_w=1.0, outline=0.9)
    return p


def shield(x, y, top=8.0, R=54.0, k=28.0, cx=48.0):
    return np.maximum(np.maximum(np.hypot(x - (cx - k), y - top) - R, np.hypot(x - (cx + k), y - top) - R), top - y)


def tp53():
    """The guardian of the genome, broken in two, over a strand of DNA left unrepaired."""
    p = Pic()
    backdrop(p, 7, cy=36, lo=0.05, hi=0.3)
    glow(p, 48, 78, 17, HALO_RED, 0.95)
    helix(p, -2, 78, 98, 78, amp=8.5, wave=30, r=1.9, a=NUC, b=GHOST, rung=GHOST, phase=0.6, skip=(41, 57),
          v_front=0.72, v_back=0.36)
    # frayed ends and what flies off them
    for x0, y0, x1, y1 in ((40, 73, 45, 70), (40, 82, 44, 86), (58, 72, 54, 69), (58, 83, 54, 80)):
        stroke(p, seg(x0, y0, x1, y1, 0.8), RED, 0.62, outline=0.8)
    spark(p, 49, 77, 4, 'inflam1')
    for x, y in ((44, 64), (55, 90), (38, 90), (60, 66)):
        p.dot(x, y, 'inflam2')
        p.dot(x + 1, y, 'supply4')
    # the two halves of the shield, fallen apart along a crack
    zig = lambda yy: 48 + 3.2 * (2 * np.abs(((yy - 8) / 9.0) % 2 - 1) - 1)
    for side, dx, dy, lean in ((-1, 3.6, 1.0, -0.035), (1, -3.6, -0.6, 0.035)):
        x = X + dx + lean * (Y - 30)
        y = Y + dy
        d = np.maximum(shield(x, y), side * (x - zig(y)) + 0.4)
        solid(p, d, STEEL, base=0.5, bevel=5, lit=0.3, rim=0.1, outline=1.0)
        inner = shield(x, y) + 6
        p.put((np.abs(inner) < 0.8) & (d <= -1.4), STEEL, 0.28)
    return p


def cdkn2a():
    """A barrier snapped across the middle, and cells crowding through where it stood."""
    p = Pic()
    backdrop(p, 8, cy=58, lo=0.05, hi=0.3)
    glow(p, 48, 52, 34, HALO_GOLD, 0.8)
    back = [(34, 17, 8.2), (60, 15, 8.4), (47, 26, 8.6)]
    for cx, cy, r in back:
        cell(p, cx, cy, r, ramp=GOLD, outline=1.0)
    # the posts and the two halves of the bar
    for x in (5, 91):
        solid(p, box(x, 46, 3.4, 16, rad=1.2), STEEL, base=0.55, bevel=3, lit=0.3, outline=1.0)
    for cx, cy, rot, sx in ((22, 45.5, 0.27, 1), (74, 46.5, -0.33, -1)):
        d = box(cx, cy, 17, 3.3, rot, rad=0.8)
        p.flat((d > 0) & (d <= 1.0), INK)
        along = (X - cx) * np.cos(rot) + (Y - cy) * np.sin(rot)
        stripe = ((along + 40) // 5.5) % 2 == 0
        p.img[(d <= 0) & stripe] = P('white')
        p.img[(d <= 0) & ~stripe] = P('blood1')
        p.put((d <= 0) & (d > -1.0) & (Y > cy + (X - cx) * np.tan(rot)), STEEL, 0.25)
    front = [(49, 41, 9.0), (43, 57, 9.2), (58, 55, 8.6),
             (12, 68, 8.8), (29, 70, 9.2), (47, 73, 9.4), (65, 70, 9.0), (83, 68, 8.8),
             (20, 85, 9.4), (38, 88, 9.2), (56, 87, 9.4), (75, 85, 9.2), (92, 88, 8.6), (3, 86, 8.4)]
    for cx, cy, r in front:
        cell(p, cx, cy, r, ramp=GOLD, outline=1.0)
    return p


def glycolysis():
    """A cell far from any vessel, burning sugar without oxygen and souring what is around it."""
    p = Pic()
    backdrop(p, 9, cx=52, cy=52, lo=0.04, hi=0.26)
    glow(p, 52, 52, 36, HALO_LIME, 0.92)
    # a vessel, small and far away
    solid(p, disc(86, 9, 6.5), RED, base=0.34, bevel=3, lit=0.1, rim=0.12)
    p.put(disc(86, 9, 3.2) <= 0, RED, 0.08)
    for k in range(4):
        p.dot(76 - k * 5, 17 + k * 4, 'pressure6')
    # sugar arriving: three rings of six
    for cx, cy, a in ((14, 17, 0.0), (29, 31, 0.52), (11, 43, 0.0)):
        hexagon = poly(turn([(7.6 * np.cos(k * np.pi / 3), 7.6 * np.sin(k * np.pi / 3)) for k in range(6)], cx, cy, a))
        p.flat((hexagon > 0) & (hexagon <= 1.0), INK)
        p.put(hexagon <= 0, AMBER, 0.95)
        p.put(hexagon <= -2.0, BG, 0.3)
    body = ell(54, 52, 23, 22)
    solid(p, body, GOLD, base=0.7, bevel=20, lit=0.2, outline=1.0)
    # a powerhouse standing idle
    mito = ell(42, 60, 9.5, 5, -0.5)
    solid(p, mito, GHOST, base=0.36, bevel=4, lit=0.12, rim=0.12)
    for k in range(-2, 3):
        x, y = 42 + k * 3.2 * np.cos(-0.5), 60 + k * 3.2 * np.sin(-0.5)
        p.flat(seg(x - 1.4, y - 2.2, x + 1.2, y + 2.4, 0.5) <= 0, 'pressure10')
    solid(p, ell(60, 46, 9.5, 9), NUC, base=0.56, bevel=8, rim=0.27, rim_w=0.9)
    # acid leaving
    for cx, cy, r in ((79, 68, 3.4), (87, 78, 2.8), (76, 82, 2.4), (90, 90, 2.0), (82, 92, 1.5), (69, 90, 1.8)):
        d = disc(cx, cy, r)
        p.flat((d > 0) & (d <= 0.9), INK)
        p.put(d <= 0, LIME, 0.82 - 0.2 * (d > -1.0))
    return p


def anoikis():
    """A cell that has let go of the lining and drifts in the open duct, alive."""
    p = Pic()
    backdrop(p, 10, cy=34, lo=0.04, hi=0.24)
    glow(p, 50, 34, 27, HALO_GOLD, 0.95)
    # the usual end of a cell that lets go: coming apart, upper left
    rng = np.random.default_rng(11)
    for cx, cy, r in ((16, 16, 8.5), (82, 14, 6.5)):
        d = disc(cx, cy, r)
        speck = fbm(3, int(cx), 2) > 0.5
        p.put((d <= 0) & speck, GHOST, 0.44 + 0.14 * (d > -1.5))
        for _ in range(7):
            a = rng.uniform(0, 6.28)
            p.dot(cx + np.cos(a) * (r + rng.uniform(1.5, 5)), cy + np.sin(a) * (r + rng.uniform(1.5, 5)), 'pressure7')
    # stroma under the membrane
    p.put(Y >= 88, BG, 0.3 + 0.3 * fbm(8, 12))
    lining(p, 86, 25, [-3, 13, 29, 47, 65, 81, 97], width=16, skip=(3,))
    # torn anchors: stubs on the membrane, and the threads the cell took with it
    for x in (41, 46, 51, 55):
        stroke(p, seg(x, 85, x + (x - 48) * 0.1, 80, 0.5), CYT, 0.9, outline=0.7)
    for x0, y0, x1, y1 in ((43, 46, 41, 55), (48, 48, 48, 58), (54, 47, 56, 56), (58, 44, 62, 51)):
        stroke(p, line([(x0, y0), ((x0 + x1) / 2 + 1.2, (y0 + y1) / 2), (x1, y1)], 0.5), GOLD, 0.78, outline=0.7)
    cell(p, 50, 33, 14, ramp=GOLD, body=0.68, outline=1.0)
    return p


def cdh1():
    """Two cells unzipping from each other, and the rest already gone off in single file."""
    p = Pic()
    backdrop(p, 11, cx=56, cy=46, lo=0.05, hi=0.28, fibres=0.2)
    glow(p, 30, 62, 26, HALO_GOLD, 0.7)
    # single file through the stroma
    for cx, cy, r in ((92, 9, 5.6), (81, 21, 6.4), (70, 34, 7.2), (60, 49, 8.0)):
        cell(p, cx, cy, r, ramp=GOLD, outline=1.0)
    # the pair, leaning apart at the top
    for cx, lean, ramp in ((13, -0.13, CYT), (36, 0.13, GOLD)):
        d = box(cx, 66, 9.5, 24, lean, rad=4.0)
        solid(p, d, ramp, base=0.62, bevel=7, lit=0.22, outline=1.0)
        solid(p, ell(cx - lean * 20, 74, 5.2, 7.2, lean), NUC, base=0.55, bevel=4, rim=0.27, rim_w=0.9)
    # the zip: meshed below, parted above
    for k, y in enumerate(range(47, 90, 4)):
        open_ = max(0.0, (68 - y) / 21.0)
        if open_ == 0:
            x = 24 if k % 2 == 0 else 25
            p.flat((np.abs(X - x) <= 1.5) & (np.abs(Y - y) <= 1), 'white')
            p.flat((np.abs(X - x) <= 1.5) & (np.abs(Y - y - 2) < 0.5), INK)
        else:
            for side in (-1, 1):
                x = 24.5 + side * (2.5 + open_ * 4.5)
                p.flat((np.abs(X - x) <= 1.2) & (np.abs(Y - y) <= 1), 'white')
                p.flat((np.abs(X - x - side * 2.2) <= 0.6) & (np.abs(Y - y) <= 1), INK)
    return p


def scissors(p, cx, cy, ang, size=15.0, gape=0.36):
    """A pair of scissors, pivot at (cx, cy), pointing along ang."""
    for s in (-1, 1):
        a = ang + s * gape
        h = ang + np.pi - s * 0.5
        hx, hy = cx + np.cos(h) * size * 0.56, cy + np.sin(h) * size * 0.56
        stroke(p, seg(cx, cy, hx, hy, 0.9), RED, 0.5)
        ring = np.abs(disc(hx + np.cos(h) * 3.2, hy + np.sin(h) * 3.2, 3.4)) - 1.1
        stroke(p, ring, RED, 0.62)
    for s in (-1, 1):
        a = ang + s * gape
        tip = (cx + np.cos(a) * size, cy + np.sin(a) * size)
        nx_, ny_ = -np.sin(a) * 2.0, np.cos(a) * 2.0
        blade = poly([(cx - nx_, cy - ny_), tip, (cx + nx_, cy + ny_)])
        stroke(p, blade - 0.3, STEEL, 0.95 if s < 0 else 0.8)
    p.dot(cx, cy, INK)


def protease():
    """Enzymes cutting a hole through the layer that holds a duct shut."""
    p = Pic()
    backdrop(p, 12, cy=40, lo=0.05, hi=0.26)
    stroma = Y >= 50
    n = fbm(40, 13)
    p.put(stroma, BG, 0.2 + 0.16 * n + 0.3 * (0.5 + 0.5 * np.cos(Y * 0.6 + 7 * n + X * 0.12)) ** 8)
    glow(p, 48, 44, 24, HALO_RED, 0.9)
    for cx, cy, r in ((8, 10, 10.5), (28, 6, 10.8), (48, 9, 10.6), (68, 6, 10.8), (88, 10, 10.5), (18, 24, 9.6), (78, 24, 9.6)):
        cell(p, cx, cy, r, ramp=GOLD, outline=1.0)
    gap = wall(p, 36, hole=(48, 12.5), seed=14)
    # what is left of it, falling away
    rng = np.random.default_rng(15)
    for _ in range(26):
        x, y = rng.uniform(36, 60), rng.uniform(40, 72)
        name = ('bm', 'eos5', 'angio5', 'angio7')[rng.integers(0, 4)]
        p.dot(x, y, name)
        if rng.random() < 0.4:
            p.dot(x + 1, y, name)
    scissors(p, 27, 62, -0.82, 16)
    scissors(p, 71, 60, np.pi + 0.86, 16)
    return p


def invasive():
    """A cell squeezing through the gap and reaching for a vessel on the far side."""
    p = Pic()
    backdrop(p, 13, cx=52, cy=62, lo=0.05, hi=0.26)
    stroma = Y >= 41
    n = fbm(40, 16)
    p.put(stroma, BG, 0.2 + 0.16 * n + 0.3 * (0.5 + 0.5 * np.cos((Y - X * 0.5) * 0.6 + 7 * n)) ** 8)
    glow(p, 46, 58, 24, HALO_GOLD, 0.85)
    for cx, cy, r in ((10, 12, 10.4), (66, 10, 10.6), (86, 14, 10.2), (26, 3, 9.6), (48, -2, 9.4)):
        cell(p, cx, cy, r, ramp=GOLD, outline=1.0)
    # the vessel it is making for
    ves = disc(84, 84, 13)
    solid(p, ves, RED, base=0.5, bevel=4, lit=0.15, rim=0.14, outline=1.0)
    p.put(disc(84, 84, 8.6) <= 0, RED, 0.07)
    for cx, cy in ((81, 82), (88, 87)):
        solid(p, disc(cx, cy, 3.1), RED, base=0.72, bevel=3, rim=0.4, rim_w=0.8)
    wall(p, 27, hole=(40, 8.5), seed=17)
    # one cell, half through
    body = smin(ell(38, 20, 12.5, 9.5), ell(40, 36, 5.2, 9), 5)
    body = smin(body, ell(46, 56, 13.5, 12, 0.5), 6)
    for x1, y1, r in ((66, 68, 3.0), (58, 76, 2.4)):
        body = smin(body, seg(50, 60, x1, y1, r) + np.clip(np.hypot(X - 50, Y - 60) / 9.0, 0, 2.4) * 0.7, 3)
    solid(p, body, GOLD, base=0.68, bevel=8, lit=0.22, outline=1.0)
    solid(p, ell(42, 47, 5.0, 10.5, 0.2), NUC, base=0.56, bevel=4, rim=0.27, rim_w=0.9)
    return p


def gata3():
    """Young cells that keep dividing, and the grown cell they were meant to turn into."""
    p = Pic()
    backdrop(p, 14, cx=40, cy=50, lo=0.05, hi=0.28)
    glow(p, 24, 54, 26, HALO_GOLD, 0.82)
    for cx, cy, r in ((27, 22, 8.4), (10, 34, 8.6), (27, 76, 8.8), (9, 72, 8.4), (16, 90, 8.2)):
        cell(p, cx, cy, r, ramp=GOLD, outline=1.0)
    body = smin(disc(16, 52, 9.6), disc(31, 48, 9.6), 5)
    solid(p, body, GOLD, base=0.66, bevel=8, outline=1.0)
    for cx, cy in ((16, 52), (31, 48)):
        solid(p, ell(cx, cy, 4.2, 4.2), NUC, base=0.56, bevel=4, rim=0.27, rim_w=0.9)
    # what it should have become: a tall cell on the lining, never reached
    grown = box(79, 48, 10.5, 33, rad=5.0)
    p.put(grown <= 0, BG, 0.12)
    p.flat(dashes(grown, 0.9, 3), 'angio4')
    p.flat(dashes(ell(79, 62, 5.6, 9), 0.8, 2), 'immune4')
    p.put((Y >= 84) & (Y < 87) & (X > 60), MEMBRANE, 0.3 + 0.5 * (Y < 85.5))
    # the way there, and the bar across it
    stroke(p, seg(43, 48, 56, 48, 1.5), AMBER, 0.95)
    stroke(p, poly([(55, 42), (63, 48), (55, 54)]), AMBER, 0.95)
    stroke(p, seg(66.5, 35, 66.5, 61, 2.0), RED, 0.5)
    return p


def generic():
    """One cell with something new about it. Used where a rules file gives no picture."""
    p = Pic()
    backdrop(p, 15, lo=0.05, hi=0.3)
    glow(p, 48, 48, 34, HALO_PINK, 0.85)
    cell(p, 48, 50, 25, ramp=CYT, body=0.62, nr=0.42, outline=1.0)
    spark(p, 67, 30, 5, 'white')
    spark(p, 67, 30, 2, 'inflam1')
    return p


PORTRAITS = [
    ('passenger', passenger), ('pik3ca', pik3ca), ('pten', pten), ('erbb2', erbb2), ('ccnd1', ccnd1),
    ('myc', myc), ('tp53', tp53), ('cdkn2a', cdkn2a), ('glycolysis', glycolysis), ('anoikis', anoikis),
    ('cdh1', cdh1), ('protease', protease), ('invasive', invasive), ('gata3', gata3), ('generic', generic),
]
PER_ROW = 5


def build():
    rows = (len(PORTRAITS) + PER_ROW - 1) // PER_ROW
    sheet = Canvas(PER_ROW * PXN, rows * PXN, P('black'))
    frames = {}
    for i, (name, fn) in enumerate(PORTRAITS):
        x, y = (i % PER_ROW) * PXN, (i // PER_ROW) * PXN
        sheet.blit(fn().canvas(), x, y)
        frames[name] = dict(x=x, y=y, w=PXN, h=PXN, about=(fn.__doc__ or '').strip())
    assert 0 not in set(sheet.d), 'portraits must be opaque'
    sheet.save('portraits/portraits.png', transparent=False)
    with open(os.path.join(OUT, 'portraits/portraits.json'), 'w') as f:
        json.dump({'image': 'portraits.png', 'cell': [PXN, PXN], 'frames': frames}, f, indent=1)
    # a labelled sheet for looking at
    pv = Canvas(PER_ROW * (PXN + 8) + 8, rows * (PXN + 20) + 18, P('grey3'))
    pv.text(8, 5, f'Portraits for the changes a lineage can carry, {PXN} x {PXN}', P('white'), bold=True)
    for i, (name, _) in enumerate(PORTRAITS):
        x, y = 8 + (i % PER_ROW) * (PXN + 8), 18 + (i // PER_ROW) * (PXN + 20)
        pv.rect(x - 1, y - 1, PXN + 2, PXN + 2, P('black'))
        pv.blit(sheet.crop((i % PER_ROW) * PXN, (i // PER_ROW) * PXN, PXN, PXN), x, y)
        pv.text(x, y + PXN + 3, name, P('grey13'))
    preview(pv, 'preview/portraits.png', 1, bg='grey3')
    return sheet


if __name__ == '__main__':
    sheet = build()
    print('portraits', len(PORTRAITS), 'at', PXN, 'px;', len(set(sheet.d)), 'colours')
