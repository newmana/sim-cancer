// The interface, driven headless: the same App the browser shows, fed input frame by frame.
import { describe, expect, it } from 'vitest';
import { App, MOD_LABEL, PICK, pickLayout, wrap, type Input, type Platform } from '../src/app/app';
import { ART } from '../src/app/gfx';
import { CHANGE_TEXT_LIMITS, validateRules, type Rules } from '../src/core/rules';
import { BARRIER, MOD_COUNT, NONE, W } from '../src/core/world';
import { BENCH_RULES } from '../src/rules/bench';
import { BREAST_RULES, DEFAULT_RARITY, RARITY_LABELS } from '../src/rules/breast';

type Picker = { kind: 'pick'; tile: number; sel: number; top: number } | { kind: 'text' } | null;
const modalOf = (app: App): Picker => (app as unknown as { modal: Picker }).modal;

function play(rules: Rules = BREAST_RULES) {
  let clock = 0;
  const store = new Map<string, string>();
  const platform: Platform = {
    now: () => (clock += 0.2),
    randomSeed: () => 7,
    store: (k, v) => void store.set(k, v),
    fetch: (k) => store.get(k) ?? null,
    showCode: () => {},
    askCode: () => {},
  };
  const app = new App(rules, platform, DEFAULT_RARITY, RARITY_LABELS);
  const input: Input = { mx: 320, my: 240, down: false, pressed: false, keys: [] };
  const frame = (over: Partial<Input> = {}): void => {
    Object.assign(input, { pressed: false, keys: [] }, over);
    clock += 16;
    app.frame(input);
  };
  /** Press at a point, keep the button down for a few frames as a hand does, then let go. */
  const click = (mx: number, my: number, hold = 3): void => {
    frame({ mx, my, pressed: true, down: true });
    for (let k = 0; k < hold; k++) frame();
    frame({ down: false });
  };
  frame();
  frame({ keys: ['Enter'] }); // leave the opening picture
  frame();
  /** Chooses the mutate tool and clicks the first group of lining cells in the edit view. */
  const openPicker = (): number => {
    frame({ keys: ['m'] });
    const w = app.sim.world;
    for (let j = 0; j < 6; j++) {
      for (let k = 0; k < 12; k++) {
        const i = (app.cy + j) * W + app.cx + k;
        if (w.type[i] !== NONE && w.type[i] <= BARRIER) {
          click(25 + k * 16 + 8, 366 + j * 16 + 8, 0);
          return i;
        }
      }
    }
    throw new Error('no lining in the edit view');
  };
  return { app, frame, click, openPicker };
}

describe('choosing a change leaves the chosen group where it was', () => {
  // The picker sits over the map, and the map moves the edit view while the button is held on
  // it. A click that chose a change used to carry through to the map on the next frame and
  // move the view to wherever the pointer happened to be.
  const lay = pickLayout(BREAST_RULES.changes.length);
  const row = (n: number): [number, number] => [lay.listX + 60, lay.rowY(n) + 8];

  it('with the Mutate button', () => {
    const g = play();
    const tile = g.openPicker();
    const view = [g.app.cx, g.app.cy];
    const L = g.app.sim.world.lineages;
    const before = L.count;
    expect(modalOf(g.app)).toMatchObject({ kind: 'pick', tile });
    g.click(...row(3));
    expect(modalOf(g.app)).toMatchObject({ kind: 'pick', sel: 3 }); // one click chooses, it does not apply
    expect(L.count).toBe(before);
    g.click(lay.mutateX + 4, lay.buttonY + 7); // this corner of the button lies over the map
    expect(modalOf(g.app)).toBeNull();
    expect(L.count).toBe(before + 1);
    expect(g.app.sim.world.lin[tile]).toBe(before);
    expect(L.change[before]).toBe(3);
    expect([g.app.cx, g.app.cy]).toEqual(view);
  });

  it('with a double click on its row', () => {
    const g = play();
    const tile = g.openPicker();
    const view = [g.app.cx, g.app.cy];
    const before = g.app.sim.world.lineages.count;
    g.click(...row(6), 0);
    g.click(...row(6));
    expect(modalOf(g.app)).toBeNull();
    expect(g.app.sim.world.lin[tile]).toBe(before);
    expect(g.app.sim.world.lineages.change[before]).toBe(6);
    expect([g.app.cx, g.app.cy]).toEqual(view);
  });

  it('with the keyboard', () => {
    const g = play();
    const tile = g.openPicker();
    const view = [g.app.cx, g.app.cy];
    const before = g.app.sim.world.lineages.count;
    g.frame({ keys: ['Home', 'ArrowDown', 'ArrowDown', 'ArrowUp'] });
    expect(modalOf(g.app)).toMatchObject({ sel: 1 });
    g.frame({ keys: ['Enter'] });
    expect(g.app.sim.world.lin[tile]).toBe(before);
    expect(g.app.sim.world.lineages.change[before]).toBe(1);
    expect([g.app.cx, g.app.cy]).toEqual(view); // the arrows chose a change; they did not move the view
  });

  it('and Cancel changes nothing at all', () => {
    const g = play();
    g.openPicker();
    const view = [g.app.cx, g.app.cy];
    const before = g.app.sim.world.lineages.count;
    g.click(lay.cancelX + 30, lay.buttonY + 7);
    expect(modalOf(g.app)).toBeNull();
    expect(g.app.sim.world.lineages.count).toBe(before);
    expect([g.app.cx, g.app.cy]).toEqual(view);
    g.openPicker();
    g.frame({ keys: ['Escape'] });
    expect(modalOf(g.app)).toBeNull();
    expect(g.app.sim.world.lineages.count).toBe(before);
  });

  it('offers the change chosen last time first', () => {
    const g = play();
    g.openPicker();
    g.frame({ keys: ['End', 'Enter'] });
    g.openPicker();
    expect(modalOf(g.app)).toMatchObject({ sel: BREAST_RULES.changes.length - 1 });
  });

  it('a click on a menu item over the map does not move the view either', () => {
    const g = play();
    const view = [g.app.cx, g.app.cy];
    g.click(80, 5, 0); // the Layers menu
    g.click(90, 40); // Oxygen, which lies over the top of the map
    expect(g.app.layer).toBe('oxygen');
    expect([g.app.cx, g.app.cy]).toEqual(view);
  });

  it('while a press that begins on the map still moves it', () => {
    const g = play();
    g.frame({ mx: 204, my: 226, pressed: true, down: true });
    expect([g.app.cx, g.app.cy]).toEqual([94, 97]);
    g.frame({ mx: 304, my: 126 }); // dragging with the button held follows the pointer
    expect([g.app.cx, g.app.cy]).toEqual([144, 47]);
    g.frame({ down: false });
    g.frame({ mx: 104, my: 226 }); // and moving without the button does nothing
    expect([g.app.cx, g.app.cy]).toEqual([144, 47]);
  });
});

describe('the picker has what it needs for every change', () => {
  it('gives each breast change a name, a family, a portrait, an icon and a description that fits', () => {
    const names = new Set<string>();
    for (const c of BREAST_RULES.changes) {
      expect(c.name, `name for ${c.id}`).toBeTruthy();
      expect(c.group, `group for ${c.id}`).toBeTruthy();
      expect(c.about, `about for ${c.id}`).toBeTruthy();
      expect(ART.portraits.frames[c.picture ?? ''], `portrait for ${c.id}`).toBeTruthy();
      expect(ART.icons.frames[c.icon ?? ''], `icon for ${c.id}`).toBeTruthy();
      expect(wrap(c.about!, PICK.aboutChars).length, `lines of description for ${c.id}`).toBeLessThanOrEqual(PICK.aboutLines);
      expect(c.name!.length).toBeLessThanOrEqual(CHANGE_TEXT_LIMITS.name);
      expect(c.group!.length).toBeLessThanOrEqual(CHANGE_TEXT_LIMITS.group);
      // name and family share a row of the list without touching
      expect(26 + (c.name!.length + c.group!.length + 2) * 6 + 8).toBeLessThanOrEqual(pickLayout(1).listW);
      names.add(c.name!);
    }
    expect(names.size).toBe(BREAST_RULES.changes.length);
  });

  it('has a fallback portrait, and every portrait is the size the panel draws', () => {
    expect(ART.portraits.frames.generic).toBeTruthy();
    for (const [name, f] of Object.entries(ART.portraits.frames)) {
      expect([f[2], f[3]], name).toEqual([PICK.portrait, PICK.portrait]);
    }
  });

  it('has a few words for each modifier', () => {
    expect(MOD_LABEL.length).toBe(MOD_COUNT);
    for (const l of MOD_LABEL) expect(l.length * 6).toBeLessThanOrEqual(PICK.portrait - 22);
  });

  it('draws every change of both rule sets, and a list too long to show at once', () => {
    const long: Rules = structuredClone(BENCH_RULES);
    for (let k = 0; k < 12; k++) long.changes.push({ id: `extra-${k}`, label: `an extra change, number ${k}`, weight: 1, mods: {} });
    for (const rules of [BREAST_RULES, BENCH_RULES, long]) {
      const g = play(rules);
      g.openPicker();
      g.frame({ keys: ['Home'] });
      for (let k = 0; k < rules.changes.length; k++) {
        g.frame();
        expect(modalOf(g.app)).toMatchObject({ sel: k });
        g.frame({ keys: ['ArrowDown'] });
      }
      const m = modalOf(g.app) as { top: number; sel: number };
      expect(m.sel).toBe(rules.changes.length - 1);
      expect(m.top).toBe(Math.max(0, rules.changes.length - PICK.rows)); // the list followed the choice
      g.frame({ keys: ['PageUp', 'PageUp', 'PageDown', 'Enter'] });
      expect(modalOf(g.app)).toBeNull();
    }
  });

  it('is refused by the rules check when its words are missing or too long', () => {
    const bad: Rules = structuredClone(BREAST_RULES);
    bad.changes[1].about = 'x'.repeat(CHANGE_TEXT_LIMITS.about + 1);
    bad.changes[2].name = '';
    const problems = validateRules(bad).join('\n');
    expect(problems).toMatch(/breast-pik3ca: about is longer than/);
    expect(problems).toMatch(/breast-pten: name must be text/);
    expect(validateRules(BREAST_RULES)).toEqual([]);
  });
});
