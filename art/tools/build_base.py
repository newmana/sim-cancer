"""Palette files and the bitmap font sheet."""
import json, os
import pal, font
from px import Canvas, OUT, preview, text_w

def palette_files():
    os.makedirs(os.path.join(OUT, 'palette'), exist_ok=True)
    for tag, names, cols in (('default', pal.NAMES, pal.COLS), ('colourblind', pal.NAMES_CB, pal.COLS_CB)):
        # 16x16 lookup image: pixel (x, y) holds palette index y*16+x
        c = Canvas(16, 16)
        for i in range(256):
            c.d[i] = i
        c.save(f'palette/palette_{tag}.png', cols=cols, transparent=False)
        with open(os.path.join(OUT, f'palette/palette_{tag}.gpl'), 'w') as f:
            f.write(f'GIMP Palette\nName: SimCancer ({tag})\nColumns: 16\n#\n')
            for n, col in zip(names, cols):
                f.write(f'{col[0]:3d} {col[1]:3d} {col[2]:3d}\t{n}\n')
        with open(os.path.join(OUT, f'palette/palette_{tag}.hex'), 'w') as f:
            for col in cols:
                f.write('%02x%02x%02x\n' % col)
        with open(os.path.join(OUT, f'palette/palette_{tag}.json'), 'w') as f:
            json.dump({'transparent_index': 0,
                       'colours': [{'index': i, 'name': n, 'hex': '#%02X%02X%02X' % col}
                                   for i, (n, col) in enumerate(zip(names, cols))],
                       'blocks': {'interface': [0, 15], 'greys': [16, 31], 'tissue': [32, 63], 'cells': [64, 87],
                                  'clones': [88, 147], 'layers': [148, 255]},
                       'layers': {L: [pal.IDX[f'{L}0'], pal.IDX[f'{L}{pal.RAMP_N - 1}']] for L in pal.LAYERS},
                       'clone_count': pal.N_CLONES, 'ramp_steps': pal.RAMP_N}, f, indent=1)

def swatch(cols, title):
    S = 14
    c = Canvas(16 * S + 8 + 150, 16 * S + 24, pal.P('grey2'))
    c.text(4, 4, title, pal.P('white'))
    for i in range(256):
        x, y = 4 + (i % 16) * S, 18 + (i // 16) * S
        c.rect(x, y, S - 1, S - 1, i if i else pal.P('grey4'))
    blocks = [(0, 'interface'), (1, 'greys'), (2, 'tissue: eosin, haematoxylin'), (3, 'membrane, blood, fat...'),
              (4, 'immune cell colours'), (5, 'clone colours ->'), (9, 'layer ramps ->')]
    for row, label in blocks:
        c.text(16 * S + 12, 18 + row * S + 3, label, pal.P('grey13'))
    return c

def font_sheet():
    per_row = 16
    n = len(font.ORDER)
    rows = (n + per_row - 1) // per_row
    c = Canvas(per_row * font.CELL_W, rows * font.CELL_H)
    for i, ch in enumerate(font.ORDER):
        c.text((i % per_row) * font.CELL_W, (i // per_row) * font.CELL_H, ch, pal.P('white'))
    c.save('font/font_6x8.png')
    with open(os.path.join(OUT, 'font/font_6x8.json'), 'w') as f:
        json.dump({'image': 'font_6x8.png', 'cell': [font.CELL_W, font.CELL_H], 'glyph': [font.GLYPH_W, font.GLYPH_H],
                   'per_row': per_row, 'baseline_row': 6, 'chars': ''.join(font.ORDER),
                   'note': 'Ink is palette index 2 (white). Recolour by palette remap. Row 7 holds descenders.'}, f,
                  indent=1, ensure_ascii=False)
    return c

def font_preview():
    lines = ['SimCancer  SIMCANCER  0123456789',
             'The quick brown fox jumps over the lazy dog.',
             'ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz',
             '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~',
             'Tile 25 µm · 256 × 160 tiles · O2 ≤ 160 µm → hypoxia',
             'Age 54 y 3 m — “run until something happens” … ±5%  ↑ ↓ ← →',
             'KRAS  TP53  APC  CDKN2A  PIK3CA  ERBB2  EGFR  BRCA1  MLH1']
    w = max(text_w(l) for l in lines) + 16
    c = Canvas(w, len(lines) * 11 + 30, pal.P('paper'))
    for i, l in enumerate(lines):
        c.text(8, 6 + i * 11, l, pal.P('black'))
    c.rect(0, len(lines) * 11 + 8, w, 22, pal.P('title'))
    c.text(8, len(lines) * 11 + 15, 'Bold: Clone Tree   Extinction Log', pal.P('white'), bold=True)
    return c

if __name__ == '__main__':
    palette_files()
    preview(swatch(pal.COLS, 'Master palette (default)'), 'preview/palette_default.png', 2)
    preview(swatch(pal.COLS_CB, 'Master palette (colour-blind-safe)'), 'preview/palette_colourblind.png', 2)
    font_sheet()
    preview(font_preview(), 'preview/font.png', 2)
    print('ok')
