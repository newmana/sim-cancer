"""Structure tile sheets, occupant sprite sheets, and labelled previews."""
import json, os
import pal, tiles, cells
from pal import P
from px import Canvas, Sheet, OUT, preview, text_w

def grid_preview(rows, S, k=2, bg='eos1', label_w=150, title=None, cols_gap=3):
    """rows: list of (label, [canvas, ...]). Sprites drawn k times larger; text at 1x."""
    maxn = max(len(r[1]) for r in rows)
    cw = S * k + cols_gap
    Wd = label_w + maxn * cw + 6
    rh = max(S * k + 3, 10)
    top = 14 if title else 4
    c = Canvas(Wd, top + len(rows) * rh + 4, P('grey3'))
    if title:
        c.text(4, 3, title, P('white'))
    for i, (label, cvs) in enumerate(rows):
        y = top + i * rh
        c.text(4, y + (rh - 8) // 2, label, P('grey13'))
        for j, cv in enumerate(cvs):
            x = label_w + j * cw
            if cv is None:
                continue
            c.rect(x, y, S * k, S * k, P(bg) if isinstance(bg, str) else bg)
            c.blit(cv.scale(k), x, y)
    return c

def build(S):
    # ---- structure
    t = tiles.all_tiles(S)
    sh = Sheet(S, S, 16)
    for name, cv in t.items():
        sh.add(name, cv)
    sh.save(f'tiles/structure_{S}.png')
    # ---- occupants
    cl = cells.all_cells(S)
    sh2 = Sheet(S, S, 16)
    for name, (cv, meta) in cl.items():
        sh2.add(name, cv, **meta)
    sheet, atlas = sh2.build()
    sheet.save(f'tiles/cells_{S}.png')
    with open(os.path.join(OUT, f'tiles/cells_{S}.json'), 'w') as f:
        json.dump({'image': f'cells_{S}.png', 'cell': [S, S],
                   'tint_slots': {k: P(v) for k, v in cells.TINT.items()},
                   'note': 'Epithelial sprites (tint: true) are recoloured per clone by remapping the three tint_slots '
                           'to that clone\'s dark, mid and light palette entries.',
                   'frames': atlas}, f, indent=1)
    return t, cl

def previews(S, t, cl):
    k = 2 if S == 16 else 4
    under = lambda name: tiles.stroma_block(S).crop(0, 0, S, S)
    def on(base, cv):
        o = base.copy(); o.blit(cv, 0, 0); return o
    st = t['stroma_0_0']
    rows = [('lumen', [t[f'lumen_{v}'] for v in range(4)]),
            ('air', [t[f'air_{v}'] for v in range(2)]),
            ('epithelium bed', [t[f'epi_{v}'] for v in range(2)]),
            ('stroma (4x4 block)', [t[f'stroma_{i}_0'] for i in range(4)] + [t[f'stroma_{i}_1'] for i in range(4)]),
            ('fat (4x4 block)', [t[f'fat_{i}_0'] for i in range(4)] + [t[f'fat_{i}_1'] for i in range(4)]),
            ('muscle, across', [t[f'muscle_h_{i}_{j}'] for j in range(2) for i in range(2)]),
            ('muscle, down', [t[f'muscle_v_{i}_{j}'] for j in range(2) for i in range(2)]),
            ('membrane 0-7', [on(st, t[f'membrane_{m:02d}']) for m in range(8)]),
            ('membrane 8-15', [on(st, t[f'membrane_{m:02d}']) for m in range(8, 16)]),
            ('vessel open 0-7', [on(st, t[f'vessel_open_{m:02d}']) for m in range(8)]),
            ('vessel open 8-15', [on(st, t[f'vessel_open_{m:02d}']) for m in range(8, 16)]),
            ('vessel closed 0-7', [on(st, t[f'vessel_closed_{m:02d}']) for m in range(8)]),
            ('vessel closed 8-15', [on(st, t[f'vessel_closed_{m:02d}']) for m in range(8, 16)]),
            ('lymphatic 0-7', [on(st, t[f'lymphatic_{m:02d}']) for m in range(8)]),
            ('lymphatic 8-15', [on(st, t[f'lymphatic_{m:02d}']) for m in range(8, 16)]),
            ('leak, sprout N E S W', [on(on(st, t['vessel_open_00']), t['vessel_leak'])] +
             [on(on(st, t['vessel_open_00']), t[f'vessel_sprout_{d}']) for d in 'NESW'])]
    preview(grid_preview(rows, S, k, title=f'Structure tiles, {S} px (shown {k*2}x)'), f'preview/structure_{S}.png', 2)

    rows = []
    for kind in cells.EPI_TYPES:
        for state in cells.EPI_STATES:
            rows.append((f'{kind}, {state}', [cl[f'epi_{kind}_{state}_{p}'][0] for p in (1, 2, 3, 4)]))
    preview(grid_preview(rows, S, k, title=f'Epithelium: packing 1-4, {S} px (shown {k*2}x)'), f'preview/cells_epithelium_{S}.png', 2)

    # the same sprites tinted for clone identity
    slots = [P(cells.TINT[x]) for x in ('dark', 'mid', 'light')]
    rows = []
    for ci in range(0, 20):
        m = {slots[0]: pal.clone(ci, '_d'), slots[1]: pal.clone(ci), slots[2]: pal.clone(ci, '_l')}
        rows.append((f'clone {ci}', [cl[f'epi_{kd}_{stt}_{p}'][0].remap(m) for kd, stt, p in
                                     [('stem', 'resting', 2), ('progenitor', 'resting', 3), ('progenitor', 'dividing', 4),
                                      ('differentiated', 'resting', 2), ('barrier', 'resting', 3),
                                      ('progenitor', 'migrating', 2), ('progenitor', 'senescent', 2), ('progenitor', 'dying', 3)]]))
    preview(grid_preview(rows, S, k, label_w=70, title=f'Clone tints: stem, progenitor, dividing, differentiated, barrier, migrating, senescent, dying'),
            f'preview/cells_clone_tints_{S}.png', 2)

    rows = [('fibroblast: resting, activated', [on(st, cl[f'fibroblast_{s}'][0]) for s in ('resting', 'activated')]),
            ('vessel cell: rest, sprout, leaky', [on(on(st, t['vessel_open_00']), cl[f'endothelial_{s}'][0]) for s in ('resting', 'sprouting', 'leaky')]),
            ('fat cell, muscle cell', [on(st, cl['fat_cell_resting'][0]), on(st, cl['muscle_cell_resting'][0])])]
    for kind in cells.IMMUNE_TYPES:
        if kind == 'macrophage':
            for lean in ('inflammatory', 'repair'):
                rows.append((f'macrophage, {lean}', [on(st, cl[f'macrophage_{lean}_{s}'][0]) for s in cells.IMMUNE_STATES]))
        else:
            rows.append((kind, [on(st, cl[f'{kind}_{s}'][0]) for s in cells.IMMUNE_STATES]))
    rows.append(('necrotic debris 1-4', [on(t['epi_0'], cl[f'debris_{p}'][0]) for p in (1, 2, 3, 4)]))
    preview(grid_preview(rows, S, k, label_w=200, title=f'Stroma, immune (patrolling, primed, killing, exhausted), remains; {S} px'),
            f'preview/cells_other_{S}.png', 2)

if __name__ == '__main__':
    for S in (16, 8):
        t, cl = build(S)
        previews(S, t, cl)
        print(S, len(t), 'structure tiles;', len(cl), 'occupant sprites')
