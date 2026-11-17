import { startShell } from './app/shell';
import { newTape, Sim } from './core/sim';
import { BENCH_RULES, DEFAULT_RARITY, RARITY_LABELS } from './rules/bench';

const app = startShell(BENCH_RULES, DEFAULT_RARITY, RARITY_LABELS);

// For poking at a build from the browser console, and for checking that this browser
// plays the reference tape to the same state as every other machine.
Object.assign(window as unknown as Record<string, unknown>, {
  toc: app,
  tocReferenceHash: (seed = 12345, ticks = 500): string => {
    const sim = new Sim(BENCH_RULES, newTape(BENCH_RULES, seed, DEFAULT_RARITY));
    for (let k = 0; k < ticks; k++) sim.step();
    return sim.world.hash().toString(16);
  },
});
