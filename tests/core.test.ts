import { describe, expect, it } from 'vitest';
import { decodeTape, encodeTape } from '../src/core/codec';
import { compileRules, validateRules } from '../src/core/rules';
import { newTape, Sim } from '../src/core/sim';
import {
  BARRIER, CAUSE_NAMES, CAUSE_OUTCOMPETED, DEBRIS, EPI, FAT, F_BARRIER_BED, LUMEN, N, NONE, STROMA,
  VESSEL, W,
} from '../src/core/world';
import { BENCH_RULES, DEFAULT_RARITY } from '../src/rules/bench';
import { BREAST_RULES } from '../src/rules/breast';
import { CAUSE_ICON, CAUSE_TEXT } from '../src/app/app';

const fresh = (seed: number, rarity = DEFAULT_RARITY) => new Sim(BENCH_RULES, newTape(BENCH_RULES, seed, rarity));
const run = (sim: Sim, ticks: number) => {
  for (let k = 0; k < ticks; k++) sim.step();
  return sim;
};
const firstLining = (sim: Sim) => {
  const w = sim.world;
  for (let i = 0; i < N; i++) if (w.type[i] !== NONE && w.type[i] < BARRIER) return i;
  throw new Error('no lining');
};

describe('determinism', () => {
  it('plays the same tape to the same state', () => {
    expect(run(fresh(42), 250).world.hash()).toBe(run(fresh(42), 250).world.hash());
  });

  it('plays different seeds to different states', () => {
    expect(run(fresh(42), 50).world.hash()).not.toBe(run(fresh(43), 50).world.hash());
  });

  it('draws the same layout from the same layout seed whatever the other seeds are', () => {
    const a = newTape(BENCH_RULES, 5, DEFAULT_RARITY);
    const b = newTape(BENCH_RULES, 5, DEFAULT_RARITY);
    b.seeds[1] ^= 0xabcdef;
    b.seeds[2] ^= 0x123456;
    const wa = new Sim(BENCH_RULES, a).world;
    const wb = new Sim(BENCH_RULES, b).world;
    expect(Buffer.from(wa.struct).equals(Buffer.from(wb.struct))).toBe(true);
  });

  // Reference tape. If this value changes, replays of old tapes change: bump the rules or engine version.
  it('matches the reference tape', () => {
    const sim = run(fresh(12345), 500);
    expect(sim.world.hash().toString(16)).toBe(REFERENCE_HASH);
  });
});

// Re-pinned on purpose, most recently when the myoepithelial layer came alive: barrier cells now
// act, MOD_COUNT grew again and lineages carry an escape tick, all of which the world hash covers.
// Both rules files went to version 3 in the same change.
const REFERENCE_HASH = 'cd276b12';

describe('tape', () => {
  it('rewinds and replays to the identical state', () => {
    const sim = run(fresh(7), 400);
    const at400 = sim.world.hash();
    sim.seek(150);
    expect(sim.world.tick).toBe(150);
    expect(sim.world.hash()).toBe(run(fresh(7), 150).world.hash());
    sim.seek(400);
    expect(sim.world.hash()).toBe(at400);
  });

  it('replays player actions exactly from a shared code', () => {
    const sim = run(fresh(9), 100);
    const i = firstLining(sim);
    sim.act({ t: 0, a: 'hit', x: i % W, y: Math.floor(i / W), c: 'bench-spread' });
    sim.act({ t: 0, a: 'rarity', v: 4 });
    run(sim, 150);
    sim.act({ t: 0, a: 'reseed', m: 0b000110, s: 99 });
    run(sim, 150);
    const copy = new Sim(BENCH_RULES, decodeTape(encodeTape(sim.exportTape())));
    copy.seek(sim.world.tick);
    expect(copy.world.hash()).toBe(sim.world.hash());
    expect(Array.from(copy.world.lineages.byPlayer.subarray(0, copy.world.lineages.count))).toContain(1);
  });

  it('includes an action taken on the very last tick', () => {
    const sim = run(fresh(5), 60);
    const i = firstLining(sim);
    sim.act({ t: 0, a: 'hit', x: i % W, y: Math.floor(i / W), c: 'bench-crowd' });
    const copy = new Sim(BENCH_RULES, decodeTape(encodeTape(sim.exportTape())));
    copy.seek(60);
    expect(copy.world.hash()).toBe(sim.world.hash());
    sim.seek(0);
    sim.seek(60);
    expect(sim.world.hash()).toBe(copy.world.hash());
  });

  it('starts a new branch when the player acts in the past', () => {
    const sim = run(fresh(3), 50);
    const i = firstLining(sim);
    sim.act({ t: 0, a: 'hit', x: i % W, y: Math.floor(i / W), c: 'bench-none' });
    run(sim, 300);
    sim.act({ t: 0, a: 'rarity', v: 0 });
    run(sim, 100);
    expect(sim.tape.log.length).toBe(2);
    sim.seek(200);
    sim.act({ t: 0, a: 'rarity', v: 2 });
    expect(sim.tape.log.map((a) => a.t)).toEqual([50, 200]);
    expect(sim.end).toBe(200);
    // the branch replays exactly too
    run(sim, 120);
    const copy = new Sim(BENCH_RULES, decodeTape(encodeTape(sim.exportTape())));
    copy.seek(320);
    expect(copy.world.hash()).toBe(sim.world.hash());
  });

  it('re-rolling a held-out stream changes the future and nothing before it', () => {
    const a = run(fresh(11), 200);
    const b = run(fresh(11), 200);
    b.act({ t: 0, a: 'reseed', m: 0b000100, s: 1 });
    expect(Buffer.from(b.world.struct).equals(Buffer.from(a.world.struct))).toBe(true);
    run(a, 200);
    run(b, 200);
    expect(b.world.hash()).not.toBe(a.world.hash());
  });

  it('refuses codes that are not tapes', () => {
    expect(() => decodeTape('hello')).toThrow(/not a tape code/);
    expect(() => decodeTape('TOC1.!!!')).toThrow();
    expect(() => decodeTape('TOC1.' + btoa('{"v":2}'))).toThrow(/not a tape this build understands/);
  });

  it('refuses a tape recorded under other rules', () => {
    const t = newTape(BENCH_RULES, 1, 0);
    t.rules = 'breast@3';
    expect(() => new Sim(BENCH_RULES, t)).toThrow(/recorded under rules breast@3/);
  });
});

describe('layout and bench rules', () => {
  it('gives every lined tile enough oxygen to divide, on any seed', () => {
    const R = compileRules(BENCH_RULES);
    for (let seed = 1; seed <= 12; seed++) {
      const w = fresh(seed).world;
      let lined = 0;
      let vessels = 0;
      let lumen = 0;
      let lowest = 1 << 20;
      for (let i = 0; i < N; i++) {
        if (w.struct[i] === VESSEL) vessels++;
        if (w.struct[i] === LUMEN) lumen++;
        if (w.struct[i] === EPI && w.type[i] !== NONE) {
          lined++;
          if (w.oxygen[i] < lowest) lowest = w.oxygen[i];
        }
      }
      expect(lowest, `seed ${seed}`).toBeGreaterThanOrEqual(R.hypoxia);
      expect(lined).toBeGreaterThan(3000);
      expect(vessels).toBeGreaterThan(500);
      expect(lumen).toBeGreaterThan(500);
    }
  });

  it('keeps healthy tissue alive when no hits land', () => {
    const quiet = structuredClone(BENCH_RULES);
    quiet.hits.perDivision = 0;
    const sim = new Sim(quiet, newTape(quiet, 21, DEFAULT_RARITY));
    const before = sim.world.lineages.tiles[0];
    run(sim, 900);
    const w = sim.world;
    let debris = 0;
    for (let i = 0; i < N; i++) if (w.type[i] === DEBRIS) debris++;
    expect(debris).toBe(0);
    expect(w.lineages.count).toBe(1);
    expect(w.lineages.tiles[0]).toBeGreaterThan(before * 0.85);
  });

  it('loses most new lineages, and names the cause', () => {
    const sim = run(fresh(1, 4), 2500);
    const w = sim.world;
    expect(w.lineages.count).toBeGreaterThan(10);
    expect(w.extinct.length).toBeGreaterThan(0);
    for (const e of w.extinct) expect(e.cause).toBeGreaterThan(0);
    // bookkeeping: tiles per lineage always match the map
    const tally = new Int32Array(w.lineages.count);
    for (let i = 0; i < N; i++) if (w.type[i] !== NONE && w.type[i] <= BARRIER) tally[w.lin[i]]++;
    expect(Array.from(w.lineages.tiles.subarray(0, w.lineages.count))).toEqual(Array.from(tally));
  });

  it('rejects a rules file with mistakes, saying what is wrong', () => {
    const bad = structuredClone(BENCH_RULES);
    bad.cells.progenitor.normalPack = 9;
    bad.changes[1].mods = { speed: 3 } as never;
    bad.changes.push({ ...bad.changes[0] });
    bad.replaceBase = 2000000;
    const problems = validateRules(bad);
    expect(problems.join('\n')).toMatch(/normalPack must be 1 to 4/);
    expect(problems.join('\n')).toMatch(/unknown modifier speed/);
    expect(problems.join('\n')).toMatch(/used twice/);
    expect(problems.join('\n')).toMatch(/replaceBase must be a whole number/);
    expect(() => compileRules(bad)).toThrow(/not valid/);
  });
});

describe('biased drift', () => {
  // One clone, planted on the same tile of the same world, with and without the ability to win
  // contests for a neighbour's tile. Everything else is held: same seed, same change, no other
  // hits. The only difference is `replace`.
  const planted = (replace: number, ticks: number) => {
    const r = structuredClone(BENCH_RULES);
    r.hits.perDivision = 0;
    r.changes = r.changes.map((c) => (c.id === 'bench-none' ? { ...c, mods: { replace } } : c));
    const sim = new Sim(r, newTape(r, 77, DEFAULT_RARITY));
    run(sim, 200);
    const i = firstLining(sim);
    sim.act({ t: 0, a: 'hit', x: i % W, y: Math.floor(i / W), c: 'bench-none' });
    const id = sim.world.lineages.count - 1;
    run(sim, ticks);
    const L = sim.world.lineages;
    return { peak: L.peak[id], died: L.died[id] >= 0, cause: L.cause[id] };
  };

  it('lets a clone that wins contests take ground a neutral one cannot', () => {
    const neutral = planted(0, 800);
    const winner = planted(450000, 800);
    expect(winner.peak).toBeGreaterThan(neutral.peak);
  });

  it('names outcompeted in the extinction log when a clone loses its ground', () => {
    // The mirror of the test above: a clone the ordinary tissue beats at every contest is taken
    // apart tile by tile, and the log has to say what killed it rather than blaming shedding.
    const loser = planted(-450000, 800);
    expect(loser.died).toBe(true);
    expect(loser.cause).toBe(CAUSE_OUTCOMPETED);
  });

  it('moves no ground on average when the contest is even', () => {
    // Drift, not selection: an even contest is still a contest, so a lone clone is usually lost
    // rather than slowly growing. Checked over several plantings so one lucky run cannot pass it.
    const plants = 5;
    let lost = 0;
    for (let k = 0; k < plants; k++) {
      const r = structuredClone(BENCH_RULES);
      r.hits.perDivision = 0;
      r.changes = r.changes.map((c) => (c.id === 'bench-none' ? { ...c, mods: {} } : c));
      const sim = new Sim(r, newTape(r, 90 + k, DEFAULT_RARITY));
      run(sim, 200);
      const i = firstLining(sim);
      sim.act({ t: 0, a: 'hit', x: i % W, y: Math.floor(i / W), c: 'bench-none' });
      const id = sim.world.lineages.count - 1;
      run(sim, 600);
      if (sim.world.lineages.tiles[id] <= 2) lost++;
    }
    expect(lost).toBeGreaterThanOrEqual(plants - 1);
  });
});

describe('the myoepithelial layer and getting out of the duct', () => {
  // The breast rules, because these are the rates the layer and the proteases were tuned against.
  const quiet = () => {
    const r = structuredClone(BREAST_RULES);
    r.hits.perDivision = 0;
    return r;
  };
  const emptyBed = (sim: Sim) => {
    const w = sim.world;
    let n = 0;
    for (let i = 0; i < N; i++) if ((w.flags[i] & F_BARRIER_BED) !== 0 && w.type[i] === NONE) n++;
    return n;
  };

  it('closes a breach in its own bed', () => {
    const r = quiet();
    const sim = new Sim(r, newTape(r, 4, DEFAULT_RARITY));
    const w = sim.world;
    // Punch scattered holes, so every one of them still has a neighbour to close it, and let
    // the layer put itself back without anything else happening on the map.
    let punched = 0;
    let seen = 0;
    for (let i = 0; i < N && punched < 60; i++) {
      if (w.type[i] !== BARRIER) continue;
      seen++;
      if (seen % 17 !== 0) continue;
      w.type[i] = NONE;
      w.pack[i] = 0;
      w.lineages.tiles[w.lin[i]]--;
      w.lin[i] = 0;
      punched++;
    }
    expect(emptyBed(sim)).toBe(punched);
    run(sim, 1200);
    expect(emptyBed(sim)).toBeLessThan(punched / 2);
  });

  // One clone, four ways, planted on the same tile of the same world next to the layer.
  // Only its changes differ.
  const GROWS = ['breast-anoikis', 'breast-tp53', 'breast-erbb2'];
  const breakout = (extra: string[], ticks: number) => {
    const r = quiet();
    const sim = new Sim(r, newTape(r, 31, DEFAULT_RARITY));
    run(sim, 200);
    const w = sim.world;
    let site = -1;
    for (let i = W * 20; i < N - W * 20 && site < 0; i++) {
      if (w.struct[i] !== EPI || w.type[i] === NONE || w.type[i] >= BARRIER) continue;
      const near = [i - W, i + W, i - 1, i + 1, i - 2 * W, i + 2 * W, i - 2, i + 2];
      if (near.some((j) => j >= 0 && j < N && (w.flags[j] & F_BARRIER_BED) !== 0)) site = i;
    }
    for (const c of [...GROWS, ...extra]) {
      sim.act({ t: 0, a: 'hit', x: site % W, y: Math.floor(site / W), c });
    }
    const id = sim.world.lineages.count - 1;
    run(sim, ticks);
    let outside = 0;
    for (let i = 0; i < N; i++) {
      if (w.lin[i] === id && (w.struct[i] === STROMA || w.struct[i] === FAT)) outside++;
    }
    return { outside, escaped: sim.world.lineages.escaped[id], holes: emptyBed(sim), tiles: sim.world.lineages.tiles[id] };
  };

  it('lets proteases open the layer without that being enough to get out', () => {
    const plain = breakout([], 1500);
    const protease = breakout(['breast-protease'], 1500);
    expect(protease.tiles).toBeGreaterThan(0);
    expect(protease.holes).toBeGreaterThan(plain.holes); // the layer is being broken
    expect(protease.outside).toBe(0); // and the cells still cannot live out there
    expect(protease.escaped).toBe(-1);
  });

  it('keeps a clone in the duct when it could live outside but cannot open the layer', () => {
    const r = breakout(['breast-invasive'], 1500);
    expect(r.tiles).toBeGreaterThan(0);
    expect(r.outside).toBe(0);
    expect(r.escaped).toBe(-1);
  });

  it('lets a clone that can do both get out, and records when', () => {
    const r = breakout(['breast-protease', 'breast-invasive'], 1500);
    expect(r.outside).toBeGreaterThan(0);
    expect(r.escaped).toBeGreaterThan(0);
  });
});

describe('the interface knows every cause', () => {
  it('has an icon and a label for each one', () => {
    // The extinction log draws by cause, and a missing icon throws on the first lineage lost
    // to it. Adding a cause without telling the interface is otherwise easy to miss.
    expect(CAUSE_ICON.length).toBe(CAUSE_NAMES.length);
    expect(CAUSE_TEXT.length).toBe(CAUSE_NAMES.length);
    for (let c = 1; c < CAUSE_NAMES.length; c++) {
      expect(CAUSE_ICON[c], `icon for ${CAUSE_NAMES[c]}`).toBeTruthy();
      expect(CAUSE_TEXT[c], `label for ${CAUSE_NAMES[c]}`).toBeTruthy();
    }
  });
});
