// Turns the world into pixels: the whole map at 2 pixels a tile, and a zoomed region at 16.

import {
  AIR, BARRIER, DEBRIS, DIFFERENTIATED, DYING, EPI, F_CLOSED, F_MUSCLE_DOWN, FAT, FIBROBLAST, H, LUMEN,
  LYMPH, MEMBRANE, MUSCLE, NONE, OXYGEN_MAX, PROGENITOR, STATE_NAMES, STEM, STROMA, TYPE_NAMES, VESSEL,
  W, World,
} from '../core/world';
import { ART, cloneColour, cloneRemap, P, ramp, sprite, Surface } from './gfx';

export type Layer = 'structure' | 'clones' | 'oxygen' | 'pressure';
export const LAYERS: { id: Layer; label: string; icon: string }[] = [
  { id: 'structure', label: 'Structure', icon: 'layer_structure' },
  { id: 'clones', label: 'Clones', icon: 'layer_clone_identity' },
  { id: 'oxygen', label: 'Oxygen', icon: 'layer_oxygen' },
  { id: 'pressure', label: 'Pressure', icon: 'layer_pressure' },
];
export const LATER_LAYERS: { label: string; icon: string }[] = [
  { label: 'Acidity', icon: 'layer_acidity' },
  { label: 'Nutrients', icon: 'layer_nutrients' },
  { label: 'Immune', icon: 'layer_immune_density' },
  { label: 'Blood', icon: 'layer_blood_supply' },
  { label: 'Growth', icon: 'layer_growth_signal' },
  { label: 'Inflammation', icon: 'layer_inflammation' },
  { label: 'Angiogenic', icon: 'layer_angiogenic_signal' },
];

/** Field strength 0..255 for the two field layers this build can show. */
export function fieldValue(w: World, layer: Layer, i: number): number {
  if (layer === 'oxygen') {
    const v = (w.oxygen[i] * 255) / (OXYGEN_MAX * 0.66);
    return v > 255 ? 255 : v;
  }
  // pressure, for now, is simply how tightly a tile is packed
  const t = w.type[i];
  if (t === NONE || t > BARRIER) return t === DEBRIS ? 40 : 0;
  return w.pack[i] * 63;
}

const hash = (x: number, y: number): number => (Math.imul(x, 73856093) ^ Math.imul(y, 19349663)) & 0xffff;

let C: Record<string, number> | null = null;
function colours(): Record<string, number> {
  if (C) return C;
  const names = [
    'eos0', 'eos1', 'eos2', 'eos3', 'eos4', 'eos5', 'eos7', 'hem3', 'hem4', 'hem6', 'bm', 'blood0', 'blood1', 'blood2',
    'blood3', 'lymph0', 'lymph1', 'fat0', 'mus0', 'mus1', 'mus2', 'air0', 'nec0', 'nec1', 'caf', 'white',
    'grey6', 'grey7', 'grey8', 'grey9', 'grey10', 'grey11', 'grey12', 'grey13', 'grey14', 'grey15', 'black',
  ];
  C = {};
  for (const n of names) C[n] = P(n);
  return C;
}

/** The whole map, one tile to a 2 x 2 block, drawn at (ox, oy). */
export function drawMap(dst: Surface, ox: number, oy: number, w: World, layer: Layer): void {
  const c = colours();
  const d = dst.data;
  const grey = layer === 'clones';
  const field = layer === 'oxygen' || layer === 'pressure';
  for (let y = 0; y < H; y++) {
    const row0 = (oy + y * 2) * dst.w + ox;
    const row1 = row0 + dst.w;
    for (let x = 0; x < W; x++) {
      const i = y * W + x;
      const s = w.struct[i];
      const t = w.type[i];
      let a: number, b: number, e: number, f: number;
      if (field) {
        const v = fieldValue(w, layer, i);
        a = ramp(layer, v, x * 2, y * 2);
        b = ramp(layer, v, x * 2 + 1, y * 2);
        e = ramp(layer, v, x * 2, y * 2 + 1);
        f = ramp(layer, v, x * 2 + 1, y * 2 + 1);
        if (s === MEMBRANE) a = c.black;
        else if (s === VESSEL && layer === 'pressure') a = c.blood2;
      } else {
        const h = hash(x, y);
        if (s === LUMEN) a = b = e = f = grey ? c.grey15 : c.eos0;
        else if (s === AIR) a = b = e = f = grey ? c.grey15 : c.air0;
        else if (s === EPI) a = b = e = f = grey ? c.grey14 : c.eos1;
        else if (s === MEMBRANE) {
          a = f = grey ? c.grey7 : c.bm;
          b = e = grey ? c.grey7 : c.eos5;
        } else if (s === STROMA) {
          const p = grey ? c.grey13 : c.eos1;
          const q = grey ? c.grey12 : c.eos2;
          a = f = p;
          b = h % 3 === 0 ? q : p;
          e = h % 5 === 0 ? q : p;
        } else if (s === VESSEL) {
          if (grey) a = b = e = f = c.grey9;
          else if (w.flags[i] & F_CLOSED) a = b = e = f = c.blood3;
          else {
            a = e = c.blood1;
            b = h % 2 ? c.blood0 : c.blood1;
            f = h % 3 === 0 ? c.blood2 : c.blood1;
          }
        } else if (s === LYMPH) {
          if (grey) a = b = e = f = c.grey11;
          else {
            a = f = c.lymph1;
            b = e = c.lymph0;
          }
        } else if (s === FAT) {
          a = b = e = grey ? c.grey14 : c.fat0;
          f = h % 7 === 0 ? (grey ? c.grey13 : c.eos2) : a;
        } else {
          a = b = grey ? c.grey11 : c.mus0;
          e = f = grey ? c.grey10 : c.mus1;
          if (w.flags[i] & F_MUSCLE_DOWN) {
            b = e;
            e = a;
          }
        }
        if (t !== NONE) {
          if (t <= BARRIER) {
            const id = w.lin[i];
            let m: number, dk: number;
            if (grey) {
              m = id ? cloneColour(id, 1) : c.eos2;
              dk = id ? cloneColour(id, 0) : c.eos3;
            } else {
              m = t === BARRIER ? c.eos5 : c.eos4;
              dk = t === BARRIER ? c.eos7 : t === STEM ? c.hem4 : c.hem3;
              if (w.state[i] === DYING) {
                m = c.eos7;
                dk = c.hem6;
              }
            }
            const pk = w.pack[i];
            a = pk >= 1 ? dk : m;
            f = pk >= 2 ? dk : m;
            b = pk >= 3 ? dk : m;
            e = pk >= 4 ? dk : m;
          } else if (t === DEBRIS) {
            if (grey) {
              a = f = c.grey9;
              b = e = c.grey7;
            } else {
              a = c.nec0;
              b = h % 2 ? c.nec1 : c.nec0;
              e = h % 3 === 0 ? c.eos3 : c.nec0;
              f = c.nec1;
            }
          } else if (t === FIBROBLAST) {
            const col = grey ? c.grey8 : c.hem3;
            const k = h % 4;
            if (k === 0) a = col;
            else if (k === 1) b = col;
            else if (k === 2) e = col;
            else f = col;
          }
        }
      }
      const o = x * 2;
      d[row0 + o] = a;
      d[row0 + o + 1] = b;
      d[row1 + o] = e;
      d[row1 + o + 1] = f;
    }
  }
}

const two = (n: number): string => (n < 10 ? '0' + n : '' + n);

/** A region of the map at 16 pixels a tile, drawn with the tile and sprite sheets. */
export function drawEdit(
  dst: Surface, ox: number, oy: number, w: World, tx: number, ty: number, cols: number, rows: number, layer: Layer,
): void {
  const T = ART.structure;
  const cells = ART.cells;
  const field = layer === 'oxygen' || layer === 'pressure';
  dst.clip(ox, oy, cols * 16, rows * 16);
  dst.rect(ox, oy, cols * 16, rows * 16, P('grey3'));
  for (let j = 0; j < rows; j++) {
    for (let k = 0; k < cols; k++) {
      const x = tx + k;
      const y = ty + j;
      if (x < 0 || y < 0 || x >= W || y >= H) continue;
      const i = y * W + x;
      const s = w.struct[i];
      const px = ox + k * 16;
      const py = oy + j * 16;
      const mask = (kind: number): number =>
        (y > 0 && w.struct[i - W] === kind ? 1 : 0) | (x < W - 1 && w.struct[i + 1] === kind ? 2 : 0) |
        (y < H - 1 && w.struct[i + W] === kind ? 4 : 0) | (x > 0 && w.struct[i - 1] === kind ? 8 : 0);
      if (field) {
        const v = fieldValue(w, layer, i);
        for (let yy = 0; yy < 16; yy++) for (let xx = 0; xx < 16; xx++) dst.set(px + xx, py + yy, ramp(layer, v, px + xx, py + yy));
        if (s === MEMBRANE) sprite(dst, T, 'membrane_' + two(mask(MEMBRANE)), px, py);
        else if (s === VESSEL) sprite(dst, T, `vessel_${w.flags[i] & F_CLOSED ? 'closed' : 'open'}_${two(mask(VESSEL))}`, px, py);
      } else {
        if (s === LUMEN) sprite(dst, T, 'lumen_' + (hash(x, y) % 4), px, py);
        else if (s === AIR) sprite(dst, T, 'air_' + (hash(x, y) % 2), px, py);
        else if (s === EPI) sprite(dst, T, 'epi_' + ((x + y) % 2), px, py);
        else if (s === FAT) sprite(dst, T, `fat_${x % 4}_${y % 4}`, px, py);
        else if (s === MUSCLE) sprite(dst, T, `muscle_${w.flags[i] & F_MUSCLE_DOWN ? 'v' : 'h'}_${x % 2}_${y % 2}`, px, py);
        else {
          sprite(dst, T, `stroma_${x % 4}_${y % 4}`, px, py);
          if (s === MEMBRANE) sprite(dst, T, 'membrane_' + two(mask(MEMBRANE)), px, py);
          else if (s === VESSEL) sprite(dst, T, `vessel_${w.flags[i] & F_CLOSED ? 'closed' : 'open'}_${two(mask(VESSEL))}`, px, py);
          else if (s === LYMPH) sprite(dst, T, 'lymphatic_' + two(mask(LYMPH)), px, py);
        }
      }
      const t = w.type[i];
      if (t === NONE) continue;
      const pk = w.pack[i] < 1 ? 1 : w.pack[i] > 4 ? 4 : w.pack[i];
      if (t <= BARRIER) {
        const id = w.lin[i];
        const name = `epi_${TYPE_NAMES[t]}_${STATE_NAMES[w.state[i]]}_${pk}`;
        sprite(dst, cells, name, px, py, layer === 'clones' && id ? cloneRemap(id) : undefined);
      } else if (t === DEBRIS) {
        sprite(dst, cells, 'debris_' + pk, px, py);
      } else if (t === FIBROBLAST) {
        sprite(dst, cells, 'fibroblast_resting', px, py);
      }
    }
  }
  dst.unclip();
}

export { DIFFERENTIATED, PROGENITOR, STROMA };
