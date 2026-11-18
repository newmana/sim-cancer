// Speed and sanity check for the core: npm run bench [ticks] [seed] [rarity]
import { BENCH_RULES, DEFAULT_RARITY } from '../src/rules/bench';
import { newTape, Sim } from '../src/core/sim';
import { BARRIER, DEBRIS, EPI, LUMEN, N, NONE, STRUCT_NAMES, CAUSE_NAMES } from '../src/core/world';

const ticks = Number(process.argv[2] ?? 3650);
const seed = Number(process.argv[3] ?? 1);
const rarity = Number(process.argv[4] ?? DEFAULT_RARITY);

let t0 = performance.now();
const sim = new Sim(BENCH_RULES, newTape(BENCH_RULES, seed, rarity));
const w0 = sim.world;
console.log(`layout + settle: ${(performance.now() - t0).toFixed(0)} ms`);
const counts = new Array(9).fill(0);
for (let i = 0; i < N; i++) counts[w0.struct[i]]++;
console.log('tiles:', STRUCT_NAMES.map((n, i) => `${n} ${counts[i]}`).join(', '));
const stats = () => {
  const w = sim.world;
  let lo = 1e9, hi = 0, sum = 0, n = 0, lumenFilled = 0, debris = 0, barrierLo = 1e9;
  for (let i = 0; i < N; i++) {
    const t = w.type[i];
    if (t === DEBRIS) debris++;
    if (t !== NONE && t < BARRIER) {
      const o = w.oxygen[i];
      if (o < lo) lo = o;
      if (o > hi) hi = o;
      sum += o; n++;
      if (w.struct[i] === LUMEN) lumenFilled++;
    }
    if (t === BARRIER && w.oxygen[i] < barrierLo) barrierLo = w.oxygen[i];
  }
  const L = w.lineages;
  let alive = 0, biggest = 0, bigId = 0;
  for (let id = 1; id < L.count; id++) if (L.died[id] < 0) { alive++; if (L.tiles[id] > biggest) { biggest = L.tiles[id]; bigId = id; } }
  return `tick ${w.tick}: lining tiles ${n} oxygen ${lo}..${hi} mean ${(sum / n).toFixed(0)} barrier min ${barrierLo}; on lumen ${lumenFilled}; debris ${debris}; lineages ${L.count - 1} (alive ${alive}, biggest L${bigId}=${biggest}); normal tiles ${L.tiles[0]}`;
};
console.log(stats());
t0 = performance.now();
const every = Math.max(1, Math.floor(ticks / 8));
for (let k = 0; k < ticks; k++) {
  sim.step();
  if ((k + 1) % every === 0) console.log(stats());
}
const ms = performance.now() - t0;
console.log(`${ticks} ticks in ${ms.toFixed(0)} ms = ${(ticks / ms * 1000).toFixed(0)} ticks/s; hash ${sim.world.hash().toString(16)}`);
const causes: Record<string, number> = {};
for (const e of sim.world.extinct) causes[CAUSE_NAMES[e.cause]] = (causes[CAUSE_NAMES[e.cause]] ?? 0) + 1;
console.log('extinct by cause:', causes);
