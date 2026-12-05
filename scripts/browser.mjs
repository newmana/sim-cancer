// Plays the built page in a real headless Chrome: npm run build && node scripts/browser.mjs
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import puppeteer from 'puppeteer-core';

const exe = process.env.CHROME ?? '/usr/bin/google-chrome';
const browser = await puppeteer.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-gpu'] });
const page = await browser.newPage();
await page.setViewport({ width: 1300, height: 980 });
const problems = [];
page.on('console', (m) => { if (m.type() === 'error') problems.push('console: ' + m.text()); });
page.on('pageerror', (e) => problems.push('page error: ' + e.message));
await page.goto('file://' + resolve('dist/index.html'));
await new Promise((r) => setTimeout(r, 600));
mkdirSync('shots', { recursive: true });
await page.screenshot({ path: 'shots/browser-0-title.png' });
await page.keyboard.press('Enter'); // leave the opening picture
await new Promise((r) => setTimeout(r, 200));
await page.screenshot({ path: 'shots/browser-1-start.png' });
const size = await page.evaluate(() => { const c = document.getElementById('screen'); return [c.style.width, c.style.height]; });
console.log('canvas shown at', size.join(' x '));
console.log('reference hash in this browser:', await page.evaluate(() => window.tocReferenceHash()));
// play at the fastest speed for five seconds and measure
await page.keyboard.press('Space');
await page.keyboard.press('+');
await page.keyboard.press('+');
const t0 = await page.evaluate(() => window.toc.sim.world.tick);
await new Promise((r) => setTimeout(r, 5000));
const t1 = await page.evaluate(() => window.toc.sim.world.tick);
console.log(`fastest speed: ${Math.round((t1 - t0) / 5)} ticks a second while drawing`);
await page.keyboard.press('Space');
await page.keyboard.press('2');
await page.screenshot({ path: 'shots/browser-2-clones.png' });
// the mutate panel, with a real mouse: choose a group, choose a change, press Mutate, and
// check that the edit view is still on the group that was chosen
const at = (x, y) => [10 + x * 2, 10 + y * 2];
await page.keyboard.press('m');
const spot = await page.evaluate(() => {
  const a = window.toc, w = a.sim.world;
  for (let j = 0; j < 6; j++) for (let k = 0; k < 12; k++) {
    const t = w.type[(a.cy + j) * 256 + a.cx + k];
    if (t >= 1 && t <= 3) return [25 + k * 16 + 8, 366 + j * 16 + 8, (a.cy + j) * 256 + a.cx + k];
  }
  return null;
});
if (!spot) problems.push('no lining in the edit view to mutate');
else {
  const lay = await page.evaluate(() => { const l = window.tocPickLayout(); return { listX: l.listX, row: l.rowY(3), mutateX: l.mutateX, buttonY: l.buttonY }; });
  const state = () => page.evaluate(() => [window.toc.cx, window.toc.cy, window.toc.sim.world.lineages.count]);
  const before = await state();
  const hold = async (x, y, ms) => {
    await page.mouse.move(...at(x, y));
    await page.mouse.down();
    await new Promise((r) => setTimeout(r, ms));
    await page.mouse.up();
    await new Promise((r) => setTimeout(r, 120));
  };
  await hold(spot[0], spot[1], 60);
  await page.mouse.move(...at(lay.listX + 60, lay.row + 8));
  await new Promise((r) => setTimeout(r, 150));
  await page.screenshot({ path: 'shots/browser-3-mutate-panel.png' });
  await hold(lay.listX + 60, lay.row + 8, 200);
  await hold(lay.mutateX + 6, lay.buttonY + 7, 250);
  const after = await state();
  const owner = await page.evaluate((i) => window.toc.sim.world.lin[i], spot[2]);
  const kept = after[0] === before[0] && after[1] === before[1];
  console.log('mutate panel:', after[2] === before[2] + 1 && owner === before[2] ? 'the chosen group got the change' : 'NO LINEAGE OPENED', '·', kept ? 'the edit view stayed put' : 'THE EDIT VIEW MOVED');
  if (!kept || after[2] !== before[2] + 1 || owner !== before[2]) problems.push('the mutate panel did not behave: ' + JSON.stringify({ before, after, owner }));
  await page.screenshot({ path: 'shots/browser-4-after-mutate.png' });
}
// the share dialog
const run = await page.evaluate(() => window.tocRunLayout());
await page.mouse.click(...at(run.shareX + run.actionW / 2, run.actionY + run.actionH / 2));
await new Promise((r) => setTimeout(r, 300));
const code = await page.evaluate(() => document.getElementById('code-text').value);
console.log('share dialog open:', await page.evaluate(() => document.getElementById('code-dialog').open), 'code length', code.length);
await page.screenshot({ path: 'shots/browser-5-share.png' });
// open the same code in a fresh page and check it replays to the same state
const want = await page.evaluate(() => [window.toc.sim.end, window.toc.sim.world.hash()]);
const page2 = await browser.newPage();
await page2.goto('file://' + resolve('dist/index.html') + '#t=' + code);
await page2.waitForFunction((end) => window.toc && window.toc.sim.world.tick === end, { timeout: 120000 }, want[0]);
const got = await page2.evaluate(() => [window.toc.sim.end, window.toc.sim.world.hash()]);
console.log('shared tape replayed in a second page:', got[0] === want[0] && got[1] === want[1] ? 'identical' : 'DIFFERENT', want, got);
console.log(problems.length ? problems.join('\n') : 'no console errors');
await browser.close();
process.exit(problems.length || got[1] !== want[1] ? 1 : 0);
