// The rules-file format. The engine knows grids, fields, cell groups and lineages.
// Everything specific to a tissue is data in a file of this shape. See docs/rules-format.md.

import { perMillion } from './rng';
import { BARRIER, DIFFERENTIATED, MOD_COUNT, MOD_NAMES, PROGENITOR, STEM } from './world';

/** Rates are chances per tile per tick, in parts per million. One tick is one day. */
export interface CellTypeRules {
  /** Chance that a group divides when it has oxygen and somewhere to put the daughter. */
  divide: number;
  /** Chance that a group at an open surface loses one cell into the lumen. */
  shed: number;
  /** Chance that a group loses one cell for no other reason. */
  turnover: number;
  /** Packing a healthy group returns to (1 to 4). */
  normalPack: number;
}

export interface ChangeRules {
  /** Stable identifier, recorded on tapes. Never reuse one for a different change. */
  id: string;
  /** Shown to the player wherever one line has to say it all: the event log, the clone tree. */
  label: string;
  /** Relative chance of being drawn when a hit lands. */
  weight: number;
  /** Which lineage modifiers this change moves, and by how much. */
  mods: Partial<Record<(typeof MOD_NAMES)[number], number>>;
  // The rest is how the change presents itself where the player chooses one. All of it is
  // optional and none of it reaches the engine, so editing it never changes a replay.
  /** A short name for lists, such as 'TP53 lost'. Without one the label is used. */
  name?: string;
  /** Two or three words for the family the change belongs to, shown beside its name. */
  group?: string;
  /** A few sentences: what the change is, and what it does in this rules file. */
  about?: string;
  /** Name of a portrait in the art pack (art/assets/portraits). */
  picture?: string;
  /** Name of a 16-pixel icon in the art pack (art/assets/icons). */
  icon?: string;
}

/** Longest `name`, `group` and `about` the interface has room for, in characters. */
export const CHANGE_TEXT_LIMITS = { name: 30, group: 14, about: 300 } as const;

export interface Rules {
  /** Name and version, stamped on every tape so old tapes replay under the rules they were made with. */
  id: string;
  version: number;
  tissue: string;
  /** Marks a rule set that stands in for real biology. The interface says so on screen. */
  placeholder: boolean;
  layout: { generator: 'breast-duct-lobule' };
  cells: { stem: CellTypeRules; progenitor: CellTypeRules; differentiated: CellTypeRules; barrier: CellTypeRules };
  oxygen: {
    /** Relaxation sweeps per tick. */
    sweeps: number;
    /** Each sweep a tile keeps (1 - 1/2^decayShift) of what reaches it. Sets how far oxygen travels. */
    decayShift: number;
    /** Field units a group consumes per cell of packing per sweep. Vessels supply 4096. */
    usePerCell: number;
    /** Below this a group cannot divide. */
    hypoxia: number;
    /** Below this a group dies, at `anoxiaDeath` per tick. */
    anoxia: number;
    anoxiaDeath: number;
  };
  /** Chance per tick that a tile of debris is cleared. */
  debrisClear: number;
  /**
   * Odds, in parts per million, that a group wins a contest for a neighbouring tile held by
   * another lineage at the same packing. 500000 is an even contest, which is drift: ground
   * changes hands both ways and no lineage gains on average. The `replace` modifier shifts it.
   */
  replaceBase: number;
  hits: {
    /** Chance per division that the daughter group opens a new lineage, before the rarity dial. */
    perDivision: number;
    /** Multiplier for each position of the rarity dial, lifelike first. Applied to hits and to nothing else. */
    rarity: number[];
  };
  changes: ChangeRules[];
  /** A lineage reaching any of these sizes, in tiles, counts as something happening. */
  milestones: number[];
}

/** Rules turned into the integer thresholds the tick uses. */
export interface CompiledRules {
  src: Rules;
  divide: Uint32Array; // by cell type, parts per million
  shed: Uint32Array;
  turnover: Uint32Array; // threshold
  normalPack: Uint8Array;
  sweeps: number;
  decayShift: number;
  usePerCell: number;
  hypoxia: number;
  anoxia: number;
  anoxiaDeath: number; // threshold
  debrisClear: number; // threshold
  replaceBase: number; // parts per million; the `replace` modifier is added before the draw
  hit: Uint32Array; // threshold by rarity position
  changeWeights: Int32Array;
  changeTotal: number;
  changeMods: Int32Array; // changes x MOD_COUNT
  milestones: number[];
}

export function compileRules(r: Rules): CompiledRules {
  const problems = validateRules(r);
  if (problems.length) throw new Error('Rules file is not valid:\n- ' + problems.join('\n- '));
  const divide = new Uint32Array(8);
  const shed = new Uint32Array(8);
  const turnover = new Uint32Array(8);
  const normalPack = new Uint8Array(8);
  const put = (t: number, c: CellTypeRules): void => {
    divide[t] = c.divide;
    shed[t] = c.shed;
    turnover[t] = perMillion(c.turnover);
    normalPack[t] = c.normalPack;
  };
  put(STEM, r.cells.stem);
  put(PROGENITOR, r.cells.progenitor);
  put(DIFFERENTIATED, r.cells.differentiated);
  put(BARRIER, r.cells.barrier);
  const changeMods = new Int32Array(r.changes.length * MOD_COUNT);
  r.changes.forEach((c, i) => {
    MOD_NAMES.forEach((name, m) => {
      changeMods[i * MOD_COUNT + m] = c.mods[name] ?? 0;
    });
  });
  const changeWeights = Int32Array.from(r.changes.map((c) => c.weight));
  return {
    src: r,
    divide,
    shed,
    turnover,
    normalPack,
    sweeps: r.oxygen.sweeps,
    decayShift: r.oxygen.decayShift,
    usePerCell: r.oxygen.usePerCell,
    hypoxia: r.oxygen.hypoxia,
    anoxia: r.oxygen.anoxia,
    anoxiaDeath: perMillion(r.oxygen.anoxiaDeath),
    debrisClear: perMillion(r.debrisClear),
    replaceBase: r.replaceBase,
    hit: Uint32Array.from(r.hits.rarity.map((m) => perMillion(r.hits.perDivision * m))),
    changeWeights,
    changeTotal: changeWeights.reduce((a, b) => a + b, 0),
    changeMods,
    milestones: r.milestones.slice().sort((a, b) => a - b),
  };
}

export function validateRules(r: Rules): string[] {
  const p: string[] = [];
  const int = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v);
  if (!r.id || !int(r.version)) p.push('id and an integer version are required');
  for (const [name, c] of Object.entries(r.cells)) {
    for (const k of ['divide', 'shed', 'turnover'] as const) {
      if (!int(c[k]) || c[k] < 0 || c[k] > 1000000) p.push(`cells.${name}.${k} must be a whole number of parts per million`);
    }
    if (!int(c.normalPack) || c.normalPack < 1 || c.normalPack > 4) p.push(`cells.${name}.normalPack must be 1 to 4`);
  }
  const o = r.oxygen;
  if (!int(o.sweeps) || o.sweeps < 1 || o.sweeps > 8) p.push('oxygen.sweeps must be 1 to 8');
  if (!int(o.decayShift) || o.decayShift < 2 || o.decayShift > 10) p.push('oxygen.decayShift must be 2 to 10');
  if (!int(o.usePerCell) || o.usePerCell < 0) p.push('oxygen.usePerCell must be a whole number');
  if (!int(o.hypoxia) || !int(o.anoxia) || o.anoxia > o.hypoxia) p.push('oxygen.anoxia must not exceed oxygen.hypoxia');
  if (!int(r.replaceBase) || r.replaceBase < 0 || r.replaceBase > 1000000) {
    p.push('replaceBase must be a whole number of parts per million, 0 to 1000000');
  }
  if (!r.hits.rarity.length) p.push('hits.rarity needs at least one dial position');
  if (!r.changes.length) p.push('at least one change is required');
  const seen = new Set<string>();
  for (const c of r.changes) {
    if (seen.has(c.id)) p.push(`change id ${c.id} is used twice`);
    seen.add(c.id);
    if (!int(c.weight) || c.weight < 0) p.push(`change ${c.id}: weight must be a whole number`);
    for (const [k, v] of Object.entries(c.mods)) {
      if (!(MOD_NAMES as readonly string[]).includes(k)) p.push(`change ${c.id}: unknown modifier ${k}`);
      if (!int(v)) p.push(`change ${c.id}: modifier ${k} must be a whole number`);
    }
    for (const k of ['name', 'group', 'about', 'picture', 'icon'] as const) {
      const v = c[k];
      if (v === undefined) continue;
      if (typeof v !== 'string' || !v) p.push(`change ${c.id}: ${k} must be text`);
      else if (k in CHANGE_TEXT_LIMITS && v.length > CHANGE_TEXT_LIMITS[k as keyof typeof CHANGE_TEXT_LIMITS]) {
        p.push(`change ${c.id}: ${k} is longer than ${CHANGE_TEXT_LIMITS[k as keyof typeof CHANGE_TEXT_LIMITS]} characters`);
      }
    }
  }
  if (r.changes.every((c) => c.weight === 0)) p.push('at least one change needs a weight above zero');
  return p;
}
