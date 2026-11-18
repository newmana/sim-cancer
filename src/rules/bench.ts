// Bench rules: a small neutral rule set that exercises every part of the engine.
//
// THIS IS A PLACEHOLDER, NOT BIOLOGY. The numbers are chosen so that something visible
// happens within a minute of play: lineages appear, most are lost, a few spread, and a
// crowded lumen runs short of oxygen. None of the rates, changes or labels describes
// breast tissue. The breast rules file replaces this one, in the same format.

import type { Rules } from '../core/rules';

export const BENCH_RULES: Rules = {
  id: 'bench',
  version: 3,
  tissue: 'breast',
  placeholder: true,
  layout: { generator: 'breast-duct-lobule' },
  cells: {
    stem: { divide: 20000, shed: 0, turnover: 300, normalPack: 2 },
    progenitor: { divide: 25000, shed: 6500, turnover: 600, normalPack: 2 },
    differentiated: { divide: 8000, shed: 6500, turnover: 600, normalPack: 2 },
    barrier: { divide: 9000, shed: 0, turnover: 150, normalPack: 2 },
  },
  oxygen: { sweeps: 2, decayShift: 7, usePerCell: 10, hypoxia: 280, anoxia: 200, anoxiaDeath: 100000 },
  debrisClear: 1500,
  replaceBase: 500000,
  hits: { perDivision: 400, rarity: [0.02, 0.1, 0.3, 1, 3] },
  changes: [
    { id: 'bench-none', label: 'no effect', weight: 40, mods: {} },
    { id: 'bench-divide', label: 'divides more often', weight: 14, mods: { divide: 20000 } },
    { id: 'bench-crowd', label: 'tolerates crowding', weight: 12, mods: { crowd: 1 } },
    { id: 'bench-spread', label: 'settles on open space', weight: 12, mods: { spread: 1 } },
    { id: 'bench-lowox', label: 'tolerates low oxygen', weight: 11, mods: { lowOxygen: 110 } },
    { id: 'bench-hold', label: 'sheds less', weight: 11, mods: { shed: 4500 } },
    { id: 'bench-replace', label: 'wins ground from its neighbours', weight: 11, mods: { replace: 200000 } },
    { id: 'bench-dissolve', label: 'breaks down the barrier beside it', weight: 8, mods: { dissolve: 9000 } },
    { id: 'bench-invade', label: 'settles beyond a broken barrier', weight: 6, mods: { invade: 1 } },
  ],
  milestones: [25, 150, 600, 2000],
};

export const RARITY_LABELS = ['lifelike', 'rare', 'uncommon', 'compressed', 'frequent'];
export const DEFAULT_RARITY = 3;
