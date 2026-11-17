"""Sample maps, the 2-pixel map key, tissue and scenario cards, title art, app icon, and a mock screen."""
import json
import math
import os
import art
import pal
import scenes
import ui
import build_icons
from pal import P
from px import Canvas, OUT, preview, text_w

SCENARIOS = {
    'breast': ['1. Seventy years of cycles', '2. A full duct', '3. The margin'],
    'colorectal': ['1. A microbe in childhood', '2. The polyp', '3. Hot or cold'],
    'lung': ['1. Pack-years', '2. Regress or progress', '3. Through the wall'],
}
STAGES = ['healthy', 'contained', 'invasive']
TISSUE_LABEL = {'breast': 'Breast', 'colorectal': 'Colorectal', 'lung': 'Lung'}
_worlds, _maps = {}, {}


def world(tissue, stage):
    if (tissue, stage) not in _worlds:
        _worlds[(tissue, stage)] = scenes.GENERATORS[tissue](stage)
    return _worlds[(tissue, stage)]


def mapimg(tissue, stage, view='structure'):
    k = (tissue, stage, view)
    if k not in _maps:
        _maps[k] = scenes.map_pixels(world(tissue, stage), view)
    return _maps[k]


def big_text(c, x, y, t, k, fill_top, fill_bot, outline, shadow=None):
    """Bitmap font scaled k times with an outline and a two-tone fill."""
    tmp = Canvas(text_w(t), 8)
    tmp.text(0, 0, t, 1)
    W, H = tmp.w * k, 8 * k
    ink = [[tmp.get(xx // k, yy // k) == 1 for xx in range(W)] for yy in range(H)]
    for yy in range(H):
        for xx in range(W):
            if ink[yy][xx]:
                if shadow is not None:
                    c.set(x + xx + k // 2 + 1, y + yy + k // 2 + 1, shadow)
    for yy in range(H):
        for xx in range(W):
            if ink[yy][xx]:
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        c.set(x + xx + a, y + yy + b, outline)
    for yy in range(H):
        for xx in range(W):
            if ink[yy][xx]:
                c.set(x + xx, y + yy, fill_top if yy < H * 0.45 else fill_bot)
    return W


def win(c, x, y, w, h, title, active=True):
    c.blit(ui.window(active, w, h), x, y)
    c.text(x + 14, y + 4, title, P('white') if active else P('grey14'))


def card(image, title, sub=None, w=160, h=100):
    c = Canvas(w, h)
    c.rect(0, 0, w, h, P('black'))
    c.bevel(1, 1, w - 2, h - 2)
    c.rect(2, 2, w - 4, 11, P('title')); c.hline(2, 2, w - 4, P('title_hi'))
    c.text(5, 4, title, P('white'))
    c.rect(2, 13, w - 4, h - 15, P('black'))
    iw, ih = w - 6, h - 17
    crop = image.crop(max(0, min(image.w - iw, sub[0] - iw // 2)), max(0, min(image.h - ih, sub[1] - ih // 2)), iw, ih)
    c.blit(crop, 3, 14)
    return c


def build_samples():
    for tissue in scenes.GENERATORS:
        for stage in STAGES:
            mapimg(tissue, stage).save(f'samples/map_{tissue}_{stage}_structure.png', transparent=False)
        mapimg(tissue, 'contained', 'clone').save(f'samples/map_{tissue}_contained_clone.png', transparent=False)
        mapimg(tissue, 'invasive', 'clone').save(f'samples/map_{tissue}_invasive_clone.png', transparent=False)
    for L in pal.LAYERS:
        mapimg('breast', 'contained', L).save(f'samples/map_breast_contained_{L}.png', transparent=False)


def build_cards():
    cards = {}
    for tissue in scenes.GENERATORS:
        w0 = world(tissue, 'healthy')
        focus = {'breast': (150, 78), 'colorectal': (128, 40), 'lung': (104, 78)}[tissue]
        cards[f'tissue_{tissue}'] = card(mapimg(tissue, 'healthy'), TISSUE_LABEL[tissue], (focus[0] * 2, focus[1] * 2))
        for i, stage in enumerate(STAGES):
            w = world(tissue, stage)
            fx, fy = w.focus if stage != 'healthy' else focus
            cards[f'scenario_{tissue}_{i + 1}'] = card(mapimg(tissue, stage), SCENARIOS[tissue][i], (fx * 2, fy * 2))
    for name, cv in cards.items():
        cv.save(f'cards/{name}.png', transparent=False)
    pv = Canvas(4 * 164 + 4, 3 * 104 + 18, P('desk'))
    pv.text(4, 4, 'Tissue cards and the nine scenario cards (160 x 100)', P('white'))
    for j, tissue in enumerate(scenes.GENERATORS):
        pv.blit(cards[f'tissue_{tissue}'], 4, 16 + j * 104)
        for i in range(3):
            pv.blit(cards[f'scenario_{tissue}_{i + 1}'], 4 + (i + 1) * 164, 16 + j * 104)
    preview(pv, 'preview/cards.png', 2)
    return cards


def build_map_key():
    """Read the 2 x 2 pixel pattern of every kind of tile back out of the map renderer."""
    rows = []
    S = scenes
    def one(label, st, occ=None, closed=False, mv=False):
        w = S.World(4, 1, st)
        if occ:
            w.occ[(0, 0)] = occ
        if closed:
            w.closed.add((0, 0))
        if mv:
            w.muscle_v.add((0, 0))
        out = {}
        for view in ('structure', 'clone'):
            m = S.map_pixels(w, view)
            out[view] = [m.get(0, 0), m.get(1, 0), m.get(0, 1), m.get(1, 1)]
        rows.append((label, out))
    for i, n in enumerate(S.STRUCT_NAMES):
        one(n, i)
    one('vessel, closed', S.VESSEL, closed=True)
    one('muscle, fibres down', S.MUSCLE, mv=True)
    for kind in ('stem', 'progenitor', 'differentiated', 'barrier'):
        for pk in (1, 2, 3, 4):
            one(f'{kind}, packing {pk}', S.EPI, (kind, 'resting', pk, 0))
    for pk in (1, 2, 3, 4):
        one(f'clone 1 cells, packing {pk}', S.EPI, ('progenitor', 'resting', pk, 1))
    one('dying cells', S.EPI, ('progenitor', 'dying', 3, 1))
    one('senescent cells', S.EPI, ('progenitor', 'senescent', 2, 1))
    for kind in ('cd8', 'nk', 'macrophage_inflammatory', 'macrophage_repair', 'treg', 'dendritic', 'neutrophil'):
        one(kind.replace('_', ', '), S.STROMA, (kind, 'patrolling', 1, 0))
    one('immune cell, killing', S.STROMA, ('cd8', 'killing', 1, 0))
    one('immune cell, exhausted', S.STROMA, ('cd8', 'exhausted', 1, 0))
    one('fibroblast', S.STROMA, ('fibroblast', 'resting', 1, 0))
    one('fibroblast, activated', S.STROMA, ('fibroblast', 'activated', 1, 0))
    one('necrotic debris', S.EPI, ('debris', 'resting', 3, 0))
    with open(os.path.join(OUT, 'tiles/map_key.json'), 'w') as f:
        json.dump({'tile_pixels': 2, 'order': 'top-left, top-right, bottom-left, bottom-right',
                   'note': 'Palette indices for one tile on the whole-map view. Stroma, fat and vessel add light '
                           'position-based speckle; packing sets how many of the four pixels take the dark shade. '
                           'In the clone view, clone n uses palette entries clone(n-1) dark and mid.',
                   'key': [{'label': l, **o} for l, o in rows]}, f, indent=1)
    half = (len(rows) + 1) // 2
    pv = Canvas(2 * 250 + 8, half * 12 + 30, P('grey3'))
    pv.text(4, 4, 'Whole-map key: one tile = 2 x 2 pixels (shown 5x). Left: structure view. Right: clone view.', P('white'))
    for i, (label, o) in enumerate(rows):
        x, y = 4 + (i // half) * 250, 18 + (i % half) * 12
        for vi, view in enumerate(('structure', 'clone')):
            for k, idx in enumerate(o[view]):
                pv.rect(x + vi * 14 + (k % 2) * 5, y + (k // 2) * 5, 5, 5, idx)
        pv.text(x + 32, y + 1, label, P('grey13'))
    preview(pv, 'preview/map_key.png', 2)


def app_icon(S=32):
    c = Canvas(S, S)
    c.rect(1, 0, S - 2, S, P('black')); c.rect(0, 1, S, S - 2, P('black'))
    c.rect(1, 1, S - 2, S - 2, P('title'))
    c.hline(2, 1, S - 4, P('title_hi'))
    m = (S - 1) / 2
    cy = m - S * 0.09
    c.ellipse(m, cy, S * 0.34, S * 0.30, P('eos4'), P('bm_dk'))
    c.ellipse(m, cy, S * 0.19, S * 0.15, P('eos0'), P('eos6'))
    n = 10 if S >= 32 else 6
    for k in range(n):
        a = 2 * math.pi * k / n + 0.3
        c.set(int(round(m + S * 0.265 * math.cos(a))), int(round(cy + S * 0.225 * math.sin(a))), P('hem5'))
    if S >= 32:
        # one clone, starting
        c.set(int(m + 6), int(cy - 5), P('clone0')); c.set(int(m + 7), int(cy - 4), P('clone0'))
        c.set(int(m + 7), int(cy - 5), P('clone0_d'))
    # the tape
    ty = S - S // 4 - 1
    c.rect(1, ty, S - 2, S // 6 + 1, P('paper')); c.hline(1, ty - 1, S - 2, P('black')); c.hline(1, ty + S // 6 + 1, S - 2, P('black'))
    for x in range(3, S - 2, max(2, S // 8)):
        c.set(x, ty + S // 6, P('shadow'))
        if S >= 32:
            c.set(x, ty + S // 6 - 1, P('shadow'))
    c.vline(int(S * 0.62), ty - 1, S // 6 + 3, P('alert'))
    return c


def logo():
    t = 'TAPE OF CANCER'
    k = 4
    W = text_w(t) * k + 12
    c = Canvas(W, 8 * k + 40)
    big_text(c, 6, 4, t, k, P('white'), P('eos3'), P('black'), P('title'))
    # the tape: a strip of tissue with a time ruler and a playhead
    y0 = 8 * k + 8
    strip = mapimg('colorectal', 'contained').crop(256 - (W - 12) // 2, 34, W - 12, 20)
    c.rect(4, y0 - 2, W - 8, 30, P('black'))
    c.blit(strip, 6, y0)
    c.rect(6, y0 + 20, W - 12, 6, P('paper'))
    for x in range(6, W - 6, 4):
        c.vline(x, y0 + 23 - (2 if (x - 6) % 16 == 0 else 0), 3 + (2 if (x - 6) % 16 == 0 else 0), P('shadow'))
    px_ = 6 + int((W - 12) * 0.57)
    c.vline(px_, y0 - 2, 30, P('alert')); c.vline(px_ + 1, y0 - 2, 30, P('black'))
    for i in range(4):
        c.hline(px_ - 3 + i, y0 - 6 + i, 8 - 2 * i, P('alert'))
    return c


def title_screen(cards, icons):
    c = Canvas(640, 480, P('desk'))
    dp = ui.elements()['desktop'][0]
    for y in range(0, 480, 8):
        for x in range(0, 640, 8):
            c.blit(dp, x, y)
    lg = logo()
    c.blit(lg, (640 - lg.w) // 2, 34)
    sub = 'A tissue-ecosystem sandbox. Nobody wins. Every run is a tape.'
    c.text((640 - text_w(sub)) // 2, 34 + lg.h + 8, sub, P('eos2'))
    y = 168
    c.text(70, y - 12, 'Choose a tissue', P('white'), bold=True)
    for i, tissue in enumerate(scenes.GENERATORS):
        c.blit(cards[f'tissue_{tissue}'], 70 + i * 170, y)
    labels = [('mode_sandbox', 'Sandbox'), ('mode_scenario', 'Scenarios'), ('mode_random_start', 'Random start'),
              ('file_load', 'Load tape'), ('file_share_link', 'Open link'), ('view_glossary', 'Glossary')]
    bw, bx = 150, 70
    for i, (ic, lab) in enumerate(labels):
        x, yy = bx + (i % 3) * 170, 290 + (i // 3) * 30
        c.rect(x, yy, bw, 24, P('black')); c.bevel(x + 1, yy + 1, bw - 2, 22)
        c.blit(icons[ic], x + 6, yy + 4)
        c.text(x + 28, yy + 8, lab, P('black'))
    c.text(70, 372, 'Rarity', P('white'), bold=True)
    c.blit(ui.dial_base(), 70, 384); c.blit(ui.dial_pointer(6), 70, 384)
    c.text(110, 392, 'lifelike', P('grey12')); c.text(110, 404, 'compressed', P('white'))
    c.text(240, 372, 'Depth', P('white'), bold=True)
    c.blit(ui.switch(False), 240, 388); c.text(266, 389, 'Expert panels', P('grey13'))
    c.blit(ui.switch(True), 240, 402); c.text(266, 403, 'Colour-blind-safe palette', P('grey13'))
    foot = 'Draft art 0.1 · sample maps are illustrations, not simulation output'
    c.text((640 - text_w(foot)) // 2, 462, foot, P('grey9'))
    return c


def clone_tree(c, x, y, w, h, nodes):
    """Tiny left-to-right tree. nodes: list of (id, parent, t0, t1, row, clone or None, alive)."""
    els = ui.elements()
    alive, dead, hit = els['node_alive'][0], els['node_extinct'][0], els['node_hit'][0]
    pos = {}
    for (i, par, t0, t1, row, clone, live) in nodes:
        x0, x1, yy = x + int(t0 * w), x + int(t1 * w), y + row
        col = P('black') if live else P('shadow')
        c.hline(x0, yy, x1 - x0, col)
        if par is not None:
            py_ = pos[par]
            c.vline(x0, min(py_, yy), abs(py_ - yy) + 1, col)
            c.blit(hit, x0 - 2, yy - 2)
        pos[i] = yy
        if live:
            n = alive
            if clone is not None:
                n = alive.remap({P('eos6'): pal.clone(clone, '_d'), P('eos4'): pal.clone(clone), P('eos2'): pal.clone(clone, '_l')})
            c.blit(n, x1 - 3, yy - 3)
        else:
            c.blit(dead, x1 - 3, yy - 3)


def mock_screen(icons):
    els = {k: v[0] for k, v in ui.elements().items()}
    c = Canvas(640, 480, P('desk'))
    for y in range(0, 480, 8):
        for x in range(0, 640, 8):
            c.blit(els['desktop'], x, y)
    # menu bar
    for x in range(0, 640, 8):
        c.blit(els['menubar'], x, 0)
    x = 6
    for i, m in enumerate(['File', 'Run', 'Tissue', 'Host', 'Layers', 'Tools', 'Treat', 'Replay', 'Windows', 'Help']):
        if m == 'Layers':
            c.rect(x - 4, 1, text_w(m) + 8, 9, P('title')); c.text(x, 2, m, P('white'))
        else:
            c.text(x, 2, m, P('black'))
        x += text_w(m) + 12
    c.text(640 - text_w('Tape of Cancer') - 6, 2, 'Tape of Cancer', P('dark'))
    # status line
    for x in range(0, 640, 8):
        c.blit(els['statusbar'], x, 469)
    c.text(4, 471, 'Age 50 y 4 m · day 18,372', P('black'))
    for i in range(5):
        c.blit(els['pip_on'] if i < 3 else els['pip_off'], 170 + i * 6, 472)
    c.text(206, 471, 'Rarity: compressed', P('black'))
    st = 'Tile 96,88 · progenitor · dividing · clone 2'
    c.text(640 - text_w(st) - 4, 471, st, P('dark'))

    w = world('breast', 'contained')
    # ---- map window
    win(c, 1, 12, 518, 337, 'Map · Breast · scenario 2: A full duct · Structure')
    c.blit(mapimg('breast', 'contained'), 4, 26)
    # edit viewport marker on the map
    ex, ey, ecols, erows = w.focus[0] + 2, w.focus[1] - 8, 12, 6
    c.frame(4 + ex * 2 - 1, 26 + ey * 2 - 1, ecols * 2 + 2, erows * 2 + 2, P('black'))
    c.frame(4 + ex * 2 - 2, 26 + ey * 2 - 2, ecols * 2 + 4, erows * 2 + 4, P('select'))
    # ---- layers window
    win(c, 521, 12, 118, 204, 'Layers')
    names = [('structure', 'Structure'), ('clone_identity', 'Clones'), ('oxygen', 'Oxygen'), ('acidity', 'Acidity'),
             ('nutrients', 'Nutrients'), ('pressure', 'Pressure'), ('immune_density', 'Immune'), ('blood_supply', 'Blood'),
             ('growth_signal', 'Growth'), ('inflammation', 'Inflammation'), ('angiogenic_signal', 'Angiogenic')]
    for i, (ic, lab) in enumerate(names):
        yy = 27 + i * 17
        if i == 0:
            c.rect(523, yy, 114, 17, P('title'))
        c.blit(icons[f'layer_{ic}'], 525, yy)
        c.text(545, yy + 5, lab, P('white') if i == 0 else P('black'))
    # ---- extinction log
    win(c, 521, 218, 118, 131, 'Extinction log')
    log = [('cause_shed', 'L43 shed', 'day 18,350'), ('cause_drift', 'L42 drift', 'day 18,102'),
           ('cause_immune_kill', 'L41 immune', 'day 17,960'), ('cause_no_oxygen', 'L39 oxygen', 'day 17,411'),
           ('cause_senescence', 'L36 senesced', 'day 16,020'), ('cause_shed', 'L35 shed', 'day 15,877')]
    for i, (ic, a, b) in enumerate(log):
        yy = 233 + i * 19
        c.blit(icons[ic], 525, yy)
        c.text(545, yy, a, P('black')); c.text(545, yy + 9, b, P('dark'))
    # ---- edit window
    win(c, 1, 351, 218, 116, 'Edit · Clones')
    tools = ['view_examine', 'tool_biopsy', 'tool_trace', 'tool_measure', 'tool_paint']
    for i, t in enumerate(tools):
        yy = 366 + i * 19
        c.rect(4, yy, 20, 19, P('black')); c.bevel(5, yy + 1, 18, 17, sunk=(i == 0))
        c.blit(icons[t], 6, yy + 2)
    c.rect(25, 365, 192, 97, P('black'))
    c.blit(scenes.edit_pixels(w, ex, ey, ecols, erows, 16, 'clone'), 25, 366)
    c.blit(els['tile_cursor_16'], 25 + 7 * 16, 366 + 3 * 16)
    # ---- clone tree window
    win(c, 221, 351, 148, 116, 'Clone tree')
    c.rect(224, 365, 142, 99, P('paper'))
    nodes = [(0, None, 0.02, 0.96, 12, None, True), (1, 0, 0.10, 0.22, 26, None, False), (2, 0, 0.18, 0.96, 44, 0, True),
             (3, 2, 0.30, 0.44, 34, None, False), (4, 2, 0.50, 0.96, 62, 1, True), (5, 4, 0.62, 0.74, 74, None, False),
             (6, 0, 0.36, 0.52, 86, None, False), (7, 2, 0.70, 0.84, 52, None, False)]
    clone_tree(c, 228, 368, 132, 96, nodes)
    c.text(228, 455, 'normal', P('dark'))
    # ---- tape window
    win(c, 371, 351, 148, 116, 'Tape')
    for x in range(376, 512, 8):
        c.blit(els['timeline_track'], x, 384)
    for (mx, name) in ((384, 'mark_event'), (412, 'mark_action'), (436, 'mark_bookmark'), (462, 'mark_branch'), (480, 'mark_event')):
        m = els[name]
        c.blit(m, mx, 384 - m.h + 2)
    c.blit(els['playhead'], 490, 376)
    c.text(376, 368, 'age 0', P('dark')); c.text(512 - text_w('age 50'), 368, 'age 50', P('dark'))
    for i, t in enumerate(['replay_rewind', 'time_pause', 'time_play', 'time_fast', 'time_run_until', 'replay_branch', 'replay_ensemble']):
        xx = 375 + i * 20
        c.rect(xx, 400, 20, 20, P('black')); c.bevel(xx + 1, 401, 18, 18, sunk=(i == 2))
        c.blit(icons[t], xx + 2, 402)
    c.text(376, 426, 'Dice held:', P('black'))
    for i, t in enumerate(['dice_layout', 'dice_mutation', 'dice_fate', 'dice_order', 'dice_immune', 'dice_host']):
        xx = 376 + i * 20
        c.blit(icons[t], xx, 438)
        if i in (0, 1):
            c.frame(xx - 1, 437, 18, 18, P('alert'))
    # ---- a tooltip and the pointer
    tip = 'Progenitor cells · dividing · clone 2'
    tx, ty = 150, 388
    c.rect(tx, ty, text_w(tip) + 8, 13, P('black')); c.rect(tx + 1, ty + 1, text_w(tip) + 6, 11, P('select'))
    c.text(tx + 4, ty + 3, tip, P('black'))
    cur = art.parse(ui.CURSORS)['cursor_examine']
    c.blit(cur, 25 + 7 * 16 + 4, 366 + 3 * 16 + 4)
    return c


if __name__ == '__main__':
    icons = build_icons.load()
    build_samples()
    cards = build_cards()
    build_map_key()
    for S in (16, 32):
        app_icon(S).save(f'title/app_icon_{S}.png')
    app_icon(32).scale(2).save('title/app_icon_64.png')
    lg = logo()
    lg.save('title/logo.png')
    ts = title_screen(cards, icons)
    ts.save('title/title_screen.png', transparent=False)
    preview(ts, 'preview/title_screen.png', 1, bg='desk')
    ms = mock_screen(icons)
    preview(ms, 'preview/mock_screen.png', 1)
    preview(ms, 'preview/mock_screen_2x.png', 2)
    cb = ms.to_image(cols=pal.COLS_CB, transparent=False).convert('RGB')
    cb.save(os.path.join(OUT, 'preview/mock_screen_colourblind.png'))
    pv = Canvas(200, 90, P('grey3'))
    pv.blit(app_icon(16), 8, 8); pv.blit(app_icon(32), 34, 8); pv.blit(app_icon(32).scale(2), 76, 8)
    preview(pv, 'preview/app_icon.png', 3)
    print('ok')
