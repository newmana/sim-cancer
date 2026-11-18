// The world: a grid of tiles, the groups of cells standing on them, the fields over them,
// the lineage table and the dice. Everything that a replay must reproduce lives here.

import { newDice } from './rng';

export const W = 256;
export const H = 160;
export const N = W * H;

// ---- structure of a tile (fixed by the layout; changes only through rules)
export const LUMEN = 0;
export const EPI = 1;
export const MEMBRANE = 2;
export const STROMA = 3;
export const VESSEL = 4;
export const LYMPH = 5;
export const FAT = 6;
export const MUSCLE = 7;
export const AIR = 8;
export const STRUCT_NAMES = [
  'lumen', 'epithelium', 'basement membrane', 'stroma', 'vessel', 'lymphatic', 'fat', 'muscle', 'air',
] as const;

// ---- occupant types. Names match the sprite atlas.
export const NONE = 0;
export const STEM = 1;
export const PROGENITOR = 2;
export const DIFFERENTIATED = 3;
export const BARRIER = 4;
export const FIBROBLAST = 5;
export const ENDOTHELIAL = 6;
export const FAT_CELL = 7;
export const MUSCLE_CELL = 8;
export const CD8 = 9;
export const NK = 10;
export const MACROPHAGE_INFLAMMATORY = 11;
export const MACROPHAGE_REPAIR = 12;
export const TREG = 13;
export const DENDRITIC = 14;
export const NEUTROPHIL = 15;
export const DEBRIS = 16;
export const TYPE_NAMES = [
  '', 'stem', 'progenitor', 'differentiated', 'barrier', 'fibroblast', 'endothelial', 'fat_cell', 'muscle_cell',
  'cd8', 'nk', 'macrophage_inflammatory', 'macrophage_repair', 'treg', 'dendritic', 'neutrophil', 'debris',
] as const;
export const TYPE_LABELS = [
  '', 'stem cells', 'progenitor cells', 'differentiated cells', 'barrier cells', 'fibroblast', 'vessel cell',
  'fat cell', 'muscle cell', 'CD8 T cell', 'NK cell', 'macrophage', 'macrophage', 'regulatory T cell',
  'dendritic cell', 'neutrophil', 'debris',
] as const;

// ---- states
export const RESTING = 0;
export const DIVIDING = 1;
export const SENESCENT = 2;
export const MIGRATING = 3;
export const DYING = 4;
export const STATE_NAMES = ['resting', 'dividing', 'senescent', 'migrating', 'dying'] as const;

// ---- tile flags
export const F_CLOSED = 1; // vessel squeezed shut
export const F_MUSCLE_DOWN = 2; // muscle fibres run down the page
export const F_BARRIER_BED = 4; // a tile where myoepithelial cells belong, and return to

// ---- why a group, and finally a lineage, was lost
export const CAUSE_NONE = 0;
export const CAUSE_SHED = 1;
export const CAUSE_TURNOVER = 2;
export const CAUSE_OXYGEN = 3;
export const CAUSE_REPLACED = 4; // every group now belongs to a descendant lineage
export const CAUSE_CROWDED = 5; // pushed out by a fuller neighbour of another lineage
export const CAUSE_OUTCOMPETED = 6; // lost a contest for its tile with a neighbouring lineage
export const CAUSE_DISSOLVED = 7; // a barrier cell broken down by a lineage next to it
export const CAUSE_NAMES = [
  '', 'shed', 'turnover', 'oxygen', 'replaced', 'crowded out', 'outcompeted', 'dissolved',
] as const;

// ---- lineage modifiers: the numeric hooks a rules file can move
export const MOD_DIVIDE = 0; // adds to the chance of dividing, in parts per million per tick
export const MOD_CROWD = 1; // extra packing allowed above the cell type's normal
export const MOD_SPREAD = 2; // above zero: daughters may settle on open lumen
export const MOD_LOW_OXYGEN = 3; // lowers both oxygen thresholds, in field units
export const MOD_SHED = 4; // subtracts from the chance of shedding, in parts per million per tick
export const MOD_REPLACE = 5; // adds to the odds of winning a contest for a neighbour's tile, in ppm
export const MOD_DISSOLVE = 6; // chance per tick of breaking down an adjoining barrier cell or membrane
export const MOD_INVADE = 7; // above zero: daughters may settle beyond a dissolved membrane
export const MOD_COUNT = 8;
export const MOD_NAMES = [
  'divide', 'crowd', 'spread', 'lowOxygen', 'shed', 'replace', 'dissolve', 'invade',
] as const;

export const OXYGEN_MAX = 4096;

export class Lineages {
  cap = 256;
  count = 1; // lineage 0 is the normal tissue and always exists
  parent = new Uint16Array(this.cap);
  born = new Int32Array(this.cap);
  died = new Int32Array(this.cap).fill(-1);
  cause = new Uint8Array(this.cap);
  lastLoss = new Uint8Array(this.cap);
  change = new Int16Array(this.cap).fill(-1); // index into rules.changes; -1 for the normal tissue
  byPlayer = new Uint8Array(this.cap);
  tiles = new Int32Array(this.cap);
  peak = new Int32Array(this.cap);
  /** Tick a lineage first reached a vessel or a lymphatic, or -1. */
  escaped = new Int32Array(this.cap).fill(-1);
  mods = new Int32Array(this.cap * MOD_COUNT);

  private grow(): void {
    const cap = this.cap * 2;
    const g = <T extends Uint16Array | Int32Array | Uint8Array | Int16Array>(a: T, n: number, fill = 0): T => {
      const b = new (a.constructor as new (n: number) => T)(n);
      if (fill) b.fill(fill);
      b.set(a);
      return b;
    };
    this.parent = g(this.parent, cap);
    this.born = g(this.born, cap);
    this.died = g(this.died, cap, -1);
    this.cause = g(this.cause, cap);
    this.lastLoss = g(this.lastLoss, cap);
    this.change = g(this.change, cap, -1);
    this.byPlayer = g(this.byPlayer, cap);
    this.tiles = g(this.tiles, cap);
    this.peak = g(this.peak, cap);
    this.escaped = g(this.escaped, cap, -1);
    this.mods = g(this.mods, cap * MOD_COUNT);
    this.cap = cap;
  }

  /** Opens a lineage as a child of `parent`. Returns 0 when the table is full. */
  open(parent: number, tick: number, change: number, delta: ArrayLike<number>, byPlayer: boolean): number {
    if (this.count >= 65535) return 0;
    if (this.count >= this.cap) this.grow();
    const id = this.count++;
    this.parent[id] = parent;
    this.born[id] = tick;
    this.died[id] = -1;
    this.cause[id] = 0;
    this.lastLoss[id] = 0;
    this.change[id] = change;
    this.byPlayer[id] = byPlayer ? 1 : 0;
    this.tiles[id] = 0;
    this.peak[id] = 0;
    this.escaped[id] = -1;
    for (let m = 0; m < MOD_COUNT; m++) {
      this.mods[id * MOD_COUNT + m] = this.mods[parent * MOD_COUNT + m] + (delta[m] | 0);
    }
    return id;
  }

  clone(): Lineages {
    const c = new Lineages();
    c.cap = this.cap;
    c.count = this.count;
    c.parent = this.parent.slice();
    c.born = this.born.slice();
    c.died = this.died.slice();
    c.cause = this.cause.slice();
    c.lastLoss = this.lastLoss.slice();
    c.change = this.change.slice();
    c.byPlayer = this.byPlayer.slice();
    c.tiles = this.tiles.slice();
    c.peak = this.peak.slice();
    c.escaped = this.escaped.slice();
    c.mods = this.mods.slice();
    return c;
  }
}

export interface Extinction {
  lineage: number;
  tick: number;
  peak: number;
  cause: number;
}

export class World {
  tick = 0;
  rarity = 0;
  struct = new Uint8Array(N);
  type = new Uint8Array(N);
  state = new Uint8Array(N);
  pack = new Uint8Array(N);
  lin = new Uint16Array(N);
  flags = new Uint8Array(N);
  oxygen = new Uint16Array(N);
  dice = newDice();
  lineages = new Lineages();
  extinct: Extinction[] = [];
  /** Lineages opened, closed or escaped during the latest step. Derived, for the interface; not part of the state. */
  born: number[] = [];
  closed: number[] = [];
  escapes: number[] = [];

  clone(): World {
    const c = new World();
    c.tick = this.tick;
    c.rarity = this.rarity;
    c.struct = this.struct.slice();
    c.type = this.type.slice();
    c.state = this.state.slice();
    c.pack = this.pack.slice();
    c.lin = this.lin.slice();
    c.flags = this.flags.slice();
    c.oxygen = this.oxygen.slice();
    c.dice = this.dice.slice();
    c.lineages = this.lineages.clone();
    c.extinct = this.extinct.slice();
    return c;
  }

  /** FNV-1a over everything a replay must reproduce. Two runs agree exactly when their hashes agree. */
  hash(): number {
    let h = 0x811c9dc5;
    const eat = (a: ArrayLike<number>, n: number, bytes: number): void => {
      for (let i = 0; i < n; i++) {
        let v = a[i];
        for (let b = 0; b < bytes; b++) {
          h = Math.imul(h ^ (v & 0xff), 0x01000193);
          v >>>= 8;
        }
      }
    };
    eat([this.tick, this.rarity, this.lineages.count, this.extinct.length], 4, 4);
    eat(this.struct, N, 1);
    eat(this.type, N, 1);
    eat(this.state, N, 1);
    eat(this.pack, N, 1);
    eat(this.lin, N, 2);
    eat(this.flags, N, 1);
    eat(this.oxygen, N, 2);
    eat(this.dice, this.dice.length, 4);
    const L = this.lineages;
    eat(L.parent, L.count, 2);
    eat(L.born, L.count, 4);
    eat(L.died, L.count, 4);
    eat(L.cause, L.count, 1);
    eat(L.change, L.count, 2);
    eat(L.tiles, L.count, 4);
    eat(L.peak, L.count, 4);
    eat(L.escaped, L.count, 4);
    eat(L.mods, L.count * MOD_COUNT, 4);
    return h >>> 0;
  }
}

export function isEpithelial(type: number): boolean {
  return type >= STEM && type <= BARRIER;
}
