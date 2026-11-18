"""Layer ramps and legends, window chrome, widgets, markers and cursors."""
import json
import math
import os
import art
import pal
from pal import P
from px import Canvas, OUT, preview

BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


# ---------------------------------------------------------------- layers

def dither_index(L, v, x, y):
    """Palette index for layer L at strength v (0..1), ordered-dithered between ramp steps."""
    p = max(0.0, min(1.0, v)) * (pal.RAMP_N - 1)
    b = int(p)
    f = p - b
    if b >= pal.RAMP_N - 1:
        return pal.layer(L, pal.RAMP_N - 1)
    return pal.layer(L, b + (1 if f * 16 > BAYER4[y % 4][x % 4] + 0.5 else 0))


def legend(L, w=120, h=8):
    c = Canvas(w, h)
    for y in range(h):
        for x in range(w):
            c.set(x, y, dither_index(L, x / (w - 1), x, y))
    return c


def build_layers():
    os.makedirs(os.path.join(OUT, 'layers'), exist_ok=True)
    c = Canvas(pal.RAMP_N, len(pal.LAYERS))
    for j, L in enumerate(pal.LAYERS):
        for k in range(pal.RAMP_N):
            c.set(k, j, pal.layer(L, k))
    c.save('layers/ramps.png', transparent=False)
    d = Canvas(17 * 4, 4)
    for lvl in range(17):
        for y in range(4):
            for x in range(4):
                if BAYER4[y][x] < lvl:
                    d.set(lvl * 4 + x, y, P('white'))
    d.save('layers/dither_bayer4.png')
    for L in pal.LAYERS:
        legend(L).save(f'layers/legend_{L}.png', transparent=False)
    with open(os.path.join(OUT, 'layers/layers.json'), 'w') as f:
        json.dump({'ramp_steps': pal.RAMP_N,
                   'solved_layers': [{'key': L, 'label': pal.LAYER_LABEL[L], 'first_index': pal.layer(L, 0),
                                      'last_index': pal.layer(L, pal.RAMP_N - 1), 'row_in_ramps_png': j,
                                      'legend': f'legend_{L}.png'} for j, L in enumerate(pal.LAYERS)],
                   'read_layers': ['Structure', 'Clone identity'],
                   'dither': {'image': 'dither_bayer4.png', 'tile': [4, 4], 'levels': 17,
                              'matrix': BAYER4,
                              'rule': 'step = floor(v*(N-1)); use step+1 where frac*16 > matrix[y%4][x%4] + 0.5'},
                   'note': 'Every ramp runs low to high and is monotone in brightness, so it reads without hue.'}, f, indent=1)
    # preview: legend bars and a dithered falloff per layer
    rows = len(pal.LAYERS)
    pv = Canvas(330, rows * 30 + 18, P('grey3'))
    pv.text(4, 4, 'Layer ramps: 12 steps, ordered dither between steps', P('white'))
    for j, L in enumerate(pal.LAYERS):
        y = 18 + j * 30
        pv.text(4, y + 9, pal.LAYER_LABEL[L], P('grey13'))
        pv.blit(legend(L, 120, 10), 120, y + 6)
        pv.text(120, y + 18, 'low', P('grey9')); pv.text(222, y + 18, 'high', P('grey9'))
        for yy in range(26):
            for xx in range(64):
                r = math.hypot(xx - 32, (yy - 13) * 1.6) / 34
                pv.set(256 + xx, y + yy, dither_index(L, 1 - r, xx, yy))
    preview(pv, 'preview/layers.png', 2)


# ---------------------------------------------------------------- chrome

def window(active=True, w=64, h=48):
    """Window frame. 9-slice margins: left 3, right 3, top 14, bottom 3."""
    c = Canvas(w, h)
    c.rect(0, 0, w, h, P('black'))
    c.bevel(1, 1, w - 2, h - 2)
    tb = P('title') if active else P('title_off')
    c.rect(2, 2, w - 4, 11, tb)
    c.hline(2, 2, w - 4, P('title_hi') if active else P('grey11'))
    c.hline(2, 12, w - 4, P('black'))
    # close box, left
    c.rect(4, 4, 7, 7, P('black')); c.bevel(5, 5, 5, 5)
    # shade box, right
    c.rect(w - 11, 4, 7, 7, P('black')); c.bevel(w - 10, 5, 5, 5)
    c.hline(w - 9, 7, 3, P('black'))
    # content well
    c.rect(2, 13, w - 4, h - 15, P('face'))
    return c


def button(state):
    c = Canvas(24, 14)
    c.rect(0, 0, 24, 14, P('black'))
    for x, y in ((0, 0), (23, 0), (0, 13), (23, 13)):
        c.set(x, y, 0)
    if state == 'pressed':
        c.bevel(1, 1, 22, 12, P('shadow'), P('dark'), P('face'))
    elif state == 'hover':
        c.bevel(1, 1, 22, 12, P('hilite'), P('white'), P('shadow'))
    elif state == 'disabled':
        c.bevel(1, 1, 22, 12, P('face'), P('face'), P('face'))
        c.frame(0, 0, 24, 14, P('shadow'))
        for x, y in ((0, 0), (23, 0), (0, 13), (23, 13)):
            c.set(x, y, 0)
    else:
        c.bevel(1, 1, 22, 12)
    return c


def well(w, h, fill='paper'):
    c = Canvas(w, h)
    c.bevel(0, 0, w, h, P(fill), sunk=True)
    c.frame(1, 1, w - 2, h - 2, P('black'))
    c.rect(2, 2, w - 4, h - 4, P(fill))
    return c


def check(on, disabled=False):
    c = well(9, 9, 'face' if disabled else 'paper')
    if on:
        col = P('shadow') if disabled else P('black')
        for x, y in ((2, 4), (3, 5), (4, 6), (5, 5), (6, 4), (6, 3), (3, 4), (4, 5), (5, 4)):
            c.set(x, y, col)
    return c


def radio(on):
    c = Canvas(9, 9)
    c.ellipse(4, 4, 4.2, 4.2, P('paper'), P('black'))
    if on:
        c.ellipse(4, 4, 1.6, 1.6, P('title'))
    return c


def arrow_button(direction, pressed=False):
    c = Canvas(11, 11)
    c.rect(0, 0, 11, 11, P('black'))
    c.bevel(1, 1, 9, 9, sunk=pressed)
    pts = [(5, 3), (4, 4), (5, 4), (6, 4), (3, 5), (4, 5), (5, 5), (6, 5), (7, 5)]
    t = Canvas(11, 11)
    for x, y in pts:
        t.set(x, y + 1, P('black'))
    for _ in range({'up': 0, 'right': 1, 'down': 2, 'left': 3}[direction]):
        t = t.rot90()
    c.blit(t, 0, 0)
    return c


def dial_base(S=33):
    c = Canvas(S, S)
    m = (S - 1) / 2
    c.ellipse(m, m, m - 3, m - 3, P('face'), P('black'))
    c.ellipse(m, m, m - 5, m - 5, P('hilite'))
    c.ellipse(m + 0.5, m + 0.5, m - 6, m - 6, P('face'))
    for k in range(9):
        a = math.radians(210 - k * 30)
        for r in (m - 1, m - 2):
            c.set(int(round(m + r * math.cos(a))), int(round(m - r * math.sin(a))), P('black'))
    return c


def dial_pointer(k, S=33):
    c = Canvas(S, S)
    m = (S - 1) / 2
    a = math.radians(210 - k * 30)
    x1, y1 = m + (m - 7) * math.cos(a), m - (m - 7) * math.sin(a)
    c.line(int(round(m)), int(round(m)), int(round(x1)), int(round(y1)), P('alert'))
    c.ellipse(m, m, 2.2, 2.2, P('dark'), P('black'))
    return c


def switch(on):
    c = Canvas(20, 10)
    c.rect(1, 0, 18, 10, P('black')); c.rect(0, 1, 20, 8, P('black'))
    c.rect(1, 1, 18, 8, P('ok') if on else P('shadow'))
    x = 10 if on else 1
    c.rect(x, 1, 9, 8, P('black')); c.bevel(x + 1, 2, 7, 6)
    return c


def nine(w, h, kind):
    c = Canvas(w, h)
    if kind == 'tooltip':
        c.rect(0, 0, w, h, P('black')); c.rect(1, 1, w - 2, h - 2, P('select'))
    elif kind == 'menu':
        c.rect(2, 2, w - 2, h - 2, P('dark'))
        c.rect(0, 0, w - 2, h - 2, P('black')); c.bevel(1, 1, w - 4, h - 4)
    elif kind == 'group':
        c.frame(0, 0, w - 1, h - 1, P('shadow')); c.frame(1, 1, w - 1, h - 1, P('hilite'))
    elif kind == 'tab_on':
        c.rect(0, 0, w, h, P('black')); c.bevel(1, 1, w - 2, h - 1)
        c.hline(1, h - 1, w - 2, P('face'))
    elif kind == 'tab_off':
        c.rect(0, 2, w, h - 2, P('black')); c.bevel(1, 3, w - 2, h - 4, P('shadow'), P('face'), P('dark'))
        c.hline(0, h - 1, w, P('black'))
    elif kind == 'thumb':
        c.rect(0, 0, w, h, P('black')); c.bevel(1, 1, w - 2, h - 2)
    elif kind == 'progress':
        c.bevel(0, 0, w, h, P('grey4'), sunk=True); c.frame(1, 1, w - 2, h - 2, P('black'))
        c.rect(2, 2, w - 4, h - 4, P('grey4'))
    return c


MARKS = r"""
@slider_knob
.kkkkk
kahhhak
kahaaak
kahaaak
kahaaak
kahaaak
kahaaak
kahaask
kaaassk
.kassk
..kkk

@slider_knob_pressed
.kkkkk
kssssak
ksaaaak
ksaaaak
ksaaaak
ksaaaak
ksaaaak
ksaaahk
kaaahhk
.kahhk
..kkk

@resize_grip
........k
.......kh
......khs
.....khsk
....khskh
...khskhs
..khskhsk
.khskhskh
khskhskhs

@playhead
kkkkkkk
kyyyyyk
kyyyyyk
kyyyyyk
.kyyyk
..kyk
...k
...k
...k
...k

@mark_event
.kkk
kyyyk
kyyyk
kyyyk
.kkk
..k
..k

@mark_action
.kkk
kbbbk
kbbbk
kbbbk
.kkk
..k
..k

@mark_bookmark
kkkkk
krrrk
krrrk
krkrk
kk.kk
k...k

@mark_branch
..k
.kgk
kgggk
.kgk
..k
..k
..k

@mark_snapshot
kkkkk
kwwwk
kwkwk
kwwwk
kkkkk
..k
..k

@node_alive
..kkk
.kqqqk
kqpppqk
kqpppqk
kqpppPk
.kPPPk
..kkk

@node_extinct
..sss
.s...s
s.s.s.s
s..s..s
s.s.s.s
.s...s
..sss

@node_selected
..yyyyy
.y.....y
y.......y
y.......y
y.......y
y.......y
y.......y
.y.....y
..yyyyy

@node_hit
..k
.kmk
kmmmk
.kmk
..k

@tile_cursor_16
kkkkk......kkkkk
kyyyk......kyyyk
kykkk......kkkyk
kyk..........kyk
kkk..........kkk
.
.
.
.
.
.
kkk..........kkk
kyk..........kyk
kykkk......kkkyk
kyyyk......kyyyk
kkkkk......kkkkk

@tile_cursor_8
yyy..yyy
y......y
y......y
.
.
y......y
y......y
yyy..yyy

@tile_trace_16
y.y.y.y.y.y.y.y
...............y
y
...............y
y
...............y
y
...............y
y
...............y
y
...............y
y
...............y
y
.y.y.y.y.y.y.y.y

@tile_trace_8
y.y.y.y
.......y
y
.......y
y
.......y
y
.y.y.y.y

@dash_h
kkkkyyyy

@dash_v
k
k
k
k
y
y
y
y

@pip_on
.kkk
kgggk
kgggk
kgggk
.kkk

@pip_off
.kkk
ksssk
ksssk
ksssk
.kkk
"""

CURSORS = r"""
@cursor_arrow
k
kk
kwk
kwwk
kwwwk
kwwwwk
kwwwwwk
kwwwwwwk
kwwwwwwwk
kwwwwwkkkk
kwwkwwk
kwk.kwwk
kk..kwwk
k....kwwk
.....kwwk
......kk

@cursor_hand
......kk
...kk.kwwkkk
..kwwkkwwkwwk
..kwwkkwwkwwkk
..kwwkkwwkwwkwk
...kwwkwwkwwkwk
.kk.kwwwwwwwwwk
kwwkkwwwwwwwwwk
kwwwkwwwwwwwwwk
.kwwwwwwwwwwwwk
..kwwwwwwwwwwk
..kwwwwwwwwwwk
...kwwwwwwwwk
....kwwwwwwk
....kwwwwwwk
....kkkkkkkk

@cursor_examine
....kkkkk
..kkwwwwwkk
.kwwkkkkkwwk
.kwk.....kwk
kwk.......kwk
kwk.......kwk
kwk.......kwk
kwk.......kwk
kwk.......kwk
.kwk.....kwk
.kwwkkkkkwwwk
..kkwwwwwkwwwk
....kkkkk.kwwwk
...........kwwwk
............kwwk
.............kk

@cursor_crosshair
.......k
......kwk
......kwk
......kwk
......kwk
.......k
.kkkk.....kkkk
kwwwwk.k.kwwwwk
.kkkk.....kkkk
.......k
......kwk
......kwk
......kwk
......kwk
.......k

@cursor_wait
kkkkkkkkkkkkk
kwwwwwwwwwwwk
.kwwwwwwwwwk
.kwkkkkkkkwk
..kwkkkkkwk
...kwkkkwk
....kwkwk
.....kwk
....kwwwk
...kwwkwwk
..kwwwkwwwk
.kwwkkkkkwwk
.kwkkkkkkkwk
kwwwwwwwwwwwk
kkkkkkkkkkkkk

@cursor_text
kkk.kkk
kwwkwwk
.kkwkk
..kwk
..kwk
..kwk
..kwk
..kwk
..kwk
..kwk
..kwk
..kwk
..kwk
.kkwkk
kwwkwwk
kkk.kkk

@cursor_no
....kkkkkk
..kkrrrrrrkk
.krrrkkkkrrrk
.krrk....krrrk
krrrrk....krrk
krkrrrk....krk
krk.krrrk..krk
krk..krrrk.krk
krk...krrrkkrk
krrk...krrrrrk
.krrk...krrrk
.krrrkkkkrrrk
..kkrrrrrrkk
....kkkkkk

@cursor_biopsy
............kkkk
...........kaaak
...........kaadk
..........kkadk
.........kwkkk
........kwak
.......kwak
......kwak
.....kwak
....kwak
...kwak
..kwak
.kwak
kwak
kak
kk

@cursor_trace
kk
kwkk
kwwwkk
.kwwwwk
.kwwkk
..kwk.kkkkkkk
..kk.kzzzzzzzk
....kzzkkzzzzk
....kzzkkzzzzk
.....kzzzzzzzk
......kkkkkkk

@cursor_measure
kk
kwkk
kwwwkk
.kwwwwk
.kwwkk
..kwk
..kk.kkkkkkkkkk
.....kzzzzzzzzk
.....kzkzkzkzzk
.....kzzzzzzzzk
.....kkkkkkkkkk

@cursor_paint
.
............kk
...........kOOk
..........kOOk
.........kOOk
........kOOk
.......kaak
......kaak
.....kxxk
....kxxxk
...kxxxk
..kxxxk
..kxxk
..kkk
"""

HOTSPOT = {'cursor_arrow': [0, 0], 'cursor_hand': [7, 7], 'cursor_examine': [6, 6], 'cursor_crosshair': [7, 7],
           'cursor_wait': [6, 7], 'cursor_text': [3, 8], 'cursor_no': [7, 7], 'cursor_biopsy': [0, 15],
           'cursor_trace': [0, 0], 'cursor_measure': [0, 0], 'cursor_paint': [2, 13]}


def body_figure():
    """Neutral figure for the destinations panel, 32 x 64, with marker positions."""
    c = Canvas(32, 64)
    f, o = P('grey12'), P('grey6')
    c.ellipse(15.5, 7, 5, 6, f, o)
    c.rect(13, 12, 6, 4, f); c.vline(13, 12, 4, o); c.vline(18, 12, 4, o)
    for (x, y, w_, h_) in ((8, 15, 16, 26), (3, 16, 5, 23), (24, 16, 5, 23), (9, 40, 6, 23), (17, 40, 6, 23)):
        c.rect(x, y, w_, h_, o); c.rect(x + 1, y + 1, w_ - 2, h_ - 2, f)
    c.rect(9, 16, 14, 24, f); c.rect(10, 39, 4, 3, f); c.rect(18, 39, 4, 3, f)
    return c


BODY_SPOTS = {'brain': [15, 6], 'lung': [15, 21], 'liver': [12, 29], 'bone': [11, 52]}


def trim(c):
    xs = [x for y in range(c.h) for x in range(c.w) if c.get(x, y)]
    ys = [y for y in range(c.h) for x in range(c.w) if c.get(x, y)]
    if not xs:
        return c
    return c.crop(0, 0, max(xs) + 1, max(ys) + 1)


def elements():
    """name -> (Canvas, meta)."""
    e = {}
    e['window_active'] = (window(True), dict(nine=[3, 14, 3, 3], note='left, top, right, bottom margins'))
    e['window_inactive'] = (window(False), dict(nine=[3, 14, 3, 3]))
    for st in ('normal', 'hover', 'pressed', 'disabled'):
        e[f'button_{st}'] = (button(st), dict(nine=[3, 3, 3, 3]))
    e['field'] = (well(24, 12), dict(nine=[3, 3, 3, 3]))
    e['well'] = (well(24, 12, 'face'), dict(nine=[3, 3, 3, 3]))
    e['check_off'] = (check(False), {}); e['check_on'] = (check(True), {})
    e['check_disabled'] = (check(True, True), {})
    e['radio_off'] = (radio(False), {}); e['radio_on'] = (radio(True), {})
    for d in ('up', 'right', 'down', 'left'):
        e[f'scroll_{d}'] = (arrow_button(d), {}); e[f'scroll_{d}_pressed'] = (arrow_button(d, True), {})
    tr = Canvas(8, 8)
    for y in range(8):
        for x in range(8):
            tr.set(x, y, P('face') if (x + y) % 2 else P('hilite'))
    e['scroll_track'] = (tr, dict(tile=True))
    e['scroll_thumb'] = (nine(11, 11, 'thumb'), dict(nine=[3, 3, 3, 3]))
    e['dropdown_button'] = (arrow_button('down'), {})
    st = Canvas(16, 6); st.bevel(0, 1, 16, 4, P('grey4'), sunk=True); st.frame(0, 1, 16, 4, P('black')); st.rect(1, 2, 14, 2, P('grey5'))
    e['slider_track'] = (st, dict(nine=[2, 0, 2, 0]))
    e['tab_on'] = (nine(24, 12, 'tab_on'), dict(nine=[3, 3, 3, 1])); e['tab_off'] = (nine(24, 12, 'tab_off'), dict(nine=[3, 5, 3, 1]))
    e['tooltip'] = (nine(16, 12, 'tooltip'), dict(nine=[2, 2, 2, 2]))
    e['menu_panel'] = (nine(20, 20, 'menu'), dict(nine=[3, 3, 5, 5]))
    e['group_box'] = (nine(16, 16, 'group'), dict(nine=[3, 3, 3, 3]))
    e['progress_frame'] = (nine(24, 8, 'progress'), dict(nine=[2, 2, 2, 2]))
    pf = Canvas(4, 4); pf.rect(0, 0, 4, 4, P('title')); pf.hline(0, 0, 4, P('title_hi'))
    e['progress_fill'] = (pf, dict(tile=True))
    mb = Canvas(8, 11); mb.rect(0, 0, 8, 11, P('face')); mb.hline(0, 0, 8, P('hilite')); mb.hline(0, 10, 8, P('black'))
    e['menubar'] = (mb, dict(tile=True))
    mh = Canvas(8, 9); mh.rect(0, 0, 8, 9, P('title'))
    e['menu_highlight'] = (mh, dict(tile=True))
    sb = Canvas(8, 11); sb.rect(0, 0, 8, 11, P('face')); sb.hline(0, 0, 8, P('black')); sb.hline(0, 1, 8, P('hilite'))
    e['statusbar'] = (sb, dict(tile=True))
    dp = Canvas(8, 8, P('desk'))
    for x, y in ((0, 0), (4, 4)):
        dp.set(x, y, P('dark'))
    for x, y in ((2, 6), (6, 2)):
        dp.set(x, y, P('grey2'))
    e['desktop'] = (dp, dict(tile=True))
    tt = Canvas(8, 9); tt.rect(0, 0, 8, 9, P('paper')); tt.hline(0, 0, 8, P('black')); tt.hline(0, 8, 8, P('black'))
    tt.set(0, 6, P('shadow')); tt.set(0, 7, P('shadow')); tt.set(4, 7, P('shadow'))
    e['timeline_track'] = (tt, dict(tile=True, note='ticks every 4 px, long tick every 8'))
    e['dial_base'] = (dial_base(), dict(note='rarity dial; pointer sprites overlay it'))
    for k in range(9):
        e[f'dial_pointer_{k}'] = (dial_pointer(k), dict(position=k, of=9))
    e['switch_off'] = (switch(False), {}); e['switch_on'] = (switch(True), {})
    e['body_figure'] = (body_figure(), dict(spots=BODY_SPOTS, note='destinations panel; place organ icons or markers at the spots'))
    for name, cv in art.parse(MARKS, 16, 16).items():
        meta = {}
        if name == 'node_alive':
            meta = dict(tint_slots={'dark': P('eos6'), 'mid': P('eos4'), 'light': P('eos2')})
        e[name] = (trim(cv), meta)
    return e


def pack(els, width=256, pad=1):
    """Shelf-pack named canvases; returns sheet and atlas."""
    x = y = pad
    shelf = 0
    place = {}
    for name, (cv, meta) in els.items():
        if x + cv.w + pad > width:
            x, y, shelf = pad, y + shelf + pad, 0
        place[name] = (x, y)
        x += cv.w + pad
        shelf = max(shelf, cv.h)
    H = y + shelf + pad
    sheet = Canvas(width, H)
    atlas = {}
    for name, (cv, meta) in els.items():
        px_, py_ = place[name]
        sheet.blit(cv, px_, py_)
        atlas[name] = dict(x=px_, y=py_, w=cv.w, h=cv.h, **meta)
    return sheet, atlas


def build_ui():
    els = elements()
    sheet, atlas = pack(els)
    sheet.save('ui/widgets.png')
    with open(os.path.join(OUT, 'ui/widgets.json'), 'w') as f:
        json.dump({'image': 'widgets.png', 'frames': atlas,
                   'note': "'nine' lists 9-slice margins as left, top, right, bottom. 'tile' marks a repeating fill."}, f, indent=1)
    cur = art.parse(CURSORS, 16, 16)
    sheet2 = Canvas(16 * len(cur), 16)
    catlas = {}
    for i, (name, cv) in enumerate(cur.items()):
        sheet2.blit(cv, i * 16, 0)
        catlas[name] = dict(x=i * 16, y=0, w=16, h=16, hotspot=HOTSPOT[name])
    sheet2.save('ui/cursors.png')
    with open(os.path.join(OUT, 'ui/cursors.json'), 'w') as f:
        json.dump({'image': 'cursors.png', 'frames': catlas}, f, indent=1)
    # previews
    pv = Canvas(sheet.w + 8, sheet.h + 60, P('desk'))
    pv.text(4, 4, 'Interface widgets (packed sheet) and cursors', P('white'))
    pv.blit(sheet, 4, 16)
    pv.rect(4, sheet.h + 22, sheet2.w + 8, 24, P('eos2'))
    pv.blit(sheet2, 8, sheet.h + 26)
    preview(pv, 'preview/ui.png', 3)
    return els, cur


if __name__ == '__main__':
    build_layers()
    els, cur = build_ui()
    print(len(els), 'interface elements;', len(cur), 'cursors')
