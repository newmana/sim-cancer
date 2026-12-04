// The game screen: a fixed desktop of windows drawn on a 640 x 480 indexed surface.
// This file knows nothing about the browser. A shell feeds it input and shows its surface,
// so the same code runs headless for tests and screenshots.

import { decodeTape, encodeTape } from '../core/codec';
import { STREAM_NAMES } from '../core/rng';
import type { Rules } from '../core/rules';
import { newTape, Sim, type Notable, type Tape } from '../core/sim';
import {
  BARRIER, DEBRIS, H, MOD_COUNT, MOD_CROWD, MOD_INVADE, MOD_SPREAD, N, NONE, OXYGEN_MAX, STATE_NAMES, STRUCT_NAMES,
  TYPE_LABELS, W,
} from '../core/world';
import { ART, bevel, cloneRemap, drawText, P, ramp, sprite, spriteDouble, spriteSize, Surface, textWidth } from './gfx';
import { drawEdit, drawMap, LATER_LAYERS, LAYERS, type Layer } from './views';

export interface Platform {
  now(): number;
  randomSeed(): number;
  store(key: string, value: string): void;
  fetch(key: string): string | null;
  /** Show a tape code so the player can copy or share it. */
  showCode(code: string): void;
  /** Ask the player for a tape code; the shell then calls app.openCode. */
  askCode(): void;
}

export interface Input {
  mx: number;
  my: number;
  down: boolean;
  pressed: boolean;
  keys: string[];
  /** The pointer is a finger. Once it lifts it points at nothing, so no tip and no pointer are drawn. */
  touch?: boolean;
}

interface MenuItem {
  label: string;
  key?: string;
  checked?: boolean;
  disabled?: boolean;
  run: () => void;
}

type Modal =
  | { kind: 'text'; title: string; lines: string[] }
  | { kind: 'pick'; tile: number; sel: number; top: number }
  | null;

const SPEED_RATE = [0, 8, 120, 480, Infinity];
const MAX_TICK = 90 * 365;
const EDIT_COLS = 12;
const EDIT_ROWS = 6;
// One entry per CAUSE_ in world.ts. A cause added there without one here throws on the first
// lineage that dies of it, so the two lists are kept side by side.
export const CAUSE_ICON = [
  '', 'cause_shed', 'cause_drift', 'cause_no_oxygen', 'replay_branch', 'layer_pressure',
  'cause_drift', 'cause_detachment',
];
export const CAUSE_TEXT = [
  '', 'shed', 'turnover', 'no oxygen', 'replaced', 'crowded out', 'outcompeted', 'dissolved',
];

// The Run window, bottom right: the timeline across the top, four buttons big enough for a
// finger, and the run's own controls. One list of positions for the drawing code, the tests
// and the scripts that click through it.
export const RUN = {
  x: 371, y: 351, w: 268, h: 116,
  trackX: 376, trackY: 383, trackW: 256,
  buttonY: 394, buttonW: 44, buttonH: 34,
  backX: 376, playX: 422, untilX: 468, fastX: 514,
  statsY: 431,
  actionY: 442, actionH: 22, actionW: 90,
  newX: 376, shareX: 468,
  dialX: 562, dialY: 395, signW: 35,
  fewerX: 562, moreX: 599, right: 634,
} as const;

// The "Mutate here" picker: a portrait on the left, the changes to choose from on the right,
// a description underneath. It sits above the edit window, so the group being changed stays in view.
export const PICK = { w: 500, row: 16, rows: 14, portrait: 144, aboutLines: 4, aboutChars: 77 } as const;

/** Where the parts of the picker are for a rules file with `count` changes. */
export function pickLayout(count: number) {
  const shown = Math.min(count, PICK.rows);
  // The list is always the full height: the portrait and what stands under it need the room,
  // and the panel then ends exactly where the edit window begins.
  const listH = PICK.rows * PICK.row + 4;
  const aboutH = 20 + PICK.aboutLines * 10;
  const h = 18 + listH + 6 + aboutH + 6 + 14 + 6;
  const x = Math.floor((640 - PICK.w) / 2);
  const y = 13;
  const aboutY = y + 18 + listH + 6;
  const buttonY = aboutY + aboutH + 6;
  return {
    x, y, w: PICK.w, h, shown, listH, aboutH, aboutY, buttonY,
    listX: x + PICK.portrait + 22, listY: y + 18, listW: PICK.w - PICK.portrait - 32,
    /** Top of the nth row on show. */
    rowY: (n: number): number => y + 20 + n * PICK.row,
    cancelX: x + PICK.w - 136, mutateX: x + PICK.w - 70, buttonW: 60,
  };
}
// One entry per modifier in world.ts, in the same order: what moving it means, in a few words.
export const MOD_LABEL = [
  'Divides more', 'Packs tighter', 'Fills the duct', 'Bears low O2', 'Sheds less', 'Holds ground',
  'Breaks layer', 'Lives outside',
];

export function ageText(tick: number): string {
  const y = Math.floor(tick / 365);
  const m = Math.floor(((tick % 365) * 12) / 365);
  return `${y} y ${m} m`;
}

const comma = (n: number): string => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');

export class App {
  readonly screen = new Surface(640, 480);
  colourBlind = false;
  sim!: Sim;
  layer: Layer = 'structure';
  paused = true;
  speed = 2;
  cx = 96; // top-left tile of the edit view
  cy = 80;
  tool: 'examine' | 'hit' = 'examine';
  held = 1; // dice streams the player is holding; layout is always held
  status = '';
  private untilEvent = false;
  private acc = 0;
  private last = 0;
  private menuOpen = -1;
  private modal: Modal = null;
  private busy: { target: number; label: string; from: number } | null = null;
  private toast = '';
  private toastUntil = 0;
  private tip = '';
  private events: { tick: number; text: string; kind: Notable['kind'] | 'action' }[] = [];
  private eventsUpTo = 0;
  private block = false;
  private input: Input = { mx: 0, my: 0, down: false, pressed: false, keys: [] };
  private lastAuto = 0;
  private autoTick = -1;
  private cursor = 'cursor_arrow';
  private wasDown = false;
  private title = true; // the opening picture is showing
  private mapDrag = false; // the button went down on the map, so moving it moves the edit view
  private lastPick = -1; // the change chosen last time, offered first next time
  private lastRowClick = { row: -1, at: 0 };

  constructor(private rules: Rules, private platform: Platform, private defaultRarity: number, private rarityLabels: string[]) {
    this.newRun(platform.randomSeed());
  }

  /** Leaves the opening picture for the desktop. */
  private begin(): void {
    if (!this.title) return;
    this.title = false;
    const start = this.input.touch ? 'Press play to start.' : 'Press Space to start.'; // a phone has no Space
    this.say(this.rules.placeholder ? `Bench rules are a placeholder, not biology. ${start}` : start, 12000);
  }

  // ------------------------------------------------------------------ runs and tapes

  private attach(sim: Sim): void {
    this.sim = sim;
    this.events = [];
    this.eventsUpTo = 0;
    this.untilEvent = false;
    this.acc = 0;
    sim.onNotable = (n) => this.note(n);
  }

  newRun(seed: number): void {
    const rarity = this.sim ? this.sim.world.rarity : this.defaultRarity;
    this.attach(new Sim(this.rules, newTape(this.rules, seed, rarity)));
    this.paused = true;
    this.focusFirstDuct();
  }

  private focusFirstDuct(): void {
    // start the edit view on the main duct, a third of the way in
    const w = this.sim.world;
    for (let y = 0; y < H; y++) {
      const i = y * W + 70;
      if (w.type[i] !== NONE && w.type[i] <= BARRIER) {
        this.cx = 70 - EDIT_COLS / 2;
        this.cy = Math.max(0, Math.min(H - EDIT_ROWS, y - 1));
        return;
      }
    }
  }

  tapeCode(): string {
    return encodeTape(this.sim.exportTape());
  }

  /** Loads a tape from its code and replays it to where it was saved. */
  openCode(code: string): boolean {
    let tape: Tape;
    try {
      tape = decodeTape(code);
      this.attach(new Sim(this.rules, tape));
    } catch (e) {
      this.modal = { kind: 'text', title: 'That tape could not be opened', lines: wrap(String((e as Error).message), 46) };
      return false;
    }
    this.paused = true;
    this.title = false;
    this.focusFirstDuct();
    if (tape.end > 0) this.busy = { target: tape.end, label: 'Replaying the tape', from: 0 };
    return true;
  }

  private save(): void {
    const code = this.tapeCode();
    this.platform.store('toc.save', code);
    this.say(`Saved. The whole tape is ${comma(code.length)} characters.`);
  }

  private load(key: string): void {
    const code = this.platform.fetch(key);
    if (!code) this.say('Nothing has been saved yet.');
    else if (this.openCode(code)) this.say('Loaded.');
  }

  private act(a: Parameters<Sim['act']>[0], text: string): void {
    const branched = this.sim.world.tick < this.sim.end;
    this.sim.act(a);
    if (branched) {
      this.events = this.events.filter((e) => e.tick <= this.sim.world.tick);
      this.eventsUpTo = this.sim.world.tick;
    }
    this.events.push({ tick: this.sim.world.tick, text, kind: 'action' });
    this.say(branched ? text + ' A new branch starts here.' : text);
  }

  private note(n: Notable): void {
    if (n.tick <= this.eventsUpTo) return;
    const L = this.sim.world.lineages;
    const label = this.changeLabel(n.lineage);
    let text: string;
    if (n.kind === 'born') text = `L${n.lineage} appeared: ${label}.`;
    else if (n.kind === 'milestone') text = `L${n.lineage} (${label}) reached ${n.size} tiles.`;
    else text = `L${n.lineage} was lost (${CAUSE_TEXT[L.cause[n.lineage]]}) after reaching ${n.size} tiles.`;
    const quiet = n.kind === 'born' && this.isNeutral(n.lineage);
    this.events.push({ tick: n.tick, text, kind: n.kind });
    if (this.events.length > 400) this.events.splice(0, this.events.length - 400);
    if (!quiet && this.untilEvent && !this.busy) {
      this.untilEvent = false;
      this.paused = true;
      this.say(text, 8000);
      this.focusLineage(n.lineage);
    }
  }

  private isNeutral(id: number): boolean {
    const c = this.sim.world.lineages.change[id];
    if (c < 0) return true;
    const m = this.sim.rules.changeMods;
    for (let k = 0; k < MOD_COUNT; k++) if (m[c * MOD_COUNT + k] !== 0) return false;
    return true;
  }

  private changeLabel(id: number): string {
    const c = this.sim.world.lineages.change[id];
    return c < 0 ? 'normal tissue' : this.sim.rules.src.changes[c].label;
  }

  private focusLineage(id: number): boolean {
    const w = this.sim.world;
    for (let i = 0; i < N; i++) {
      if (w.lin[i] === id && w.type[i] !== NONE && w.type[i] <= BARRIER) {
        this.cx = Math.max(0, Math.min(W - EDIT_COLS, (i % W) - EDIT_COLS / 2));
        this.cy = Math.max(0, Math.min(H - EDIT_ROWS, Math.floor(i / W) - EDIT_ROWS / 2));
        return true;
      }
    }
    return false;
  }

  private say(text: string, ms = 5000): void {
    this.toast = text;
    this.toastUntil = this.platform.now() + ms;
  }

  private seekTo(tick: number, label: string): void {
    tick = Math.max(0, Math.min(this.sim.end, tick));
    this.untilEvent = false;
    this.paused = true;
    this.busy = { target: tick, label, from: Math.min(tick, this.sim.world.tick) };
  }

  private setRarity(v: number): void {
    const max = this.sim.rules.hit.length - 1;
    v = Math.max(0, Math.min(max, v));
    if (v === this.sim.world.rarity) return;
    this.act({ t: 0, a: 'rarity', v }, `Rarity set to ${this.rarityLabels[v]}.`);
  }

  private reroll(): void {
    const m = ~this.held & 0b111110;
    if (m === 0) {
      this.say('Every die is held. Release one to re-roll it.');
      return;
    }
    const names = STREAM_NAMES.filter((_, s) => m & (1 << s)).join(', ');
    this.act({ t: 0, a: 'reseed', m, s: this.platform.randomSeed() }, `Re-rolled from here: ${names}.`);
  }

  // ------------------------------------------------------------------ one frame

  frame(input: Input): void {
    const now = this.platform.now();
    const dt = this.last ? Math.min(100, now - this.last) : 16;
    this.last = now;
    this.input = input;
    this.tip = '';
    this.cursor = 'cursor_arrow';
    if (this.title) {
      // any ordinary key or a click moves on; the key is used up, so Space does not also start the run
      if (input.pressed || input.keys.some((k) => k.length === 1 || k === 'Enter' || k === 'Escape')) this.begin();
      else this.drawTitle(now);
      this.wasDown = input.down;
      if (this.title) return;
      input = { ...input, pressed: false, keys: [] };
      this.input = input;
    }
    this.keys(input.keys);
    this.advance(dt, now);
    this.block = this.menuOpen >= 0 || this.modal !== null || this.busy !== null;
    this.draw(now);
    if (now - this.lastAuto > 15000 && this.sim.end !== this.autoTick && !this.busy) {
      this.lastAuto = now;
      this.autoTick = this.sim.end;
      this.platform.store('toc.auto', this.tapeCode());
    }
    this.wasDown = input.down;
  }

  private advance(dt: number, now: number): void {
    const sim = this.sim;
    if (this.busy) {
      this.cursor = 'cursor_wait';
      if (sim.seek(this.busy.target, 14, () => this.platform.now())) this.busy = null;
      if (sim.world.tick > this.eventsUpTo) this.eventsUpTo = sim.world.tick;
      return;
    }
    if (this.paused || this.modal) return;
    const rate = this.untilEvent ? Infinity : SPEED_RATE[this.speed];
    let n: number;
    if (rate === Infinity) n = 1 << 20;
    else {
      this.acc += (rate * dt) / 1000;
      n = Math.floor(this.acc);
      this.acc -= n;
    }
    const stopAt = now + 12;
    for (let k = 0; k < n; k++) {
      if (sim.world.tick >= MAX_TICK) {
        this.paused = true;
        this.untilEvent = false;
        this.say('This run has reached 90 years. Rewind, branch, or start a new run.', 10000);
        break;
      }
      sim.step();
      if (this.paused) break; // a notable event stopped the run
      if ((k & 7) === 7 && this.platform.now() > stopAt) {
        this.acc = 0;
        break;
      }
    }
    if (sim.world.tick > this.eventsUpTo) this.eventsUpTo = sim.world.tick;
  }

  private keys(keys: string[]): void {
    for (const k of keys) {
      if (this.modal) {
        if (this.modal.kind === 'pick') this.pickKey(k);
        else if (k === 'Escape' || k === 'Enter' || k === ' ') this.modal = null;
        continue;
      }
      if (this.busy) continue;
      if (k === 'Escape') this.menuOpen = -1;
      else if (k === ' ') this.togglePause();
      else if (k === '+' || k === '=') this.speed = Math.min(4, this.speed + 1);
      else if (k === '-') this.speed = Math.max(1, this.speed - 1);
      else if (k >= '1' && k <= '4') this.layer = LAYERS[Number(k) - 1].id;
      else if (k === 'u') this.runUntil();
      else if (k === 'e') this.tool = 'examine';
      else if (k === 'm') this.tool = 'hit';
      else if (k === 'r') this.reroll();
      else if (k === 'b') this.seekTo(this.sim.world.tick - 365, 'Rewinding a year');
      else if (k === 's') this.save();
      else if (k === 'l') this.load('toc.save');
      else if (k === 'n') this.newRun(this.platform.randomSeed());
      else if (k === 'ArrowLeft') this.cx = Math.max(0, this.cx - 2);
      else if (k === 'ArrowRight') this.cx = Math.min(W - EDIT_COLS, this.cx + 2);
      else if (k === 'ArrowUp') this.cy = Math.max(0, this.cy - 2);
      else if (k === 'ArrowDown') this.cy = Math.min(H - EDIT_ROWS, this.cy + 2);
    }
  }

  private togglePause(): void {
    this.paused = !this.paused;
    this.untilEvent = false;
    this.toastUntil = 0;
  }

  private play(speed: number): void {
    this.speed = speed;
    this.paused = false;
    this.untilEvent = false;
    this.toastUntil = 0;
  }

  private runUntil(): void {
    this.untilEvent = true;
    this.paused = false;
    this.say('Running until something happens…', 60000);
  }

  // ------------------------------------------------------------------ small widgets

  private over(x: number, y: number, w: number, h: number): boolean {
    const i = this.input;
    return i.mx >= x && i.my >= y && i.mx < x + w && i.my < y + h;
  }

  private hot(x: number, y: number, w: number, h: number): boolean {
    return !this.block && this.over(x, y, w, h);
  }

  private window(x: number, y: number, w: number, h: number, title: string): void {
    const s = this.screen;
    s.rect(x, y, w, h, P('black'));
    bevel(s, x + 1, y + 1, w - 2, h - 2);
    s.rect(x + 2, y + 2, w - 4, 11, P('title'));
    s.hline(x + 2, y + 2, w - 4, P('title_hi'));
    s.hline(x + 2, y + 12, w - 4, P('black'));
    s.rect(x + 4, y + 4, 7, 7, P('black'));
    bevel(s, x + 5, y + 5, 5, 5);
    drawText(s, x + 14, y + 4, title, P('white'));
  }

  /** A square icon button. Returns true on the frame it is clicked. */
  private button(x: number, y: number, icon: string, tip: string, on = false, disabled = false): boolean {
    const s = this.screen;
    const hot = this.hot(x, y, 20, 20) && !disabled;
    s.rect(x, y, 20, 20, P('black'));
    bevel(s, x + 1, y + 1, 18, 18, on || (hot && this.input.down));
    sprite(s, ART.icons, icon, x + 2 + (on ? 1 : 0), y + 2 + (on ? 1 : 0));
    if (disabled) for (let yy = 1; yy < 19; yy++) for (let xx = 1 + (yy & 1); xx < 19; xx += 2) s.set(x + xx, y + yy, P('face'));
    if (this.hot(x, y, 20, 20)) this.tip = tip;
    return hot && this.input.pressed;
  }

  private textButton(x: number, y: number, w: number, label: string, tip = '', h = 14): boolean {
    const s = this.screen;
    const hot = this.hot(x, y, w, h);
    s.rect(x, y, w, h, P('black'));
    bevel(s, x + 1, y + 1, w - 2, h - 2, hot && this.input.down);
    drawText(s, x + Math.floor((w - textWidth(label)) / 2), y + Math.floor((h - 8) / 2), label, P('black'));
    if (hot && tip) this.tip = tip;
    return hot && this.input.pressed;
  }

  /** A button big enough for a finger, with its icon drawn double size. Returns true on the frame it is pressed. */
  private bigButton(x: number, y: number, icon: string, tip: string, on = false): boolean {
    const s = this.screen;
    const w = RUN.buttonW;
    const h = RUN.buttonH;
    const hot = this.hot(x, y, w, h);
    const sunk = on || (hot && this.input.down);
    s.rect(x, y, w, h, P('black'));
    bevel(s, x + 1, y + 1, w - 2, h - 2, sunk);
    s.clip(x + 2, y + 2, w - 4, h - 4);
    spriteDouble(s, ART.icons, icon, x + (w - 32) / 2 + (sunk ? 1 : 0), y + 2 + (sunk ? 1 : 0));
    s.unclip();
    if (hot) this.tip = tip;
    return hot && this.input.pressed;
  }

  // ------------------------------------------------------------------ drawing

  private draw(now: number): void {
    const s = this.screen;
    const w = this.sim.world;
    // desktop
    const dw = ART.widgets;
    for (let y = 0; y < 480; y += 8) for (let x = 0; x < 640; x += 8) sprite(s, dw, 'desktop', x, y);
    this.status = '';
    this.drawMapWindow();
    this.drawLayers();
    this.drawLog();
    this.drawEditWindow();
    this.drawTree();
    this.drawRun();
    this.drawMenuBar();
    this.drawStatus(now);
    if (now < this.toastUntil && this.toast && !this.modal) this.drawBanner(); // the status line still carries it
    if (this.menuOpen >= 0) this.drawMenu();
    if (this.modal) this.drawModal();
    if (this.busy) this.drawBusy();
    // A finger that has lifted is nowhere: a tip left behind would sit on top of the button just pressed.
    const pointing = !this.input.touch || this.input.down;
    if (this.tip && pointing) this.drawTip();
    if (pointing) {
      const hs = ART.hotspots[this.cursor];
      sprite(s, ART.cursors, this.cursor, this.input.mx - hs[0], this.input.my - hs[1]);
    }
    void w;
  }

  /** The opening picture, with the few words that depend on the build. */
  private drawTitle(now: number): void {
    const s = this.screen;
    s.data.set(ART.splash.surf.data);
    const centre = (y: number, text: string, colour: number): void => {
      drawText(s, Math.floor((640 - textWidth(text)) / 2), y, text, colour);
    };
    centre(101, 'A tissue-ecosystem sandbox. Nobody wins. Every run is a risk.', P('eos2'));
    if (now % 1100 < 760) centre(451, 'Click or press any key to begin', P('white'));
    centre(466, this.rules.placeholder ? 'First playable · bench rules are a placeholder, not biology' : 'First playable', this.rules.placeholder ? P('alert') : P('grey9'));
    const hs = ART.hotspots.cursor_arrow;
    sprite(s, ART.cursors, 'cursor_arrow', this.input.mx - hs[0], this.input.my - hs[1]);
  }

  private drawMapWindow(): void {
    const s = this.screen;
    const w = this.sim.world;
    const label = LAYERS.find((l) => l.id === this.layer)!.label;
    this.window(1, 12, 518, 337, `Map · Breast · ${label}`);
    drawMap(s, 4, 26, w, this.layer);
    // where the edit window is looking
    const vx = 4 + this.cx * 2;
    const vy = 26 + this.cy * 2;
    s.frame(vx - 1, vy - 1, EDIT_COLS * 2 + 2, EDIT_ROWS * 2 + 2, P('black'));
    s.frame(vx - 2, vy - 2, EDIT_COLS * 2 + 4, EDIT_ROWS * 2 + 4, P('select'));
    if (this.layer === 'oxygen' || this.layer === 'pressure') {
      s.rect(420, 330, 96, 14, P('black'));
      s.rect(421, 331, 94, 12, P('paper'));
      drawText(s, 424, 333, 'low', P('black'));
      for (let yy = 0; yy < 8; yy++) for (let xx = 0; xx < 40; xx++) s.set(446 + xx, 333 + yy, ramp(this.layer, (xx * 255) / 39, xx, yy));
      drawText(s, 490, 333, 'high', P('black'));
    }
    // The edit view follows the pointer only while a press that began on the map is held.
    // A button that went down somewhere else, on a menu or in a dialog that has since closed,
    // must not move it: the group the player chose has to stay where they chose it.
    if (!this.input.down) this.mapDrag = false;
    if (this.hot(4, 26, 512, 320)) {
      this.cursor = 'cursor_hand';
      const tx = Math.floor((this.input.mx - 4) / 2);
      const ty = Math.floor((this.input.my - 26) / 2);
      this.describe(ty * W + tx);
      if (this.input.pressed) this.mapDrag = true;
      if (this.mapDrag && this.input.down) {
        this.cx = Math.max(0, Math.min(W - EDIT_COLS, tx - EDIT_COLS / 2));
        this.cy = Math.max(0, Math.min(H - EDIT_ROWS, ty - EDIT_ROWS / 2));
      }
    }
  }

  private describe(i: number): void {
    const w = this.sim.world;
    if (i < 0 || i >= N) return;
    const parts = [`${i % W},${Math.floor(i / W)}`, STRUCT_NAMES[w.struct[i]]];
    const t = w.type[i];
    if (t !== NONE) {
      if (t <= BARRIER) {
        parts.push(`${TYPE_LABELS[t]} ×${w.pack[i]}`);
        if (w.state[i]) parts.push(STATE_NAMES[w.state[i]]);
        const id = w.lin[i];
        parts.push(id ? `L${id} ${this.changeLabel(id)}` : 'normal');
      } else parts.push(TYPE_LABELS[t]);
    }
    parts.push(`O2 ${Math.round((w.oxygen[i] * 100) / OXYGEN_MAX)}%`);
    this.status = parts.join(' · ');
  }

  private drawLayers(): void {
    const s = this.screen;
    this.window(521, 12, 118, 204, 'Layers');
    let y = 27;
    LAYERS.forEach((l, k) => {
      const on = l.id === this.layer;
      if (on) s.rect(523, y, 114, 17, P('title'));
      sprite(s, ART.icons, l.icon, 525, y);
      drawText(s, 545, y + 5, l.label, on ? P('white') : P('black'));
      drawText(s, 628, y + 5, String(k + 1), on ? P('title_hi') : P('shadow'));
      if (this.hot(523, y, 114, 17)) {
        this.tip = `Show ${l.label.toLowerCase()} (key ${k + 1})`;
        if (this.input.pressed) this.layer = l.id;
      }
      y += 17;
    });
    for (const l of LATER_LAYERS) {
      sprite(s, ART.icons, l.icon, 525, y);
      // grey the icon out: these layers are not simulated yet
      for (let yy = 0; yy < 16; yy++) for (let xx = yy & 1; xx < 16; xx += 2) s.set(525 + xx, y + yy, P('face'));
      drawText(s, 545, y + 5, l.label, P('shadow'));
      if (this.hot(523, y, 114, 17)) this.tip = `${l.label}: not in this build`;
      y += 17;
    }
  }

  private drawLog(): void {
    const s = this.screen;
    const w = this.sim.world;
    this.window(521, 218, 118, 131, 'Extinction log');
    const n = w.extinct.length;
    if (n === 0) {
      drawText(s, 527, 238, 'No lineage has', P('dark'));
      drawText(s, 527, 248, 'been lost yet.', P('dark'));
      return;
    }
    for (let k = 0; k < 6 && k < n; k++) {
      const e = w.extinct[n - 1 - k];
      const y = 233 + k * 19;
      sprite(s, ART.icons, CAUSE_ICON[e.cause], 525, y);
      drawText(s, 545, y, `L${e.lineage} ${CAUSE_TEXT[e.cause]}`, P('black'));
      drawText(s, 545, y + 9, `${Math.floor(e.tick / 365)} y · peak ${e.peak}`, P('dark'));
      if (this.hot(523, y, 114, 18)) this.tip = `L${e.lineage} · ${this.changeLabel(e.lineage)} · lost at ${ageText(e.tick)} · ${CAUSE_TEXT[e.cause]}`;
    }
  }

  private drawEditWindow(): void {
    const s = this.screen;
    const w = this.sim.world;
    const label = LAYERS.find((l) => l.id === this.layer)!.label;
    this.window(1, 351, 218, 116, `Edit · ${label}`);
    if (this.button(4, 366, 'view_examine', 'Examine: point at a tile to read it (E)', this.tool === 'examine')) this.tool = 'examine';
    if (this.button(4, 386, 'event_mutate_here', 'Mutate here: give a group of cells a change (M)', this.tool === 'hit')) this.tool = 'hit';
    if (this.button(4, 406, 'tool_biopsy', 'Biopsy: not in this build', false, true)) void 0;
    if (this.button(4, 426, 'tool_trace', 'Trace: not in this build', false, true)) void 0;
    if (this.button(4, 446, 'tool_measure', 'Measure: not in this build', false, true)) void 0;
    s.rect(25, 365, 194 - 2, 98, P('black'));
    drawEdit(s, 25, 366, w, this.cx, this.cy, EDIT_COLS, EDIT_ROWS, this.layer);
    if (this.hot(25, 366, EDIT_COLS * 16, EDIT_ROWS * 16)) {
      const k = Math.floor((this.input.mx - 25) / 16);
      const j = Math.floor((this.input.my - 366) / 16);
      const i = (this.cy + j) * W + this.cx + k;
      sprite(s, ART.widgets, 'tile_cursor_16', 25 + k * 16, 366 + j * 16);
      this.cursor = this.tool === 'hit' ? 'cursor_crosshair' : 'cursor_examine';
      this.describe(i);
      if (this.input.pressed && this.tool === 'hit') {
        const t = w.type[i];
        if (t !== NONE && t <= BARRIER) this.openPicker(i);
        else this.say('There is no group of lining cells on that tile.');
      }
    }
    if (this.modal?.kind === 'pick') {
      // the group being changed stays marked while its change is chosen
      const k = (this.modal.tile % W) - this.cx;
      const j = Math.floor(this.modal.tile / W) - this.cy;
      if (k >= 0 && j >= 0 && k < EDIT_COLS && j < EDIT_ROWS) sprite(s, ART.widgets, 'tile_cursor_16', 25 + k * 16, 366 + j * 16);
    }
  }

  private drawTree(): void {
    const s = this.screen;
    const w = this.sim.world;
    const L = w.lineages;
    this.window(221, 351, 148, 116, 'Clone tree');
    const X = 224, Y = 365, WD = 142, HT = 99;
    s.rect(X, Y, WD, HT, P('paper'));
    // choose who to show: the largest living lineages, their ancestors, then the most recent losses
    const chosen = new Set<number>([0]);
    const alive: number[] = [];
    for (let id = 1; id < L.count; id++) if (L.died[id] < 0) alive.push(id);
    alive.sort((a, b) => L.tiles[b] - L.tiles[a] || a - b);
    const addWithAncestors = (id: number, limit: number): void => {
      const chain: number[] = [];
      for (let k = id; k !== 0 && !chosen.has(k); k = L.parent[k]) chain.push(k);
      if (chosen.size + chain.length <= limit) for (const k of chain) chosen.add(k);
    };
    for (const id of alive) addWithAncestors(id, 7);
    const rowsMax = alive.length > 6 ? 9 : 10;
    for (let k = w.extinct.length - 1; k >= 0 && chosen.size < rowsMax; k--) addWithAncestors(w.extinct[k].lineage, rowsMax);
    const kids = new Map<number, number[]>();
    for (const id of chosen) {
      if (id === 0) continue;
      let p = L.parent[id];
      while (!chosen.has(p)) p = L.parent[p];
      if (!kids.has(p)) kids.set(p, []);
      kids.get(p)!.push(id);
    }
    const rows: number[] = [];
    const visit = (id: number): void => {
      rows.push(id);
      for (const k of (kids.get(id) ?? []).sort((a, b) => L.born[a] - L.born[b])) visit(k);
    };
    visit(0);
    const span = Math.max(1, w.tick);
    const tx = (t: number): number => X + 5 + Math.floor((t * (WD - 14)) / span);
    const rowY = new Map<number, number>();
    rows.forEach((id, r) => rowY.set(id, Y + 6 + r * 9));
    s.clip(X, Y, WD, HT);
    for (const id of rows) {
      const y = rowY.get(id)!;
      const live = L.died[id] < 0;
      const x0 = tx(L.born[id]);
      const x1 = tx(live ? w.tick : L.died[id]);
      const col = live ? P('black') : P('shadow');
      s.hline(x0, y, x1 - x0 + 1, col);
      if (id !== 0) {
        let p = L.parent[id];
        while (!chosen.has(p)) p = L.parent[p];
        const py = rowY.get(p)!;
        s.vline(x0, Math.min(py, y), Math.abs(py - y) + 1, col);
        sprite(s, ART.widgets, 'node_hit', x0 - 2, y - 2);
      }
      if (live) sprite(s, ART.widgets, 'node_alive', x1 - 3, y - 3, id ? cloneRemap(id) : undefined);
      else sprite(s, ART.widgets, 'node_extinct', x1 - 3, y - 3);
      if (this.hot(X, y - 4, WD, 9)) {
        s.unclip();
        this.tip = id === 0
          ? `Normal tissue · ${comma(L.tiles[0])} tiles`
          : live
            ? `L${id} · ${this.changeLabel(id)} · ${comma(L.tiles[id])} tiles · click to find it`
            : `L${id} · ${this.changeLabel(id)} · lost at ${ageText(L.died[id])} (${CAUSE_TEXT[L.cause[id]]})`;
        if (this.input.pressed && live && id !== 0 && this.focusLineage(id)) this.layer = 'clones';
        s.clip(X, Y, WD, HT);
      }
    }
    s.unclip();
    const hidden = alive.length - rows.filter((id) => id !== 0 && L.died[id] < 0).length;
    if (hidden > 0) drawText(s, X + 3, Y + HT - 9, `+${hidden} smaller alive`, P('dark'));
  }

  private drawRun(): void {
    const s = this.screen;
    const sim = this.sim;
    const w = sim.world;
    const L = w.lineages;
    const R = RUN;
    this.window(R.x, R.y, R.w, R.h, `Run · seed ${(sim.tape.seeds[0] >>> 0).toString(16).padStart(8, '0')}`);

    // ---- the tape's timeline, the full width of the window
    const X = R.trackX, WD = R.trackW, TY = R.trackY;
    const span = Math.max(365, sim.end);
    const tx = (t: number): number => X + Math.floor((t * (WD - 1)) / span);
    drawText(s, X, TY - 16, 'age 0', P('dark'));
    const endLabel = `age ${Math.floor(span / 365)}`;
    drawText(s, X + WD - textWidth(endLabel), TY - 16, endLabel, P('dark'));
    for (let x = X; x < X + WD; x += 8) sprite(s, ART.widgets, 'timeline_track', x, TY);
    // marks: the latest few dozen events, actions on top
    const from = Math.max(0, this.events.length - 60);
    for (let k = from; k < this.events.length; k++) {
      const e = this.events[k];
      if (e.kind === 'born') continue;
      const name = e.kind === 'action' ? 'mark_action' : e.kind === 'lost' ? 'mark_snapshot' : 'mark_event';
      const [, mh] = spriteSize(ART.widgets, name);
      sprite(s, ART.widgets, name, tx(e.tick) - 2, TY - mh + 2);
    }
    for (const m of sim.tape.marks) sprite(s, ART.widgets, 'mark_bookmark', tx(m.t) - 2, TY - 4);
    sprite(s, ART.widgets, 'playhead', tx(w.tick) - 3, TY - 8);
    if (this.hot(X, TY - 18, WD, 28)) {
      const t = Math.round(((this.input.mx - X) * span) / (WD - 1));
      const near = this.events.find((e) => e.kind !== 'born' && Math.abs(tx(e.tick) - this.input.mx) <= 2);
      this.tip = near ? `${ageText(near.tick)}: ${near.text}` : `Go to ${ageText(Math.min(t, sim.end))}`;
      if (this.input.pressed) this.seekTo(t, t < w.tick ? 'Rewinding' : 'Playing forward');
    }

    // ---- transport: back a year, then the three ways to play. Play turns into pause while the run is going.
    const running = !this.paused;
    if (this.bigButton(R.backX, R.buttonY, 'replay_rewind', 'Back one year (B)')) this.seekTo(w.tick - 365, 'Rewinding a year');
    if (this.bigButton(R.playX, R.buttonY, running ? 'time_pause' : 'time_play', running ? 'Pause (Space)' : 'Play: 4 months a second (Space)')) {
      if (running) this.togglePause();
      else this.play(2);
    }
    if (this.bigButton(R.untilX, R.buttonY, 'time_run_until', 'Play until something happens (U)', running && this.untilEvent)) this.runUntil();
    if (this.bigButton(R.fastX, R.buttonY, 'time_fastest', 'Play as fast as it will go', running && !this.untilEvent && this.speed === 4)) this.play(4);

    // ---- rarity: the dial, its setting in words, and under them a button for each way it turns
    sprite(s, ART.widgets, 'dial_base', R.dialX, R.dialY);
    const top = sim.rules.hit.length - 1;
    sprite(s, ART.widgets, `dial_pointer_${Math.round((w.rarity * 8) / Math.max(1, top))}`, R.dialX, R.dialY);
    drawText(s, R.dialX + 36, R.dialY + 2, 'Rarity', P('black'));
    if (this.hot(R.dialX, R.dialY, R.right - R.dialX, 33)) this.tip = 'Rarity changes how often a new lineage starts, and nothing else';
    const rarity = this.rarityLabels[w.rarity];
    drawText(s, R.right - textWidth(rarity), R.statsY, rarity, P('dark'));
    const turn = (x: number, by: number, tip: string): void => {
      if (this.textButton(x, R.actionY, R.signW, '', tip, R.actionH)) this.setRarity(w.rarity + by);
      const cx = x + (R.signW >> 1);
      const cy = R.actionY + (R.actionH >> 1);
      s.rect(cx - 5, cy - 1, 10, 2, P('black'));
      if (by > 0) s.rect(cx - 1, cy - 5, 2, 10, P('black'));
    };
    turn(R.fewerX, -1, 'Fewer new lineages');
    turn(R.moreX, 1, 'More new lineages');

    // ---- the run so far, and what can be done with it
    let alive = 0;
    for (let id = 1; id < L.count; id++) if (L.died[id] < 0) alive++;
    const room = R.right - textWidth(rarity) - 6 - X;
    let stats = `Lineages ${comma(L.count - 1)} · alive ${alive} · lost ${comma(w.extinct.length)}`;
    if (textWidth(stats) > room) stats = `Lineages ${comma(L.count - 1)} · alive ${alive}`;
    drawText(s, X, R.statsY, stats, P('black'));
    if (this.textButton(R.newX, R.actionY, R.actionW, 'New run', 'Throw every die again and start over (N)', R.actionH)) this.newRun(this.platform.randomSeed());
    if (this.textButton(R.shareX, R.actionY, R.actionW, 'Share', 'Show this tape as a code to copy', R.actionH)) this.platform.showCode(this.tapeCode());
  }

  private menus(): { title: string; items: MenuItem[] }[] {
    const p = this.platform;
    return [
      {
        title: 'File',
        items: [
          { label: 'New run', key: 'N', run: () => this.newRun(p.randomSeed()) },
          { label: 'Save', key: 'S', run: () => this.save() },
          { label: 'Load', key: 'L', run: () => this.load('toc.save') },
          { label: 'Resume last session', run: () => this.load('toc.auto') },
          { label: 'Share this tape…', run: () => p.showCode(this.tapeCode()) },
          { label: 'Open a tape code…', run: () => p.askCode() },
        ],
      },
      {
        title: 'Run',
        items: [
          { label: this.paused ? 'Play' : 'Pause', key: 'Space', run: () => this.togglePause() },
          { label: 'Slower', key: '-', run: () => (this.speed = Math.max(1, this.speed - 1)) },
          { label: 'Faster', key: '+', run: () => (this.speed = Math.min(4, this.speed + 1)) },
          { label: 'Run until something happens', key: 'U', run: () => this.runUntil() },
          { label: 'Back one year', key: 'B', run: () => this.seekTo(this.sim.world.tick - 365, 'Rewinding a year') },
          { label: 'Back to the start', run: () => this.seekTo(0, 'Rewinding') },
          { label: 'Re-roll the free dice', key: 'R', run: () => this.reroll() },
          { label: 'Bookmark this moment', run: () => { this.sim.mark(ageText(this.sim.world.tick)); this.say('Bookmarked.'); } },
        ],
      },
      {
        title: 'Layers',
        items: LAYERS.map((l, k) => ({ label: l.label, key: String(k + 1), checked: this.layer === l.id, run: () => (this.layer = l.id) })),
      },
      {
        title: 'Options',
        items: [
          { label: 'Colour-blind-safe palette', checked: this.colourBlind, run: () => (this.colourBlind = !this.colourBlind) },
          { label: 'Rarity: fewer lineages', run: () => this.setRarity(this.sim.world.rarity - 1) },
          { label: 'Rarity: more lineages', run: () => this.setRarity(this.sim.world.rarity + 1) },
          // A held die keeps its stream when the others are re-rolled. The layout die is thrown once.
          ...STREAM_NAMES.slice(1).map((name, k) => ({
            label: `Hold the ${name} die`,
            checked: (this.held & (2 << k)) !== 0,
            run: () => void (this.held ^= 2 << k),
          })),
        ],
      },
      {
        title: 'Help',
        items: [
          { label: 'About this build', run: () => (this.modal = { kind: 'text', title: 'SimCancer · first playable', lines: about(this.rules) }) },
          { label: 'Keys', run: () => (this.modal = { kind: 'text', title: 'Keys', lines: KEYS }) },
          { label: 'Title screen', run: () => { this.paused = true; this.title = true; } },
        ],
      },
    ];
  }

  private menuX: number[] = [];

  private drawMenuBar(): void {
    const s = this.screen;
    for (let x = 0; x < 640; x += 8) sprite(s, ART.widgets, 'menubar', x, 0);
    const menus = this.menus();
    let x = 6;
    this.menuX = [];
    menus.forEach((m, k) => {
      const wd = textWidth(m.title) + 8;
      this.menuX.push(x - 4);
      const open = this.menuOpen === k;
      if (open) s.rect(x - 4, 1, wd, 9, P('title'));
      drawText(s, x, 2, m.title, open ? P('white') : P('black'));
      const canOpen = !this.modal && !this.busy;
      if (canOpen && this.over(x - 4, 0, wd, 11)) {
        if (this.input.pressed) this.menuOpen = open ? -1 : k;
        else if (this.menuOpen >= 0) this.menuOpen = k;
      }
      x += wd + 4;
    });
    const note = this.rules.placeholder ? 'Bench rules · placeholder, not biology' : `Rules ${this.sim.tape.rules}`;
    drawText(s, 640 - textWidth(note) - 6, 2, note, this.rules.placeholder ? P('alert') : P('dark'));
  }

  private drawMenu(): void {
    const s = this.screen;
    const m = this.menus()[this.menuOpen];
    const x = this.menuX[this.menuOpen];
    const wd = Math.max(...m.items.map((it) => textWidth(it.label) + (it.key ? textWidth(it.key) + 18 : 0))) + 28;
    const ht = m.items.length * 11 + 4;
    s.rect(x + 2, 13, wd, ht, P('dark'));
    s.rect(x, 11, wd, ht, P('black'));
    bevel(s, x + 1, 12, wd - 2, ht - 2);
    let inside = false;
    m.items.forEach((it, k) => {
      const y = 14 + k * 11;
      const over = this.over(x + 1, y, wd - 2, 11);
      if (over) {
        inside = true;
        s.rect(x + 2, y, wd - 4, 10, P('title'));
      }
      const col = over ? P('white') : P('black');
      if (it.checked) drawText(s, x + 5, y + 1, '•', col);
      drawText(s, x + 14, y + 1, it.label, col);
      if (it.key) drawText(s, x + wd - textWidth(it.key) - 6, y + 1, it.key, over ? P('title_hi') : P('shadow'));
      if (over && this.input.pressed) {
        this.menuOpen = -1;
        it.run();
        this.eatClick();
      }
    });
    if (this.input.pressed && !inside && this.input.my > 11) this.menuOpen = -1;
  }

  private drawStatus(now: number): void {
    const s = this.screen;
    const w = this.sim.world;
    for (let x = 0; x < 640; x += 8) sprite(s, ART.widgets, 'statusbar', x, 469);
    const left = `Age ${ageText(w.tick)} · day ${comma(w.tick)}`;
    let x = drawText(s, 4, 471, left, P('black')) + 6;
    for (let k = 1; k <= 4; k++) {
      sprite(s, ART.widgets, !this.paused && (this.untilEvent || this.speed >= k) ? 'pip_on' : 'pip_off', x, 472);
      x += 6;
    }
    x += 4;
    if (w.tick < this.sim.end) x = drawText(s, x, 471, `replaying · tape runs to ${ageText(this.sim.end)}`, P('info')) + 6;
    const text = this.status || (now < this.toastUntil ? this.toast : this.paused ? 'Paused' : '');
    const room = Math.floor((640 - x - 6) / 6);
    const shown = [...text].length > room ? [...text].slice(0, Math.max(0, room - 1)).join('') + '…' : text;
    drawText(s, 640 - textWidth(shown) - 4, 471, shown, this.status ? P('dark') : P('black'));
  }

  /** The latest message, across the top of the map, so it is seen wherever the pointer is. */
  private drawBanner(): void {
    const s = this.screen;
    const room = Math.floor(500 / 6);
    const text = [...this.toast].length > room ? [...this.toast].slice(0, room - 1).join('') + '…' : this.toast;
    const wd = textWidth(text) + 10;
    const x = 4 + Math.floor((512 - wd) / 2);
    s.rect(x, 29, wd, 13, P('black'));
    s.rect(x + 1, 30, wd - 2, 11, P('paper'));
    drawText(s, x + 5, 32, text, P('black'));
  }

  private drawTip(): void {
    const s = this.screen;
    const wd = textWidth(this.tip) + 8;
    let x = this.input.mx + 10;
    let y = this.input.my + 14;
    if (x + wd > 638) x = 638 - wd;
    if (x < 2) x = 2;
    if (y + 13 > 468) y = this.input.my - 16;
    s.rect(x, y, wd, 13, P('black'));
    s.rect(x + 1, y + 1, wd - 2, 11, P('select'));
    drawText(s, x + 4, y + 3, this.tip, P('black'));
  }

  private drawBusy(): void {
    const s = this.screen;
    const b = this.busy!;
    const x = 220, y = 210, wd = 200, ht = 52;
    this.window(x, y, wd, ht, b.label);
    const total = Math.max(1, b.target - b.from);
    const done = Math.max(0, Math.min(total, this.sim.world.tick - b.from));
    s.rect(x + 10, y + 22, wd - 20, 10, P('black'));
    s.rect(x + 11, y + 23, wd - 22, 8, P('grey4'));
    s.rect(x + 11, y + 23, Math.floor(((wd - 22) * done) / total), 8, P('title'));
    drawText(s, x + 10, y + 38, `${ageText(this.sim.world.tick)} of ${ageText(b.target)}`, P('black'));
  }

  private drawModal(): void {
    const s = this.screen;
    const m = this.modal!;
    if (m.kind === 'text') {
      const wd = Math.max(200, Math.max(...m.lines.map((l) => textWidth(l))) + 24, textWidth(m.title) + 40);
      const ht = m.lines.length * 10 + 46;
      const x = Math.floor((640 - wd) / 2);
      const y = Math.floor((480 - ht) / 2);
      this.window(x, y, wd, ht, m.title);
      m.lines.forEach((l, k) => drawText(s, x + 12, y + 20 + k * 10, l, P('black')));
      this.block = false;
      if (this.textButton(x + wd - 52, y + ht - 20, 44, 'OK')) {
        this.modal = null;
        this.eatClick();
      }
      this.block = true;
      return;
    }
    this.drawPicker(m);
  }

  // ------------------------------------------------------------------ the "Mutate here" picker

  /** A click that has done its work must not also land on whatever is drawn after it this frame. */
  private eatClick(): void {
    this.input = { ...this.input, pressed: false };
  }

  private openPicker(tile: number): void {
    const changes = this.sim.rules.src.changes;
    let sel = this.lastPick;
    if (sel < 0 || sel >= changes.length) {
      // start on the first change that does something, which makes a better first picture
      sel = Math.max(0, changes.findIndex((c) => Object.values(c.mods).some((v) => v !== 0)));
    }
    this.modal = { kind: 'pick', tile, sel, top: 0 };
    this.lastRowClick = { row: -1, at: 0 };
    this.eatClick();
  }

  private pickKey(k: string): void {
    const m = this.modal;
    if (!m || m.kind !== 'pick') return;
    const last = this.sim.rules.src.changes.length - 1;
    if (k === 'Escape') this.modal = null;
    else if (k === 'Enter') this.applyPick();
    else if (k === 'ArrowUp') m.sel = Math.max(0, m.sel - 1);
    else if (k === 'ArrowDown') m.sel = Math.min(last, m.sel + 1);
    else if (k === 'PageUp') m.sel = Math.max(0, m.sel - PICK.rows);
    else if (k === 'PageDown') m.sel = Math.min(last, m.sel + PICK.rows);
    else if (k === 'Home') m.sel = 0;
    else if (k === 'End') m.sel = last;
  }

  private applyPick(): void {
    const m = this.modal;
    if (!m || m.kind !== 'pick') return;
    const c = this.sim.rules.src.changes[m.sel];
    this.modal = null;
    this.lastPick = m.sel;
    const before = this.sim.world.lineages.count;
    this.act({ t: 0, a: 'hit', x: m.tile % W, y: Math.floor(m.tile / W), c: c.id }, `You gave a group a change: ${c.name ?? c.label}.`);
    if (this.sim.world.lineages.count > before) this.layer = 'clones';
  }

  /** How strongly a change moves one modifier, as one to three pips against the strongest in the file. */
  private pips(change: number, mod: number): number {
    const rules = this.sim.rules;
    const v = Math.abs(rules.changeMods[change * MOD_COUNT + mod]);
    if (v === 0) return 0;
    if (mod === MOD_CROWD || mod === MOD_SPREAD || mod === MOD_INVADE) return 1; // on or off
    let max = 0;
    for (let c = 0; c < rules.src.changes.length; c++) max = Math.max(max, Math.abs(rules.changeMods[c * MOD_COUNT + mod]));
    return v * 3 > max * 2 ? 3 : v * 3 > max ? 2 : 1;
  }

  private drawPicker(m: Extract<NonNullable<Modal>, { kind: 'pick' }>): void {
    const s = this.screen;
    const rules = this.sim.rules;
    const changes = rules.src.changes;
    const w = this.sim.world;
    const lay = pickLayout(changes.length);
    const { x, y, w: wd, h: ht, shown, listH, aboutH } = lay;
    // keep the chosen row inside the rows on show
    m.sel = Math.max(0, Math.min(changes.length - 1, m.sel));
    m.top = Math.max(0, Math.min(changes.length - shown, Math.min(m.sel, Math.max(m.top, m.sel - shown + 1))));
    const c = changes[m.sel];
    const t = w.type[m.tile];
    this.window(x, y, wd, ht, `Mutate here · ${TYPE_LABELS[t] ?? 'cells'} at ${m.tile % W},${Math.floor(m.tile / W)}`);
    this.block = false;

    // ---- the portrait
    const px = x + 12, py = y + 20;
    const side = PICK.portrait;
    s.rect(px - 2, py - 2, side + 4, side + 4, P('black'));
    bevel(s, px - 1, py - 1, side + 2, side + 2, true);
    sprite(s, ART.portraits, c.picture && ART.portraits.frames[c.picture] ? c.picture : 'generic', px, py);

    // ---- what it changes, under the portrait
    let ey = py + side + 6;
    drawText(s, px - 2, ey, 'What it changes', P('dark'));
    ey += 11;
    let any = false;
    for (let k = 0; k < MOD_COUNT; k++) {
      const n = this.pips(m.sel, k);
      if (n === 0) continue;
      any = true;
      drawText(s, px - 2, ey, MOD_LABEL[k], P('black'));
      const graded = !(k === MOD_CROWD || k === MOD_SPREAD || k === MOD_INVADE);
      for (let i = 0; i < (graded ? 3 : 1); i++) sprite(s, ART.widgets, i < n ? 'pip_on' : 'pip_off', px + side - 16 + i * 6, ey + 1);
      if (this.hot(px - 2, ey - 1, side + 4, 10)) {
        this.tip = graded
          ? 'Pips compare this change with the others in these rules. The numbers behind them are estimates'
          : 'This change switches it on';
      }
      ey += 10;
    }
    if (!any) drawText(s, px - 2, ey, 'Nothing at all', P('black'));
    const share = (c.weight * 100) / Math.max(1, rules.changeTotal);
    const fy = y + 18 + listH - 21;
    drawText(s, px - 2, fy, 'Arising by chance', P('dark'));
    drawText(s, px - 2, fy + 10, `${share >= 10 ? Math.round(share) : share.toFixed(1)}% of changes`, P('black'));

    // ---- the changes to choose from
    const lx = lay.listX, ly = lay.listY, lw = lay.listW;
    s.rect(lx, ly, lw, listH, P('black'));
    bevel(s, lx + 1, ly + 1, lw - 2, listH - 2, true, P('paper'));
    for (let r = 0; r < shown; r++) {
      const k = m.top + r;
      const ch = changes[k];
      const ry = lay.rowY(r);
      const on = k === m.sel;
      const over = this.hot(lx + 2, ry, lw - 4, PICK.row);
      if (on) s.rect(lx + 2, ry, lw - 4, PICK.row, P('title'));
      else if (over) s.rect(lx + 2, ry, lw - 4, PICK.row, P('eos1'));
      const icon = ch.icon && ART.icons.frames[ch.icon] ? ch.icon : 'event_mutate_here';
      if (on) s.rect(lx + 3, ry, 18, PICK.row, P('paper'));
      sprite(s, ART.icons, icon, lx + 4, ry);
      drawText(s, lx + 26, ry + 4, ch.name ?? clip(ch.label, 44), on ? P('white') : P('black'));
      if (ch.group) drawText(s, lx + lw - 8 - textWidth(ch.group), ry + 4, ch.group, on ? P('eos2') : P('shadow'));
      if (over && this.input.pressed) {
        const now = this.platform.now();
        const twice = this.lastRowClick.row === k && now - this.lastRowClick.at < 450;
        this.lastRowClick = { row: k, at: now };
        m.sel = k;
        if (twice) {
          this.applyPick();
          this.block = true;
          return;
        }
      }
    }
    if (changes.length > shown) {
      // more changes than rows: two small buttons walk the list
      if (this.textButton(lx + lw - 20, ly + 3, 16, '↑', 'Earlier in the list') && m.top > 0) m.sel = Math.min(m.sel, --m.top + shown - 1);
      if (this.textButton(lx + lw - 20, ly + listH - 17, 16, '↓', 'Later in the list') && m.top < changes.length - shown) m.sel = Math.max(m.sel, ++m.top);
    }

    // ---- the description
    const ax = x + 10, ay = lay.aboutY;
    s.rect(ax, ay, wd - 20, aboutH, P('black'));
    bevel(s, ax + 1, ay + 1, wd - 22, aboutH - 2, true, P('paper'));
    drawText(s, ax + 7, ay + 5, c.name ?? clip(c.label, 60), P('black'), true);
    const about = c.about ?? `${c.label.charAt(0).toUpperCase()}${c.label.slice(1)}.${rules.src.placeholder ? ' These rules are a placeholder that exercises the engine. They are not biology.' : ''}`;
    wrap(about, PICK.aboutChars).slice(0, PICK.aboutLines).forEach((l, k) => drawText(s, ax + 7, ay + 17 + k * 10, l, P('black')));

    // ---- the two buttons
    const by = lay.buttonY;
    drawText(s, x + 12, by + 3, 'It opens a new lineage on the tape.', P('dark'));
    if (this.textButton(lay.cancelX, by, lay.buttonW, 'Cancel', 'Leave this group as it is (Esc)')) {
      this.modal = null;
      this.eatClick();
    } else if (this.textButton(lay.mutateX, by, lay.buttonW, 'Mutate', 'Give this group the chosen change (Enter)')) {
      this.applyPick();
      this.eatClick();
    }
    this.block = true;
  }
}

/** Shortens text to n characters, ending in an ellipsis when something was cut. */
function clip(text: string, n: number): string {
  const ch = [...text];
  return ch.length > n ? ch.slice(0, n - 1).join('') + '…' : text;
}

export function wrap(text: string, width: number): string[] {
  const out: string[] = [];
  let line = '';
  for (const word of text.split(/\s+/)) {
    if ((line + ' ' + word).trim().length > width) {
      out.push(line);
      line = word;
    } else line = (line + ' ' + word).trim();
  }
  if (line) out.push(line);
  return out;
}

const about = (rules: Rules): string[] => [
  'A slice of breast tissue: a duct branching into a lobule,',
  'in stroma and fat. Lineages of cells arise, compete and',
  'mostly disappear. Every run is a risk that replays exactly.',
  '',
  ...(rules.placeholder
    ? [
        `This build runs on ${rules.id.toUpperCase()} RULES, a placeholder that`,
        'exercises the engine: generic lineages under an oxygen limit.',
        'They are not biology and say nothing about any real tissue.',
      ]
    : [
        `This build runs on the ${rules.tissue} rules, version ${rules.version}.`,
        'The mechanisms are drawn from published work. The numbers are',
        'first estimates. It is not a risk calculator and predicts',
        'nothing about any person.',
      ]),
  '',
  'Working: map, layers, examine, mutate here with a portrait of each',
  'change, clone tree, extinction log, the myoepithelial layer and',
  'invasion, rewind, branch, re-roll, save, load, share.',
  'Not yet: immune cells, acidity, vessels that grow, treatment.',
];

const KEYS = [
  'Space      play or pause',
  '+  -       faster, slower',
  'U          run until something happens',
  'B          back one year',
  'R          re-roll the dice that are not held',
  '1 2 3 4    structure, clones, oxygen, pressure',
  'E  M       examine, mutate here',
  'Up Down    in the mutate picker: browse; Enter mutates, Esc cancels',
  'Arrows     move the edit view',
  'S  L  N    save, load, new run',
];

export { DEBRIS };
