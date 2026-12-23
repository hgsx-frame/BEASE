/* Bease · FX: partículas, confeti y microinteracciones (el sonido vive en sound.js) */
(() => {
  'use strict';

  // ============================================================ CANVAS FX (confeti + polvo dorado)
  const FX = (() => {
    const canvas = document.getElementById('fx');
    const ctx = canvas ? canvas.getContext('2d') : null;
    const root = document.documentElement;
    const FRAME_MS = 1000 / 60;
    const MAX_DT = 0.05;
    const DUST_COUNT = 14;
    let W = 0, H = 0, DPR = 1, parts = [], dust = [], raf = 0, last = 0, acc = 0, dustOn = false;
    let blurred = false;
    let sprites = null;
    const COLORS = ['#ffd45c', '#ffe89a', '#6ab0ff', '#ffffff', '#ff8a8a', '#5be0a8', '#f3c64f', '#9cc8ff'];

    function buildSprites() {
      if (sprites) return;
      const make = (golden, spark) => {
        const c = document.createElement('canvas');
        c.width = c.height = 64;
        const g = c.getContext('2d');
        if (!g) return c;
        const cx = 32;
        const grad = g.createRadialGradient(cx, cx, 0, cx, cx, 22);
        if (golden) {
          grad.addColorStop(0, 'rgba(255, 244, 200, .95)');
          grad.addColorStop(0.4, 'rgba(255, 212, 92, .55)');
          grad.addColorStop(1, 'rgba(255, 200, 70, 0)');
        } else {
          grad.addColorStop(0, 'rgba(255, 255, 255, .95)');
          grad.addColorStop(0.4, 'rgba(180, 215, 255, .5)');
          grad.addColorStop(1, 'rgba(180, 215, 255, 0)');
        }
        g.fillStyle = grad;
        g.beginPath(); g.arc(cx, cx, 22, 0, Math.PI * 2); g.fill();
        g.save();
        g.shadowColor = golden ? 'rgba(255, 200, 70, .95)' : 'rgba(180, 215, 255, .95)';
        g.shadowBlur = 8;
        g.fillStyle = golden ? '#ffe28a' : '#ffffff';
        g.beginPath(); g.arc(cx, cx, 5, 0, Math.PI * 2); g.fill();
        g.restore();
        if (spark) {
          g.strokeStyle = '#fff3bd';
          g.lineWidth = 2;
          g.beginPath();
          g.moveTo(cx - 18, cx); g.lineTo(cx + 18, cx);
          g.moveTo(cx, cx - 18); g.lineTo(cx, cx + 18);
          g.stroke();
        }
        return c;
      };
      sprites = { gold: make(true, false), goldSpark: make(true, true), white: make(false, false) };
    }

    function canRun() {
      return !document.hidden && !blurred && !root.classList.contains('fx-paused') && !root.classList.contains('anim-off');
    }

    function resize() {
      if (!canvas) return;
      DPR = Math.min(window.devicePixelRatio || 1, 1.25);
      W = window.innerWidth; H = window.innerHeight;
      canvas.width = Math.max(1, Math.floor(W * DPR));
      canvas.height = Math.max(1, Math.floor(H * DPR));
      canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    }

    function makeDust(initial = true) {
      return {
        x: Math.random() * W,
        y: initial ? Math.random() * H : H + 10 + Math.random() * 40,
        r: 1 + Math.random() * 2.2,
        vy: 6 + Math.random() * 16,
        vx: (Math.random() - 0.5) * 10,
        phase: Math.random() * Math.PI * 2,
        speed: 0.6 + Math.random() * 1.4,
        gold: Math.random() < 0.6,
        alpha: 0.25 + Math.random() * 0.55,
      };
    }

    function setDust(on) {
      dustOn = !!on;
      if (dustOn && dust.length === 0 && W > 0) {
        for (let i = 0; i < DUST_COUNT; i++) dust.push(makeDust(true));
      }
      if (!dustOn) dust = [];
      syncLoop();
    }

    function stopLoop() {
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
    }

    function ensureLoop() {
      if (!ctx || raf || !canRun() || !(dustOn || parts.length)) return;
      last = 0;
      acc = 0;
      raf = requestAnimationFrame(step);
    }

    function syncLoop() {
      if (root.classList.contains('anim-off')) {  // sin animaciones no quedan chispas congeladas
        parts.length = 0;
        if (ctx) ctx.clearRect(0, 0, W, H);
      }
      if (dustOn || parts.length) {
        if (canRun()) ensureLoop();
        else stopLoop();
      } else {
        stopLoop();
      }
    }

    function syncPauseClass() {
      if (document.hidden || blurred) root.classList.add('fx-paused');
      else root.classList.remove('fx-paused');
      syncLoop();
    }

    function step(now) {
      raf = 0;
      if (!ctx || !canRun()) return;
      if (!last) { last = now; acc = FRAME_MS; }
      // Acumulador con timestamps de rAF: un dibujo por fotograma, sin déficit.
      acc += Math.min(MAX_DT * 1000, Math.max(0, now - last));
      last = now;
      if (acc < FRAME_MS - 0.5) {
        raf = requestAnimationFrame(step);
        return;
      }
      const dt = Math.min(MAX_DT, acc / 1000);
      acc = 0;
      ctx.clearRect(0, 0, W, H);

      // polvo dorado ascendente (sprites pre-renderizados, sin shadowBlur por partícula)
      if (dustOn) {
        for (const d of dust) {
          d.y -= d.vy * dt;
          d.x += Math.sin(now / 1000 * d.speed + d.phase) * 6 * dt + d.vx * dt;
          if (d.y < -12) { Object.assign(d, makeDust(false)); }
          const a = d.alpha * (0.55 + 0.45 * Math.sin(now / 1000 * 2.2 * d.speed + d.phase));
          const spr = d.gold ? (d.r > 2.2 ? sprites.goldSpark : sprites.gold) : sprites.white;
          const s = 26 + d.r * 4;
          ctx.globalAlpha = Math.max(0, Math.min(1, a));
          ctx.drawImage(spr, d.x - s / 2, d.y - s / 2, s, s);
        }
        ctx.globalAlpha = 1;
      }

      // confeti / chispas (sin shadowBlur; transform por partícula sin save/restore)
      if (parts.length) {
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
        for (let i = parts.length - 1; i >= 0; i--) {
          const p = parts[i];
          p.life -= dt;
          if (p.life <= 0) { parts.splice(i, 1); continue; }
          p.vy += p.g * dt;
          p.vx *= (1 - p.drag * dt);
          p.x += p.vx * dt; p.y += p.vy * dt;
          p.rot += p.vr * dt;
          const t = p.life / p.maxLife;
          const a = Math.min(1, t * 2.2) * p.alpha;
          ctx.setTransform(DPR, 0, 0, DPR, DPR * p.x, DPR * p.y);
          ctx.globalAlpha = Math.max(0, Math.min(1, a));
          ctx.rotate(p.rot);
          ctx.fillStyle = p.color;
          if (p.shape === 'circle') {
            ctx.beginPath(); ctx.arc(0, 0, p.size * 0.5, 0, Math.PI * 2); ctx.fill();
          } else if (p.shape === 'star') {
            const s = p.size;
            ctx.beginPath();
            ctx.moveTo(0, -s); ctx.lineTo(s * 0.26, -s * 0.26); ctx.lineTo(s, 0); ctx.lineTo(s * 0.26, s * 0.26);
            ctx.lineTo(0, s); ctx.lineTo(-s * 0.26, s * 0.26); ctx.lineTo(-s, 0); ctx.lineTo(-s * 0.26, -s * 0.26);
            ctx.closePath(); ctx.fill();
          } else {
            ctx.fillRect(-p.size * 0.5, -p.size * 0.28, p.size, p.size * 0.56);
          }
        }
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
        ctx.globalAlpha = 1;
      }

      if ((dustOn || parts.length) && canRun()) raf = requestAnimationFrame(step);
    }

    function burst(x, y, opts = {}) {
      if (!ctx || root.classList.contains('anim-off')) return;
      if (W === 0) resize();
      const count = opts.count || 46;
      const spread = opts.spread || 360;
      const power = opts.power || 520;
      const baseAngle = opts.angle != null ? opts.angle : -Math.PI / 2;
      const gravity = opts.gravity != null ? opts.gravity : 980;
      for (let i = 0; i < count; i++) {
        const ang = baseAngle + (Math.random() - 0.5) * (spread * Math.PI / 180);
        const sp = power * (0.35 + Math.random() * 0.85);
        const life = 0.9 + Math.random() * (opts.life || 0.9);
        const shapeRoll = Math.random();
        parts.push({
          x: x + (Math.random() - 0.5) * 8, y: y + (Math.random() - 0.5) * 8,
          vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp,
          g: gravity * (0.8 + Math.random() * 0.5), drag: 1.2 + Math.random() * 1.6,
          life, maxLife: life, alpha: 0.75 + Math.random() * 0.25,
          size: 5 + Math.random() * 7, rot: Math.random() * Math.PI * 2, vr: (Math.random() - 0.5) * 14,
          color: COLORS[(Math.random() * COLORS.length) | 0],
          shape: shapeRoll < 0.45 ? 'rect' : (shapeRoll < 0.8 ? 'star' : 'circle'),
        });
      }
      ensureLoop();
    }

    function celebrate() {
      const cx = window.innerWidth / 2, cy = window.innerHeight * 0.42;
      burst(cx, cy, { count: 70, power: 640, life: 1.3, spread: 360 });
      setTimeout(() => burst(window.innerWidth * 0.2, window.innerHeight * 0.55, { count: 42, power: 560, angle: -Math.PI / 2.6, spread: 120 }), 140);
      setTimeout(() => burst(window.innerWidth * 0.8, window.innerHeight * 0.55, { count: 42, power: 560, angle: -Math.PI / 1.5, spread: 120 }), 220);
    }

    let resizeTimer = 0;
    function onResize() {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => { resize(); syncLoop(); }, 120);
    }

    if (canvas) {
      buildSprites();
      resize();
      window.addEventListener('resize', onResize, { passive: true });
      window.addEventListener('blur', () => { blurred = true; syncPauseClass(); });
      window.addEventListener('focus', () => { blurred = false; syncPauseClass(); });
      document.addEventListener('visibilitychange', syncPauseClass);
    }

    return { burst, celebrate, setDust, resize };
  })();

  // ============================================================ MICROINTERACCIONES
  const Interactive = (() => {
    let lastTilt = null;
    let pendingEl = null;
    let pendingX = 0, pendingY = 0;
    let raf = 0, resetTimer = 0;

    function resetTilt() {
      if (!lastTilt) return;
      lastTilt.classList.remove('tilting');
      lastTilt.style.transform = '';
      lastTilt = null;
    }

    function applyTilt() {
      raf = 0;
      const el = pendingEl;
      if (!el || !el.isConnected) return;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      const px = Math.min(1, Math.max(0, (pendingX - r.left) / r.width));
      const py = Math.min(1, Math.max(0, (pendingY - r.top) / r.height));
      el.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
      el.style.setProperty('--my', (py * 100).toFixed(1) + '%');
      const tiltable = el.classList.contains('stat-card') || el.classList.contains('feature') || el.classList.contains('changelog-item');
      if (tiltable) {
        if (lastTilt && lastTilt !== el) resetTilt();
        lastTilt = el;
        el.classList.add('tilting');
        const rx = (0.5 - py) * 7;
        const ry = (px - 0.5) * 9;
        el.style.transform = `perspective(760px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translate3d(0, -2px, 0)`;
      } else {
        resetTilt();
      }
    }

    function scheduleTilt() {
      if (!raf) raf = requestAnimationFrame(applyTilt);
    }

    function clearTilt() {
      pendingEl = null;
      if (resetTimer) { clearTimeout(resetTimer); resetTimer = 0; }
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
      resetTilt();
    }

    function init() {
      // ondas de clic
      document.addEventListener('pointerdown', (ev) => {
        const el = ev.target instanceof Element ? ev.target.closest('.btn, .tab, .seg-btn, .chip-btn, .tb-btn, .f10-link, .link-btn, .backup-row, .changelog-item') : null;
        if (!el || el.disabled) return;
        try {
          const r = el.getBoundingClientRect();
          const size = Math.max(r.width, r.height) * 1.05;
          const span = document.createElement('span');
          span.className = 'ripple';
          span.style.width = span.style.height = size + 'px';
          span.style.left = (ev.clientX - r.left - size / 2) + 'px';
          span.style.top = (ev.clientY - r.top - size / 2) + 'px';
          el.appendChild(span);
          setTimeout(() => span.remove(), 650);
        } catch (_) { /* noop */ }
      }, true);

      // luz que sigue al ratón + inclinación suave en tarjetas (un solo estilo por fotograma)
      document.addEventListener('pointermove', (ev) => {
        const el = ev.target instanceof Element ? ev.target.closest('.tilt') : null;
        if (!el) {
          pendingEl = null;
          if (raf) { cancelAnimationFrame(raf); raf = 0; }
          // Evita parpadeo al cruzar el hueco entre tarjetas: solo suelta tras una pausa breve.
          if (lastTilt && !resetTimer) resetTimer = setTimeout(() => { resetTimer = 0; if (!pendingEl) resetTilt(); }, 90);
          return;
        }
        if (resetTimer) { clearTimeout(resetTimer); resetTimer = 0; }
        pendingEl = el;
        pendingX = ev.clientX;
        pendingY = ev.clientY;
        scheduleTilt();
      }, { passive: true });

      document.addEventListener('pointerleave', clearTilt, true);
      document.documentElement.addEventListener('mouseleave', clearTilt);
      document.addEventListener('pointercancel', clearTilt, true);
      window.addEventListener('blur', clearTilt);
    }

    return { init };
  })();

  window.BeaseFX = {
    burst: FX.burst,
    celebrate: FX.celebrate,
    setDust: FX.setDust,
    initInteractions: Interactive.init,
  };
})();
