"""Icon sheet (16 x 16), atlas, and a labelled preview."""
import importlib, json, os
import art
from pal import P
from px import Canvas, Sheet, OUT, preview

PARTS = ['icons_a', 'icons_b', 'icons_c']

def load():
    icons = {}
    for p in PARTS:
        try:
            mod = importlib.import_module(p)
        except ModuleNotFoundError:
            continue
        got = art.parse(mod.RAW)
        dup = set(got) & set(icons)
        assert not dup, dup
        icons.update(got)
    return icons

def build():
    icons = load()
    sh = Sheet(16, 16, 16)
    for name, cv in icons.items():
        sh.add(name, cv, group=name.split('_')[0])
    sh.save('icons/icons_16.png')
    # 2x sheet for toolbars on large displays (pure pixel doubling)
    sh2 = Sheet(32, 32, 16)
    for name, cv in icons.items():
        sh2.add(name, cv.scale(2), group=name.split('_')[0])
    sh2.save('icons/icons_32.png')
    return icons

def contact(icons, names=None, cols=4, title='Icons'):
    names = names or list(icons)
    cw, rh = 190, 40
    rows = (len(names) + cols - 1) // cols
    c = Canvas(cols * cw + 8, rows * rh + 20, P('grey3'))
    c.text(4, 4, title, P('white'))
    for i, n in enumerate(names):
        x, y = 4 + (i % cols) * cw, 18 + (i // cols) * rh
        c.bevel(x, y, 36, 36)
        c.blit(icons[n].scale(2), x + 2, y + 2)
        c.text(x + 42, y + 14, n, P('grey13'))
    return c

if __name__ == '__main__':
    icons = build()
    groups = {}
    for n in icons:
        groups.setdefault(n.split('_')[0], []).append(n)
    print(len(icons), 'icons;', {g: len(v) for g, v in groups.items()})
    names = list(icons)
    per = 64
    for k in range(0, len(names), per):
        preview(contact(icons, names[k:k + per], title=f'Icons {k + 1}-{min(len(names), k + per)} of {len(names)} (shown 2x on a button face)'),
                f'preview/icons_{k // per + 1}.png', 1)
