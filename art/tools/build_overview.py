"""One contact sheet showing every sheet in the pack. Preview only."""
import os
from PIL import Image
import pal
from pal import P
from px import Canvas, OUT, preview

def load(rel):
    im = Image.open(os.path.join(OUT, rel))
    assert im.mode == 'P', rel
    c = Canvas(*im.size)
    c.d[:] = im.tobytes()
    return c

def grid(sheet, cell, pad_bg, per_row, count, gap=1):
    """Re-flow a 16-per-row sheet into per_row columns over a background colour."""
    rows = (count + per_row - 1) // per_row
    c = Canvas(per_row * (cell + gap) + gap, rows * (cell + gap) + gap, P('grey3'))
    for i in range(count):
        src = sheet.crop((i % 16) * cell, (i // 16) * cell, cell, cell)
        x, y = gap + (i % per_row) * (cell + gap), gap + (i // per_row) * (cell + gap)
        c.rect(x, y, cell, cell, pad_bg)
        c.blit(src, x, y)
    return c

def build():
    W = 640
    c = Canvas(W, 900, P('grey3'))
    y = 4
    def head(t):
        nonlocal y
        c.text(4, y, t, P('white'), bold=True); y += 11
    head('SimCancer graphics 0.2: 256-colour palette, 640 x 480 screen, tiles at 2, 8 and 16 px')
    y += 2
    head('Icons, 16 px: 134')
    g = grid(load('icons/icons_16.png'), 16, P('face'), 36, 134); c.blit(g, 4, y); y += g.h + 6
    head('Cell groups, 16 px: 119 (type x state x packing 1-4; epithelium recolours per clone)')
    g = grid(load('tiles/cells_16.png'), 16, P('eos1'), 36, 119); c.blit(g, 4, y); y += g.h + 6
    head('Structure tiles, 16 px: 117 (membrane, vessel and lymphatic in 16 joining variants)')
    g = grid(load('tiles/structure_16.png'), 16, P('eos1'), 36, 117); c.blit(g, 4, y); y += g.h + 6
    head('The same sets at 8 px')
    g = grid(load('tiles/cells_8.png'), 8, P('eos1'), 68, 119); c.blit(g, 4, y)
    y += g.h + 2
    g = grid(load('tiles/structure_8.png'), 8, P('eos1'), 68, 117); c.blit(g, 4, y); y += g.h + 6
    head('Layer ramps, dithered')
    for i, L in enumerate(pal.LAYERS):
        x, yy = 4 + (i % 3) * 212, y + (i // 3) * 22
        c.blit(load(f'layers/legend_{L}.png'), x, yy)
        c.text(x, yy + 10, pal.LAYER_LABEL[L], P('grey13'))
    y += 3 * 22 + 4
    head('Interface widgets, markers and cursors; palette; font')
    wsheet = load('ui/widgets.png')
    c.rect(4, y, wsheet.w, wsheet.h, P('desk')); c.blit(wsheet, 4, y)
    cur = load('ui/cursors.png')
    c.rect(268, y, cur.w + 4, 20, P('eos2')); c.blit(cur, 270, y + 2)
    for i in range(256):
        c.rect(268 + (i % 32) * 6, y + 26 + (i // 32) * 6, 6, 6, i if i else P('grey4'))
    c.text(268, y + 80, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', P('white'))
    c.text(268, y + 90, 'abcdefghijklmnopqrstuvwxyz 0123456789', P('white'))
    c.text(268, y + 100, 'Tile 25 µm · O2 ≤ 160 µm → hypoxia', P('grey13'))
    lg = load('title/logo.png')
    c.blit(lg, 268, y + 114)
    y += max(wsheet.h, 114 + lg.h) + 6
    head('Portraits for the changes a lineage can carry, 144 px: 15 (the first four shown)')
    ps = load('portraits/portraits.png').crop(0, 0, 576, 144)
    c.blit(ps, 4, y); y += ps.h + 6
    out = c.crop(0, 0, W, y)
    preview(out, 'preview/contact_sheet.png', 2, bg='grey3')
    return out

if __name__ == '__main__':
    o = build()
    print('contact sheet', o.w, 'x', o.h)
