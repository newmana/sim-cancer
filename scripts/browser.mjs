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
// the share dialog
await page.mouse.click(Math.round(605 * 2), Math.round(452 * 2) + 10);
await new Promise((r) => setTimeout(r, 300));
const code = await page.evaluate(() => document.getElementById('code-text').value);
console.log('share dialog open:', await page.evaluate(() => document.getElementById('code-dialog').open), 'code length', code.length);
await page.screenshot({ path: 'shots/browser-3-share.png' });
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
