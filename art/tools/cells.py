"""Occupant sprites: a tile holds a small group of cells of one type, one state and one clone,
packed 1 to 4 deep. Drawn on a transparent ground so the structure tile shows through.

Epithelial sprites use three tint slots (dark, mid, light). In the structure view they keep the
stained-slide pinks; in the clone-identity view the renderer remaps those three indices to a clone's colours.
"""
import math
import random
from pal import P
from px import Canvas

TINT = {'dark': 'eos6', 'mid': 'eos4', 'light': 'eos2'}
EPI_TYPES = ['stem', 'progenitor', 'differentiated', 'barrier']
EPI_STATES = ['resting', 'dividing', 'senescent', 'migrating', 'dying']
IMMUNE_TYPES = ['cd8', 'nk', 'macrophage', 'treg', 'dendritic', 'neutrophil']
IMMUNE_STATES = ['patrolling', 'primed', 'killing', 'exhausted']

LAYOUT = {
    16: {1: [(3, 3, 10, 10)], 2: [(1, 3, 7, 10), (8, 3, 7, 10)],
         3: [(1, 1, 7, 7), (8, 1, 7, 7), (4, 8, 8, 7)], 4: [(1, 1, 7, 7), (8, 1, 7, 7), (1, 8, 7, 7), (8, 8, 7, 7)]},
    8: {1: [(2, 2, 4, 4)], 2: [(0, 2, 4, 4), (4, 2, 4, 4)],
        3: [(0, 0, 4, 4), (4, 0, 4, 4), (2, 4, 4, 4)], 4: [(0, 0, 4, 4), (4, 0, 4, 4), (0, 4, 4, 4), (4, 4, 4, 4)]},
}


def _blob(c, x, y, w, h, body, edge, light=None):
    """Rounded cell body."""
    cut = 2 if min(w, h) >= 9 else (1 if min(w, h) >= 4 else 0)
    for yy in range(h):
        for xx in range(w):
            dx, dy = min(xx, w - 1 - xx), min(yy, h - 1 - yy)
            if dx + dy < cut:
                continue
            on_edge = dx == 0 or dy == 0 or dx + dy == cut
            c.set(x + xx, y + yy, edge if (on_edge and min(w, h) >= 6) else body)
    if light is not None and min(w, h) >= 6:
        c.set(x + 2, y + 2, light); c.set(x + 3, y + 2, light) if w >= 9 else None
        if h >= 9:
            c.set(x + 2, y + 3, light)


def _nucleus(c, x, y, w, h, kind, state, first):
    """Nucleus inside the body rectangle (x, y, w, h)."""
    big = min(w, h) >= 6
    dk, md, lt = P('hem5'), P('hem3'), P('hem1')
    if state == 'dying':
        # condensed fragments
        pts = [(w // 2 - 1, h // 2), (w // 2 + 1, h // 2 - 1), (w // 2, h // 2 + 1)] if big else [(w // 2 - 1, h // 2 - 1), (w // 2, h // 2)]
        for px_, py_ in pts:
            c.set(x + px_, y + py_, P('hem6'))
        return
    if state == 'dividing' and first:
        # a dark plate across the middle, pale halo either side
        if big:
            for i in range(1, w - 1):
                c.set(x + i, y + h // 2 - 1, P(TINT['light'])); c.set(x + i, y + h // 2 + 1, P(TINT['light']))
            for i in range(2, w - 2):
                c.set(x + i, y + h // 2, P('hem6'))
        else:
            for i in range(w):
                c.set(x + i, y + h // 2 - (1 if h > 3 else 0), P('hem6'))
        return
    if state == 'senescent':
        dk, md = P('hem3'), P('hem2')
    if kind == 'stem':
        nw, nh = (w - 2, h - 2) if big else (2, 2)
        ox, oy = (1, 1) if big else ((w - 2) // 2, (h - 2) // 2)
    elif kind == 'progenitor':
        nw, nh = (max(3, w - 4), max(3, h - 4)) if big else (2, 2)
        ox, oy = (w - nw) // 2, (h - nh) // 2
    else:  # differentiated: small nucleus at the base
        nw, nh = (max(2, w // 2 - 1), max(2, h // 3)) if big else (2, 1)
        ox, oy = (w - nw) // 2, h - nh - (2 if big else 1)
    for yy in range(nh):
        for xx in range(nw):
            corner = big and (xx in (0, nw - 1)) and (yy in (0, nh - 1)) and nw > 2 and nh > 2
            if not corner:
                c.set(x + ox + xx, y + oy + yy, dk if (xx + yy) % 3 else md)
    if kind == 'stem':
        c.set(x + ox + nw // 2, y + oy + nh // 2, lt)
        if not big:
            c.set(x + ox, y + oy, lt)
    if kind == 'differentiated' and big:
        # pale cap toward the surface
        for xx in range(2, w - 2):
            c.set(x + xx, y + 1, P(TINT['light']))
            if h >= 9:
                c.set(x + xx, y + 2, P(TINT['light']))


def epithelial(S, kind, state, packing):
    c = Canvas(S, S)
    body, edge, light = P(TINT['mid']), P(TINT['dark']), P(TINT['light'])
    if state == 'senescent':
        body, light = P('sen_l'), P('white')
    if state == 'dying':
        body, light = P('eos7'), None
    if kind == 'barrier':
        # flat spindle cells lying side by side
        hh = 4 if S == 16 else 2
        ys = {16: {1: [6], 2: [3, 9], 3: [1, 6, 11], 4: [0, 4, 8, 12]},
              8: {1: [3], 2: [1, 5], 3: [0, 3, 6], 4: [0, 2, 4, 6]}}[S][packing]
        for i, y in enumerate(ys):
            x0, wd = (1, S - 2) if S == 16 else (0, S)
            if state == 'dying':
                x0, wd = x0 + S // 4, wd - S // 2
            for yy in range(hh):
                for xx in range(wd):
                    tip = (xx in (0, wd - 1)) and (yy in (0, hh - 1))
                    if tip and hh > 2:
                        continue
                    onedge = hh > 2 and (yy in (0, hh - 1) or xx in (0, wd - 1))
                    c.set(x0 + xx, y + yy, edge if onedge else body)
            nx, nwd = x0 + wd // 2 - (2 if S == 16 else 1), (4 if S == 16 else 2)
            ny = y + (1 if hh > 2 else 0)
            ncol = P('hem6') if state == 'dying' else (P('hem3') if state == 'senescent' else P('hem5'))
            if state == 'dividing' and i == 0:
                for yy in range(hh):
                    c.set(x0 + wd // 2, y + yy, P('hem6'))
            else:
                for xx in range(nwd):
                    c.set(nx + xx, ny, ncol)
                    if hh > 2:
                        c.set(nx + xx, ny + 1, ncol)
            if state == 'migrating':
                c.set(x0 + wd, y + hh // 2, light); c.set(x0 + wd + 1, y + hh // 2, light)
        return c
    for i, (x, y, w, h) in enumerate(LAYOUT[S][packing]):
        if state == 'dying':
            # shrunken, with a pale halo left behind and a bleb
            x, y, w, h = x + 1, y + 1, max(2, w - 2), max(2, h - 2)
        if state == 'senescent' and S == 16 and packing == 1:
            x, y, w, h = 1, 2, 14, 12
        _blob(c, x, y, w, h, body, edge, light)
        _nucleus(c, x, y, w, h, kind, state, i == 0)
        if state == 'senescent':
            c.set(x + w - 2, y + 1, P('sen')); c.set(x + 1, y + h - 2, P('sen'))
        if state == 'dying':
            c.set(x + w, y, edge); c.set(x - 1, y + h - 1, edge)
        if state == 'migrating':
            # a dashed wake toward the lower left and a pointed front: the group is heading up and right
            if S == 16:
                for k in (1, 3):
                    c.set(x - k + 1, y + h - 2 + k, edge)
                    c.set(x - k + 3, y + h - 1 + k, edge)
                c.set(x + w, y - 1, edge); c.set(x + w - 1, y, edge); c.set(x + w, y, body)
                c.set(x + w - 2, y + 1, P('white'))
            else:
                c.set(x, y + h - 1, 0); c.set(x - 1, y + h, edge)
                c.set(x + w - 1, y, P('white'))
    return c


# ---- stroma -------------------------------------------------------------

def fibroblast(S, state):
    """Thin spindle; plumper and rust-coloured once activated."""
    c = Canvas(S, S)
    act = state == 'activated'
    body = P('caf') if act else P('eos4')
    half = (2 if act else 1) if S == 16 else (1 if act else 0)
    n = S - 2
    for i in range(n):
        x = 1 + i
        y = S - 2 - i * (S - 4) // n - 1
        t = abs(i - n / 2) / (n / 2)
        wd = int(round(half * (1 - t ** 1.5)))
        for k in range(-wd, wd + 1):
            c.set(x, y + k, body)
    m = S // 2
    for k in range(-(S // 8), S // 8 + 1):
        c.set(m + k, m - k - (0 if S == 16 else 0), P('hem5'))
        if act and S == 16:
            c.set(m + k, m - k + 1, P('hem4'))
    if act:
        # stress fibres
        c.set(1, S - 4 if S == 16 else S - 3, P('caf')); c.set(S - 2, 1, P('caf'))
        if S == 16:
            c.set(3, S - 2, P('eos6')); c.set(S - 4, 0, P('eos6')); c.set(0, S - 5, P('eos6'))
    return c


def endothelial(S, state):
    """Vessel-wall cell, drawn over a vessel tile."""
    c = Canvas(S, S)
    m = S // 2
    r = S * 5 // 16
    for a in range(0, 360, 6):
        if state == 'leaky' and (a // 45) % 2:
            continue
        x = int(round(m - 0.5 + r * math.cos(math.radians(a))))
        y = int(round(m - 0.5 + r * math.sin(math.radians(a))))
        c.set(x, y, P('hem3') if state != 'sprouting' else P('hem4'))
    if state == 'leaky':
        rr = random.Random('leaky%d' % S)
        for _ in range(S // 2):
            a = rr.random() * 6.28
            c.set(int(m + (r + 2) * math.cos(a)), int(m + (r + 2) * math.sin(a)), P('blood1'))
    if state == 'sprouting':
        for i in range(S // 2 - 1):
            c.set(m + r - 1 + i, m - 1 - i // 2, P('blood0'))
            c.set(m + r - 1 + i, m - 2 - i // 2, P('hem4'))
        c.set(S - 1, m - 2 - (S // 2 - 2) // 2, P('hem2'))
    return c


def fat_cell(S):
    c = Canvas(S, S)
    c.ellipse((S - 1) / 2, (S - 1) / 2, S / 2 - 1, S / 2 - 1, P('fat0'), P('eos3'))
    c.set(S - 3, S // 2, P('hem4')); c.set(S - 3, S // 2 + 1, P('hem4'))
    return c


def muscle_cell(S):
    c = Canvas(S, S)
    hh = S // 4
    for i in range(S - 2):
        t = abs(i - (S - 2) / 2) / ((S - 2) / 2)
        wd = int(round(hh * (1 - t ** 2)))
        for k in range(-wd, wd + 1):
            c.set(1 + i, S // 2 + k, P('mus1') if abs(k) < wd or wd == 0 else P('mus2'))
    for k in range(-(S // 6), S // 6 + 1):
        c.set(S // 2 + k, S // 2, P('hem4'))
    return c


# ---- immune -------------------------------------------------------------

def _round(c, cx, cy, r, d, m, l):
    c.ellipse(cx, cy, r, r, m, d)
    c.set(int(cx - r / 2), int(cy - r / 2), l)


def immune(S, kind, state, lean='inflammatory'):
    c = Canvas(S, S)
    big = S == 16
    cx = cy = (S - 1) / 2
    key = {'cd8': 'cd8', 'nk': 'nk', 'macrophage': 'mac', 'treg': 'treg', 'dendritic': 'dc', 'neutrophil': 'neu'}[kind]
    d, m, l = P(key + '_d'), P(key), P(key + '_l')
    if kind == 'macrophage' and lean == 'repair':
        m = P('rep')
    if state == 'exhausted':
        m, l = P('exh'), P('grey12')
    if kind == 'cd8':
        _round(c, cx, cy, 3.4 if big else 1.6, d, m, l)
        if big:
            c.ellipse(cx + 0.5, cy + 0.5, 1.6, 1.6, d)
        else:
            c.set(4, 4, d)
    elif kind == 'nk':
        _round(c, cx, cy, 3.9 if big else 1.6, d, m, l)
        for px_, py_ in ([(6, 9), (9, 6), (9, 9), (7, 7)] if big else [(4, 3), (3, 4)]):
            c.set(px_, py_, d)
    elif kind == 'treg':
        _round(c, cx, cy, 3.4 if big else 1.6, d, m, l)
        if big:
            c.ellipse(cx, cy, 1.4, 1.4, l)
            c.set(7, 7, d); c.set(8, 8, d)
        else:
            c.set(3, 3, l); c.set(4, 4, l)
    elif kind == 'macrophage':
        if big:
            c.ellipse(cx - 0.5, cy, 5.6, 4.6, m, d)
            c.ellipse(cx + 3, cy - 3, 2.2, 2.0, m, d)
            c.ellipse(cx - 3.5, cy + 3, 2.0, 1.8, m, d)
            c.ellipse(cx, cy, 4.2, 3.2, m)
            for px_, py_ in [(5, 6), (6, 5), (7, 5), (8, 6), (5, 7), (8, 7)]:
                c.set(px_, py_, d)       # kidney-shaped nucleus
            for px_, py_ in [(9, 9), (6, 10), (11, 7)]:
                c.set(px_, py_, l)       # vacuoles
        else:
            c.ellipse(cx, cy, 2.9, 2.3, m, d)
            c.set(3, 3, d); c.set(4, 3, d); c.set(5, 5, l)
    elif kind == 'dendritic':
        arms = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
        L = 6 if big else 3
        for i, (ax, ay) in enumerate(arms):
            ln = L if i % 2 == 0 else L - (2 if big else 1)
            for k in range(1, ln + 1):
                c.set(int(cx + 0.5) + ax * k, int(cy + 0.5) + ay * k, d if k == ln else m)
        c.ellipse(cx + 0.5, cy + 0.5, 2.4 if big else 1.0, 2.4 if big else 1.0, m, d if big else None)
        c.set(int(cx + 0.5), int(cy + 0.5), l)
    elif kind == 'neutrophil':
        _round(c, cx, cy, 3.9 if big else 1.6, d, m, l)
        for px_, py_ in ([(6, 7), (7, 7), (8, 8), (9, 8), (9, 9), (7, 9), (6, 9)] if big else [(3, 4), (4, 4), (4, 3)]):
            c.set(px_, py_, d)
    fl = P('flash')
    if state == 'primed':
        if big:
            for px_, py_ in [(13, 1), (13, 2), (13, 3), (12, 2), (14, 2)]:
                c.set(px_, py_, fl)
        else:
            c.set(7, 0, fl); c.set(6, 0, fl); c.set(7, 1, fl)
    if state == 'killing':
        if big:
            for px_, py_ in [(13, 2), (14, 1), (12, 3), (14, 7), (15, 7), (13, 7), (13, 12), (14, 13), (12, 11),
                             (15, 4), (15, 10)]:
                c.set(px_, py_, fl)
            c.set(13, 7, P('alert'))
        else:
            for px_, py_ in [(7, 1), (7, 4), (7, 6), (6, 0)]:
                c.set(px_, py_, fl)
            c.set(6, 4, P('alert'))
    return c


def debris(S, packing, v=0):
    """Necrotic debris: grey-tan clumps with dark specks."""
    c = Canvas(S, S)
    r = random.Random('debris%d-%d-%d' % (S, packing, v))
    for _ in range(packing * (S // 4) + S // 4):
        x, y = r.randrange(1, S - 1), r.randrange(1, S - 1)
        c.set(x, y, P('nec0'))
        c.set(x + r.choice([-1, 0, 1]), y + r.choice([-1, 0, 1]), P('nec0'))
        if r.random() < 0.6:
            c.set(x + 1, y, P('eos3'))
    for _ in range(packing * (S // 8) + 1):
        c.set(r.randrange(S), r.randrange(S), P('nec1'))
    for _ in range(packing):
        c.set(r.randrange(S), r.randrange(S), P('hem6'))
    return c


def all_cells(S):
    """name -> (Canvas, meta) for every occupant sprite at size S."""
    t = {}
    for kind in EPI_TYPES:
        for state in EPI_STATES:
            for p in (1, 2, 3, 4):
                t[f'epi_{kind}_{state}_{p}'] = (epithelial(S, kind, state, p),
                                                dict(group='epithelium', type=kind, state=state, packing=p, tint=True))
    for st in ('resting', 'activated'):
        t[f'fibroblast_{st}'] = (fibroblast(S, st), dict(group='stroma', type='fibroblast', state=st))
    for st in ('resting', 'sprouting', 'leaky'):
        t[f'endothelial_{st}'] = (endothelial(S, st), dict(group='stroma', type='vessel cell', state=st))
    t['fat_cell_resting'] = (fat_cell(S), dict(group='stroma', type='fat cell', state='resting'))
    t['muscle_cell_resting'] = (muscle_cell(S), dict(group='stroma', type='smooth-muscle cell', state='resting'))
    for kind in IMMUNE_TYPES:
        for st in IMMUNE_STATES:
            if kind == 'macrophage':
                for lean in ('inflammatory', 'repair'):
                    t[f'macrophage_{lean}_{st}'] = (immune(S, kind, st, lean),
                                                    dict(group='immune', type='macrophage', lean=lean, state=st))
            else:
                t[f'{kind}_{st}'] = (immune(S, kind, st), dict(group='immune', type=kind, state=st))
    for p in (1, 2, 3, 4):
        t[f'debris_{p}'] = (debris(S, p), dict(group='remains', type='necrotic debris', packing=p))
    return t
