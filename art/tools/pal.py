"""Master 256-colour palette for Tape of Cancer.

Index 0 is transparent. Every colour is snapped to the 6-bit-per-channel
VGA DAC so the set could have been shown on 1990 hardware.
Two palettes share the same indices: 'default' and 'cb' (colour-blind-safe).
A renderer switches between them by swapping the palette only.
"""
import colorsys

def q6(v):
    return int(round(round(max(0, min(255, v)) / 255 * 63) * 255 / 63))

def rgb(h):
    h = h.lstrip('#')
    return tuple(q6(int(h[i:i + 2], 16)) for i in (0, 2, 4))

def ramp(stops, n):
    """n colours interpolated through hex stops."""
    pts = [tuple(int(s.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) for s in stops]
    out = []
    for k in range(n):
        t = k / (n - 1) * (len(pts) - 1)
        i = min(int(t), len(pts) - 2)
        f = t - i
        out.append(tuple(q6(pts[i][c] + (pts[i + 1][c] - pts[i][c]) * f) for c in range(3)))
    return out

def lum(c):
    def f(u):
        u /= 255
        return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])

LAYERS = ['oxygen', 'nutrients', 'acidity', 'pressure', 'supply', 'angio', 'growth', 'inflam', 'immune']
LAYER_LABEL = {
    'oxygen': 'Oxygen', 'nutrients': 'Nutrients', 'acidity': 'Acidity', 'pressure': 'Pressure',
    'supply': 'Blood supply', 'angio': 'Angiogenic signal', 'growth': 'Growth signal',
    'inflam': 'Inflammation', 'immune': 'Immune density'}
RAMP_N = 12
N_CLONES = 20

def build(variant='default'):
    names, cols = [], []

    def add(name, c):
        names.append(name)
        cols.append(c if isinstance(c, tuple) else rgb(c))

    # 0-15 interface
    ui = [('none', '#000000'), ('black', '#000000'), ('white', '#FFFFFF'), ('face', '#C6C6CC'),
          ('hilite', '#EBEBEF'), ('shadow', '#868A92'), ('dark', '#4D515B'), ('desk', '#2B3A4A'),
          ('title', '#5B2A6E'), ('title_hi', '#8A4FA0'), ('title_off', '#7D7D86'), ('select', '#F2C94C'),
          ('alert', '#D0312D'), ('ok', '#2F9E57'), ('info', '#2F6FD0'), ('paper', '#FFFBEA')]
    if variant == 'cb':
        ui[12] = ('alert', '#D55E00')
        ui[13] = ('ok', '#0072B2')
        ui[14] = ('info', '#56B4E9')
    for n, c in ui:
        add(n, c)
    # 16-31 greys
    for i, c in enumerate(ramp(['#101014', '#F0F0F4'], 16)):
        add(f'grey{i}', c)
    # 32-63 stained-slide tissue colours
    for i, c in enumerate(['#FDF3F6', '#FBE3EB', '#F6CADA', '#F0AFC6', '#E890B0', '#DB7099', '#C8537F', '#A93B66']):
        add(f'eos{i}', c)
    for i, c in enumerate(['#E3D5EE', '#C4AEDD', '#9F82C6', '#7A5BAA', '#57388A', '#371F63', '#1F1040']):
        add(f'hem{i}', c)
    add('bm', '#B0207A'); add('bm_dk', '#7C1458')
    for i, c in enumerate(['#F06A5A', '#D23A32', '#9E1F22', '#5E1014']):
        add(f'blood{i}', c)
    add('lymph0', '#D6E6EC'); add('lymph1', '#9FC3CF')
    add('fat0', '#FFFDF6'); add('fat1', '#F4EBD3')
    for i, c in enumerate(['#E57D8C', '#C45569', '#96384E']):
        add(f'mus{i}', c)
    add('air0', '#F4F8FB'); add('air1', '#DCE7EF')
    add('nec0', '#9A8F7C'); add('nec1', '#5F574A')
    # 64-87 cell colours
    if variant == 'cb':
        cells = [('cd8', '#00306B', '#0072B2', '#9CCDF0'), ('nk', '#005A46', '#009E73', '#9FE3CE'),
                 ('mac', '#7A3600', '#D55E00', '#F6C39C'), ('treg', '#6E3A5A', '#CC79A7', '#F2CFE2'),
                 ('dc', '#1D5E86', '#56B4E9', '#CDEBFB'), ('neu', '#7A6A00', '#F0E442', '#FBF7B8')]
    else:
        cells = [('cd8', '#16337A', '#2E5FC4', '#8FB4F2'), ('nk', '#0B5A5E', '#18A3A0', '#8FE3DA'),
                 ('mac', '#7A3E0C', '#D98324', '#F7CC8A'), ('treg', '#5E1470', '#B03CC8', '#E6A6F0'),
                 ('dc', '#1F5A1E', '#46A53C', '#B4E39A'), ('neu', '#6B5A00', '#D6BC1E', '#F6EC9A')]
    for n, d, m, l in cells:
        add(n + '_d', d); add(n, m); add(n + '_l', l)
    add('sen', '#3FA7A0'); add('sen_l', '#BFE6DE'); add('caf', '#C8602E'); add('rep', '#5E9E8A')
    add('exh', '#8792A8'); add('flash', '#FFF07A')
    # 88-147 clone colours: 20 clones x (dark, mid, light)
    if variant == 'cb':
        base = ['#E69F00', '#56B4E9', '#009E73', '#F0E442', '#0072B2', '#D55E00', '#CC79A7', '#666666']
        hsv = []
        for tier in range(3):
            for b in base:
                if len(hsv) == N_CLONES:
                    break
                r, g, bl = (int(b[i:i + 2], 16) / 255 for i in (1, 3, 5))
                h, s, v = colorsys.rgb_to_hsv(r, g, bl)
                if tier == 1:
                    s, v = s * 0.55, min(1, v * 1.1 + 0.1)
                if tier == 2:
                    v = v * 0.62
                hsv.append((h, s, v))
    else:
        hues = [205, 35, 135, 275, 55, 180, 15, 240, 95, 310, 160, 0, 220, 75, 290, 115, 25, 195, 255, 340]
        hsv = [(h / 360, 0.80 if i % 2 == 0 else 0.62, 0.90 if i % 2 == 0 else 0.74) for i, h in enumerate(hues)]
    for i, (h, s, v) in enumerate(hsv):
        def c(s2, v2):
            r, g, b = colorsys.hsv_to_rgb(h, max(0, min(1, s2)), max(0, min(1, v2)))
            return (q6(r * 255), q6(g * 255), q6(b * 255))
        add(f'clone{i}_d', c(min(1, s * 1.1), v * 0.52))
        add(f'clone{i}', c(s, v))
        add(f'clone{i}_l', c(s * 0.42, min(1, v * 1.25 + 0.12)))
    # 148-255 layer ramps, low to high, each strictly monotone in luminance
    stops = {
        'oxygen': ['#0C0A24', '#2A1C66', '#6A2A8C', '#B8306A', '#E8503E', '#FF9A7A', '#FFE0CC'],
        'nutrients': ['#FFF9E0', '#F7DC7A', '#E0A82A', '#A8701A', '#6A430E', '#2E1C06'],
        'acidity': ['#F1F6E4', '#DCEE7A', '#B4D22A', '#7E9A14', '#4E650C', '#232F04'],
        'pressure': ['#F2F3F7', '#C0C6D8', '#8088AE', '#4E5488', '#2A2C5E', '#101030'],
        'supply': ['#FDF0F0', '#F7B8B4', '#E8605E', '#C2182B', '#860E1E', '#3E0610'],
        'angio': ['#FBEFFA', '#F2B0E6', '#DC58C8', '#A81896', '#660E66', '#2A0630'],
        'growth': ['#F3F9EC', '#BEE6A0', '#72C25A', '#2E9238', '#125E22', '#062A10'],
        'inflam': ['#FFF8DC', '#FFD76A', '#FF9A1E', '#E8501A', '#A81A12', '#4A0808'],
        'immune': ['#EEF5FC', '#AED2F4', '#5A9EE4', '#2462C0', '#103A88', '#06153E'],
    }
    for L in LAYERS:
        cs = ramp(stops[L], RAMP_N)
        for k, c in enumerate(cs):
            add(f'{L}{k}', c)
    assert len(cols) == 256, len(cols)
    assert len(set(names)) == 256, 'duplicate colour name'
    return names, cols

NAMES, COLS = build('default')
NAMES_CB, COLS_CB = build('cb')
IDX = {n: i for i, n in enumerate(NAMES)}

def P(name):
    return IDX[name]

def flat(cols=COLS):
    out = []
    for c in cols:
        out += list(c)
    return out

def clone(i, shade=''):
    return IDX[f'clone{i % N_CLONES}{shade}']

def layer(L, k):
    return IDX[f'{L}{max(0, min(RAMP_N - 1, k))}']

if __name__ == '__main__':
    for L in LAYERS:
        ls = [lum(COLS[IDX[f'{L}{k}']]) for k in range(RAMP_N)]
        mono = all(a > b for a, b in zip(ls, ls[1:])) or all(a < b for a, b in zip(ls, ls[1:]))
        print(L, 'monotone' if mono else 'NOT MONOTONE', [round(x, 3) for x in ls])
    print(len(set(COLS)), 'distinct colours of 256')
