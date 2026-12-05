import { pickLayout, RUN } from './app/app';
import { startShell } from './app/shell';
import { newTape, Sim } from './core/sim';
import { BENCH_RULES } from './rules/bench';
import { BREAST_RULES, DEFAULT_RARITY, RARITY_LABELS } from './rules/breast';

// The game plays the breast rules. The bench rules stay in the build for the reference tape
// below and for anyone who wants to watch the engine on its own.
const app = startShell(BREAST_RULES, DEFAULT_RARITY, RARITY_LABELS);

// For poking at a build from the browser console, and for checking that this browser
// plays the reference tape to the same state as every other machine. The reference tape is
// recorded on the bench rules, so this stays on them whatever the game is playing.
Object.assign(window as unknown as Record<string, unknown>, {
  toc: app,
  // where the parts of the "Mutate here" panel and of the Run window are, for scripts that click through them
  tocPickLayout: () => pickLayout(BREAST_RULES.changes.length),
  tocRunLayout: () => RUN,
  tocReferenceHash: (seed = 12345, ticks = 500): string => {
    const sim = new Sim(BENCH_RULES, newTape(BENCH_RULES, seed, DEFAULT_RARITY));
    for (let k = 0; k < ticks; k++) sim.step();
    return sim.world.hash().toString(16);
  },
});
