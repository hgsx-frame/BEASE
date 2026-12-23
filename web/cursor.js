/* Cursores personalizados con estela y efectos al hacer clic (Snow y Solid).
   Un solo lienzo encima de todo; sin movimiento ni partículas no se pide ningún fotograma. */
(() => {
  'use strict';

  const TAU = Math.PI * 2;
  const MAX_PARTICLES = 220;
  const MAX_EFFECTS = 16;
  const MAX_POINTS = 40;
  const ACTIVE_MS = 1200;   // giro y arcoíris siguen este tiempo tras el último movimiento
  const SAVE_MS = 500;

  const SHAPES = [
    ['system', 'Sistema'], ['arrow', 'Flecha neón'], ['dot', 'Punto'], ['ring', 'Anillo'],
    ['cross', 'Mira'], ['dotring', 'Punto y anillo'], ['triangle', 'Triángulo gamer'], ['pixel', 'Pixel 8-bit'],
    ['sword', 'Espada'], ['bolt', 'Rayo'], ['diamond', 'Diamante'], ['hex', 'Hexágono'], ['sniper', 'Francotirador'],
    ['brackets', 'Objetivo'],
  ];
  const TRAILS = [
    ['none', 'Ninguno'], ['line', 'Estela'], ['dust', 'Partículas'], ['flakes', 'Nieve'], ['sparks', 'Chispas'],
    ['bubbles', 'Burbujas'], ['rainbow', 'Arcoíris'], ['comet', 'Cometa'], ['confetti', 'Confeti'],
  ];
  const CLICKS = [
    ['none', 'Ninguno'], ['wave', 'Onda'], ['burst', 'Explosión'], ['rings', 'Anillos'], ['stars', 'Estrellas'],
  ];
  const COLOR_MODES = [['theme', 'Del tema'], ['own', 'Propio'], ['rainbow', 'Arcoíris']];
  const SWATCHES = ['#ffffff', '#38bdf8', '#7cb518', '#f43f5e', '#f97316', '#eab308', '#8b5cf6', '#ec4899'];
  const POINTERS = ['arrow', 'triangle', 'pixel', 'sword', 'bolt'];   // la punta manda: no giran

  const DEFAULTS = Object.freeze({
    shape: 'system', trail: 'none', click: 'none', colorMode: 'theme', color: '#38bdf8',
    size: 24, amount: 50, glow: 50, spin: 0, follow: 0, grow: true,
  });
  const RANGES = { size: [12, 64], amount: [10, 100], glow: [0, 100], spin: [0, 100], follow: [0, 100] };
  const PRESETS = [
    ['Nieve', { shape: 'hex', trail: 'flakes', click: 'wave', colorMode: 'own', color: '#bae6fd', size: 26, amount: 55, glow: 60, spin: 30, follow: 0 }],
    ['Neón', { shape: 'arrow', trail: 'line', click: 'rings', colorMode: 'theme', size: 24, amount: 55, glow: 85, spin: 0, follow: 0 }],
    ['Gamer', { shape: 'cross', trail: 'none', click: 'burst', colorMode: 'own', color: '#7cb518', size: 26, amount: 40, glow: 40, spin: 0, follow: 0 }],
    ['Fiesta', { shape: 'diamond', trail: 'confetti', click: 'stars', colorMode: 'rainbow', size: 28, amount: 60, glow: 55, spin: 45, follow: 0 }],
    ['Forja', { shape: 'sword', trail: 'sparks', click: 'burst', colorMode: 'own', color: '#f97316', size: 30, amount: 60, glow: 65, spin: 0, follow: 0 }],
    ['Mínimo', { shape: 'dotring', trail: 'none', click: 'wave', colorMode: 'theme', size: 22, amount: 30, glow: 15, spin: 0, follow: 20 }],
  ];

  const CLICKABLE = 'a[href],button,summary,select,label,[role="button"],[role="tab"],[role="switch"],[role="radio"],[role="option"],[role="menuitem"],[onclick],.btn,.dropdown,input[type="range"],input[type="checkbox"],input[type="radio"],input[type="color"]';
  // zonas donde se queda el cursor de Windows (el desplegable nativo de select tapa el lienzo)
  const NATIVE = 'input:not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="button"]):not([type="submit"]):not([type="color"]),textarea,[contenteditable]:not([contenteditable="false"]),.win-grip,select,option';

  const root = document.documentElement;
  const media = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;

  let cfg = Object.assign({}, DEFAULTS);
  let broken = false, touched = false, saveTimer = 0;
  let canvas = null, ctx = null, raf = 0, lastFrame = 0;
  let vw = 0, vh = 0, dpr = 1, sizeDirty = true, dirtyRect = null, box = null;
  let themeColor = '#38bdf8', colorDirty = true;
  const sprites = new Map();
  const particles = [];
  const effects = [];
  let angle = 0, scale = 1, hover = false, nativeZone = false, dragging = false, down = false;
  let lastActive = 0, hue = 0;
  let demo = null, ui = null;

  const source = () => ({ x: 0, y: 0, px: 0, py: 0, fx: 0, fy: 0, rx: 0, ry: 0, on: false, acc: 0, hist: [] });
  const real = source();
  const ghost = source();

  const now = () => (window.performance ? window.performance.now() : Date.now());
  const clamp = (n, a, b) => Math.min(b, Math.max(a, n));
  const rand = (a, b) => a + Math.random() * (b - a);
  const has = (list, id) => list.some(x => x[0] === id);
  const paused = () => root.classList.contains('fx-paused') || !!document.hidden;
  const still = () => root.classList.contains('anim-off') || root.classList.contains('no-motion') || !!(media && media.matches);
  const enabled = () => !broken && (cfg.shape !== 'system' || cfg.trail !== 'none' || cfg.click !== 'none');

  // ------------------------------------------------------------------ ajustes
  function validate(raw) {
    const out = Object.assign({}, DEFAULTS);
    if (!raw || typeof raw !== 'object') return out;
    if (has(SHAPES, raw.shape)) out.shape = raw.shape;
    if (has(TRAILS, raw.trail)) out.trail = raw.trail;
    if (has(CLICKS, raw.click)) out.click = raw.click;
    if (has(COLOR_MODES, raw.colorMode)) out.colorMode = raw.colorMode;
    if (typeof raw.color === 'string' && /^#[0-9a-f]{6}$/i.test(raw.color)) out.color = raw.color.toLowerCase();
    for (const [key, [lo, hi]] of Object.entries(RANGES)) {
      if (typeof raw[key] === 'number' && Number.isFinite(raw[key])) out[key] = Math.round(clamp(raw[key], lo, hi));
    }
    if (typeof raw.grow === 'boolean') out.grow = raw.grow;
    return out;
  }

  let loaded = false, pending = {};
  async function load() {
    try {
      const res = await fetch('/api/cursor', { method: 'GET', headers: {} });
      const data = await res.json();
      if (loaded || !data || !data.ok) return;
      loaded = true;
      cfg = validate(Object.assign({}, validate(data.cursor), pending));
      apply();
      syncUi();
      if (touched) { clearTimeout(saveTimer); saveTimer = setTimeout(() => saveNow(false), SAVE_MS); }
    } catch (_) { /* sin servidor se queda el cursor normal */ }
  }

  function saveNow(keepalive) {
    if (!saveTimer || !loaded) return;  // sin leer lo guardado no se escribe encima
    clearTimeout(saveTimer);
    saveTimer = 0;
    try {
      const res = fetch('/api/cursor', {
        method: 'POST', keepalive: !!keepalive,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cursor: cfg }),
      });
      if (res && res.catch) res.catch(() => {});
    } catch (_) { /* se reintenta en el siguiente cambio */ }
  }

  function change(patch, noDemo) {
    touched = true;
    if (!loaded) { Object.assign(pending, patch); load(); }
    cfg = validate(Object.assign({}, cfg, patch));
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => saveNow(false), SAVE_MS);
    apply();
    syncUi();
    if (!noDemo) startDemo();
    try { document.dispatchEvent(new CustomEvent('bease:cursor')); } catch (_) { /* sin eventos */ }
  }

  function apply() {
    sprites.clear();
    colorDirty = true;
    particles.length = 0;
    effects.length = 0;
    real.hist.length = 0;
    ghost.hist.length = 0;
    angle = 0;
    scale = 1;
    refresh();
  }

  // ------------------------------------------------------------------ fallos: vuelve el cursor de Windows
  function fail(err) {
    broken = true;
    if (raf) window.cancelAnimationFrame(raf);
    raf = 0;
    root.classList.remove('cur-hide');
    if (canvas) canvas.style.display = 'none';
    if (window.console) window.console.error('cursor.js', err);
  }
  const guard = (fn) => (arg) => {
    if (broken) return;
    try { fn(arg); } catch (err) { fail(err); }
  };

  function setHidden(on) {
    if (root.classList.contains('cur-hide') !== on) root.classList.toggle('cur-hide', on);
  }
  function syncHidden() {
    setHidden(enabled() && cfg.shape !== 'system' && real.on && !dragging && !paused());
  }

  // ------------------------------------------------------------------ color
  function readTheme() {
    colorDirty = false;
    if (!window.getComputedStyle || !document.body) return;
    const parts = String(window.getComputedStyle(document.body).getPropertyValue('--accent-rgb') || '').split(',').map(n => parseInt(n, 10));
    if (parts.length !== 3 || !parts.every(n => n >= 0 && n <= 255)) return;
    const next = '#' + parts.map(n => n.toString(16).padStart(2, '0')).join('');
    if (next !== themeColor) { themeColor = next; sprites.clear(); }
  }
  function hslHex(h) {
    const f = (n) => {
      const k = (n + h / 30) % 12;
      return Math.round(255 * (0.6 - 0.4 * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, '0');
    };
    return '#' + f(0) + f(8) + f(4);
  }
  // el arcoíris va a saltos de 15 grados para reutilizar los dibujos ya hechos
  const bucket = (h) => hslHex((Math.floor(h / 15) * 15) % 360);
  function colorNow() {
    if (cfg.colorMode === 'own') return cfg.color;
    if (cfg.colorMode === 'rainbow') return still() ? bucket(200) : bucket(hue);
    return themeColor;
  }
  const particleColor = () => (cfg.colorMode === 'rainbow' ? bucket(Math.random() * 360) : colorNow());

  // ------------------------------------------------------------------ dibujos ya preparados
  function makeSprite(half, res, paint) {
    const c = document.createElement('canvas');
    c.width = c.height = Math.ceil(half * 2 * res);
    const g = c.getContext('2d');
    g.setTransform(res, 0, 0, res, half * res, half * res);
    g.lineJoin = 'round';
    g.lineCap = 'round';
    paint(g);
    return { img: c, half };
  }

  function poly(g, pts) {
    g.beginPath();
    pts.forEach((p, i) => (i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])));
    g.closePath();
  }
  function starPath(g, r, inner, points) {
    const pts = [];
    for (let i = 0; i < points * 2; i++) {
      const a = -Math.PI / 2 + i * Math.PI / points, d = i % 2 ? r * inner : r;
      pts.push([Math.cos(a) * d, Math.sin(a) * d]);
    }
    poly(g, pts);
  }
  function flake(g, r) {
    g.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = i * Math.PI / 3, cx = Math.cos(a), cy = Math.sin(a);
      g.moveTo(0, 0);
      g.lineTo(cx * r, cy * r);
      for (const side of [-1, 1]) {
        const b = a + side * 0.8;
        g.moveTo(cx * r * 0.55, cy * r * 0.55);
        g.lineTo(cx * r * 0.55 + Math.cos(b) * r * 0.32, cy * r * 0.55 + Math.sin(b) * r * 0.32);
      }
    }
  }
  const PIXEL_ARROW = ['X.......', 'XX......', 'XoX.....', 'XooX....', 'XoooX...', 'XooooX..', 'XoooooX.', 'XooXXXXX', 'XoX.....', 'XX......'];

  // forma del cursor en (0,0); s = tamaño en px
  function paintShape(g, shape, s, color) {
    const r = s / 2, glow = cfg.glow / 100;
    g.shadowColor = color;
    g.shadowBlur = glow * s * 0.18 * dpr;  // halo discreto: más se ve borroso
    g.strokeStyle = color;
    g.fillStyle = color;
    g.lineWidth = Math.max(1.5, s / 12);
    const outline = () => {
      g.fill();
      g.shadowBlur = 0;
      g.lineWidth = Math.max(1, s / 18);
      g.strokeStyle = '#ffffff';
      g.stroke();
    };
    if (shape === 'arrow') {
      poly(g, [[0, 0], [0, s], [s * 0.27, s * 0.76], [s * 0.45, s * 1.12], [s * 0.62, s * 1.03], [s * 0.45, s * 0.69], [s * 0.78, s * 0.67]]);
      g.fillStyle = 'rgba(8,10,16,.88)';
      g.fill();
      g.stroke();
    } else if (shape === 'triangle') {
      poly(g, [[0, 0], [s * 0.95, s * 0.42], [s * 0.5, s * 0.55], [s * 0.32, s]]);
      outline();
    } else if (shape === 'pixel') {
      const u = s / 9;
      g.shadowBlur = 0;
      PIXEL_ARROW.forEach((row, y) => {
        for (let x = 0; x < row.length; x++) {
          if (row[x] === '.') continue;
          g.fillStyle = row[x] === 'X' ? '#10121a' : color;
          g.fillRect(x * u, y * u, u + 0.4, u + 0.4);
        }
      });
    } else if (shape === 'dot') {
      g.beginPath();
      g.arc(0, 0, r * 0.45, 0, TAU);
      outline();
    } else if (shape === 'ring') {
      g.beginPath();
      g.arc(0, 0, r * 0.8, 0, TAU);
      g.stroke();
      g.beginPath();
      g.arc(0, 0, Math.max(1, s / 20), 0, TAU);
      g.fill();
    } else if (shape === 'cross') {
      g.beginPath();
      for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        g.moveTo(x * r * 0.35, y * r * 0.35);
        g.lineTo(x * r, y * r);
      }
      g.stroke();
      g.beginPath();
      g.arc(0, 0, Math.max(1, s / 18), 0, TAU);
      g.fill();
    } else if (shape === 'sword') {  // la punta de la hoja es la que pulsa
      poly(g, [[0, 0], [s * 0.3, s * 0.08], [s * 0.74, s * 0.6], [s * 0.6, s * 0.74], [s * 0.08, s * 0.3]]);
      outline();
      g.lineWidth = Math.max(1.6, s / 11);
      g.strokeStyle = color;
      g.beginPath();
      g.moveTo(s * 0.86, s * 0.5); g.lineTo(s * 0.5, s * 0.86);
      g.moveTo(s * 0.7, s * 0.7); g.lineTo(s * 0.98, s * 0.98);
      g.stroke();
    } else if (shape === 'bolt') {
      poly(g, [[0, 0], [s * 0.62, s * 0.38], [s * 0.4, s * 0.47], [s * 0.72, s * 1.05], [s * 0.1, s * 0.6], [s * 0.34, s * 0.52]]);
      outline();
    } else if (shape === 'diamond') {
      poly(g, [[0, -r], [r * 0.72, 0], [0, r], [-r * 0.72, 0]]);
      outline();
      g.strokeStyle = 'rgba(255,255,255,.7)';
      g.beginPath();
      g.moveTo(-r * 0.72, 0); g.lineTo(r * 0.72, 0);
      g.stroke();
    } else if (shape === 'hex') {
      for (const [k, fill] of [[0.95, false], [0.32, true]]) {
        poly(g, [0, 1, 2, 3, 4, 5].map(n => [Math.cos(n * TAU / 6) * r * k, Math.sin(n * TAU / 6) * r * k]));
        if (fill) g.fill(); else g.stroke();
      }
    } else if (shape === 'sniper') {
      g.lineWidth = Math.max(1.2, s / 18);
      g.beginPath();
      g.arc(0, 0, r * 0.75, 0, TAU);
      for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        g.moveTo(x * r * 0.25, y * r * 0.25);
        g.lineTo(x * r, y * r);
      }
      g.stroke();
      g.beginPath();
      g.arc(0, 0, Math.max(1, s / 22), 0, TAU);
      g.fill();
    } else if (shape === 'brackets') {
      g.lineWidth = Math.max(1.5, s / 11);
      g.beginPath();
      for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        g.moveTo(x * r * 0.8, y * r * 0.35);
        g.lineTo(x * r * 0.8, y * r * 0.8);
        g.lineTo(x * r * 0.35, y * r * 0.8);
      }
      g.stroke();
      g.beginPath();
      g.arc(0, 0, Math.max(1, s / 14), 0, TAU);
      g.fill();
    } else if (shape === 'dotring') {
      g.beginPath();
      g.arc(0, 0, r * 0.25, 0, TAU);
      g.fill();
    }
  }

  // el mismo dibujo en los tamaños de un cursor de Windows; la «mano» lleva un punto para distinguirla
  function windowsImages() {
    if (cfg.shape === 'system') return null;
    readTheme();
    const color = cfg.colorMode === 'own' ? cfg.color : themeColor;
    const tip = POINTERS.includes(cfg.shape);
    const k = 0.55 + (Math.min(64, Math.max(12, cfg.size)) - 12) / 52 * 0.25;
    const draw = (n, hand) => {
      const c = document.createElement('canvas');
      c.width = c.height = n;
      const g = c.getContext('2d');
      const hot = tip ? Math.round(n * 0.08) : Math.floor(n / 2);
      const s = n * (tip ? k : k + 0.15);
      g.lineJoin = 'round';
      g.lineCap = 'round';
      g.translate(hot, hot);
      const glow = cfg.glow;
      cfg.glow = 0;  // en Windows, nítido: un puntero pequeño con halo se ve desenfocado
      paintShape(g, cfg.shape, s, color);
      cfg.glow = glow;
      if (cfg.shape === 'dotring') {
        g.lineWidth = Math.max(1.5, s / 12);
        g.beginPath();
        g.arc(0, 0, s * 0.4, 0, TAU);
        g.stroke();
      }
      if (hand) {
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.shadowBlur = 0;
        g.beginPath();
        g.arc(n * 0.82, n * 0.82, n * 0.11, 0, TAU);
        g.fillStyle = color;
        g.fill();
        g.lineWidth = Math.max(1, n / 24);
        g.strokeStyle = '#ffffff';
        g.stroke();
      }
      return { size: n, x: hot, y: hot, png: c.toDataURL('image/png').split(',')[1] };
    };
    return { arrow: [32, 48, 64, 96].map(n => draw(n, false)), hand: [32, 48, 64, 96].map(n => draw(n, true)) };
  }

  function shapeSprite(shape, color) {
    const key = 's|' + shape + '|' + color;
    let s = sprites.get(key);
    if (!s) {
      const size = cfg.size;
      // el doble de resolución para que no se emborrone al crecer
      s = makeSprite(size * 1.25 + size * cfg.glow / 180, dpr * 1.5, g => paintShape(g, shape, size, color));
      sprites.set(key, s);
    }
    return s;
  }
  function outerRing(color) {
    const key = 'o|' + color;
    let s = sprites.get(key);
    if (!s) {
      const size = cfg.size;
      s = makeSprite(size, dpr * 1.5, g => {
        g.shadowColor = color;
        g.shadowBlur = cfg.glow / 100 * size * 0.14 * dpr;
        g.strokeStyle = color;
        g.lineWidth = Math.max(1.5, size / 14);
        g.beginPath();
        g.arc(0, 0, size * 0.65, 0, TAU);
        g.stroke();
      });
      sprites.set(key, s);
    }
    return s;
  }

  // partículas: radio 8 dentro de una casilla de 32, el brillo es un degradado
  function bitSprite(kind, color) {
    const key = 'p|' + kind + '|' + color;
    let s = sprites.get(key);
    if (s) return s;
    s = makeSprite(16, 2, g => {
      const glow = cfg.glow / 100;
      if (glow > 0 && kind !== 'confetti') {
        const grad = g.createRadialGradient(0, 0, 0, 0, 0, 16);
        grad.addColorStop(0, color);
        grad.addColorStop(1, 'rgba(0,0,0,0)');
        g.globalAlpha = glow * 0.55;
        g.fillStyle = grad;
        g.fillRect(-16, -16, 32, 32);
        g.globalAlpha = 1;
      }
      g.fillStyle = color;
      g.strokeStyle = color;
      g.beginPath();
      if (kind === 'flakes') { g.lineWidth = 1.5; flake(g, 9); g.stroke(); }
      else if (kind === 'bubbles') {
        g.lineWidth = 1.5;
        g.arc(0, 0, 8, 0, TAU);
        g.stroke();
        g.beginPath();
        g.arc(-3, -3, 1.8, 0, TAU);
        g.fill();
      } else if (kind === 'star') { starPath(g, 10, 0.45, 5); g.fill(); }
      else if (kind === 'confetti') g.fillRect(-7, -4, 14, 8);
      else if (kind === 'sparks') { g.lineWidth = 2.5; g.moveTo(-9, 0); g.lineTo(9, 0); g.stroke(); }
      else { g.arc(0, 0, 5, 0, TAU); g.fill(); }
    });
    sprites.set(key, s);
    return s;
  }

  // ------------------------------------------------------------------ partículas y efectos de clic
  function addParticle(p) {
    if (particles.length >= MAX_PARTICLES) particles.shift();
    p.age = 0;
    particles.push(p);
  }

  function emit(kind, x, y) {
    const size = 2.5 + cfg.size / 12;
    const p = { kind, x, y, vx: rand(-25, 25), vy: rand(-25, 25), g: 0, life: 0.35 + cfg.amount / 140, size: size * rand(0.6, 1.2), rot: rand(0, TAU), vr: 0, color: particleColor() };
    if (kind === 'flakes') { p.vy = rand(20, 70); p.vr = rand(-2, 2); p.life *= 1.5; }
    else if (kind === 'sparks') { const a = rand(0, TAU), v = rand(60, 220); p.vx = Math.cos(a) * v; p.vy = Math.sin(a) * v - 40; p.g = 380; p.life *= 0.6; }
    else if (kind === 'bubbles') { p.vy = rand(-70, -20); p.size *= 1.3; p.life *= 1.3; }
    else if (kind === 'confetti') { p.vy = rand(-90, 10); p.vx = rand(-70, 70); p.g = 260; p.vr = rand(-9, 9); p.color = bucket(Math.random() * 360); }
    addParticle(p);
  }

  function moveEmit(src) {
    const dx = src.x - src.px, dy = src.y - src.py;
    src.px = src.x;
    src.py = src.y;
    if (cfg.trail === 'none' || still()) return;
    const dist = Math.hypot(dx, dy);
    if (cfg.trail === 'line' || cfg.trail === 'rainbow' || cfg.trail === 'comet') {
      src.hist.push({ x: src.x, y: src.y, t: now(), h: hue });
      if (src.hist.length > MAX_POINTS) src.hist.shift();
      return;
    }
    // se sueltan según la distancia recorrida: quieto no sale nada
    const gap = 30 - cfg.amount * 0.24;
    src.acc = Math.min(src.acc + dist, gap * 6);
    while (src.acc >= gap) {
      src.acc -= gap;
      const k = Math.random();
      emit(cfg.trail, src.x - dx * k, src.y - dy * k);
    }
  }

  function clickAt(x, y) {
    if (cfg.click === 'none' || still()) return;
    const color = colorNow();
    if (cfg.click === 'wave' || cfg.click === 'rings') {
      const n = cfg.click === 'rings' ? 3 : 1;
      for (let i = 0; i < n; i++) {
        effects.push({ kind: cfg.click, x, y, age: -i * 0.09, life: 0.5, color: cfg.colorMode === 'rainbow' ? bucket(hue + i * 60) : color });
      }
      while (effects.length > MAX_EFFECTS) effects.shift();
      return;
    }
    const stars = cfg.click === 'stars';
    const n = Math.round((stars ? 6 : 14) + cfg.amount / (stars ? 16 : 6));
    for (let i = 0; i < n; i++) {
      const a = i / n * TAU + rand(-0.2, 0.2), v = rand(90, stars ? 190 : 280);
      addParticle({ kind: stars ? 'star' : 'dust', x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, g: stars ? 180 : 0, life: rand(0.4, 0.75), size: (stars ? 4 : 2.5) + cfg.size / 12, rot: rand(0, TAU), vr: rand(-6, 6), color: particleColor() });
    }
  }

  // ------------------------------------------------------------------ pintado
  function grow(x, y, r) {
    if (!box) box = [x - r, y - r, x + r, y + r];
    else {
      box[0] = Math.min(box[0], x - r); box[1] = Math.min(box[1], y - r);
      box[2] = Math.max(box[2], x + r); box[3] = Math.max(box[3], y + r);
    }
  }
  function stamp(s, x, y, sc, rot) {
    const c = Math.cos(rot) * sc * dpr, n = Math.sin(rot) * sc * dpr;
    ctx.setTransform(c, n, -n, c, x * dpr, y * dpr);
    ctx.drawImage(s.img, -s.half, -s.half, s.half * 2, s.half * 2);
    grow(x, y, s.half * sc * 1.45);
  }

  function drawTrail(src, t) {
    const life = 120 + cfg.amount * 4;
    const h = src.hist;
    while (h.length && t - h[0].t > life) h.shift();
    if (h.length < 2) { if (h.length) h.length = t - h[0].t > 60 ? 0 : 1; return; }
    const base = cfg.size * 0.34, glow = cfg.glow / 100;
    if (cfg.trail === 'comet') {
      const color = colorNow();
      const s = bitSprite('dust', color);
      for (let i = 1; i < h.length; i++) {
        const a = h[i - 1], b = h[i], k = clamp(1 - (t - b.t) / life, 0, 1);
        const steps = clamp(Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 6), 1, 6);
        ctx.globalAlpha = k;
        for (let j = 1; j <= steps; j++) stamp(s, a.x + (b.x - a.x) * j / steps, a.y + (b.y - a.y) * j / steps, (0.25 + k) * cfg.size / 22, 0);
      }
      return;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.lineCap = 'round';
    for (let i = 1; i < h.length; i++) {
      const a = h[i - 1], b = h[i], k = clamp(1 - (t - b.t) / life, 0, 1);
      ctx.strokeStyle = cfg.trail === 'rainbow' ? bucket(b.h + i * 12) : colorNow();
      const w = base * k * (cfg.trail === 'rainbow' ? 1.4 : 1);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      if (glow > 0) {
        ctx.globalAlpha = k * glow * 0.25;
        ctx.lineWidth = w * 2.6;
        ctx.stroke();
      }
      ctx.globalAlpha = k * 0.9;
      ctx.lineWidth = Math.max(0.5, w);
      ctx.stroke();
      grow(a.x, a.y, base * 3);
      grow(b.x, b.y, base * 3);
    }
  }

  function drawParticles(dt) {
    let n = 0;
    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      p.age += dt;
      if (p.age >= p.life) continue;
      particles[n++] = p;
      p.vy += p.g * dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.rot += p.vr * dt;
      ctx.globalAlpha = 1 - p.age / p.life;
      stamp(bitSprite(p.kind, p.color), p.x, p.y, p.size / 8, p.kind === 'sparks' ? Math.atan2(p.vy, p.vx) : p.rot);
    }
    particles.length = n;
  }

  function drawEffects(dt) {
    let n = 0;
    for (let i = 0; i < effects.length; i++) {
      const e = effects[i];
      e.age += dt;
      if (e.age >= e.life) continue;
      effects[n++] = e;
      if (e.age < 0) continue;
      const k = e.age / e.life, r = 4 + (1 - (1 - k) * (1 - k)) * cfg.size * (e.kind === 'wave' ? 2.2 : 1.7);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.beginPath();
      ctx.arc(e.x, e.y, r, 0, TAU);
      if (e.kind === 'wave') {
        ctx.fillStyle = e.color;
        ctx.globalAlpha = (1 - k) * 0.22;
        ctx.fill();
      }
      ctx.strokeStyle = e.color;
      ctx.globalAlpha = 1 - k;
      ctx.lineWidth = 1 + 3 * (1 - k) * (0.5 + cfg.glow / 100);
      ctx.stroke();
      grow(e.x, e.y, r + 8);
    }
    effects.length = n;
  }

  // devuelve true mientras el dibujo siga persiguiendo al puntero
  function follow(src, dt) {
    const lag = still() ? 0 : cfg.follow / 100 * 0.88;
    const k = lag ? 1 - Math.pow(lag, dt * 60) : 1;
    src.fx += (src.x - src.fx) * k;
    src.fy += (src.y - src.fy) * k;
    const ringLag = still() || cfg.shape !== 'dotring' ? 0 : Math.max(0.78, lag);
    const rk = ringLag ? 1 - Math.pow(ringLag, dt * 60) : 1;
    src.rx += (src.x - src.rx) * rk;
    src.ry += (src.y - src.ry) * rk;
    let moving = false;
    if (Math.abs(src.x - src.fx) + Math.abs(src.y - src.fy) > 0.3) moving = true; else { src.fx = src.x; src.fy = src.y; }
    if (Math.abs(src.x - src.rx) + Math.abs(src.y - src.ry) > 0.3) moving = true; else { src.rx = src.x; src.ry = src.y; }
    return moving;
  }

  function drawShape(src, shape, sc) {
    const color = colorNow();
    const rot = POINTERS.includes(shape) || still() ? 0 : angle;
    ctx.globalAlpha = 1;
    if (shape === 'dotring') stamp(outerRing(color), src.rx, src.ry, sc * (down ? 0.8 : 1), 0);
    stamp(shapeSprite(shape, color), src.fx, src.fy, sc * (down ? 0.9 : 1), rot);
  }

  function resizeCanvas() {
    sizeDirty = false;
    vw = window.innerWidth;
    vh = window.innerHeight;
    const next = Math.min(3, window.devicePixelRatio || 1);
    if (next !== dpr) { dpr = next; sprites.clear(); }
    canvas.width = Math.round(vw * dpr);
    canvas.height = Math.round(vh * dpr);
    canvas.style.width = vw + 'px';
    canvas.style.height = vh + 'px';
    dirtyRect = null;
  }

  function clearDirty() {
    if (!dirtyRect) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(dirtyRect[0] - 2, dirtyRect[1] - 2, dirtyRect[2] - dirtyRect[0] + 4, dirtyRect[3] - dirtyRect[1] + 4);
    dirtyRect = null;
  }

  function frame(t) {
    raf = 0;
    if (!enabled() || paused()) return;
    if (sizeDirty) resizeCanvas();
    if (colorDirty) readTheme();
    const dt = lastFrame ? clamp((t - lastFrame) / 1000, 0.001, 0.05) : 1 / 60;
    lastFrame = t;
    const calm = still();
    let again = false;
    if (demo) again = stepDemo(t) || again;

    const recent = !calm && t - lastActive < ACTIVE_MS;
    if (recent) {
      if (cfg.colorMode === 'rainbow') { hue = (hue + dt * 90) % 360; again = true; }
      if (cfg.spin > 0 && cfg.shape !== 'system' && !POINTERS.includes(cfg.shape)) { angle = (angle + dt * cfg.spin / 100 * 7) % TAU; again = true; }
    }
    const target = cfg.grow && hover && !nativeZone ? 1.45 : 1;
    if (calm) scale = target;
    else {
      scale += (target - scale) * Math.min(1, dt * 18);
      if (Math.abs(target - scale) > 0.01) again = true; else scale = target;
    }

    clearDirty();
    box = null;
    ctx.globalCompositeOperation = 'source-over';
    for (const src of [real, ghost]) {
      if (src.on && follow(src, dt)) again = true;
      if (!calm && src.hist.length) { drawTrail(src, t); if (src.hist.length > 1) again = true; }
    }
    drawEffects(dt);
    drawParticles(dt);
    if (real.on && !nativeZone && !dragging && cfg.shape !== 'system') drawShape(real, cfg.shape, scale);
    if (ghost.on) drawShape(ghost, cfg.shape === 'system' ? 'arrow' : cfg.shape, 1);
    ctx.globalAlpha = 1;
    dirtyRect = box;
    if (particles.length || effects.length || again) kick();
    else lastFrame = 0;
  }
  const onFrame = guard(frame);
  function kick() {
    if (!raf && canvas && enabled() && !paused()) raf = window.requestAnimationFrame(onFrame);
  }

  function stop() {
    if (raf) window.cancelAnimationFrame(raf);
    raf = 0;
    lastFrame = 0;
    particles.length = 0;
    effects.length = 0;
    real.hist.length = 0;
    demo = null;
    ghost.on = false;
    ghost.hist.length = 0;
    if (ctx) clearDirty();
  }

  function ensureCanvas() {
    if (canvas) return;
    canvas = document.createElement('canvas');
    canvas.id = 'curLayer';
    canvas.setAttribute('aria-hidden', 'true');
    // fuera de body: las animaciones de ventana lo desplazarían
    root.appendChild(canvas);
    ctx = canvas.getContext('2d');
  }

  function refresh() {
    if (broken) return;
    try {
      if (!enabled() || paused()) {
        stop();
        if (canvas) canvas.style.display = enabled() ? '' : 'none';
      } else {
        ensureCanvas();
        canvas.style.display = '';
        if (still()) { particles.length = 0; effects.length = 0; real.hist.length = 0; ghost.hist.length = 0; }
        kick();
      }
      syncHidden();
    } catch (err) { fail(err); }
  }

  // ------------------------------------------------------------------ ratón (solo se observa)
  function zone(target) {
    const el = target && target.closest ? target : null;
    nativeZone = !!(el && el.closest(NATIVE));
    const hit = el && el.closest(CLICKABLE);
    hover = !!(hit && !hit.disabled);
  }

  function place(x, y) {
    if (!real.on) {
      real.on = true;
      real.px = real.fx = real.rx = x;
      real.py = real.fy = real.ry = y;
      syncHidden();
    }
    real.x = x;
    real.y = y;
  }

  const onMove = guard((ev) => {
    if (down && ev.buttons === 0) down = false;  // arrastrar la ventana se come el pointerup
    if (ev.pointerType === 'touch' || !enabled() || paused()) return;
    const wasOff = !real.on || dragging;
    dragging = false;
    if (wasOff) zone(ev.target);
    place(ev.clientX, ev.clientY);
    if (wasOff) syncHidden();
    if (demo) endDemo();
    lastActive = now();
    moveEmit(real);
    kick();
  });

  const onOver = guard((ev) => {
    if (ev.pointerType === 'touch' || !enabled()) return;
    zone(ev.target);
    kick();
  });

  const leave = guard(() => {
    real.on = false;
    real.hist.length = 0;
    down = false;
    syncHidden();
    kick();
  });

  const onDown = guard((ev) => {
    if (ev.pointerType === 'touch' || !enabled() || paused()) return;
    if (ev.button !== 0 && ev.button !== 2) return;   // los laterales son atrás/adelante
    down = true;
    zone(ev.target);
    place(ev.clientX, ev.clientY);
    lastActive = now();
    clickAt(ev.clientX, ev.clientY);
    kick();
  });
  const onUp = guard(() => { if (down) { down = false; kick(); } });
  const onDrag = guard(() => {
    if (dragging || !enabled()) return;
    dragging = true;
    syncHidden();
    kick();
  });

  // ------------------------------------------------------------------ demostración en la vista previa
  function startDemo() {
    if (!ui || !ui.open || !enabled() || paused() || still()) return;
    const r = ui.stage.getBoundingClientRect();
    if (!r.width) return;
    demo = { t0: now(), cx: r.left + r.width / 2, cy: r.top + r.height / 2, ax: r.width * 0.36, ay: r.height * 0.3, clicked: false };
    ghost.on = true;
    ghost.hist.length = 0;
    ghost.x = ghost.px = ghost.fx = ghost.rx = demo.cx;
    ghost.y = ghost.py = ghost.fy = ghost.ry = demo.cy;
    kick();
  }
  function stepDemo(t) {
    const k = clamp((t - demo.t0) / 1600, 0, 1);
    ghost.x = demo.cx + Math.sin(k * TAU) * demo.ax;
    ghost.y = demo.cy + Math.sin(k * TAU * 2) * demo.ay;
    lastActive = t;
    moveEmit(ghost);
    if (!demo.clicked && k >= 0.99) { demo.clicked = true; clickAt(ghost.x, ghost.y); }
    if (t - demo.t0 > 2300) { endDemo(); return true; }
    return true;
  }
  function endDemo() {
    demo = null;
    ghost.on = false;
    ghost.hist.length = 0;
    kick();
  }

  // ------------------------------------------------------------------ diálogo de ajustes
  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function button(cls, text, onClick) {
    const b = el('button', cls, text);
    b.type = 'button';
    b.setAttribute('data-sfx', 'select');
    b.addEventListener('click', onClick);
    return b;
  }
  function section(parent, title) {
    const s = el('div', 'curdlg-section');
    s.appendChild(el('strong', 'curdlg-label', title));
    parent.appendChild(s);
    return s;
  }
  function chips(parent, key, list, cls) {
    const wrap = el('div', 'curdlg-chips' + (cls ? ' ' + cls : ''));
    for (const [id, label] of list) {
      const b = button('chip-btn', undefined, () => change({ [key]: id }));
      if (key === 'shape' && id !== 'system') {
        const thumb = el('canvas', 'curdlg-thumb');
        thumb.width = thumb.height = 56;
        thumb.setAttribute('aria-hidden', 'true');
        b.appendChild(thumb);
        ui.thumbs.push([id, thumb]);
      }
      b.appendChild(el('span', '', label));
      wrap.appendChild(b);
      ui.chips.push([key, id, b]);
    }
    parent.appendChild(wrap);
    return wrap;
  }
  function slider(parent, key, label, unit) {
    const row = el('div', 'curdlg-slider');
    const head = el('div', 'curdlg-slider-head');
    head.appendChild(el('span', '', label));
    const out = el('output', 'curdlg-value');
    head.appendChild(out);
    const input = el('input', 'range');
    input.type = 'range';
    input.min = String(RANGES[key][0]);
    input.max = String(RANGES[key][1]);
    input.setAttribute('aria-label', label);
    input.addEventListener('input', () => change({ [key]: Number(input.value) }, true));
    input.addEventListener('change', () => startDemo());
    row.appendChild(head);
    row.appendChild(input);
    parent.appendChild(row);
    ui.sliders.push({ key, unit, input, out });
  }

  function paintThumbs() {
    if (colorDirty) readTheme();
    const color = colorNow();
    for (const [shape, c] of ui.thumbs) {
      const g = c.getContext('2d');
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.clearRect(0, 0, 56, 56);
      const tip = POINTERS.includes(shape);
      g.setTransform(1, 0, 0, 1, tip ? 14 : 28, tip ? 9 : 28);
      g.lineJoin = 'round';
      g.lineCap = 'round';
      paintShape(g, shape, 36, color);
      if (shape === 'dotring') {
        g.strokeStyle = color;
        g.lineWidth = 2.5;
        g.beginPath();
        g.arc(0, 0, 20, 0, TAU);
        g.stroke();
      }
    }
  }

  function syncUi() {
    if (!ui || !ui.open) return;
    for (const [key, id, b] of ui.chips) {
      const on = cfg[key] === id;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    for (const s of ui.sliders) {
      const [lo, hi] = RANGES[s.key];
      s.input.value = String(cfg[s.key]);
      s.input.style.setProperty('--fill', Math.round((cfg[s.key] - lo) / (hi - lo) * 100) + '%');
      s.out.textContent = cfg[s.key] + s.unit;
    }
    ui.grow.checked = cfg.grow;
    ui.color.value = cfg.color;
    ui.note.hidden = !still();
    paintThumbs();
  }

  function buildDialog() {
    ui = { chips: [], sliders: [], thumbs: [], open: false };
    const overlay = el('div', 'curdlg');
    overlay.hidden = true;
    const card = el('div', 'curdlg-card');
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-modal', 'true');
    card.setAttribute('aria-label', 'Cursor');

    const head = el('div', 'curdlg-head');
    head.appendChild(el('strong', 'curdlg-title', 'Cursor'));
    const x = button('curdlg-close', '✕', close);
    x.setAttribute('aria-label', 'Cerrar');
    x.setAttribute('data-sfx', 'close');
    head.appendChild(x);
    card.appendChild(head);

    const body = el('div', 'curdlg-body');
    const stage = el('div', 'curdlg-stage');
    stage.appendChild(el('span', '', 'Vista previa: mueve el ratón y haz clic aquí'));
    body.appendChild(stage);
    const note = el('p', 'curdlg-note', 'Las animaciones están desactivadas: solo se ve la forma del cursor.');
    body.appendChild(note);

    const presets = section(body, 'Preajustes');
    const pw = el('div', 'curdlg-chips');
    for (const [label, values] of PRESETS) pw.appendChild(button('chip-btn', label, () => change(Object.assign({ grow: true }, values))));
    presets.appendChild(pw);

    chips(section(body, 'Forma'), 'shape', SHAPES, 'curdlg-shapes');
    chips(section(body, 'Estela'), 'trail', TRAILS);
    chips(section(body, 'Efecto al hacer clic'), 'click', CLICKS);

    const colorSec = section(body, 'Color');
    const colorRow = chips(colorSec, 'colorMode', COLOR_MODES);
    for (const hex of SWATCHES) {
      const dot = button('curdlg-dot', undefined, () => change({ color: hex, colorMode: 'own' }));
      dot.style.setProperty('--dot', hex);
      dot.title = hex;
      dot.setAttribute('aria-label', hex);
      colorRow.appendChild(dot);
    }
    const color = el('input', 'curdlg-color');
    color.type = 'color';
    color.setAttribute('aria-label', 'Elegir cualquier color');
    color.title = 'Elegir cualquier color';
    color.addEventListener('input', () => change({ color: color.value, colorMode: 'own' }, true));
    color.addEventListener('change', () => startDemo());
    colorRow.appendChild(color);

    const sliders = section(body, 'Ajustes finos');
    const grid = el('div', 'curdlg-grid');
    sliders.appendChild(grid);
    slider(grid, 'size', 'Tamaño', ' px');
    slider(grid, 'amount', 'Largo y cantidad de la estela', ' %');
    slider(grid, 'glow', 'Intensidad del brillo', ' %');
    slider(grid, 'spin', 'Velocidad de giro', ' %');
    slider(grid, 'follow', 'Suavidad al seguir', ' %');

    const growRow = el('div', 'curdlg-toggle');
    growRow.appendChild(el('span', '', 'Crecer sobre lo que se puede pulsar'));
    const sw = el('label', 'switch');
    const chk = el('input');
    chk.type = 'checkbox';
    chk.setAttribute('aria-label', 'Crecer sobre lo que se puede pulsar');
    chk.addEventListener('change', () => change({ grow: chk.checked }, true));
    sw.appendChild(chk);
    sw.appendChild(el('span', 'slider'));
    growRow.appendChild(sw);
    sliders.appendChild(growRow);
    if (window.BeaseWindows) window.BeaseWindows.cursorSection(body);
    card.appendChild(body);

    const foot = el('div', 'curdlg-foot');
    foot.appendChild(button('chip-btn', 'Restablecer', () => change(Object.assign({}, DEFAULTS))));
    foot.appendChild(button('chip-btn active', 'Listo', close));
    card.appendChild(foot);
    overlay.appendChild(card);
    overlay.addEventListener('pointerdown', (ev) => { if (ev.target === overlay) close(); });
    document.body.appendChild(overlay);

    Object.assign(ui, { overlay, stage, note, color, grow: chk, close: x });
  }

  function open() {
    if (!ui) buildDialog();
    // el panel de Ambiente se cierra solo con un clic fuera: mejor cerrarlo ya
    const amb = document.getElementById('ambClose');
    if (amb) amb.click();
    ui.back = document.activeElement;
    ui.open = true;
    ui.overlay.hidden = false;
    syncUi();
    if (ui.close.focus) ui.close.focus();
    startDemo();
  }
  function close() {
    if (!ui || !ui.open) return;
    ui.open = false;
    ui.overlay.hidden = true;
    if (demo) endDemo();
    saveNow(false);
    if (ui.back && ui.back.isConnected && ui.back.focus) ui.back.focus({ preventScroll: true });
  }

  function insertRow() {
    if (document.getElementById('curRow')) return;
    const host = root.getAttribute('data-ui') === 'solid' ? document.getElementById('lookCard') : document.getElementById('ambPop');
    if (!host) return;
    const row = el('div', 'pop-row');
    row.id = 'curRow';
    const info = el('div', 'pop-info');
    info.appendChild(el('strong', '', 'Cursor'));
    info.appendChild(el('span', '', 'Forma, estela y efectos del ratón.'));
    row.appendChild(info);
    row.appendChild(button('chip-btn', 'Personalizar', open));
    host.appendChild(row);
  }

  // ------------------------------------------------------------------ arranque
  function init() {
    insertRow();
    const passive = { capture: true, passive: true };
    window.addEventListener('pointermove', onMove, passive);
    window.addEventListener('pointerover', onOver, passive);
    window.addEventListener('pointerdown', onDown, passive);
    window.addEventListener('pointerup', onUp, passive);
    window.addEventListener('pointercancel', onUp, passive);
    window.addEventListener('pointerout', (ev) => { if (!ev.relatedTarget) leave(); }, passive);
    root.addEventListener('pointerleave', leave, { passive: true });
    window.addEventListener('dragstart', onDrag, passive);
    window.addEventListener('dragenter', onDrag, passive);
    window.addEventListener('blur', leave);
    window.addEventListener('resize', () => { sizeDirty = true; kick(); }, { passive: true });
    window.addEventListener('pagehide', () => saveNow(true));
    document.addEventListener('visibilitychange', refresh);
    window.addEventListener('keydown', (ev) => {
      if (ev.key === 'Tab' && ui && ui.open) {  // el teclado no sale del diálogo
        const items = Array.from(ui.overlay.querySelectorAll('button,input')).filter(n => !n.disabled && n.getClientRects().length);
        const first = items[0], last = items[items.length - 1];
        const inside = ui.overlay.contains(document.activeElement);
        if (items.length && (!inside || document.activeElement === (ev.shiftKey ? first : last))) {
          ev.preventDefault();
          (ev.shiftKey ? last : first).focus();
        }
        return;
      }
      if (ev.key !== 'Escape' || !ui || !ui.open) return;
      if (ui.color.getAttribute('aria-expanded') === 'true') return;  // primero se cierra el selector de color
      ev.preventDefault();
      ev.stopImmediatePropagation();
      close();
    }, true);
    if (media && media.addEventListener) media.addEventListener('change', refresh);

    if (window.MutationObserver) {
      let state = '';
      const rootState = () => [paused(), still()].join();
      state = rootState();
      new window.MutationObserver(() => {
        const next = rootState();
        if (next === state) return;
        state = next;
        refresh();
        syncUi();
      }).observe(root, { attributes: true, attributeFilter: ['class'] });
      if (document.body) {
        new window.MutationObserver(() => { colorDirty = true; kick(); })
          .observe(document.body, { attributes: true, attributeFilter: ['class', 'style'] });
      }
    }
    load();
  }

  window.BeaseCursor = {
    SHAPES: SHAPES.map(s => s[0]), TRAILS: TRAILS.map(s => s[0]), CLICKS: CLICKS.map(s => s[0]),
    open, close, windowsImages,
    set: (patch) => change(patch, true),
    get: () => Object.assign({}, cfg),
    broken: () => broken,
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
