# Rules-file format

The engine knows grids, fields, groups of cells and lineages. Everything specific to a tissue
lives in a rules file: one TypeScript object of type `Rules` (`src/core/rules.ts`). The engine
checks a rules file when it loads and refuses one with mistakes, saying what is wrong.

This document describes version 1 of the format, which is what the first playable build needs.
It will grow as the engine gains mechanisms. `src/rules/bench.ts` is a complete example.

## Units

- One tick is one day. One tile is 25 µm.
- Rates are chances per tile per tick, in whole parts per million. `25000` is 2.5% a day.
- Oxygen runs from 0 to 4096. Open vessels hold 4096.
- Every number is a whole number. The core does no fractional maths.

## Fields

| Field | Meaning |
| --- | --- |
| `id`, `version` | Stamped on every tape as `id@version`. A tape only replays under the rules it was recorded with |
| `tissue` | Shown in window titles |
| `placeholder` | `true` makes the interface say the rules are not biology. Set it to `false` only for reviewed rules |
| `layout.generator` | Which map generator to run. Only `breast-duct-lobule` exists |
| `cells.stem`, `.progenitor`, `.differentiated`, `.barrier` | Per cell type: `divide`, `shed`, `turnover` rates and `normalPack` (1 to 4). Barrier cells use `divide` to repair their own bed and `turnover` to age out; they never shed |
| `oxygen.sweeps` | Relaxation sweeps per tick |
| `oxygen.decayShift` | Each sweep a tile keeps 1 − 1/2^shift of what reaches it. Larger means oxygen travels further |
| `oxygen.usePerCell` | Units a group consumes per cell of packing per sweep |
| `oxygen.hypoxia` | Below this a group cannot divide |
| `oxygen.anoxia`, `oxygen.anoxiaDeath` | Below this a group dies, at this rate, leaving debris |
| `debrisClear` | Rate at which a tile of debris is cleared |
| `replaceBase` | Odds, in parts per million, that a group wins a contest for a neighbouring tile of another lineage at the same packing. `500000` is an even contest, which is drift |
| `hits.perDivision` | Chance per division that the daughter group opens a new lineage |
| `hits.rarity` | Multiplier for each position of the rarity dial. It scales hits and nothing else |
| `changes` | The list a hit draws from: `id`, `label`, `weight`, `mods`, and how the change presents itself (below) |
| `milestones` | Lineage sizes, in tiles, that count as "something happened" |

## What a change can do

A change moves one or more lineage modifiers. A lineage inherits its parent's modifiers and
adds its own, so changes stack down a family line.

| Modifier | Unit | Effect in the tick |
| --- | --- | --- |
| `divide` | parts per million | Added to the cell type's chance of dividing |
| `crowd` | cells | Extra packing allowed above `normalPack`. A fuller group can push out a thinner neighbour of another lineage |
| `spread` | flag | Above zero, daughters may settle on open lumen |
| `lowOxygen` | oxygen units | Subtracted from both oxygen thresholds |
| `shed` | parts per million | Subtracted from the chance of shedding |
| `replace` | parts per million | Added to the odds of winning a contest for a neighbour's tile, and subtracted when that neighbour is the one being challenged. A clone with `replace` of 280000 takes a tile from ordinary tissue about 78 times in 100 and holds its own about as often |
| `dissolve` | parts per million | Chance per tick of breaking down one adjoining barrier cell, or of turning one adjoining basement membrane tile into stroma. The membrane does not come back |
| `invade` | flag | Above zero, daughters may settle on a cleared barrier bed and on stroma and fat. A lineage that reaches a vessel or a lymphatic has its escape tick recorded |

These eight modifiers are all the engine offers today. A rules file that needs a mechanism the engine
lacks (a signal that gates division, hormones, an immune cell that kills) needs that mechanism
added to the engine first, with its own modifier and tests.

## How a change presents itself

The "Mutate here" panel shows a portrait of the chosen change, a list to choose from, and a
description. A change supplies these itself. All five fields are optional, none of them reaches
the engine, and editing them never changes how a tape replays, so they need no version bump.

| Field | Limit | Used for |
| --- | --- | --- |
| `name` | 30 characters | The change's row in the list, and the heading over its description. Without one, `label` is used |
| `group` | 14 characters | The family the change belongs to, at the right of its row: `growth signal`, `brake lost` |
| `about` | 300 characters | The description: what is established about the gene, then what this file makes of it |
| `picture` | | A portrait from `art/assets/portraits`. Without one, or with a name the pack lacks, `generic` is drawn |
| `icon` | | A 16-pixel icon from `art/assets/icons`, at the left of the row |

`label` is still what the event log and the clone tree show, where one line has to say it all.
The pips under the portrait are worked out from `mods`: one to three for a rate, against the
largest value any change in the file gives that modifier, and a single pip for a flag.

## One tick, as built

1. Oxygen: supply from open vessels, spread, fade and use.
2. Every tile once, from a random start with a stride that shares no factor with the tile
   count, so no direction is favoured. For each group of lining cells: death without oxygen,
   everyday loss, shedding at an open surface, then division.
3. A dividing group fills its own tile first. A full group pushes its daughter into a random
   neighbour: an empty bed, a group of its own lineage with room, or a thinner group of another
   lineage, which is pushed out.
   A neighbour of another lineage at the same packing is contested instead, and the loser of
   the contest gives up a cell, which may be the challenger's own. At `replaceBase` alone the
   contest is even and ground changes hands both ways without either lineage gaining: that is
   drift, and it is why most new lineages are lost even when nothing is wrong with them.
4. Rarely, the daughter group carries a new change and opens a lineage.
5. A lineage that makes proteases wears down the barrier cells beside it, and then the membrane.
6. A lineage that can invade and stands next to a vessel or a lymphatic has escaped; the tick is
   recorded on the lineage and the map's story ends there.
7. A lineage whose last tile goes is closed, with the cause.

Barrier cells keep their own layer up. They age out slowly and divide back into any stretch of
their bed that has been broken, but they never shed, never contest and never leave the bed, so a
breach closes again unless a lineage keeps working on it. Ordinary cells leave the bed alone; only
a lineage that can invade settles there. Getting out of a duct therefore takes two separate
abilities and is a race against repair, not a single step.

Fibroblasts, vessels and lymphatics are drawn but do not act yet.

## Writing the breast rules

1. Copy `src/rules/bench.ts` to `src/rules/breast.ts`. Give it `id: 'breast'`, `version: 1`.
2. Replace the rates, oxygen numbers and changes. Keep `placeholder: true` until someone who
   works on that cancer has reviewed the file.
3. Point `src/main.ts` at the new rules.
4. Run `npm test`. The layout and bookkeeping tests apply to any rules file. Add a reference
   tape for the new rules beside the bench one.
5. For each change that needs a mechanism the engine lacks, open an issue naming the mechanism.

Changing a rules file after tapes exist changes how those tapes replay. Bump `version` when
you do, so old tapes are refused with a clear message and do not replay wrongly.
