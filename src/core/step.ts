// One tick: fields, then every group of cells in a shuffled order, then bookkeeping.
// Integer arithmetic throughout; every random draw comes from a named dice stream.

import type { CompiledRules } from './rules';
import * as rng from './rng';
import * as wd from './world';
import type { World } from './world';

// Bind what the hot loops use to local constants, once. A bundler inlines imports anyway, but
// the test runner reads an imported binding through a property lookup on every use, which makes
// these loops many times slower under test.
const below = rng.below;
const nextU32 = rng.nextU32;
const FATE = rng.FATE;
const MUTATION = rng.MUTATION;
const ORDER = rng.ORDER;
const BARRIER = wd.BARRIER;
const CAUSE_CROWDED = wd.CAUSE_CROWDED;
const CAUSE_DISSOLVED = wd.CAUSE_DISSOLVED;
const CAUSE_OUTCOMPETED = wd.CAUSE_OUTCOMPETED;
const CAUSE_OXYGEN = wd.CAUSE_OXYGEN;
const CAUSE_REPLACED = wd.CAUSE_REPLACED;
const CAUSE_SHED = wd.CAUSE_SHED;
const CAUSE_TURNOVER = wd.CAUSE_TURNOVER;
const DEBRIS = wd.DEBRIS;
const DIVIDING = wd.DIVIDING;
const EPI = wd.EPI;
const F_BARRIER_BED = wd.F_BARRIER_BED;
const F_CLOSED = wd.F_CLOSED;
const FAT = wd.FAT;
const H = wd.H;
const LUMEN = wd.LUMEN;
const LYMPH = wd.LYMPH;
const MEMBRANE = wd.MEMBRANE;
const MOD_COUNT = wd.MOD_COUNT;
const MOD_CROWD = wd.MOD_CROWD;
const MOD_DISSOLVE = wd.MOD_DISSOLVE;
const MOD_DIVIDE = wd.MOD_DIVIDE;
const MOD_INVADE = wd.MOD_INVADE;
const MOD_LOW_OXYGEN = wd.MOD_LOW_OXYGEN;
const MOD_REPLACE = wd.MOD_REPLACE;
const MOD_SHED = wd.MOD_SHED;
const MOD_SPREAD = wd.MOD_SPREAD;
const N = wd.N;
const NONE = wd.NONE;
const OXYGEN_MAX = wd.OXYGEN_MAX;
const PROGENITOR = wd.PROGENITOR;
const RESTING = wd.RESTING;
const STROMA = wd.STROMA;
const VESSEL = wd.VESSEL;
const W = wd.W;

const PPM = 4294.967296;

/** Oxygen spreads from open vessels, fades with distance and is used by cells. */
export function relaxOxygen(w: World, R: CompiledRules, sweeps: number): void {
  const o = w.oxygen;
  const struct = w.struct;
  const flags = w.flags;
  const pack = w.pack;
  const type = w.type;
  const shift = R.decayShift;
  const use = R.usePerCell;
  for (let s = 0; s < sweeps; s++) {
    // alternate the sweep direction so no side of the map is favoured
    const forward = ((w.tick + s) & 1) === 0;
    for (let k = 0; k < N; k++) {
      const i = forward ? k : N - 1 - k;
      if (struct[i] === VESSEL && (flags[i] & F_CLOSED) === 0) {
        o[i] = OXYGEN_MAX;
        continue;
      }
      const x = i % W;
      const up = i >= W ? o[i - W] : o[i];
      const down = i < N - W ? o[i + W] : o[i];
      const left = x > 0 ? o[i - 1] : o[i];
      const right = x < W - 1 ? o[i + 1] : o[i];
      let v = (up + down + left + right) >> 2;
      v -= v >> shift;
      if (type[i] !== NONE && type[i] !== DEBRIS) v -= pack[i] * use;
      o[i] = v > 0 ? v : 0;
    }
  }
}

function removeGroup(w: World, i: number, cause: number, leaveDebris: boolean): void {
  const L = w.lineages;
  const id = w.lin[i];
  L.tiles[id]--;
  L.lastLoss[id] = cause;
  if (leaveDebris) {
    w.type[i] = DEBRIS;
    w.state[i] = RESTING;
  } else {
    w.type[i] = NONE;
    w.state[i] = RESTING;
    w.pack[i] = 0;
  }
  w.lin[i] = 0;
  if (id !== 0 && L.tiles[id] === 0) {
    L.died[id] = w.tick;
    L.cause[id] = cause;
    w.extinct.push({ lineage: id, tick: w.tick, peak: L.peak[id], cause });
    w.closed.push(id);
  }
}

function loseCell(w: World, i: number, cause: number): boolean {
  if (w.pack[i] > 1) {
    w.pack[i]--;
    return false;
  }
  removeGroup(w, i, cause, false);
  return true;
}

function claim(w: World, i: number, id: number): void {
  const L = w.lineages;
  w.lin[i] = id;
  const n = ++L.tiles[id];
  if (n > L.peak[id]) L.peak[id] = n;
}

function pickChange(w: World, R: CompiledRules): number {
  let r = below(w.dice, MUTATION, R.changeTotal);
  for (let c = 0; c < R.changeWeights.length; c++) {
    r -= R.changeWeights[c];
    if (r < 0) return c;
  }
  return R.changeWeights.length - 1;
}

/** Gives the group on a tile a change, opening a new lineage for it. Returns the lineage, or 0. */
export function applyHit(w: World, R: CompiledRules, i: number, change: number, byPlayer: boolean): number {
  const t = w.type[i];
  if (t === NONE || t === DEBRIS || t > BARRIER) return 0;
  if (change < 0 || change >= R.changeWeights.length) return 0;
  const L = w.lineages;
  const from = w.lin[i];
  const id = L.open(from, w.tick, change, R.changeMods.subarray(change * MOD_COUNT, change * MOD_COUNT + MOD_COUNT), byPlayer);
  if (id === 0) return 0;
  L.tiles[from]--;
  if (from !== 0 && L.tiles[from] === 0) {
    L.died[from] = w.tick;
    L.cause[from] = CAUSE_REPLACED; // every group now belongs to a descendant
    w.extinct.push({ lineage: from, tick: w.tick, peak: L.peak[from], cause: CAUSE_REPLACED });
    w.closed.push(from);
  }
  claim(w, i, id);
  w.born.push(id);
  return id;
}

export function step(w: World, R: CompiledRules): void {
  w.tick++;
  w.born.length = 0;
  w.closed.length = 0;
  w.escapes.length = 0;
  relaxOxygen(w, R, R.sweeps);

  const dice = w.dice;
  const type = w.type;
  const state = w.state;
  const pack = w.pack;
  const lin = w.lin;
  const struct = w.struct;
  const oxygen = w.oxygen;
  const mods = w.lineages.mods;
  const escaped = w.lineages.escaped;
  const flags = w.flags;
  const hitThreshold = R.hit[w.rarity < R.hit.length ? w.rarity : R.hit.length - 1];

  // Visit every tile once, in an order that favours no direction: a random start and a stride
  // that shares no factor with the tile count (which is 2^13 x 5).
  let stride = (nextU32(dice, ORDER) % N) | 1;
  if (stride % 5 === 0) stride = (stride + 2) % N;
  let i = below(dice, ORDER, N);

  for (let k = 0; k < N; k++) {
    i += stride;
    if (i >= N) i -= N;
    const t = type[i];
    if (t === NONE) continue;
    if (t === DEBRIS) {
      if (nextU32(dice, FATE) < R.debrisClear) {
        type[i] = NONE;
        pack[i] = 0;
      }
      continue;
    }
    if (t > BARRIER) continue; // other cell types do not act in this build

    const id = lin[i];
    const m = id * MOD_COUNT;
    const ox = oxygen[i];
    const lowOx = mods[m + MOD_LOW_OXYGEN];

    // 1. no oxygen: the group dies where it stands
    if (ox < R.anoxia - lowOx) {
      if (nextU32(dice, FATE) < R.anoxiaDeath) {
        removeGroup(w, i, CAUSE_OXYGEN, true);
        continue;
      }
    }
    if (state[i] === DIVIDING) state[i] = RESTING;

    // Myoepithelial cells keep their own layer up. They turn over slowly and divide back into
    // any stretch of their bed that has been broken, so a breach closes again unless something
    // keeps opening it. They never shed, never contest and never leave the bed.
    if (t === BARRIER) {
      if (nextU32(dice, FATE) < R.turnover[BARRIER]) {
        if (loseCell(w, i, CAUSE_TURNOVER)) continue;
      }
      if (ox < R.hypoxia - lowOx) continue;
      const bdiv = R.divide[BARRIER];
      if (bdiv <= 0 || nextU32(dice, FATE) >= Math.floor(bdiv * PPM)) continue;
      if (pack[i] < R.normalPack[BARRIER] && pack[i] < 4) {
        pack[i]++;
        state[i] = DIVIDING;
        continue;
      }
      const bx = i % W;
      const by = (i - bx) / W;
      const bdir = below(dice, FATE, 4);
      let bj = -1;
      if (bdir === 0 && by > 0) bj = i - W;
      else if (bdir === 1 && bx < W - 1) bj = i + 1;
      else if (bdir === 2 && by < H - 1) bj = i + W;
      else if (bdir === 3 && bx > 0) bj = i - 1;
      if (bj >= 0 && type[bj] === NONE && (flags[bj] & F_BARRIER_BED) !== 0) {
        type[bj] = BARRIER;
        state[bj] = RESTING;
        pack[bj] = 1;
        claim(w, bj, id);
        state[i] = DIVIDING;
      }
      continue;
    }

    // 2. everyday loss
    if (nextU32(dice, FATE) < R.turnover[t]) {
      if (loseCell(w, i, CAUSE_TURNOVER)) continue;
    }

    // 3. shedding from an open surface
    const x = i % W;
    const y = (i - x) / W;
    const open =
      (y > 0 && struct[i - W] === LUMEN && type[i - W] === NONE) ||
      (y < H - 1 && struct[i + W] === LUMEN && type[i + W] === NONE) ||
      (x > 0 && struct[i - 1] === LUMEN && type[i - 1] === NONE) ||
      (x < W - 1 && struct[i + 1] === LUMEN && type[i + 1] === NONE);
    if (open) {
      const shed = R.shed[t] - mods[m + MOD_SHED];
      if (shed > 0 && nextU32(dice, FATE) < Math.floor(shed * PPM)) {
        if (loseCell(w, i, CAUSE_SHED)) continue;
      }
    }

    // 4. breaking out: a lineage that makes proteases wears down the myoepithelial layer beside
    // it and then the basement membrane under that. Neither comes back once the membrane is gone.
    const dissolve = mods[m + MOD_DISSOLVE];
    if (dissolve > 0 && nextU32(dice, FATE) < Math.floor(dissolve * PPM)) {
      const dx = i % W;
      const dy = (i - dx) / W;
      const ddir = below(dice, FATE, 4);
      let dj = -1;
      if (ddir === 0 && dy > 0) dj = i - W;
      else if (ddir === 1 && dx < W - 1) dj = i + 1;
      else if (ddir === 2 && dy < H - 1) dj = i + W;
      else if (ddir === 3 && dx > 0) dj = i - 1;
      if (dj >= 0) {
        if (type[dj] === BARRIER) removeGroup(w, dj, CAUSE_DISSOLVED, false);
        else if (struct[dj] === MEMBRANE) struct[dj] = STROMA;
      }
    }

    // 5. getting out: a lineage standing next to a vessel or a lymphatic has somewhere to go.
    // The map's story ends there; where it would end up is the report's business, not the map's.
    if (mods[m + MOD_INVADE] > 0 && escaped[id] < 0) {
      const ex = i % W;
      const ey = (i - ex) / W;
      const up = ey > 0 ? struct[i - W] : LUMEN;
      const down = ey < H - 1 ? struct[i + W] : LUMEN;
      const left = ex > 0 ? struct[i - 1] : LUMEN;
      const right = ex < W - 1 ? struct[i + 1] : LUMEN;
      if (up === VESSEL || up === LYMPH || down === VESSEL || down === LYMPH ||
          left === VESSEL || left === LYMPH || right === VESSEL || right === LYMPH) {
        escaped[id] = w.tick;
        w.escapes.push(id);
      }
    }

    // 6. division
    if (ox < R.hypoxia - lowOx) continue;
    const div = R.divide[t] + mods[m + MOD_DIVIDE];
    if (div <= 0 || nextU32(dice, FATE) >= Math.floor(div * PPM)) continue;
    const crowd = mods[m + MOD_CROWD];
    let dest = -1;
    let topUp = false;
    if (pack[i] < R.normalPack[t] + crowd && pack[i] < 4) {
      dest = i;
      topUp = true;
    } else {
      // a full group pushes its daughter into a neighbouring tile, chosen at random
      const dir = below(dice, FATE, 4);
      let j = -1;
      if (dir === 0 && y > 0) j = i - W;
      else if (dir === 1 && x < W - 1) j = i + 1;
      else if (dir === 2 && y < H - 1) j = i + W;
      else if (dir === 3 && x > 0) j = i - 1;
      if (j >= 0) {
        const tj = type[j];
        if (tj === NONE) {
          const sj = struct[j];
          const bed = (flags[j] & F_BARRIER_BED) !== 0;
          const invade = mods[m + MOD_INVADE] > 0;
          // The myoepithelial bed is the layer's ground, not open epithelium: ordinary cells
          // leave it to be repaired, and only a lineage that can invade takes it.
          if (sj === EPI && (!bed || invade)) dest = j;
          else if (sj === LUMEN && mods[m + MOD_SPREAD] > 0) dest = j;
          else if (invade && (sj === STROMA || sj === FAT)) dest = j;
        } else if (tj < BARRIER) {
          if (lin[j] === id) {
            // room in a group of its own lineage
            if (pack[j] < R.normalPack[tj] + crowd && pack[j] < 4) {
              dest = j;
              topUp = true;
            }
          } else if (pack[j] < pack[i]) {
            // a thinner group of another lineage is pushed out
            removeGroup(w, j, CAUSE_CROWDED, false);
            dest = j;
          } else if (pack[j] === pack[i]) {
            // An equal neighbour of another lineage: the two contest the tile, and one of them
            // loses a cell. At the base odds the contest is even, so ground changes hands both
            // ways and neither lineage gains: that is drift. `replace` tilts it, which is how a
            // clone wins ground without waiting for a neighbour to die of its own accord.
            //
            // The contest is between the two groups, so the defender's `replace` counts against
            // the challenger's. That matters: a small clone is attacked from every side and only
            // attacks from one, so odds that ignored the defender would leave it losing ground
            // however strong it was. It also makes `replace` mean what Vermeulen (2013) measured,
            // the chance of replacing the neighbour you are up against.
            // The contest is decisive and symmetric: the loser gives up its tile, whichever
            // side that is. Anything softer is biased towards whoever divides more often, and
            // leaves a worn-down group to be finished off by the crowding rule above, which
            // would put the wrong cause in the extinction log.
            let odds = R.replaceBase + mods[m + MOD_REPLACE] - mods[lin[j] * MOD_COUNT + MOD_REPLACE];
            if (odds < 0) odds = 0;
            else if (odds > 1000000) odds = 1000000;
            if (nextU32(dice, FATE) < Math.floor(odds * PPM)) {
              removeGroup(w, j, CAUSE_OUTCOMPETED, false);
              dest = j;
            } else {
              removeGroup(w, i, CAUSE_OUTCOMPETED, false);
              continue; // the dividing group lost the contest and its tile with it
            }
          }
        }
      }
    }
    if (dest < 0) continue;
    state[i] = DIVIDING;
    if (topUp) {
      pack[dest]++;
    } else {
      type[dest] = struct[dest] === LUMEN ? PROGENITOR : t;
      state[dest] = RESTING;
      pack[dest] = 1;
      claim(w, dest, id);
    }
    // 7. rarely, the daughter group carries a new change and opens a lineage of its own
    if (hitThreshold > 0 && nextU32(dice, MUTATION) < hitThreshold) {
      applyHit(w, R, dest, pickChange(w, R), false);
    }
  }
}

/** Counts tiles per lineage from scratch. Used once, after layout. */
export function countLineages(w: World): void {
  const L = w.lineages;
  L.tiles.fill(0);
  for (let i = 0; i < N; i++) {
    const t = w.type[i];
    if (t !== NONE && t !== DEBRIS && t <= BARRIER) L.tiles[w.lin[i]]++;
  }
  for (let id = 0; id < L.count; id++) if (L.tiles[id] > L.peak[id]) L.peak[id] = L.tiles[id];
}
