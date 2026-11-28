// Types for the generated asset module, and helpers that turn it into index surfaces.

export type Frames = Record<string, number[]>; // name -> [x, y, w, h]

export interface SheetData {
  w: number;
  h: number;
  data: string; // base64 of palette indices, row by row
  lz?: boolean; // the indices are packed; see unpackLz
}

export interface PackData {
  palette: string;
  paletteCB: string;
  names: Record<string, number>;
  layers: Record<string, number[]>; // layer -> [first palette index, steps]
  cloneBase: number;
  cloneCount: number;
  tint: { dark: number; mid: number; light: number };
  font: SheetData & { cell: number[]; perRow: number; chars: string };
  icons: SheetData & { frames: Frames };
  cells: SheetData & { frames: Frames };
  structure: SheetData & { frames: Frames };
  widgets: SheetData & { frames: Frames };
  cursors: SheetData & { frames: Frames; hotspots: Record<string, number[]> };
  logo: SheetData;
  portraits: SheetData & { frames: Frames };
  splash: SheetData;
}

export function fromBase64(text: string): Uint8Array {
  const b = atob(text);
  const out = new Uint8Array(b.length);
  for (let i = 0; i < b.length; i++) out[i] = b.charCodeAt(i);
  return out;
}

/**
 * Undoes the packer in art/tools/pack_game.py. A control byte below 128 means that many
 * plus one literal bytes follow. Otherwise copy (control & 127) + 3 bytes from `offset`
 * bytes back in the output; the offset is the next two bytes, low byte first.
 */
export function unpackLz(src: Uint8Array, size: number): Uint8Array {
  const out = new Uint8Array(size);
  let i = 0;
  let o = 0;
  while (i < src.length) {
    const c = src[i++];
    if (c < 128) {
      if (o + c + 1 > size) break;
      for (let k = 0; k <= c; k++) out[o++] = src[i++];
    } else {
      const n = (c & 127) + 3;
      const from = o - (src[i] | (src[i + 1] << 8));
      i += 2;
      if (from < 0 || o + n > size) break;
      for (let k = 0; k < n; k++) out[o++] = out[from + k];
    }
  }
  if (i !== src.length || o !== size) throw new Error('The packed art is damaged');
  return out;
}

export function sheetPixels(d: SheetData): Uint8Array {
  const bytes = fromBase64(d.data);
  return d.lz ? unpackLz(bytes, d.w * d.h) : bytes;
}
