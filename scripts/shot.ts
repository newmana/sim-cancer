// Headless play: drives the real interface code without a browser and writes PNG frames.
//   npm run shot -- [years] [seed]
import { mkdirSync, writeFileSync } from 'node:fs';
import { App, pickLayout, RUN, type Input, type Platform } from '../src/app/app';
import { ART } from '../src/app/gfx';
import { BREAST_RULES, DEFAULT_RARITY, RARITY_LABELS } from '../src/rules/breast';
import { encodePng } from './png';

const years = Number(process.argv[2] ?? 25);
const seed = Number(process.argv[3] ?? 1);
let clock = 0;
const store = new Map<string, string>();
let shown = '';
const platform: Platform = {
  // each look at the clock costs a fifth of a millisecond, so frame budgets work without real time
  now: () => (clock += 0.2),
  randomSeed: () => seed,
  store: (k, v) => void store.set(k, v),
  fetch: (k) => store.get(k) ?? null,
  showCode: (c) => void (shown = c),
  askCode: () => {},
};
const app = new App(BREAST_RULES, platform, DEFAULT_RARITY, RARITY_LABELS);
const input: Input = { mx: 320, my: 240, down: false, pressed: false, keys: [] };
const frame = (over: Partial<Input> = {}): void => {
  Object.assign(input, { pressed: false, keys: [] }, over);
  clock += 16;
  app.frame(input);
};
mkdirSync('shots', { recursive: true });
const snap = (name: string, scale = 1): void => {
  writeFileSync(`shots/${name}.png`, encodePng(640, 480, app.screen.data, app.colourBlind ? ART.paletteCB : ART.palette, scale));
  console.log('wrote', `shots/${name}.png`, `age ${Math.floor(app.sim.world.tick / 365)} y`);
};

frame();
snap('00-title');
frame({ keys: ['Enter'] }); // leave the opening picture
frame();
snap('01-start');
// play at the fastest speed for the requested number of years
frame({ keys: [' ', '+', '+'] });
const t0 = performance.now();
let frames = 0;
while (app.sim.world.tick < years * 365) {
  frame();
  frames++;
}
console.log(`${years} years in ${(performance.now() - t0).toFixed(0)} ms with ${frames} frames drawn`);
frame({ keys: [' '] });
snap('02-structure');
frame({ keys: ['2'] });
// find the largest living lineage through the clone tree's own data and look at it
const L = app.sim.world.lineages;
let big = 0;
for (let id = 1; id < L.count; id++) if (L.died[id] < 0 && L.tiles[id] > (big ? L.tiles[big] : 0)) big = id;
if (big) (app as unknown as { focusLineage(id: number): boolean }).focusLineage(big);
frame({ mx: 120, my: 420 });
snap('03-clones');
frame({ keys: ['3'], mx: 300, my: 200 });
snap('04-oxygen');
frame({ keys: ['4'] });
snap('05-pressure');
frame({ keys: ['2'], mx: 30, my: 5, pressed: true, down: true });
frame({ mx: 40, my: 40, down: false });
snap('06-menu');
frame({ keys: ['Escape'], mx: 14, my: 396, pressed: true, down: true }); // choose the mutate tool
frame({ down: false });
// click the first tile in the edit view that holds a group of lining cells
const w = app.sim.world;
let target: number[] | null = null;
for (let j = 0; j < 6 && !target; j++) for (let k = 0; k < 12 && !target; k++) {
  const t = w.type[(app.cy + j) * 256 + app.cx + k];
  if (t >= 1 && t <= 3) target = [25 + k * 16 + 8, 366 + j * 16 + 8];
}
if (!target) throw new Error('no lining in the edit view');
frame({ mx: target[0], my: target[1], pressed: true, down: true });
frame({ down: false, mx: 300, my: 250 });
snap('07-mutate-picker');
// walk the list so every portrait is drawn in place once
const lay = pickLayout(BREAST_RULES.changes.length);
frame({ keys: ['Home'] });
for (let k = 0; k < BREAST_RULES.changes.length; k++) {
  frame();
  snap(`07-picker-${String(k).padStart(2, '0')}-${BREAST_RULES.changes[k].picture ?? 'generic'}`);
  frame({ keys: ['ArrowDown'] });
}
const before = L.count;
const view = [app.cx, app.cy];
// choose the fourth change, then press Mutate and keep the button down for a few frames, as a hand does
frame({ mx: lay.listX + 60, my: lay.rowY(3) + 8, pressed: true, down: true });
frame({ down: false });
frame({ mx: lay.mutateX + 6, my: lay.buttonY + 7, pressed: true, down: true });
frame();
frame();
frame({ down: false, mx: 320, my: 100 });
snap('08-after-mutate');
if (L.count !== before + 1) throw new Error('the mutate tool did not open a lineage');
if (app.cx !== view[0] || app.cy !== view[1]) throw new Error('choosing a change moved the edit view');
// save, play on, rewind a year, then load the save and check it replays to the saved state
frame({ keys: ['s'] });
const savedTick = app.sim.end;
const savedHash = app.sim.world.hash();
frame({ keys: [' '] });
for (let k = 0; k < 40; k++) frame();
frame({ keys: [' '] });
frame({ keys: ['b'] });
for (let k = 0; k < 400; k++) frame();
snap('09-rewound');
frame({ keys: ['l'] });
for (let k = 0; k < 3000 && (app as unknown as { busy: unknown }).busy; k++) frame();
snap('10-loaded');
if (app.sim.world.tick !== savedTick || app.sim.world.hash() !== savedHash) throw new Error('the loaded tape did not replay to the saved state');
console.log('save, rewind and load replayed exactly; tape code length', store.get('toc.save')!.length);
frame({ mx: RUN.shareX + 45, my: RUN.actionY + 11, pressed: true, down: true }); // Share
frame({ down: false });
console.log('share code starts', shown.slice(0, 24), '…');
console.log('lineages', L.count - 1, 'extinct', app.sim.world.extinct.length, 'largest', big, big ? L.tiles[big] : 0);
