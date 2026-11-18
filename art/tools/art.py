"""Shared colour key and parser for hand-drawn ASCII pixel art."""
from pal import P
from px import Canvas

KEY = {
    '.': 0, 'k': P('black'), 'w': P('white'), 'a': P('face'), 'h': P('hilite'), 's': P('shadow'), 'd': P('dark'),
    'D': P('desk'), 'u': P('title'), 'v': P('title_hi'), 'y': P('select'), 'r': P('alert'), 'g': P('ok'),
    'b': P('info'), 'c': P('paper'),
    'p': P('eos4'), 'P': P('eos6'), 'q': P('eos2'), 'n': P('hem5'), 'N': P('hem3'),
    'm': P('bm'), 'M': P('bm_dk'), 'x': P('blood1'), 'X': P('blood3'), 'e': P('blood0'),
    'o': P('mac'), 'O': P('mac_d'), 'l': P('mac_l'),
    't': P('nk'), 'T': P('nk_d'), 'j': P('nk_l'),
    'C': P('cd8'), 'B': P('cd8_d'), 'i': P('cd8_l'),
    'F': P('dc'), 'G': P('dc_d'), 'f': P('dc_l'),
    'z': P('neu'), 'Y': P('neu_d'), 'Z': P('neu_l'),
    'V': P('treg'), 'U': P('treg_d'), 'W': P('treg_l'),
    'L': P('lymph1'), 'A': P('air1'), 'E': P('nec0'), 'H': P('fat1'), 'S': P('grey9'), 'K': P('grey3'),
}


def parse(raw, w=16, h=16):
    """'@name' starts a picture; rows may be short (padded with '.') and may stop early."""
    out, name, rows = {}, None, []

    def flush():
        if name is None:
            return
        while rows and rows[-1] == '':
            rows.pop()
        if len(rows) > h:
            raise ValueError(f'{name}: {len(rows)} rows, limit {h}')
        c = Canvas(w, h)
        for y, r in enumerate(rows):
            if len(r) > w:
                raise ValueError(f'{name}: row {y} is {len(r)} wide, limit {w}: {r!r}')
            for x, ch in enumerate(r):
                if ch not in KEY:
                    raise ValueError(f'{name}: unknown key {ch!r} in row {y}')
                c.d[y * w + x] = KEY[ch]
        if name in out:
            raise ValueError(f'duplicate picture {name}')
        out[name] = c
    for line in raw.split('\n'):
        line = line.rstrip()
        if line.startswith('@'):
            flush()
            name, rows = line[1:].strip(), []
        elif name is not None and (line or rows):
            rows.append(line)
    flush()
    # drop trailing empty rows that only came from blank separator lines
    return out
