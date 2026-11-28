"""Rebuild every asset: python3 tools/build.py"""
import json, os, shutil, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'assets')

def run():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    for script in ('build_base.py', 'build_tiles.py', 'ui.py', 'build_icons.py', 'build_scenes.py', 'build_splash.py', 'build_portraits.py', 'build_overview.py'):
        subprocess.run([sys.executable, os.path.join(HERE, script)], check=True, cwd=HERE)

def verify_and_manifest():
    sys.path.insert(0, HERE)
    import pal
    master, cb = bytes(pal.flat(pal.COLS)), bytes(pal.flat(pal.COLS_CB))
    files, problems = [], []
    for dirpath, _, names in os.walk(OUT):
        for n in sorted(names):
            p = os.path.join(dirpath, n)
            rel = os.path.relpath(p, OUT).replace(os.sep, '/')
            if rel == 'manifest.json':
                continue
            entry = {'path': rel, 'bytes': os.path.getsize(p)}
            if n.endswith('.png'):
                im = Image.open(p)
                entry['size'] = list(im.size)
                if rel.startswith('preview/'):
                    entry['role'] = 'preview only, not a game asset'
                else:
                    if im.mode != 'P':
                        problems.append(f'{rel}: mode {im.mode}, expected indexed')
                    else:
                        got = bytes(im.getpalette()[:768]).ljust(768, b'\0')
                        want = cb if 'colourblind' in rel else master
                        if got != want:
                            problems.append(f'{rel}: palette differs from master')
                    entry['indexed'] = im.mode == 'P'
                    entry['transparent_index_0'] = 'transparency' in im.info
            elif n.endswith('.json'):
                with open(p) as f:
                    d = json.load(f)
                if 'frames' in d:
                    entry['frames'] = len(d['frames'])
                    img = os.path.join(dirpath, d['image'])
                    w, h = Image.open(img).size
                    for k, fr in d['frames'].items():
                        if fr['x'] + fr['w'] > w or fr['y'] + fr['h'] > h:
                            problems.append(f'{rel}: frame {k} falls outside {d["image"]}')
            files.append(entry)
    groups = {}
    for e in files:
        groups.setdefault(e['path'].split('/')[0], []).append(e)
    manifest = {'name': 'SimCancer graphics', 'version': '0.2', 'screen': [640, 480], 'tile_sizes': [2, 8, 16],
                'palette': 'palette/palette_default.png', 'transparent_index': 0,
                'counts': {g: len(v) for g, v in sorted(groups.items())}, 'files': files}
    with open(os.path.join(OUT, 'manifest.json'), 'w') as f:
        json.dump(manifest, f, indent=1)
    return files, problems

if __name__ == '__main__':
    run()
    files, problems = verify_and_manifest()
    assets = [f for f in files if not f['path'].startswith('preview/')]
    print(len(files), 'files;', len(assets), 'assets;', len(files) - len(assets), 'previews')
    for d in ('tiles', 'icons', 'ui'):
        for f in files:
            if f['path'].startswith(d + '/') and 'frames' in f:
                print('  ', f['path'], f['frames'], 'frames')
    print('problems:', problems if problems else 'none')
    sys.exit(1 if problems else 0)
