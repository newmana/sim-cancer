// Types for the generated asset module, and helpers that turn it into index surfaces.

export type Frames = Record<string, number[]>; // name -> [x, y, w, h]

export interface SheetData {
  w: number;
  h: number;
  data: string; // base64 of raw palette indices, row by row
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
}

export function fromBase64(text: string): Uint8Array {
  const b = atob(text);
  const out = new Uint8Array(b.length);
  for (let i = 0; i < b.length; i++) out[i] = b.charCodeAt(i);
  return out;
}
