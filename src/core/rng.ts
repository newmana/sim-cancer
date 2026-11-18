// Seeded dice. Six independent streams, each a small counter generator (sfc32) held in a
// shared Uint32Array so a snapshot can copy all of them at once.
// Only 32-bit integer operations are used, so every platform draws the same numbers.

export const STREAM_NAMES = ['layout', 'mutation', 'fate', 'order', 'immune', 'host'] as const;
export type StreamName = (typeof STREAM_NAMES)[number];

export const LAYOUT = 0;
export const MUTATION = 1;
export const FATE = 2;
export const ORDER = 3;
export const IMMUNE = 4;
export const HOST = 5;
export const STREAM_COUNT = 6;

export function newDice(): Uint32Array {
  return new Uint32Array(STREAM_COUNT * 4);
}

export function seedStream(st: Uint32Array, s: number, seed: number): void {
  // splitmix32 spreads one seed over the generator's state
  let z = seed >>> 0;
  const mix = (): number => {
    z = (z + 0x9e3779b9) >>> 0;
    let t = z;
    t = Math.imul(t ^ (t >>> 16), 0x21f0aaad);
    t = Math.imul(t ^ (t >>> 15), 0x735a2d97);
    return (t ^ (t >>> 15)) >>> 0;
  };
  const o = s * 4;
  st[o] = mix();
  st[o + 1] = mix();
  st[o + 2] = mix();
  st[o + 3] = 1;
  for (let i = 0; i < 12; i++) nextU32(st, s);
}

export function nextU32(st: Uint32Array, s: number): number {
  const o = s * 4;
  let a = st[o] | 0;
  let b = st[o + 1] | 0;
  let c = st[o + 2] | 0;
  let d = st[o + 3] | 0;
  const t = (((a + b) | 0) + d) | 0;
  d = (d + 1) | 0;
  a = b ^ (b >>> 9);
  b = (c + (c << 3)) | 0;
  c = (c << 21) | (c >>> 11);
  c = (c + t) | 0;
  st[o] = a;
  st[o + 1] = b;
  st[o + 2] = c;
  st[o + 3] = d;
  return t >>> 0;
}

/** Uniform integer in [0, n). Exact for n below 2^21: the product stays inside 53 bits. */
export function below(st: Uint32Array, s: number, n: number): number {
  return Math.floor((nextU32(st, s) * n) / 4294967296);
}

/** True with probability threshold / 2^32. Build thresholds once with perMillion(). */
export function chance(st: Uint32Array, s: number, threshold: number): boolean {
  return nextU32(st, s) < threshold;
}

/** Converts parts-per-million into a 32-bit threshold. */
export function perMillion(ppm: number): number {
  if (ppm <= 0) return 0;
  const t = Math.floor(ppm * 4294.967296);
  return t > 4294967295 ? 4294967295 : t;
}

/** A fresh 32-bit seed for the interface to hand to a new run. Not used inside the simulation. */
export function hashSeed(a: number, b: number): number {
  let h = (a ^ 0x9e3779b9) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
  h = (h + b) >>> 0;
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return (h ^ (h >>> 16)) >>> 0;
}
