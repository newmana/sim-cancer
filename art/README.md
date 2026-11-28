# SimCancer: graphics pack 0.2

Pixel art for the game described in the design document. Version 0.2 (29 November 2026) follows
the game's change of name from Tape of Cancer to SimCancer, with new lettering on the opening
picture and a new logo, and adds a portrait for each change in the breast rules.
Everything is original, drawn by the scripts in `tools/`, and stored as indexed PNG in one 256-colour palette.
The pack is engine-neutral: PNG sheets with a JSON atlas beside each one.

## What is inside

| Folder | Contents |
| --- | --- |
| `assets/palette/` | Master palette and a colour-blind-safe palette with the same indices, each as PNG lookup, GIMP `.gpl`, `.hex` and named `.json` |
| `assets/font/` | One bitmap font, 6 x 8 cell, 114 glyphs |
| `assets/tiles/` | Structure tiles (117) and cell-group sprites (119) at 16 px and 8 px, plus the 2-pixel whole-map key |
| `assets/layers/` | Nine layer ramps, dither patterns, legend bars |
| `assets/ui/` | Window frames, widgets, markers, clone-tree nodes, the rarity dial, a body figure, 11 cursors |
| `assets/icons/` | 134 icons at 16 px, and the same sheet doubled to 32 px |
| `assets/cards/` | Three tissue cards and nine scenario cards, 160 x 100 |
| `assets/title/` | Opening picture (`splash.png`, 640 x 480), logo, a mock menu screen, app icon at 16, 32 and 64 px |
| `assets/portraits/` | Fifteen portraits, 144 x 144, on one sheet: one for each change in the breast rules and a fallback |
| `assets/samples/` | Sample whole-map renders of the three tissues |
| `assets/preview/` | Labelled sheets and a mock screen for looking at. Not game assets |
| `tools/` | The generator scripts |

`assets/manifest.json` lists every file with its size and frame count.

## Conventions

- **Palette.** Index 0 is transparent in every sprite. Colours are snapped to the 6-bit VGA range.
  Blocks: interface 0-15, greys 16-31, stained-slide tissue 32-63, cell colours 64-87, clones 88-147, layer ramps 148-255.
- **Colour-blind mode.** Swap the palette, not the sprites. Both palettes use the same indices.
  Every layer ramp is monotone in brightness, so it reads without hue.
- **Tile sizes.** 2 px on the whole map, 8 or 16 px in the edit window.
- **Structure tiles.** Lumen, air, epithelium bed, stroma, fat, muscle, basement membrane, vessel (open and closed), lymphatic.
  Membrane, vessel and lymphatic are drawn on a transparent ground: draw a stroma tile first.
  Each has 16 variants named by a neighbour mask: north 1, east 2, south 4, west 8.
  Stroma and fat are 4 x 4 seamless blocks, muscle is 2 x 2: pick the tile by `x mod n`, `y mod n`.
- **Cell groups.** One sprite per type, state and packing count (1 to 4), drawn on a transparent ground.
  Epithelial sprites carry three tint slots (`tint_slots` in `cells_16.json`).
  Remap those three indices to a clone's dark, mid and light entries to show clone identity. Twenty clone colours are provided; reuse them in order after that.
- **Layers.** `layers.json` gives each ramp's index range and the ordered-dither rule used in the legends.
- **Widgets.** `nine` in `widgets.json` gives 9-slice margins as left, top, right, bottom. `tile` marks a repeating fill.
- **Cursors.** `cursors.json` gives each hotspot.
- **Opening picture.** Painted, not placed pixel by pixel: each pixel gets a material (a dark-to-light run of palette colours)
  and a brightness, and ordered dither picks between neighbouring colours. It has no transparent pixels.
- **Font.** Ink is index 2. Recolour by palette remap. Row 7 of each cell holds descenders.
- **Portraits.** Painted like the opening picture, and opaque. Each is an emblem for what a change does:
  ordinary cells are magenta, the lineage that has changed is gold, nuclei are blue, as on the opening picture.
  A change in a rules file names its portrait with `picture`; `generic` is used when it names none.
  `portraits.json` carries a one-line description of each picture.

## What is illustration only

The sample maps, the pictures on the cards, the opening picture, the portraits and the mock screen are drawn from simple geometry to set the look.
They are not output of the simulation and show no biological result. No portrait is a micrograph.

## Not in this pack

- Sound.
- Charts (history graphs, fate chart, clone-tree lines). The game draws these from the palette; node and marker sprites are provided.
- Portraits for colon and lung changes. Those rules files do not exist yet.

## Rebuild

```
pip install pillow numpy
python3 art/tools/build.py
python3 art/tools/pack_game.py
```

The build regenerates every file, checks that each asset uses the master palette, and rewrites the manifest.
Scripts write to `assets/` beside `tools/`. After a rebuild, run `python3 tools/pack_game.py` to refresh the game's asset module.
To add a cell type, state or icon, edit `tools/cells.py` or the `icons_*.py` files and rebuild.
To add a portrait, write a function in `tools/build_portraits.py`, add it to `PORTRAITS`, and rebuild.
