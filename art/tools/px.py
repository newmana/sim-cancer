"""Tiny indexed-colour canvas. Every image stays in the 256-colour master palette."""
import json
import os
from PIL import Image
import pal
import font

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')


class Canvas:
    def __init__(s, w, h, fill=0):
        s.w, s.h = w, h
        s.d = bytearray([fill]) * (w * h)

    # --- pixels
    def get(s, x, y):
        return s.d[y * s.w + x] if 0 <= x < s.w and 0 <= y < s.h else 0

    def set(s, x, y, c):
        if 0 <= x < s.w and 0 <= y < s.h:
            s.d[y * s.w + x] = c

    def rect(s, x, y, w, h, c):
        for yy in range(max(0, y), min(s.h, y + h)):
            for xx in range(max(0, x), min(s.w, x + w)):
                s.d[yy * s.w + xx] = c

    def frame(s, x, y, w, h, c):
        s.rect(x, y, w, 1, c); s.rect(x, y + h - 1, w, 1, c)
        s.rect(x, y, 1, h, c); s.rect(x + w - 1, y, 1, h, c)

    def hline(s, x, y, n, c):
        s.rect(x, y, n, 1, c)

    def vline(s, x, y, n, c):
        s.rect(x, y, 1, n, c)

    def line(s, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        e = dx + dy
        while True:
            s.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * e
            if e2 >= dy:
                e += dy; x0 += sx
            if e2 <= dx:
                e += dx; y0 += sy

    def ellipse(s, cx, cy, rx, ry, c, edge=None):
        """Filled ellipse centred on (cx, cy) in pixel-centre coordinates; radii may be fractional."""
        x0, x1 = int(cx - rx - 1), int(cx + rx + 2)
        y0, y1 = int(cy - ry - 1), int(cy + ry + 2)
        inside = set()
        for y in range(y0, y1):
            for x in range(x0, x1):
                if ((x - cx) / max(rx, 0.01)) ** 2 + ((y - cy) / max(ry, 0.01)) ** 2 <= 1.0:
                    inside.add((x, y))
        for (x, y) in inside:
            if edge is not None and any((x + a, y + b) not in inside for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                s.set(x, y, edge)
            else:
                s.set(x, y, c)

    def bevel(s, x, y, w, h, face=None, hi=None, sh=None, sunk=False):
        face = pal.P('face') if face is None else face
        hi = pal.P('hilite') if hi is None else hi
        sh = pal.P('shadow') if sh is None else sh
        if sunk:
            hi, sh = sh, hi
        s.rect(x, y, w, h, face)
        s.hline(x, y, w - 1, hi); s.vline(x, y, h - 1, hi)
        s.hline(x, y + h - 1, w, sh); s.vline(x + w - 1, y, h, sh)

    # --- composition
    def blit(s, o, x, y, remap=None):
        for yy in range(o.h):
            for xx in range(o.w):
                c = o.d[yy * o.w + xx]
                if c:
                    s.set(x + xx, y + yy, remap.get(c, c) if remap else c)

    def crop(s, x, y, w, h):
        o = Canvas(w, h)
        for yy in range(h):
            for xx in range(w):
                o.d[yy * w + xx] = s.get(x + xx, y + yy)
        return o

    def copy(s):
        o = Canvas(s.w, s.h)
        o.d[:] = s.d
        return o

    def flip_h(s):
        o = Canvas(s.w, s.h)
        for y in range(s.h):
            for x in range(s.w):
                o.d[y * s.w + (s.w - 1 - x)] = s.d[y * s.w + x]
        return o

    def flip_v(s):
        o = Canvas(s.w, s.h)
        for y in range(s.h):
            o.d[(s.h - 1 - y) * s.w:(s.h - y) * s.w] = s.d[y * s.w:(y + 1) * s.w]
        return o

    def rot90(s):
        o = Canvas(s.h, s.w)
        for y in range(s.h):
            for x in range(s.w):
                o.d[x * o.w + (s.h - 1 - y)] = s.d[y * s.w + x]
        return o

    def scale(s, n):
        o = Canvas(s.w * n, s.h * n)
        for y in range(s.h):
            row = bytearray()
            for x in range(s.w):
                row += bytes([s.d[y * s.w + x]]) * n
            for k in range(n):
                o.d[(y * n + k) * o.w:(y * n + k + 1) * o.w] = row
        return o

    def remap(s, m):
        o = s.copy()
        for i, c in enumerate(o.d):
            if c in m:
                o.d[i] = m[c]
        return o

    # --- text
    def text(s, x, y, t, c, bold=False, shadow=None):
        cx = x
        for ch in t:
            if ch == '\n':
                y += font.CELL_H + 1; cx = x
                continue
            g = font.GLYPHS.get(ch, font.GLYPHS['?'])
            for r, row in enumerate(g):
                for k, v in enumerate(row):
                    if v == '#':
                        if shadow is not None:
                            s.set(cx + k + 1, y + r + 1, shadow)
                        s.set(cx + k, y + r, c)
                        if bold:
                            s.set(cx + k + 1, y + r, c)
            cx += font.CELL_W + (1 if bold else 0)
        return cx

    # --- output
    def to_image(s, cols=None, transparent=True):
        im = Image.frombytes('P', (s.w, s.h), bytes(s.d))
        im.putpalette(pal.flat(cols or pal.COLS))
        if transparent:
            im.info['transparency'] = 0
        return im

    def save(s, rel, cols=None, transparent=True):
        path = os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im = s.to_image(cols, transparent)
        if transparent:
            im.save(path, transparency=0, optimize=True)
        else:
            im.save(path, optimize=True)
        return path


def text_w(t, bold=False):
    return len(t) * (font.CELL_W + (1 if bold else 0))


def from_ascii(rows, key):
    h, w = len(rows), max(len(r) for r in rows)
    c = Canvas(w, h)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch not in key:
                raise KeyError(f'unknown key {ch!r} in row {y}: {r}')
            c.d[y * w + x] = key[ch]
    return c


class Sheet:
    """Packs equal-sized cells into a grid and records where each one landed."""

    def __init__(s, cell_w, cell_h, cols, pad=0):
        s.cw, s.ch, s.cols, s.pad = cell_w, cell_h, cols, pad
        s.items = []

    def add(s, name, canvas, **meta):
        assert canvas.w == s.cw and canvas.h == s.ch, (name, canvas.w, canvas.h)
        s.items.append((name, canvas, meta))

    def build(s):
        n = len(s.items)
        rows = (n + s.cols - 1) // s.cols
        W = s.cols * (s.cw + s.pad) + s.pad
        H = rows * (s.ch + s.pad) + s.pad
        c = Canvas(W, H)
        atlas = {}
        for i, (name, cv, meta) in enumerate(s.items):
            x = s.pad + (i % s.cols) * (s.cw + s.pad)
            y = s.pad + (i // s.cols) * (s.ch + s.pad)
            c.blit(cv, x, y)
            atlas[name] = dict(x=x, y=y, w=s.cw, h=s.ch, **meta)
        return c, atlas

    def save(s, rel_png):
        c, atlas = s.build()
        c.save(rel_png)
        with open(os.path.join(OUT, rel_png[:-4] + '.json'), 'w') as f:
            json.dump({'image': os.path.basename(rel_png), 'cell': [s.cw, s.ch], 'frames': atlas}, f, indent=1)
        return c, atlas


def preview(canvas, rel, scale=1, bg='desk'):
    """Opaque RGB preview for looking at, never shipped as a game asset."""
    c = Canvas(canvas.w, canvas.h, pal.P(bg))
    c.blit(canvas, 0, 0)
    if scale > 1:
        c = c.scale(scale)
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    c.to_image(transparent=False).convert('RGB').save(path)
    return path
