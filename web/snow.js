/* Nieve ligera para Bease: sprites pre-renderizados, 60 fps, pausa real y DPR limitado. */
(() => {
  const canvas = document.getElementById('snow');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const TAU = Math.PI * 2;
  const FRAME_MS = 1000 / 60;
  const MAX_DT = 0.05;
  const MAX_R = 3.6;
  const HALO_FACTOR = 3.4;
  const SPR = 64;
  const SPR_SCALE = (SPR / 2) / (MAX_R * HALO_FACTOR);
  const DRAW_PER_R = 2 * HALO_FACTOR;
  const TARGET_MAX = 110;
  const TARGET_MIN = 45;
  let W = 0, H = 0, DPR = 1, flakes = [], raf = 0, lastDraw = 0, acc = 0, resizeTimer = 0;
  let blurred = false;
  let sprites = null;
  const mql = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;

  function rnd(a, b) { return a + Math.random() * (b - a); }

  function makeSprite(golden, halo) {
    const c = document.createElement('canvas');
    c.width = c.height = SPR;
    const g = c.getContext('2d');
    if (!g) return c;
    const cx = SPR / 2;
    if (halo) {
      const rad = MAX_R * HALO_FACTOR * SPR_SCALE;
      const grad = g.createRadialGradient(cx, cx, 0, cx, cx, rad);
      if (golden) {
        grad.addColorStop(0, 'rgba(255, 244, 205, .95)');
        grad.addColorStop(0.45, 'rgba(255, 214, 110, .5)');
        grad.addColorStop(1, 'rgba(255, 196, 70, 0)');
      } else {
        grad.addColorStop(0, 'rgba(255, 255, 255, .95)');
        grad.addColorStop(0.45, 'rgba(224, 238, 255, .45)');
        grad.addColorStop(1, 'rgba(190, 216, 255, 0)');
      }
      g.fillStyle = grad;
      g.beginPath();
      g.arc(cx, cx, rad, 0, TAU);
      g.fill();
    }
    g.save();
    g.shadowColor = golden ? 'rgba(255, 190, 60, .65)' : 'rgba(37, 99, 235, .30)';
    g.shadowBlur = 9 * SPR_SCALE;
    g.fillStyle = golden ? 'rgba(255, 222, 130, 1)' : 'rgba(255, 255, 255, 1)';
    g.beginPath();
    g.arc(cx, cx, MAX_R * SPR_SCALE, 0, TAU);
    g.fill();
    g.restore();
    return c;
  }

  function buildSprites() {
    if (sprites) return;
    sprites = {
      nearNormal: makeSprite(false, true),
      nearGold: makeSprite(true, true),
      farNormal: makeSprite(false, false),
      farGold: makeSprite(true, false),
    };
  }

  function makeFlake(anywhere = true) {
    const depth = Math.pow(Math.random(), 1.35);
    const r = 0.7 + depth * 2.9;
    const xmas = document.body.classList.contains('christmas-on');
    return {
      x: anywhere ? Math.random() * W : Math.random() * (W + 20) - 10,
      y: anywhere ? Math.random() * H : -14,
      r, depth,
      vy: 0.22 + depth * 1.05,
      driftAmp: 0.25 + depth * 1.5,
      driftSpeed: rnd(0.006, 0.02),
      phase: rnd(0, TAU),
      alpha: 0.32 + depth * 0.58,
      twinkle: rnd(0.5, 1.5),
      golden: xmas && Math.random() < 0.16,
      life: 0,
    };
  }

  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, 1.25);
    W = Math.max(1, window.innerWidth);
    H = Math.max(1, window.innerHeight);
    canvas.width = Math.floor(W * DPR);
    canvas.height = Math.floor(H * DPR);
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    const target = Math.min(TARGET_MAX, Math.max(TARGET_MIN, Math.round((W * H) / 9000)));
    while (flakes.length < target) flakes.push(makeFlake(true));
    if (flakes.length > target) flakes.length = target;
  }

  function prefersReduced() {
    return (mql && mql.matches) || document.documentElement.classList.contains('no-motion');
  }

  function canRun() {
    return !document.hidden && !blurred
      && document.body.classList.contains('christmas-on')
      && !document.documentElement.classList.contains('fx-paused')
      && !document.body.classList.contains('snow-off')
      && !prefersReduced();
  }

  function paint(now, dt) {
    if (W <= 0 || H <= 0) return;
    ctx.clearRect(0, 0, W, H);
    const wind = Math.sin(now * 0.00033) * 0.42 + 0.14;
    for (let i = 0; i < flakes.length; i++) {
      let f = flakes[i];
      if (dt > 0) {
        f.life += dt;
        f.y += f.vy * dt * 60;
        f.phase += f.driftSpeed * dt * 60;
        f.x += wind * (f.depth + 0.25) * dt * 60;
        const px = f.x + Math.sin(f.phase) * f.driftAmp;
        if (f.y > H + 14 || px > W + 26 || px < -30) {
          flakes[i] = makeFlake(false);
          continue;
        }
      }
      const x = f.x + Math.sin(f.phase) * f.driftAmp;
      const y = f.y;
      const tw = 0.86 + 0.14 * Math.sin(f.life * f.twinkle + f.phase);
      const a = f.alpha * tw;
      const spr = f.depth > 0.55
        ? (f.golden ? sprites.nearGold : sprites.nearNormal)
        : (f.golden ? sprites.farGold : sprites.farNormal);
      const s = DRAW_PER_R * f.r;
      ctx.globalAlpha = a < 0 ? 0 : (a > 1 ? 1 : a);
      ctx.drawImage(spr, x - s / 2, y - s / 2, s, s);
    }
    ctx.globalAlpha = 1;
  }

  function stop() {
    if (raf) { cancelAnimationFrame(raf); raf = 0; }
  }

  function start() {
    if (raf || !canRun()) return;
    lastDraw = 0;
    acc = 0;
    raf = requestAnimationFrame(frame);
  }

  function frame(now) {
    raf = 0;
    if (!canRun()) return;
    if (!lastDraw) { lastDraw = now; acc = FRAME_MS; }
    // Acumulador con timestamps de rAF: un solo dibujo por fotograma, sin déficit.
    acc += Math.min(MAX_DT * 1000, Math.max(0, now - lastDraw));
    lastDraw = now;
    if (acc < FRAME_MS - 0.5) {
      raf = requestAnimationFrame(frame);
      return;
    }
    const dt = Math.min(MAX_DT, acc / 1000);
    acc = 0;
    paint(now, dt);
    if (canRun()) raf = requestAnimationFrame(frame);
  }

  function sync() {
    if (canRun()) {
      start();
      return;
    }
    stop();
    if (prefersReduced() && !document.hidden && document.body.classList.contains('christmas-on') && !document.body.classList.contains('snow-off')) {
      paint(performance.now(), 0);
    }
  }

  function scheduleResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      resize();
      sync();
    }, 140);
  }

  buildSprites();
  resize();
  window.addEventListener('resize', scheduleResize, { passive: true });
  window.addEventListener('blur', () => { blurred = true; sync(); });
  window.addEventListener('focus', () => { blurred = false; sync(); });
  document.addEventListener('visibilitychange', sync);
  if (mql) {
    if (typeof mql.addEventListener === 'function') mql.addEventListener('change', sync);
    else if (typeof mql.addListener === 'function') mql.addListener(sync);
  }
  const mo = new MutationObserver(sync);
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  if (document.body) mo.observe(document.body, { attributes: true, attributeFilter: ['class'] });
  sync();
})();
