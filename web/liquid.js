/* Liquid Glass (solo Solid): una lente SVG dobla el fondo en los cantos de cada panel, como un cristal curvo,
   y un brillo sigue al cursor sobre los botones. Solo trabaja con body.btn-shape-liquid. */
(() => {
  'use strict';

  // Solo en lo que no se desplaza: en las tarjetas, la lente se recalculaba en cada paso del scroll y frenaba el menú.
  const LENS = '.side, .modal-card, .toast, .dd-menu, .search-list';
  const GLOW = 'button:not(:disabled), .dropdown:not(.disabled)';
  const NS = 'http://www.w3.org/2000/svg';
  const body = document.body;
  const filters = new Map();        // medida -> <filter>
  const watched = new Set();
  let svg = null, glow = null, mutations = null, sizes = null, timer = 0, serial = 0, resizing = 0;
  const waiting = new Set();

  const active = () => body.classList.contains('btn-shape-liquid');

  // Mapa de desplazamiento: rojo = eje x, verde = eje y, 128 = no mover. Solo se curva una franja junto al borde.
  function lensMap(w, h, r, bezel) {
    const k = 0.5, cw = Math.max(1, Math.round(w * k)), ch = Math.max(1, Math.round(h * k));
    const canvas = document.createElement('canvas');
    canvas.width = cw; canvas.height = ch;
    const ctx = canvas.getContext('2d');
    const img = ctx.createImageData(cw, ch);
    for (let j = 0; j < ch; j++) {
      const py = (j + 0.5) / k - h / 2;
      for (let i = 0; i < cw; i++) {
        const px = (i + 0.5) / k - w / 2;
        const qx = Math.abs(px) - (w / 2 - r), qy = Math.abs(py) - (h / 2 - r);
        const depth = r - (Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0));
        let nx = 0, ny = 0;
        if (depth >= 0 && depth < bezel) {
          if (qx > 0 && qy > 0) { const len = Math.hypot(qx, qy); nx = qx / len; ny = qy / len; }
          else if (qx > qy) nx = 1;
          else ny = 1;
          const bend = (1 - depth / bezel) ** 2;
          nx *= Math.sign(px) * bend; ny *= Math.sign(py) * bend;
        }
        const o = (j * cw + i) * 4;
        img.data[o] = 128 - 127 * nx;       // muestrea hacia dentro: el canto amplía lo que hay detrás
        img.data[o + 1] = 128 - 127 * ny;
        img.data[o + 2] = 128;
        img.data[o + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    return canvas.toDataURL('image/png');
  }

  function node(name, attrs) {
    const el = document.createElementNS(NS, name);
    Object.entries(attrs).forEach(([key, value]) => el.setAttribute(key, value));
    return el;
  }

  function filterFor(w, h, r) {
    const key = w + 'x' + h + 'r' + r;
    let filter = filters.get(key);
    if (!filter) {
      const bezel = Math.max(8, Math.min(30, Math.round(Math.min(w, h) * 0.22)));
      filter = node('filter', { id: 'lg-lens-' + (++serial), x: 0, y: 0, width: w, height: h,
        filterUnits: 'userSpaceOnUse', 'color-interpolation-filters': 'sRGB' });
      filter.appendChild(node('feImage', { href: lensMap(w, h, r, bezel), x: 0, y: 0, width: w, height: h,
        preserveAspectRatio: 'none', result: 'map' }));
      filter.appendChild(node('feDisplacementMap', { in: 'SourceGraphic', in2: 'map', scale: Math.round(bezel * 1.5),
        xChannelSelector: 'R', yChannelSelector: 'G' }));
      svg.appendChild(filter);
      filters.set(key, filter);
    }
    return filter.id;
  }

  function fit(el) {
    const w = el.offsetWidth, h = el.offsetHeight;
    if (!w || !h) return;
    const r = Math.round(Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, w / 2, h / 2));
    el.style.setProperty('--lg-lens', 'url("#' + filterFor(w, h, r) + '")');
    if (filters.size > 40) prune();
  }

  function prune() {
    const used = new Set([...watched].map(el => el.style.getPropertyValue('--lg-lens').replace(/^url\("#|"\)$/g, '')));
    filters.forEach((filter, key) => { if (!used.has(filter.id)) { filter.remove(); filters.delete(key); } });
  }

  // Un panel nuevo se ajusta al momento; si va cambiando de tamaño (se arrastra la ventana), se espera a que pare.
  function resized(entries) {
    entries.forEach(e => {
      if (!e.target.style.getPropertyValue('--lg-lens')) { fit(e.target); return; }
      e.target.style.removeProperty('--lg-lens');
      waiting.add(e.target);
    });
    if (!waiting.size) return;
    clearTimeout(resizing);
    resizing = setTimeout(() => { waiting.forEach(el => { if (el.isConnected) fit(el); }); waiting.clear(); }, 150);
  }

  function scan() {
    timer = 0;
    watched.forEach(el => { if (!el.isConnected) { sizes.unobserve(el); watched.delete(el); } });
    document.querySelectorAll(LENS).forEach(el => {
      if (watched.has(el)) return;
      watched.add(el);
      sizes.observe(el);            // avisa ya con su tamaño y cada vez que cambie
    });
  }

  function hideGlow() { if (glow) glow.classList.remove('on'); }

  function onMove(ev) {
    const target = ev.target instanceof Element ? ev.target.closest(GLOW) : null;
    if (!target) { hideGlow(); return; }
    const box = target.getBoundingClientRect();
    glow.style.left = box.left + 'px';
    glow.style.top = box.top + 'px';
    glow.style.width = box.width + 'px';
    glow.style.height = box.height + 'px';
    glow.style.borderRadius = getComputedStyle(target).borderRadius;
    glow.style.setProperty('--x', (ev.clientX - box.left) + 'px');
    glow.style.setProperty('--y', (ev.clientY - box.top) + 'px');
    glow.classList.add('on');
  }

  function start() {
    if (svg) return;
    svg = node('svg', { width: 0, height: 0, 'aria-hidden': 'true' });
    svg.style.position = 'absolute';
    glow = document.createElement('i');
    glow.id = 'lg-glow';
    glow.setAttribute('aria-hidden', 'true');
    document.documentElement.append(svg, glow);
    sizes = new ResizeObserver(resized);
    mutations = new MutationObserver(() => { if (!timer) timer = setTimeout(scan, 250); });
    mutations.observe(body, { childList: true, subtree: true });
    document.addEventListener('pointermove', onMove, { passive: true });
    document.addEventListener('pointerdown', hideGlow, { passive: true });
    document.addEventListener('scroll', hideGlow, { passive: true, capture: true });
    document.documentElement.addEventListener('pointerleave', hideGlow);
    scan();
  }

  function stop() {
    if (!svg) return;
    mutations.disconnect();
    sizes.disconnect();
    clearTimeout(timer); timer = 0;
    clearTimeout(resizing); waiting.clear();
    watched.forEach(el => el.style.removeProperty('--lg-lens'));
    watched.clear();
    filters.clear();
    svg.remove(); glow.remove();
    svg = glow = null;
    document.removeEventListener('pointermove', onMove);
    document.removeEventListener('pointerdown', hideGlow);
    document.removeEventListener('scroll', hideGlow, { capture: true });
    document.documentElement.removeEventListener('pointerleave', hideGlow);
  }

  const sync = () => (active() ? start() : stop());
  new MutationObserver(sync).observe(body, { attributes: true, attributeFilter: ['class'] });
  sync();
})();
