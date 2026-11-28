// A tape as text, short enough to live in a link. Plain JSON, UTF-8, base64url, with a prefix
// that names the format. No compression yet: a tape is a few hundred bytes.

import type { Tape } from './sim';

// TOC is from the project's first name, Tape of Cancer. It stays, so tapes shared before the
// game became SimCancer still open. The same goes for the `toc.` keys saves are stored under.
const PREFIX = 'TOC1.';

function toBase64Url(bytes: Uint8Array): string {
  let s = '';
  for (let i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function fromBase64Url(text: string): Uint8Array {
  const b = atob(text.replace(/-/g, '+').replace(/_/g, '/'));
  const out = new Uint8Array(b.length);
  for (let i = 0; i < b.length; i++) out[i] = b.charCodeAt(i);
  return out;
}

export function encodeTape(tape: Tape): string {
  return PREFIX + toBase64Url(new TextEncoder().encode(JSON.stringify(tape)));
}

export function decodeTape(code: string): Tape {
  const text = code.trim();
  if (!text.startsWith(PREFIX)) throw new Error('That is not a tape code. A tape code starts with ' + PREFIX);
  let tape: Tape;
  try {
    tape = JSON.parse(new TextDecoder().decode(fromBase64Url(text.slice(PREFIX.length))));
  } catch {
    throw new Error('The tape code is damaged and could not be read.');
  }
  const ok =
    tape && tape.v === 1 && typeof tape.rules === 'string' && Array.isArray(tape.seeds) && tape.seeds.length === 6 &&
    tape.seeds.every((s) => Number.isInteger(s)) && Array.isArray(tape.log) && Number.isInteger(tape.rarity);
  if (!ok) throw new Error('The tape code was read but its contents are not a tape this build understands.');
  tape.marks = Array.isArray(tape.marks) ? tape.marks : [];
  tape.end = Number.isInteger(tape.end) ? tape.end : 0;
  return tape;
}
