// An indexed-colour drawing surface, and the art pack decoded onto surfaces.
// The whole screen is one 640 x 480 surface of palette indices, as on a VGA card;
// colour only appears at the last step, when the shell looks each index up in the palette.

import { fromBase64, sheetPixels, type Frames, type SheetData } from '../assets/pack';
import { PACK } from '../assets/pack.gen';

export class Surface {
  readonly w: number;
  readonly h: number;
  readonly data: Uint8Array;
  private cx0 = 0;
  private cy0 = 0;
  private cx1: number;
  private cy1: number;

  constructor(w: number, h: number, data?: Uint8Array) {
    this.w = w;
    this.h = h;
    this.data = data ?? new Uint8Array(w * h);
    this.cx1 = w;
    this.cy1 = h;
  }

  clip(x: number, y: number, w: number, h: number): void {
    this.cx0 = Math.max(0, x);
    this.cy0 = Math.max(0, y);
    this.cx1 = Math.min(this.w, x + w);
    this.cy1 = Math.min(this.h, y + h);
  }

  unclip(): void {
    this.cx0 = 0;
    this.cy0 = 0;
    this.cx1 = this.w;
    this.cy1 = this.h;
  }

  set(x: number, y: number, c: number): void {
    if (x >= this.cx0 && y >= this.cy0 && x < this.cx1 && y < this.cy1) this.data[y * this.w + x] = c;
  }

  rect(x: number, y: number, w: number, h: number, c: number): void {
    const x0 = Math.max(this.cx0, x);
    const y0 = Math.max(this.cy0, y);
    const x1 = Math.min(this.cx1, x + w);
    const y1 = Math.min(this.cy1, y + h);
    if (x1 <= x0) return;
    for (let yy = y0; yy < y1; yy++) this.data.fill(c, yy * this.w + x0, yy * this.w + x1);
  }

  hline(x: number, y: number, n: number, c: number): void {
    this.rect(x, y, n, 1, c);
  }

  vline(x: number, y: number, n: number, c: number): void {
    this.rect(x, y, 1, n, c);
  }

  frame(x: number, y: number, w: number, h: number, c: number): void {
    this.rect(x, y, w, 1, c);
    this.rect(x, y + h - 1, w, 1, c);
    this.rect(x, y, 1, h, c);
    this.rect(x + w - 1, y, 1, h, c);
  }

  line(x0: number, y0: number, x1: number, y1: number, c: number): void {
    const dx = Math.abs(x1 - x0);
    const dy = -Math.abs(y1 - y0);
    const sx = x0 < x1 ? 1 : -1;
    const sy = y0 < y1 ? 1 : -1;
    let e = dx + dy;
    for (;;) {
      this.set(x0, y0, c);
      if (x0 === x1 && y0 === y1) break;
      const e2 = 2 * e;
      if (e2 >= dy) {
        e += dy;
        x0 += sx;
      }
      if (e2 <= dx) {
        e += dx;
        y0 += sy;
      }
    }
  }

  /** Copies a rectangle of another surface. Index 0 is transparent. An optional table recolours it. */
  blit(src: Surface, sx: number, sy: number, sw: number, sh: number, dx: number, dy: number, remap?: Uint8Array): void {
    for (let yy = 0; yy < sh; yy++) {
      const ty = dy + yy;
      if (ty < this.cy0 || ty >= this.cy1) continue;
      const so = (sy + yy) * src.w + sx;
      const to = ty * this.w + dx;
      for (let xx = 0; xx < sw; xx++) {
        const tx = dx + xx;
        if (tx < this.cx0 || tx >= this.cx1) continue;
        const c = src.data[so + xx];
        if (c !== 0) this.data[to + xx] = remap ? remap[c] : c;
      }
    }
  }
}

export interface Sheet {
  surf: Surface;
  frames: Frames;
}

function sheet(d: SheetData & { frames?: Frames }): Sheet {
  return { surf: new Surface(d.w, d.h, sheetPixels(d)), frames: d.frames ?? {} };
}

export const P = (name: string): number => {
  const i = PACK.names[name];
  if (i === undefined) throw new Error('No palette colour named ' + name);
  return i;
};

export const ART = {
  palette: fromBase64(PACK.palette),
  paletteCB: fromBase64(PACK.paletteCB),
  font: sheet(PACK.font),
  icons: sheet(PACK.icons),
  cells: sheet(PACK.cells),
  structure: sheet(PACK.structure),
  widgets: sheet(PACK.widgets),
  cursors: sheet(PACK.cursors),
  logo: sheet(PACK.logo),
  portraits: sheet(PACK.portraits),
  splash: sheet(PACK.splash),
  hotspots: PACK.cursors.hotspots,
  layers: PACK.layers,
  tint: PACK.tint,
  cloneBase: PACK.cloneBase,
  cloneCount: PACK.cloneCount,
};

const FONT_W = PACK.font.cell[0];
const FONT_H = PACK.font.cell[1];
const GLYPH: Record<string, number> = {};
[...PACK.font.chars].forEach((ch, i) => (GLYPH[ch] = i));

export function textWidth(s: string, bold = false): number {
  return [...s].length * (FONT_W + (bold ? 1 : 0));
}

export function drawText(dst: Surface, x: number, y: number, s: string, c: number, bold = false): number {
  const f = ART.font.surf;
  for (const ch of s) {
    const g = GLYPH[ch] ?? GLYPH['?'];
    const gx = (g % PACK.font.perRow) * FONT_W;
    const gy = Math.floor(g / PACK.font.perRow) * FONT_H;
    for (let yy = 0; yy < FONT_H; yy++) {
      for (let xx = 0; xx < FONT_W; xx++) {
        if (f.data[(gy + yy) * f.w + gx + xx] !== 0) {
          dst.set(x + xx, y + yy, c);
          if (bold) dst.set(x + xx + 1, y + yy, c);
        }
      }
    }
    x += FONT_W + (bold ? 1 : 0);
  }
  return x;
}

export function sprite(dst: Surface, sh: Sheet, name: string, x: number, y: number, remap?: Uint8Array): void {
  const f = sh.frames[name];
  if (!f) throw new Error('No sprite named ' + name);
  dst.blit(sh.surf, f[0], f[1], f[2], f[3], x, y, remap);
}

/** A sprite at twice its size, every pixel doubled, as the pack's 32 px icons are made. */
export function spriteDouble(dst: Surface, sh: Sheet, name: string, x: number, y: number): void {
  const f = sh.frames[name];
  if (!f) throw new Error('No sprite named ' + name);
  const src = sh.surf;
  for (let yy = 0; yy < f[3]; yy++) {
    for (let xx = 0; xx < f[2]; xx++) {
      const c = src.data[(f[1] + yy) * src.w + f[0] + xx];
      if (c !== 0) dst.rect(x + xx * 2, y + yy * 2, 2, 2, c);
    }
  }
}

export function spriteSize(sh: Sheet, name: string): number[] {
  const f = sh.frames[name];
  return [f[2], f[3]];
}

/** Raised or sunken 3D panel in the interface greys. */
export function bevel(dst: Surface, x: number, y: number, w: number, h: number, sunk = false, face = P('face')): void {
  const hi = sunk ? P('shadow') : P('hilite');
  const sh = sunk ? P('hilite') : P('shadow');
  dst.rect(x, y, w, h, face);
  dst.hline(x, y, w - 1, hi);
  dst.vline(x, y, h - 1, hi);
  dst.hline(x, y + h - 1, w, sh);
  dst.vline(x + w - 1, y, h, sh);
}

/** Recolouring table that turns the stained-slide tint slots into one clone's three shades. */
const cloneTables = new Map<number, Uint8Array>();
export function cloneRemap(lineage: number): Uint8Array {
  const k = (lineage - 1) % ART.cloneCount;
  let t = cloneTables.get(k);
  if (!t) {
    t = new Uint8Array(256);
    for (let i = 0; i < 256; i++) t[i] = i;
    t[ART.tint.dark] = ART.cloneBase + k * 3;
    t[ART.tint.mid] = ART.cloneBase + k * 3 + 1;
    t[ART.tint.light] = ART.cloneBase + k * 3 + 2;
    cloneTables.set(k, t);
  }
  return t;
}

export function cloneColour(lineage: number, shade: 0 | 1 | 2 = 1): number {
  return ART.cloneBase + ((lineage - 1) % ART.cloneCount) * 3 + shade;
}

const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];

/** Palette index for a layer at strength v (0..255), ordered-dithered between ramp steps. */
export function ramp(layer: string, v: number, x: number, y: number): number {
  const [first, steps] = ART.layers[layer];
  const p = (v < 0 ? 0 : v > 255 ? 255 : v) * (steps - 1) * 16;
  const q = Math.floor(p / 255);
  const step = q >> 4;
  if (step >= steps - 1) return first + steps - 1;
  return first + step + ((q & 15) > BAYER[(y & 3) * 4 + (x & 3)] ? 1 : 0);
}
