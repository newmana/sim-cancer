// The tape and the machine that plays it.
//
// A tape is the starting settings, one seed per dice stream, and a log of everything the
// player did, each entry stamped with the tick it happened on. Playing a tape rebuilds the
// run exactly. Snapshots are only a cache that makes rewinding quick.

import { layoutBreast } from './layout_breast';
import { compileRules, type CompiledRules, type Rules } from './rules';
import { seedStream, STREAM_COUNT } from './rng';
import { applyHit, countLineages, relaxOxygen, step } from './step';
import { N, W, World } from './world';

export type Action =
  | { t: number; a: 'rarity'; v: number }
  | { t: number; a: 'hit'; x: number; y: number; c: string }
  | { t: number; a: 'reseed'; m: number; s: number };

export interface Bookmark {
  t: number;
  name: string;
}

export interface Tape {
  /** Tape format version. */
  v: 1;
  /** Rules id and version this tape was recorded under, such as "bench@1". */
  rules: string;
  tissue: string;
  /** One seed per dice stream, in the order layout, mutation, fate, order, immune, host. */
  seeds: number[];
  /** Rarity dial position at the start. */
  rarity: number;
  log: Action[];
  marks: Bookmark[];
  /** How far the run had played when the tape was saved or shared. */
  end: number;
}

export function newTape(rules: Rules, seed: number, rarity: number): Tape {
  const seeds: number[] = [];
  let z = seed >>> 0;
  for (let s = 0; s < STREAM_COUNT; s++) {
    z = (Math.imul(z ^ (z >>> 15), 0x2c1b3c6d) + 0x9e3779b9 + s) >>> 0;
    seeds.push(z);
  }
  return { v: 1, rules: `${rules.id}@${rules.version}`, tissue: rules.tissue, seeds, rarity, log: [], marks: [], end: 0 };
}

export interface Notable {
  tick: number;
  kind: 'born' | 'lost' | 'milestone';
  lineage: number;
  size: number;
}

const SNAP_LIMIT = 40;

export class Sim {
  readonly rules: CompiledRules;
  tape: Tape;
  world!: World;
  /** Furthest tick this tape has been played to. Rewinding does not lower it; branching does. */
  end = 0;
  /** Things worth stopping for, found during the latest step. */
  notable: Notable[] = [];
  /** Called for each notable thing as it is found, including while replaying. */
  onNotable: ((n: Notable) => void) | null = null;
  private ptr = 0;
  private snaps = new Map<number, World>();
  private snapEvery = 128;
  private reached: Uint8Array = new Uint8Array(256);

  constructor(rules: Rules, tape: Tape) {
    if (tape.rules !== `${rules.id}@${rules.version}`) {
      throw new Error(`This tape was recorded under rules ${tape.rules}; this build has ${rules.id}@${rules.version}.`);
    }
    this.rules = compileRules(rules);
    this.tape = tape;
    this.restart();
  }

  private build(): World {
    const w = new World();
    for (let s = 0; s < STREAM_COUNT; s++) seedStream(w.dice, s, this.tape.seeds[s] >>> 0);
    w.rarity = this.tape.rarity;
    layoutBreast(w);
    countLineages(w);
    // let the oxygen field settle before the first day
    relaxOxygen(w, this.rules, 160);
    return w;
  }

  private restart(): void {
    this.world = this.build();
    this.ptr = 0;
    this.snaps.clear();
    this.snaps.set(0, this.world.clone());
    this.reached = new Uint8Array(256);
  }

  private apply(a: Action): void {
    const w = this.world;
    if (a.a === 'rarity') {
      w.rarity = Math.max(0, Math.min(this.rules.hit.length - 1, a.v | 0));
    } else if (a.a === 'hit') {
      const c = this.rules.src.changes.findIndex((ch) => ch.id === a.c);
      if (c >= 0 && a.x >= 0 && a.x < W && a.y >= 0 && a.y * W + a.x < N) applyHit(w, this.rules, a.y * W + a.x, c, true);
    } else if (a.a === 'reseed') {
      for (let s = 0; s < STREAM_COUNT; s++) {
        if (a.m & (1 << s)) seedStream(w.dice, s, (a.s + Math.imul(s + 1, 0x9e3779b1)) >>> 0);
      }
    }
  }

  /** Advances one tick, first applying any logged action stamped with the current tick. */
  step(): void {
    const w = this.world;
    const log = this.tape.log;
    while (this.ptr < log.length && log[this.ptr].t <= w.tick) this.apply(log[this.ptr++]);
    step(w, this.rules);
    if (w.tick > this.end) this.end = w.tick;
    if (w.tick % this.snapEvery === 0 && !this.snaps.has(w.tick)) this.keepSnapshot();
    this.findNotable();
  }

  private keepSnapshot(): void {
    this.snaps.set(this.world.tick, this.world.clone());
    if (this.snaps.size > SNAP_LIMIT) {
      this.snapEvery *= 2;
      for (const t of [...this.snaps.keys()]) if (t % this.snapEvery !== 0) this.snaps.delete(t);
    }
  }

  private findNotable(): void {
    const w = this.world;
    const L = w.lineages;
    this.notable.length = 0;
    for (const id of w.born) this.notable.push({ tick: w.tick, kind: 'born', lineage: id, size: 1 });
    for (const id of w.closed) {
      if (L.peak[id] >= this.rules.milestones[0]) this.notable.push({ tick: w.tick, kind: 'lost', lineage: id, size: L.peak[id] });
    }
    if (L.count > this.reached.length) {
      const g = new Uint8Array(this.reached.length * 2);
      g.set(this.reached);
      this.reached = g;
    }
    const ms = this.rules.milestones;
    for (let id = 1; id < L.count; id++) {
      const r = this.reached[id];
      if (r < ms.length && L.tiles[id] >= ms[r]) {
        this.reached[id] = r + 1;
        this.notable.push({ tick: w.tick, kind: 'milestone', lineage: id, size: ms[r] });
      }
    }
    if (this.onNotable) for (const n of this.notable) this.onNotable(n);
  }

  /** Records a player action at the current tick and applies it. Acting in the past starts a new branch. */
  act(a: Action): void {
    const w = this.world;
    a.t = w.tick;
    const log = this.tape.log;
    // actions already logged for this tick take effect first
    while (this.ptr < log.length && log[this.ptr].t <= w.tick) this.apply(log[this.ptr++]);
    if (this.ptr < log.length || this.end > w.tick) {
      log.length = this.ptr;
      this.tape.marks = this.tape.marks.filter((m) => m.t <= w.tick);
      for (const t of [...this.snaps.keys()]) if (t > w.tick) this.snaps.delete(t);
      this.end = w.tick;
    }
    log.push(a);
    this.ptr = log.length;
    this.apply(a);
  }

  /**
   * Moves to a tick by replaying from the nearest snapshot. With a time budget it may stop early
   * and return false; call it again with the same tick to carry on.
   */
  seek(tick: number, budgetMs = Infinity, now: () => number = () => 0): boolean {
    tick = Math.max(0, tick | 0);
    let best = -1;
    for (const t of this.snaps.keys()) if (t <= tick && t > best) best = t;
    if (tick < this.world.tick || best > this.world.tick) this.restore(best);
    const start = now();
    while (this.world.tick < tick) {
      this.step();
      if (now() - start > budgetMs) return false;
    }
    // the state at a tick includes what the player did on that tick
    const log = this.tape.log;
    while (this.ptr < log.length && log[this.ptr].t <= this.world.tick) this.apply(log[this.ptr++]);
    this.notable.length = 0;
    return true;
  }

  private restore(t: number): void {
    this.world = this.snaps.get(t)!.clone();
    const log = this.tape.log;
    this.ptr = 0;
    // a snapshot at tick t was taken before the actions stamped t were applied
    while (this.ptr < log.length && log[this.ptr].t < t) this.ptr++;
    const L = this.world.lineages;
    const ms = this.rules.milestones;
    this.reached = new Uint8Array(Math.max(256, L.count * 2));
    for (let id = 1; id < L.count; id++) {
      let r = 0;
      while (r < ms.length && L.peak[id] >= ms[r]) r++;
      this.reached[id] = r;
    }
  }

  mark(name: string): void {
    this.tape.marks.push({ t: this.world.tick, name });
  }

  /** The tape as it should be saved or shared: a copy, stamped with how far it has played. */
  exportTape(upTo: number = this.end): Tape {
    return {
      ...this.tape,
      seeds: this.tape.seeds.slice(),
      log: this.tape.log.filter((a) => a.t <= upTo).map((a) => ({ ...a })),
      marks: this.tape.marks.filter((m) => m.t <= upTo).map((m) => ({ ...m })),
      end: upTo,
    };
  }
}
