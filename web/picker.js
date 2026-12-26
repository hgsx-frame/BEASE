/* Selector de color propio de Bease (Snow y Solid): sustituye al popup nativo de #accentPicker.
   app.js sigue escuchando 'input' (vista previa) y 'change' (guardar) en ese mismo campo. */
(() => {
  'use strict';

  const INPUT_ID = 'accentPicker';
  const RECENT_KEY = 'bease.recentColors';
  const RECENT_MAX = 8;
  const GAP = 8;

  let pop = null, ui = null, anchor = null;
  let hsv = { h: 0, s: 0, v: 0 };
  let hex = '#000000';
  let dirty = false;
  let picking = false;   // cuentagotas abierto: nada debe cerrar el selector
  let session = 0;       // invalida un cuentagotas que termine con el selector ya cerrado
  let watcher = null;

  // ------------------------------------------------------------------ conversión de color
  const clamp = (n, a, b) => Math.min(b, Math.max(a, n));

  function parseHex(text, allowShort) {
    let t = String(text || '').trim().replace(/^#/, '').toLowerCase();
    if (allowShort && /^[0-9a-f]{3}$/.test(t)) t = t.replace(/./g, '$&$&');
    return /^[0-9a-f]{6}$/.test(t) ? '#' + t : null;
  }
  const hexToRgb = (h) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const rgbToHex = (rgb) => '#' + rgb.map(n => clamp(Math.round(n), 0, 255).toString(16).padStart(2, '0')).join('');

  function rgbToHsv([r, g, b]) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), d = max - Math.min(r, g, b);
    let h = 0;
    if (d) {
      if (max === r) h = ((g - b) / d) % 6;
      else if (max === g) h = (b - r) / d + 2;
      else h = (r - g) / d + 4;
      h = (h * 60 + 360) % 360;
    }
    return { h, s: max ? d / max : 0, v: max };
  }
  function hsvToRgb({ h, s, v }) {
    const f = (n) => {
      const k = (n + h / 60) % 6;
      return (v - v * s * Math.max(0, Math.min(k, 4 - k, 1))) * 255;
    };
    return [f(5), f(3), f(1)];
  }

  // ------------------------------------------------------------------ colores recientes
  function readRecent() {
    try {
      const list = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
      return Array.isArray(list) ? list.map(c => parseHex(c)).filter(Boolean).slice(0, RECENT_MAX) : [];
    } catch (_) { return []; }
  }
  function pushRecent(color) {
    try {
      localStorage.setItem(RECENT_KEY, JSON.stringify([color, ...readRecent().filter(c => c !== color)].slice(0, RECENT_MAX)));
    } catch (_) { /* sin almacenamiento no hay recientes */ }
  }
  function renderRecent() {
    const list = readRecent();
    ui.recentWrap.hidden = !list.length;
    ui.recent.textContent = '';
    list.forEach(color => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'cp-dot';
      b.style.setProperty('--dot', color);
      b.title = color;
      b.setAttribute('aria-label', color);
      b.addEventListener('click', () => setColor(color));
      ui.recent.appendChild(b);
    });
  }

  // ------------------------------------------------------------------ estado y pintado
  function paint(skip) {
    ui.sv.style.setProperty('--cp-hue', hsv.h);
    ui.knob.style.left = (hsv.s * 100) + '%';
    ui.knob.style.top = ((1 - hsv.v) * 100) + '%';
    ui.sv.setAttribute('aria-valuenow', Math.round(hsv.s * 100));
    ui.sv.setAttribute('aria-valuetext', Math.round(hsv.s * 100) + '%, ' + Math.round(hsv.v * 100) + '%');
    pop.style.setProperty('--cp-color', hex);
    if (skip !== ui.hue) ui.hue.value = Math.round(hsv.h);
    if (skip !== ui.hex) ui.hex.value = hex;
    const rgb = hexToRgb(hex);
    ui.rgb.forEach((field, i) => { if (skip !== field) field.value = rgb[i]; });
  }

  function emit(type) {
    if (anchor) anchor.dispatchEvent(new Event(type, { bubbles: true }));
  }

  function changed(skip) {
    paint(skip);
    if (!anchor) return;
    dirty = true;
    anchor.value = hex;
    emit('input');
  }

  function setHsv(next, skip) {
    hsv = { h: clamp(next.h, 0, 359.999), s: clamp(next.s, 0, 1), v: clamp(next.v, 0, 1) };
    hex = rgbToHex(hsvToRgb(hsv));
    changed(skip);
  }

  // conserva el tono cuando el color nuevo es gris, para que la barra no salte a rojo
  function loadColor(color) {
    const next = rgbToHsv(hexToRgb(color));
    if (!next.s || !next.v) next.h = hsv.h;
    if (!next.v) next.s = hsv.s;
    hsv = next;
    hex = color;
  }
  function setColor(color, skip) {
    loadColor(color);
    changed(skip);
  }

  // ------------------------------------------------------------------ construcción
  function build() {
    pop = document.createElement('div');
    pop.className = 'cpick' + (document.querySelector('link[href*="solid.css"]') ? ' cp-solid' : '');
    pop.id = 'colorPop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', 'Selector de color');
    pop.hidden = true;
    const channel = (name, label) =>
      '<label class="cp-field"><input type="number" min="0" max="255" step="1" inputmode="numeric" aria-label="' + label + '" data-cp-ch><span>' + name + '</span></label>';
    const eye = typeof window.EyeDropper === 'function'
      ? '<button type="button" class="cp-eye" title="Cuentagotas" aria-label="Cuentagotas"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m2 22 1-4 11-11 3 3L6 21l-4 1zM13 6l5 5M15 8l3.5-3.5a2.1 2.1 0 0 1 3 3L18 11"/></svg></button>'
      : '';
    pop.innerHTML =
      '<div class="cp-sv" tabindex="0" role="slider" aria-label="Saturación y brillo" aria-valuemin="0" aria-valuemax="100"><i class="cp-knob"></i></div>' +
      '<div class="cp-row">' + eye +
        '<span class="cp-preview" aria-hidden="true"></span>' +
        '<input type="range" class="cp-hue" min="0" max="359" step="1" aria-label="Tono">' +
      '</div>' +
      '<div class="cp-fields">' +
        '<label class="cp-field cp-field-hex"><input type="text" class="cp-hex" maxlength="7" spellcheck="false" autocomplete="off" aria-label="Color en hexadecimal"><span>HEX</span></label>' +
        channel('R', 'Rojo') + channel('G', 'Verde') + channel('B', 'Azul') +
      '</div>' +
      '<div class="cp-recent-wrap"><span class="cp-label">Recientes</span><div class="cp-recent"></div></div>';

    ui = {
      sv: pop.querySelector('.cp-sv'),
      knob: pop.querySelector('.cp-knob'),
      hue: pop.querySelector('.cp-hue'),
      hex: pop.querySelector('.cp-hex'),
      rgb: Array.from(pop.querySelectorAll('[data-cp-ch]')),
      eye: pop.querySelector('.cp-eye'),
      recent: pop.querySelector('.cp-recent'),
      recentWrap: pop.querySelector('.cp-recent-wrap'),
    };
    bind();
    document.body.appendChild(pop);
  }

  function bind() {
    // el 'pointerdown' no debe llegar a document: app.js cerraría #ambPop al tomarlo como clic fuera
    ['pointerdown', 'click', 'input', 'change'].forEach(type => pop.addEventListener(type, ev => ev.stopPropagation()));

    const fromPointer = (ev) => {
      const r = ui.sv.getBoundingClientRect();
      if (!r.width || !r.height) return;
      setHsv({ h: hsv.h, s: (ev.clientX - r.left) / r.width, v: 1 - (ev.clientY - r.top) / r.height });
    };
    ui.sv.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      ui.sv.focus({ preventScroll: true });
      ui.sv.setPointerCapture(ev.pointerId);
      fromPointer(ev);
    });
    ui.sv.addEventListener('pointermove', (ev) => { if (ui.sv.hasPointerCapture(ev.pointerId)) fromPointer(ev); });
    ui.sv.addEventListener('keydown', (ev) => {
      const step = ev.shiftKey ? 0.1 : 0.01;
      const move = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[ev.key];
      if (!move) return;
      ev.preventDefault();
      setHsv({ h: hsv.h, s: hsv.s + move[0], v: hsv.v + move[1] });
    });

    ui.hue.addEventListener('input', () => setHsv({ h: Number(ui.hue.value), s: hsv.s, v: hsv.v }, ui.hue));

    ui.hex.addEventListener('input', () => { const c = parseHex(ui.hex.value); if (c) setColor(c, ui.hex); });
    ui.hex.addEventListener('change', () => {
      const c = parseHex(ui.hex.value, true);
      if (c && c !== hex) setColor(c); else ui.hex.value = hex;
    });
    ui.hex.addEventListener('blur', () => { ui.hex.value = hex; });

    ui.rgb.forEach((field) => {
      field.addEventListener('input', () => {
        const values = ui.rgb.map(f => (f.value.trim() === '' ? NaN : Number(f.value)));
        if (values.every(n => Number.isInteger(n) && n >= 0 && n <= 255)) setColor(rgbToHex(values), field);
      });
      field.addEventListener('blur', () => paint());
    });

    if (ui.eye) ui.eye.addEventListener('click', async () => {
      if (picking) return;
      const mine = session;
      picking = true;
      try {
        const res = await new window.EyeDropper().open();
        const c = parseHex(res && res.sRGBHex);
        if (c && mine === session) setColor(c);
      } catch (_) { /* cancelado con Escape */ }
      if (mine === session) picking = false;
    });

    pop.addEventListener('keydown', (ev) => {
      ev.stopPropagation();
      if (ev.key === 'Enter' && ev.target instanceof HTMLInputElement) {
        ev.preventDefault();
        if (ev.target === ui.hex) { const c = parseHex(ui.hex.value, true); if (c && c !== hex) setColor(c); }
        close();
        return;
      }
      if (ev.key !== 'Tab') return;
      const items = Array.from(pop.querySelectorAll('button, input, [tabindex="0"]')).filter(el => el.getClientRects().length);
      const first = items[0], last = items[items.length - 1];
      if (ev.shiftKey && ev.target === first) { ev.preventDefault(); last.focus(); }
      else if (!ev.shiftKey && ev.target === last) { ev.preventDefault(); first.focus(); }
    });
  }

  // ------------------------------------------------------------------ apertura y cierre
  function place() {
    if (!anchor) return;
    if (!anchor.getClientRects().length) { close(); return; }
    const r = anchor.getBoundingClientRect();
    const vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
    // el botón se ha ido de la vista (scroll de la página o de su panel): el selector no se queda suelto
    let box = { top: 0, bottom: vh };
    for (let el = anchor.parentElement; el && el !== document.body; el = el.parentElement) {
      if (!/(auto|scroll|hidden)/.test(getComputedStyle(el).overflowY)) continue;
      const c = el.getBoundingClientRect();
      box = { top: Math.max(box.top, c.top), bottom: Math.min(box.bottom, c.bottom) };
    }
    if (r.bottom <= box.top || r.top >= box.bottom) { close(); return; }
    pop.style.maxHeight = (vh - GAP * 2) + 'px';
    const w = pop.offsetWidth, h = pop.offsetHeight;
    let top = r.bottom + GAP, above = false;
    if (top + h > vh - GAP && r.top - GAP - h >= GAP) { top = r.top - GAP - h; above = true; }
    pop.style.left = clamp(r.right - w, GAP, Math.max(GAP, vw - w - GAP)) + 'px';
    pop.style.top = clamp(top, GAP, Math.max(GAP, vh - h - GAP)) + 'px';
    pop.classList.toggle('cp-above', above);
  }

  const onPointerOutside = (ev) => {
    const t = ev.target;
    if (picking || !(t instanceof Element) || pop.contains(t) || t === anchor) return;
    // un color predefinido sustituye al elegido aquí: guardar los dos a la vez competiría
    close({ commit: !t.closest('[data-accent], [data-wall-palette]') });
  };
  const onEscape = (ev) => {
    if (ev.key !== 'Escape' || picking) return;
    ev.preventDefault();
    ev.stopImmediatePropagation();   // que Escape no cierre además #ambPop
    close({ focus: true });
  };
  const onScroll = (ev) => { if (!(ev.target instanceof Node) || !pop.contains(ev.target)) place(); };

  function listen(on) {
    const fn = on ? 'addEventListener' : 'removeEventListener';
    document[fn]('pointerdown', onPointerOutside, true);
    document[fn]('scroll', onScroll, true);
    window[fn]('keydown', onEscape, true);
    window[fn]('resize', place);
  }

  function open(input) {
    if (!pop) build();
    close();
    anchor = input;
    dirty = false;
    picking = false;
    loadColor(parseHex(input.value) || '#7cb518');
    renderRecent();
    pop.hidden = false;
    paint();
    place();
    input.setAttribute('aria-expanded', 'true');
    listen(true);
    // si el panel que contiene el botón se cierra o se oculta, el selector se va con él
    const host = input.closest('#ambPop');
    if (host && window.MutationObserver) {
      const wasShown = host.classList.contains('show');
      watcher = new MutationObserver(() => { if (wasShown && !host.classList.contains('show')) close(); });
      watcher.observe(host, { attributes: true, attributeFilter: ['class'] });
    }
    ui.sv.focus({ preventScroll: true });
  }

  function close({ commit = true, focus = false } = {}) {
    if (!anchor) return;
    const input = anchor, hadFocus = pop.contains(document.activeElement);
    session++;
    listen(false);
    if (watcher) { watcher.disconnect(); watcher = null; }
    pop.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    if (dirty && commit) {
      input.value = hex;   // app.js puede haber reescrito el valor mientras estaba abierto
      pushRecent(hex);
      emit('change');
    }
    dirty = false;
    anchor = null;
    if ((focus || hadFocus) && input.isConnected) input.focus({ preventScroll: true });
  }

  // en captura y delegado: preventDefault en el clic es lo que impide el popup nativo
  document.addEventListener('click', (ev) => {
    const input = ev.target;
    if (!(input instanceof HTMLInputElement) || (input.id !== INPUT_ID && !input.classList.contains('curdlg-color') && !input.classList.contains('wall-color'))) return;
    ev.preventDefault();
    if (input.disabled) return;
    if (anchor === input) close(); else open(input);
  }, true);
})();
