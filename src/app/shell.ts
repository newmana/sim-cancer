// The browser shell: shows the indexed screen through the palette, feeds the game its input,
// and owns the few things the game cannot draw for itself (storage, copying a tape code).

import { hashSeed } from '../core/rng';
import type { Rules } from '../core/rules';
import { App, type Platform } from './app';
import { ART } from './gfx';

function lookup(palette: Uint8Array): Uint32Array {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    t[i] = (0xff000000 | (palette[i * 3 + 2] << 16) | (palette[i * 3 + 1] << 8) | palette[i * 3]) >>> 0;
  }
  return t;
}

export function startShell(rules: Rules, defaultRarity: number, rarityLabels: string[]): App {
  const canvas = document.getElementById('screen') as HTMLCanvasElement;
  const ctx = canvas.getContext('2d', { alpha: false })!;
  const image = ctx.createImageData(640, 480);
  const pixels = new Uint32Array(image.data.buffer);
  const tables = [lookup(ART.palette), lookup(ART.paletteCB)];

  // ---- the tape code dialog
  const dialog = document.getElementById('code-dialog') as HTMLDialogElement;
  const form = document.getElementById('code-form') as HTMLFormElement;
  const title = document.getElementById('code-title')!;
  const help = document.getElementById('code-help')!;
  const text = document.getElementById('code-text') as HTMLTextAreaElement;
  const note = document.getElementById('code-note')!;
  const copy = document.getElementById('code-copy') as HTMLButtonElement;
  const open = document.getElementById('code-open') as HTMLButtonElement;
  const close = document.getElementById('code-close') as HTMLButtonElement;
  const show = (mode: 'share' | 'open', code: string): void => {
    title.textContent = mode === 'share' ? 'Share this tape' : 'Open a tape code';
    help.textContent = mode === 'share'
      ? 'This code is the whole run: its seeds and everything you did. Send it to someone, and they open it with File, Open a tape code.'
      : 'Paste a tape code here. The run is rebuilt by replaying it.';
    text.value = code;
    text.readOnly = mode === 'share';
    copy.hidden = mode !== 'share';
    open.hidden = mode !== 'open';
    note.textContent = '';
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
    text.focus();
    text.select();
  };
  const hide = (): void => {
    if (dialog.open) dialog.close();
    canvas.focus();
  };
  close.addEventListener('click', hide);
  copy.addEventListener('click', () => {
    const done = (): void => void (note.textContent = 'Copied.');
    const fallback = (): void => {
      text.select();
      try {
        if (document.execCommand('copy')) done();
        else note.textContent = 'Select the code and copy it by hand.';
      } catch {
        note.textContent = 'Select the code and copy it by hand.';
      }
    };
    try {
      navigator.clipboard.writeText(text.value).then(done, fallback);
    } catch {
      fallback();
    }
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    if (open.hidden) return;
    const code = text.value.trim();
    if (!code) {
      note.textContent = 'Paste a tape code first.';
      return;
    }
    hide();
    app.openCode(code);
  });

  // ---- what the game needs from its surroundings
  let seedCount = 0;
  const platform: Platform = {
    now: () => performance.now(),
    randomSeed: () => {
      const a = new Uint32Array(1);
      try {
        crypto.getRandomValues(a);
      } catch {
        a[0] = Math.floor(Math.random() * 4294967296);
      }
      return hashSeed(a[0], ++seedCount);
    },
    store: (key, value) => {
      try {
        localStorage.setItem(key, value);
      } catch {
        /* storage may be missing; the game carries on without saves */
      }
    },
    fetch: (key) => {
      try {
        return localStorage.getItem(key);
      } catch {
        return null;
      }
    },
    showCode: (code) => show('share', code),
    askCode: () => show('open', ''),
  };
  const app = new App(rules, platform, defaultRarity, rarityLabels);

  // ---- input
  const input = { mx: 320, my: 240, down: false, touch: false };
  let pressed = false;
  let keys: string[] = [];
  const place = (e: PointerEvent): void => {
    input.touch = e.pointerType === 'touch';
    const r = canvas.getBoundingClientRect();
    input.mx = Math.max(0, Math.min(639, Math.floor(((e.clientX - r.left) * 640) / r.width)));
    input.my = Math.max(0, Math.min(479, Math.floor(((e.clientY - r.top) * 480) / r.height)));
  };
  canvas.addEventListener('pointermove', place);
  canvas.addEventListener('pointerdown', (e) => {
    place(e);
    input.down = true;
    pressed = true;
    canvas.focus();
    try {
      canvas.setPointerCapture(e.pointerId);
    } catch {
      /* not every pointer can be captured */
    }
    e.preventDefault();
  });
  const up = (e: PointerEvent): void => {
    place(e);
    input.down = false;
  };
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  window.addEventListener('keydown', (e) => {
    if (dialog.open || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (k === ' ' || k.startsWith('Arrow')) e.preventDefault();
    keys.push(k);
  });

  // ---- whole-number scaling, falling back to fit-the-window on small screens
  // The room is measured on the page, not with window.innerWidth: on a phone that grows with
  // whatever overflows the page, the canvas included, and the screen ends up cut off at both sides.
  const root = document.documentElement;
  const fit = (): void => {
    const sx = root.clientWidth / 640;
    const sy = root.clientHeight / 480;
    const s = Math.min(sx, sy);
    const scale = s >= 1 ? Math.floor(s) : s;
    canvas.style.width = Math.floor(640 * scale) + 'px';
    canvas.style.height = Math.floor(480 * scale) + 'px';
  };
  window.addEventListener('resize', fit);
  fit();

  // ---- a phone turned on its side gives the game the whole screen, where the browser can
  // A phone is a screen under 600 px on its short side: once the browser's own bars are taken
  // off, it cannot show the game's 480 lines, so every line it gets back counts.
  // Browsers only go full screen when the person asks. Chrome counts turning the phone as
  // asking; where that is refused, the next touch asks again. Turning the phone upright
  // gives the browser back. The iPhone has no way to ask at all, and is left as it is.
  if (Math.min(screen.width, screen.height) < 600 && screen.orientation && root.requestFullscreen) {
    const onItsSide = (): boolean => screen.orientation.type.startsWith('landscape');
    let ask = onItsSide(); // ask at the next touch
    const fill = (touched: boolean): void => {
      ask = false;
      if (!onItsSide() || document.fullscreenElement) return;
      // a refusal after a touch is final; a refusal after a turn waits for a touch
      root.requestFullscreen({ navigationUI: 'hide' }).catch(() => void (ask = !touched));
    };
    screen.orientation.addEventListener('change', () => {
      if (onItsSide()) fill(false);
      else {
        ask = false;
        if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
      }
    });
    canvas.addEventListener('pointerup', (e) => {
      if (ask && e.pointerType === 'touch') fill(true);
    });
    document.addEventListener('fullscreenchange', fit);
  }

  // ---- a tape handed over in the link
  const fromLink = /^#t=(.+)$/.exec(location.hash);
  if (fromLink) app.openCode(decodeURIComponent(fromLink[1]));

  const frame = (): void => {
    app.frame({ mx: input.mx, my: input.my, down: input.down, pressed, keys, touch: input.touch });
    pressed = false;
    keys = [];
    const src = app.screen.data;
    const lut = tables[app.colourBlind ? 1 : 0];
    for (let i = 0; i < src.length; i++) pixels[i] = lut[src[i]];
    ctx.putImageData(image, 0, 0);
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
  canvas.focus();
  return app;
}
