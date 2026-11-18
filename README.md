# Tape of Cancer

A tissue-ecosystem sandbox in the spirit of the 1990 planet simulators. You watch, and can
nudge, a slice of tissue in which lineages of cells arise, compete, stall and mostly disappear.
Every run is a tape: its seeds, its settings and a log of what you did. A tape replays exactly,
on any machine, and can be saved, rewound, branched and shared.

**Status: first playable.** One tissue layout (a breast duct branching into a lobule), with a
breast rules file beside the bench ones.

> **Bench rules are a placeholder, not biology.** They are a small neutral rule set that
> exercises the engine: generic lineages competing under an oxygen limit. No rate, change or
> label in them describes real tissue. The breast rules replace them, in the same format.
> The game teaches how mechanisms interact. It is not a risk calculator and predicts nothing
> about any person.

## Play

```
npm install
npm run dev        # then open the address it prints
npm run build      # writes dist/index.html, one self-contained file
```

`dist/index.html` opens straight from disk or from any static host. The game opens on a title
picture; click or press a key to reach the desktop.

| Key | Does |
| --- | --- |
| Space | play or pause |
| `+` `-` | faster, slower |
| U | run until something happens |
| B | back one year |
| R | re-roll the dice that are not held |
| 1 2 3 4 | structure, clones, oxygen, pressure |
| E, M | examine, mutate here |
| arrows | move the edit view |
| S, L, N | save, load, new run |

Click the map to move the edit view, a row of the clone tree to find that lineage, and the
tape's timeline to rewind. Acting after a rewind starts a new branch.

## What is here

| Part | Where | Notes |
| --- | --- | --- |
| Simulation core | `src/core` | Deterministic, no graphics, clock or storage. Integer maths; six seeded dice streams |
| Rules-file format | `src/core/rules.ts`, [docs/rules-format.md](docs/rules-format.md) | Everything specific to a tissue is data |
| Bench rules | `src/rules/bench.ts` | The placeholder rule set |
| Breast rules | `src/rules/breast.ts` | The first tissue rules file |
| Tape | `src/core/sim.ts`, `src/core/codec.ts` | Action log, snapshots, rewind, branch, text code |
| Interface | `src/app` | A 640 x 480 indexed-colour screen drawn in code; runs headless too |
| Graphics pack | `art` | Palette, font, tiles, sprites, icons, the title picture; drawn by scripts. See [art/README.md](art/README.md) |
| Tests | `tests` | Replays are exact; the layout is sound; bookkeeping holds |

## The tape

- A tape holds a format version, the rules id and version, one seed per dice stream
  (layout, mutation, fate, order, immune, host), the starting rarity, and the action log.
- Actions are stamped with the tick they happened on. Three exist so far: set the rarity
  dial, give a group a change, and re-roll chosen dice streams.
- A tape code is that JSON as base64url with a `TOC1.` prefix: a few hundred characters.
  `index.html#t=<code>` opens it directly when you host the page yourself.
- Snapshots are a cache for rewinding and are never saved.

Rules that keep replays exact: all randomness comes from the seeded streams; updates run in
a fixed order; the core uses integers; nothing reads the clock or the frame rate. A reference
tape in `tests/core.test.ts` pins the result. If you change the engine or a rules file in a
way that changes replays, bump the rules version and update the reference hash on purpose.

## Checks

```
npm test                    # 15 tests, about ten seconds
npm run shot                # plays the real interface headless and writes PNG frames to shots/
npm run build && npm run browser   # plays the built page in headless Chrome
npm run bench               # speed of the core
```

Measured on the build machine: about 1,100 simulated days a second in Node and about 1,000 in
Chrome while drawing, against a target of 550 for "a lifetime in under a minute". Node 22 and
Chrome play the reference tape to the same state. Firefox and Safari have not been checked.

## Not yet

- The breast rules file. Until it exists the screen says "placeholder, not biology".
- Immune cells, acidity, nutrients, growth signal, inflammation, vessels that grow or close,
  treatment. Their layers are greyed out in the Layers window.
- What happens after a lineage escapes. The tick is recorded; the report that should show where
  those cells would settle is not built.
- Genes with two-hit logic and the traits panel.
- Ensemble runs and the fate chart, compare, bookmarks in the interface.
- A worker thread for the core, compressed tape codes, saved snapshots.
- Colon and lung.
