// Layout: a slice through a duct that branches into a lobule, set in fibrous stroma and fat.
// Geometry only. All arithmetic is on integers (distances in sixteenths of a tile), so the
// same layout seed draws the same map on every machine.

import { below, LAYOUT } from './rng';
import {
  BARRIER, DIFFERENTIATED, EPI, F_BARRIER_BED, FAT, FIBROBLAST, H, LUMEN, LYMPH, MEMBRANE, N, PROGENITOR,
  RESTING, STROMA, VESSEL, W, World,
} from './world';

interface Shape {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  r: number; // radius in 1/16 tile
}

export function isqrt(n: number): number {
  if (n <= 0) return 0;
  let r = Math.floor(Math.sqrt(n));
  while (r * r > n) r--;
  while ((r + 1) * (r + 1) <= n) r++;
  return r;
}

/** Distance from the tile at (px, py) to a segment, in 1/16 tile. */
function segDist(px: number, py: number, s: Shape): number {
  const ax = s.x1 * 16;
  const ay = s.y1 * 16;
  const dx = s.x2 * 16 - ax;
  const dy = s.y2 * 16 - ay;
  const ux = px * 16 - ax;
  const uy = py * 16 - ay;
  const len2 = dx * dx + dy * dy;
  let d2 = ux * ux + uy * uy;
  if (len2 > 0) {
    const dot = ux * dx + uy * dy;
    if (dot >= len2) {
      const vx = ux - dx;
      const vy = uy - dy;
      d2 = vx * vx + vy * vy;
    } else if (dot > 0) {
      d2 -= Math.floor((dot * dot) / len2);
    }
  }
  return isqrt(d2);
}

function lattice(ix: number, iy: number, salt: number): number {
  let h = Math.imul(ix, 0x27d4eb2d) ^ Math.imul(iy, 0x165667b1) ^ salt;
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39);
  return ((h ^ (h >>> 15)) >>> 0) & 255;
}

/** Smooth value noise in 0..255 with a period of `cell` tiles between lattice points. */
function noise(x: number, y: number, cell: number, salt: number): number {
  const ix = Math.floor(x / cell);
  const iy = Math.floor(y / cell);
  const fx = x - ix * cell;
  const fy = y - iy * cell;
  const a = lattice(ix, iy, salt);
  const b = lattice(ix + 1, iy, salt);
  const c = lattice(ix, iy + 1, salt);
  const d = lattice(ix + 1, iy + 1, salt);
  const top = a * (cell - fx) + b * fx;
  const bot = c * (cell - fx) + d * fx;
  return Math.floor((top * (cell - fy) + bot * fy) / (cell * cell));
}

const DX = [0, 1, 0, -1];
const DY = [-1, 0, 1, 0];

export function layoutBreast(w: World): void {
  const st = w.dice;
  const salt = below(st, LAYOUT, 1 << 20);
  const jitter = (n: number): number => below(st, LAYOUT, 2 * n + 1) - n;

  // ---- the duct tree: one duct in from the left, branching into three terminal ducts that run
  // through the lobule, with acini hanging off them on short ductules
  const jy = jitter(6);
  const pt = (x: number, y: number, j: number): number[] => [x + jitter(j), y + jitter(j)];
  const root = [62, 80 + jy];
  const forkA = pt(104, 56, 3);
  const forkB = pt(110, 104, 3);
  const paths = [
    [forkA, pt(134, 44, 3), pt(176, 34, 4), pt(216, 44, 4)],
    [forkA, pt(130, 72, 3), pt(172, 78, 4), pt(224, 80, 4)],
    [forkB, pt(138, 114, 3), pt(178, 124, 4), pt(214, 114, 4)],
  ];
  const shapes: Shape[] = [
    { x1: -10, y1: 78 + jy, x2: root[0], y2: root[1], r: 74 },
    { x1: root[0], y1: root[1], x2: forkA[0], y2: forkA[1], r: 61 },
    { x1: root[0], y1: root[1], x2: forkB[0], y2: forkB[1], r: 61 },
  ];
  const terminal: Shape[] = [];
  for (const path of paths) {
    for (let k = 0; k + 1 < path.length; k++) {
      const sh = { x1: path[k][0], y1: path[k][1], x2: path[k + 1][0], y2: path[k + 1][1], r: 52 - 2 * k };
      shapes.push(sh);
      terminal.push(sh);
    }
  }
  const acini: number[][] = [];
  for (let tries = 0; tries < 6000 && acini.length < 26; tries++) {
    const x = 126 + below(st, LAYOUT, 116);
    const y = 12 + below(st, LAYOUT, 137);
    const ex = (x - 184) * 66;
    const ey = (y - 80) * 58;
    if (ex * ex + ey * ey > 58 * 66 * 58 * 66) continue;
    let ok = true;
    for (const a of acini) {
      const ddx = a[0] - x;
      const ddy = a[1] - y;
      if (ddx * ddx + ddy * ddy < 289) {
        ok = false;
        break;
      }
    }
    // keep clear of the terminal ducts, so an acinus hangs beside a duct and not on top of it
    let near = 1 << 30;
    let foot = [x, y];
    for (const sh of terminal) {
      const d = segDist(x, y, sh);
      if (d < near) {
        near = d;
        const dx = sh.x2 - sh.x1;
        const dy = sh.y2 - sh.y1;
        const len2 = dx * dx + dy * dy;
        let dot = (x - sh.x1) * dx + (y - sh.y1) * dy;
        dot = dot < 0 ? 0 : dot > len2 ? len2 : dot;
        foot = [sh.x1 + Math.floor((dx * dot) / len2), sh.y1 + Math.floor((dy * dot) / len2)];
      }
    }
    if (!ok || near < 150 || near > 420) continue;
    const r = 64 + below(st, LAYOUT, 27);
    acini.push([x, y]);
    shapes.push({ x1: x, y1: y, x2: x, y2: y, r });
    shapes.push({ x1: foot[0], y1: foot[1], x2: x, y2: y, r: 27 });
  }

  // ---- classify every tile by its distance from the nearest duct wall
  const dist = new Int32Array(N);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      let d = 1 << 30;
      for (let k = 0; k < shapes.length; k++) {
        const v = segDist(x, y, shapes[k]) - shapes[k].r;
        if (v < d) d = v;
      }
      const i = y * W + x;
      dist[i] = d;
      if (d < -35) {
        w.struct[i] = LUMEN;
      } else if (d < -3) {
        w.struct[i] = EPI;
        w.type[i] = below(st, LAYOUT, 100) < 18 ? PROGENITOR : DIFFERENTIATED;
        w.pack[i] = 2;
      } else if (d < 13) {
        w.struct[i] = EPI;
        w.type[i] = BARRIER;
        w.pack[i] = 2;
        w.flags[i] |= F_BARRIER_BED; // myoepithelial ground: the layer returns here when it is breached
      } else if (d < 37) {
        w.struct[i] = MEMBRANE;
      } else {
        const n1 = noise(x, y, 16, salt);
        const n2 = noise(x, y, 23, salt ^ 0x5bd1e995);
        w.struct[i] = d < 112 + ((n1 - 128) * 5) / 16 || n2 > 196 ? STROMA : FAT;
      }
      w.state[i] = RESTING;
    }
  }

  // ---- where ducts merge, hollow out any epithelium lying more than four steps inside the wall,
  // so the lining is never thicker than a duct's own
  {
    const depth = new Int32Array(N).fill(1 << 20);
    const q: number[] = [];
    for (let i = 0; i < N; i++) {
      if (w.struct[i] !== EPI && w.struct[i] !== LUMEN) {
        depth[i] = 0;
        q.push(i);
      }
    }
    for (let h = 0; h < q.length; h++) {
      const i = q[h];
      const x = i % W;
      const y = (i - x) / W;
      for (let k = 0; k < 4; k++) {
        const xx = x + DX[k];
        const yy = y + DY[k];
        if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
        const j = yy * W + xx;
        if (depth[j] > depth[i] + 1) {
          depth[j] = depth[i] + 1;
          q.push(j);
        }
      }
    }
    for (let i = 0; i < N; i++) {
      if (w.struct[i] === EPI && depth[i] > 4) {
        w.struct[i] = LUMEN;
        w.type[i] = 0;
        w.pack[i] = 0;
        w.flags[i] &= ~F_BARRIER_BED; // hollowed out: no myoepithelial layer belongs here
      }
    }
  }

  // ---- vessels and lymphatics wander through stroma and fat, never touching a duct wall
  const free = (i: number): boolean => dist[i] > 40 && (w.struct[i] === STROMA || w.struct[i] === FAT);
  const walk = (x: number, y: number, steps: number, kind: number, straight: number): void => {
    let dir = below(st, LAYOUT, 4);
    for (let s = 0; s < steps; s++) {
      if (x < 0 || y < 0 || x >= W || y >= H) return;
      const i = y * W + x;
      if (!free(i) && w.struct[i] !== kind) return;
      w.struct[i] = kind;
      if (below(st, LAYOUT, 100) >= straight) dir = (dir + (below(st, LAYOUT, 2) ? 1 : 3)) & 3;
      x += DX[dir];
      y += DY[dir];
    }
  };
  const starts: number[] = [];
  for (let i = 0; i < N; i++) if (w.struct[i] === STROMA && dist[i] > 56) starts.push(i);
  if (starts.length) {
    for (let k = 0; k < 40; k++) {
      const i = starts[below(st, LAYOUT, starts.length)];
      walk(i % W, Math.floor(i / W), 30 + below(st, LAYOUT, 60), VESSEL, 75);
    }
    for (let k = 0; k < 9; k++) {
      const i = starts[below(st, LAYOUT, starts.length)];
      walk(i % W, Math.floor(i / W), 20 + below(st, LAYOUT, 30), LYMPH, 75);
    }
  }
  // fat has its own sparse vessels
  for (let k = 0; k < 36; k++) {
    const x = below(st, LAYOUT, W);
    const y = below(st, LAYOUT, H);
    if (w.struct[y * W + x] === FAT && dist[y * W + x] > 160) walk(x, y, 40 + below(st, LAYOUT, 80), VESSEL, 82);
  }

  // ---- make sure no stretch of duct is left far from a vessel: add short capillaries beside it
  const far = new Int32Array(N).fill(1 << 20);
  const queue: number[] = [];
  const relax = (): void => {
    for (let q = 0; q < queue.length; q++) {
      const i = queue[q];
      const x = i % W;
      const y = (i - x) / W;
      for (let k = 0; k < 4; k++) {
        const xx = x + DX[k];
        const yy = y + DY[k];
        if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
        const j = yy * W + xx;
        if (far[j] > far[i] + 1) {
          far[j] = far[i] + 1;
          queue.push(j);
        }
      }
    }
    queue.length = 0;
  };
  for (let i = 0; i < N; i++) {
    if (w.struct[i] === VESSEL) {
      far[i] = 0;
      queue.push(i);
    }
  }
  relax();
  for (let i = 0; i < N; i++) {
    if (dist[i] >= 40 && dist[i] <= 60 && far[i] > 4 && (w.struct[i] === STROMA || w.struct[i] === FAT)) {
      // run a few tiles along the wall: step to whichever neighbour stays in the same band
      let x = i % W;
      let y = (i - x) / W;
      for (let s = 0; s < 5; s++) {
        const j = y * W + x;
        if (w.struct[j] !== STROMA && w.struct[j] !== FAT) break;
        w.struct[j] = VESSEL;
        far[j] = 0;
        queue.push(j);
        let moved = false;
        for (let k = 0; k < 4 && !moved; k++) {
          const xx = x + DX[k];
          const yy = y + DY[k];
          if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
          const n = yy * W + xx;
          if (dist[n] >= 40 && dist[n] <= 60 && far[n] > 2 && (w.struct[n] === STROMA || w.struct[n] === FAT)) {
            x = xx;
            y = yy;
            moved = true;
          }
        }
        if (!moved) break;
      }
      relax();
    }
  }

  // ---- last, any lined tile still more than seven steps from a vessel gets a capillary at the
  // nearest free tile
  for (let i = 0; i < N; i++) {
    if (w.struct[i] !== EPI || far[i] <= 7) continue;
    const seen = new Set<number>([i]);
    const q = [i];
    let placed = false;
    for (let h = 0; h < q.length && !placed && h < 600; h++) {
      const c = q[h];
      const x = c % W;
      const y = (c - x) / W;
      for (let k = 0; k < 4; k++) {
        const xx = x + DX[k];
        const yy = y + DY[k];
        if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
        const j = yy * W + xx;
        if (seen.has(j)) continue;
        seen.add(j);
        if (free(j)) {
          w.struct[j] = VESSEL;
          far[j] = 0;
          queue.push(j);
          placed = true;
          break;
        }
        q.push(j);
      }
    }
    relax();
  }

  // ---- resting fibroblasts scattered through the stroma
  for (let i = 0; i < N; i++) {
    if (w.struct[i] === STROMA && below(st, LAYOUT, 1000) < 35) {
      w.type[i] = FIBROBLAST;
      w.pack[i] = 1;
    }
  }
}
