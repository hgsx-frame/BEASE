/* Bease con mando (Xbox y PlayStation): foco con stick izquierdo y cruceta, ratón virtual con el derecho,
   teclado en pantalla para los campos de texto. Solo actúa con la ventana de Bease en primer plano. */
(() => {
  'use strict';
  const DEAD = 0.22, CURSOR_SPEED = 1100, REPEAT_FIRST = 380, REPEAT_NEXT = 120;
  const FOCUSABLE = 'button,a[href],input:not([type="hidden"]),select,textarea,summary,[role="button"],[role="tab"],[role="option"],[role="switch"],[tabindex]:not([tabindex="-1"]),label.switch,.gp-target';
  // la capa abierta de más arriba se queda con el mando
  const LAYERS = ['.gp-osk:not([hidden])', '.cpick:not([hidden])', '#ddMenu.open', '#ddMenu[aria-hidden="false"]', '.modal.show', '.wizard.show', '.curdlg:not([hidden])', '#ambPop[aria-hidden="false"]'];
  const en = () => document.documentElement.lang === 'en';
  const T = (es, english) => (en() ? english : es);
  const $ = s => document.querySelector(s);

  let raf = 0, last = 0, pad = null, focused = null, mode = 'focus';
  let cursor = null, hint = null, osk = null, oskTarget = null;
  const point = { x: window.innerWidth / 2, y: window.innerHeight / 2 };
  const held = {}, nextRepeat = {};
  let pressedOn = null;

  const visible = el => {
    if (!el.getClientRects().length) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) return false;
    for (let n = el; n && n !== document.body; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.visibility === 'hidden' || s.display === 'none' || Number(s.opacity) === 0 || s.pointerEvents === 'none') {
        if (n === el && el.type === 'checkbox') continue;  // los interruptores ocultan la casilla y pintan el carril
        return false;
      }
    }
    return true;
  };
  const layer = () => {
    for (const s of LAYERS) {
      const all = Array.from(document.querySelectorAll(s)).filter(el => el.getClientRects().length);
      if (all.length) return all[all.length - 1];
    }
    return document.body;
  };
  const centre = el => {
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2, r };
  };
  function candidates() {
    const scope = layer();
    return Array.from(scope.querySelectorAll(FOCUSABLE)).filter(el => {
      if (el.disabled || el.closest('.gp-hint,[inert]')) return false;
      if (el.matches('input') && el.closest('label.switch')) return false;  // se usa el interruptor entero
      return visible(el);
    });
  }

  // ------------------------------------------------------------------ foco
  function setFocus(el, scroll) {
    if (focused && focused !== el) focused.classList.remove('gp-focus');
    focused = el;
    if (!el) return;
    el.classList.add('gp-focus');
    if (scroll) el.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (el.focus) el.focus({ preventScroll: true });
    const c = centre(el);
    point.x = c.x;
    point.y = c.y;
    hover(el);
  }
  function current() {
    return focused && focused.isConnected && visible(focused) && layer().contains(focused) ? focused : null;
  }
  function move(dx, dy) {
    mode = 'focus';
    showCursor(false);
    const list = candidates();
    const from = current();
    if (!from) {
      const top = list.find(el => { const c = centre(el); return c.y > 0 && c.y < window.innerHeight; });
      setFocus(top || list[0] || null, true);
      return;
    }
    // mandos especiales: deslizadores y listas se cambian con izquierda/derecha
    if (dx && from.matches('input[type="range"],select')) { adjust(from, dx); return; }
    const a = centre(from);
    let best = null, score = Infinity;
    for (const el of list) {
      if (el === from || el.contains(from) || from.contains(el)) continue;
      const b = centre(el);
      const ahead = (b.x - a.x) * dx + (b.y - a.y) * dy;
      if (ahead <= 4) continue;
      const overlap = dx ? Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top) : Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
      const side = overlap > 0 ? 0 : Math.abs(dx ? b.y - a.y : b.x - a.x);
      const value = ahead + side * 2.6 + Math.abs(dx ? b.y - a.y : b.x - a.x) * 0.3;
      if (value < score) { score = value; best = el; }
    }
    if (best) setFocus(best, true);
    else scrollBy(dx * 160, dy * 160);
  }
  function emitValue(el) {
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function adjust(el, dir) {
    if (el.tagName === 'SELECT') {
      const next = Math.min(el.options.length - 1, Math.max(0, el.selectedIndex + dir));
      if (next !== el.selectedIndex) { el.selectedIndex = next; emitValue(el); }
      return;
    }
    const min = Number(el.min || 0), max = Number(el.max || 100), step = Number(el.step) || 1;
    const jump = Math.max(step, Math.round((max - min) / 25 / step) * step);
    el.value = String(Math.min(max, Math.max(min, Number(el.value) + dir * jump)));
    emitValue(el);
  }
  function scrollBy(x, y) {
    let el = document.elementFromPoint(point.x, point.y) || focused;
    for (; el && el !== document.body; el = el.parentElement) {
      const s = getComputedStyle(el);
      if (y && /(auto|scroll)/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 2) { el.scrollTop += y; return; }
      if (x && /(auto|scroll)/.test(s.overflowX) && el.scrollWidth > el.clientWidth + 2) { el.scrollLeft += x; return; }
    }
    const main = document.querySelector('main') || document.scrollingElement;
    const before = main.scrollTop;
    main.scrollTop += y;
    if (main.scrollTop === before) document.scrollingElement.scrollTop += y;
  }

  // ------------------------------------------------------------------ ratón virtual
  const pointerInit = (extra) => Object.assign({ bubbles: true, cancelable: true, composed: true, clientX: point.x, clientY: point.y, pointerId: 1, pointerType: 'mouse', isPrimary: true, view: window }, extra);
  const fire = (el, type, extra) => el.dispatchEvent(new (type.startsWith('pointer') ? PointerEvent : MouseEvent)(type, pointerInit(extra)));
  let hovered = null;
  function under() { return document.elementFromPoint(point.x, point.y) || document.body; }
  function hover(el) {
    if (hovered === el) return;
    if (hovered && hovered.isConnected) fire(hovered, 'pointerout', { relatedTarget: el });
    hovered = el;
    fire(el, 'pointerover');
    fire(el, 'pointermove');
  }
  function showCursor(on) {
    if (!cursor) return;
    // si hay un cursor propio de Bease, ya se dibuja él al recibir el movimiento
    const own = window.BeaseCursor && window.BeaseCursor.get().shape !== 'system';
    cursor.hidden = !on || own;
    if (on && focused) { focused.classList.remove('gp-focus'); focused = null; }
  }
  function moveCursor(vx, vy, dt) {
    mode = 'cursor';
    point.x = Math.min(window.innerWidth - 2, Math.max(1, point.x + vx * CURSOR_SPEED * dt));
    point.y = Math.min(window.innerHeight - 2, Math.max(1, point.y + vy * CURSOR_SPEED * dt));
    showCursor(true);
    cursor.style.transform = 'translate(' + point.x + 'px,' + point.y + 'px)';
    const el = under();
    hover(el);
    fire(el, 'pointermove', { buttons: pressedOn ? 1 : 0 });
    const target = el.closest && el.closest(FOCUSABLE);
    document.querySelectorAll('.gp-hover').forEach(n => { if (n !== target) n.classList.remove('gp-hover'); });
    if (target) target.classList.add('gp-hover');
    if (vy > 0.4 && point.y > window.innerHeight - 40) scrollBy(0, 700 * dt);
    if (vy < -0.4 && point.y < 70) scrollBy(0, -700 * dt);
  }

  // ------------------------------------------------------------------ pulsar
  const textField = el => el && el.matches && el.matches('textarea,input:not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="button"]):not([type="submit"]):not([type="color"])');
  function press() {
    const intro = $('#intro');
    if (intro && !intro.classList.contains('gone') && visible(intro)) { fire(intro, 'pointerdown', { button: 0 }); return; }
    let el = mode === 'cursor' ? under() : current();
    if (!el) { move(0, 1); return; }
    if (mode === 'focus') { const c = centre(el); point.x = c.x; point.y = c.y; }
    pressedOn = el;
    fire(el, 'pointerdown', { button: 0, buttons: 1 });
    fire(el, 'mousedown', { button: 0, buttons: 1 });
  }
  function release() {
    const el = pressedOn;
    pressedOn = null;
    if (!el || !el.isConnected) return;
    const end = mode === 'cursor' ? under() : el;
    fire(end, 'pointerup', { button: 0 });
    fire(end, 'mouseup', { button: 0 });
    if (end !== el && !el.contains(end)) return;  // era un arrastre, no un clic
    const field = el.closest('textarea,input,select');
    if (textField(field)) { openKeyboard(field); return; }
    if (field && field.tagName === 'SELECT') { field.selectedIndex = (field.selectedIndex + 1) % field.options.length; emitValue(field); return; }
    const clickable = el.closest(FOCUSABLE) || el;
    if (typeof clickable.click === 'function') clickable.click(); else fire(clickable, 'click', { button: 0 });
  }
  function back() {
    if (osk && !osk.hidden) { closeKeyboard(); return; }
    const scope = layer();
    const before = scope;
    const esc = () => (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true, cancelable: true }));
    if (scope !== document.body) {
      esc();
      setTimeout(() => {  // lo que no cierre con Escape, con su botón de cerrar o cancelar
        if (layer() !== before || !before.getClientRects().length) return;
        const close = before.querySelector('[data-close],.modal-close,#modalCancel,#ambClose,#wizClose,.curdlg-x,[aria-label="Cerrar"]');
        if (close) close.click();
      }, 120);
      return;
    }
    const open = $('#search.open #searchInput');
    if (open) { open.focus(); esc(); return; }
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'BrowserBack', bubbles: true, cancelable: true }));
  }
  function tabStep(dir) {
    const tabs = Array.from(document.querySelectorAll('#tabs [role="tab"], #tabs .tab')).filter(visible);
    if (!tabs.length || layer() !== document.body) return;
    const at = Math.max(0, tabs.findIndex(t => t.classList.contains('active')));
    const next = tabs[(at + dir + tabs.length) % tabs.length];
    next.click();
    mode = 'focus';
    showCursor(false);
    setFocus(next, true);
  }

  // ------------------------------------------------------------------ teclado en pantalla
  const ROWS = ['1234567890', 'qwertyuiop', 'asdfghjklñ', 'zxcvbnm-_.', '@:/\\!?#()='];
  let shift = false;
  function openKeyboard(field) {
    oskTarget = field;
    if (!osk) buildKeyboard();
    osk.hidden = false;
    field.focus({ preventScroll: true });
    paintKeyboard();
    setFocus(osk.querySelector('button'), false);
  }
  function closeKeyboard() {
    if (!osk || osk.hidden) return;
    osk.hidden = true;
    if (oskTarget && oskTarget.isConnected) {
      oskTarget.dispatchEvent(new Event('change', { bubbles: true }));
      mode = 'focus';
      setFocus(oskTarget, true);
    }
  }
  function write(text, erase) {
    const f = oskTarget;
    if (!f || !f.isConnected) return;
    f.value = erase ? f.value.slice(0, -1) : (f.maxLength > 0 ? (f.value + text).slice(0, f.maxLength) : f.value + text);
    f.dispatchEvent(new Event('input', { bubbles: true }));
    paintKeyboard();
  }
  function paintKeyboard() {
    const f = oskTarget;
    osk.querySelector('.gp-osk-text').textContent = (f.type === 'password' ? '•'.repeat(f.value.length) : f.value) || (f.placeholder || '');
    osk.querySelectorAll('[data-char]').forEach(b => { b.textContent = shift ? b.dataset.char.toUpperCase() : b.dataset.char; });
  }
  function buildKeyboard() {
    osk = document.createElement('div');
    osk.className = 'gp-osk';
    osk.hidden = true;
    const text = document.createElement('div');
    text.className = 'gp-osk-text';
    osk.appendChild(text);
    const key = (row, label, fn, extra) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = label;
      if (extra) b.className = extra;
      b.addEventListener('click', fn);
      b.addEventListener('pointerdown', ev => ev.stopPropagation());  // no cerrar los paneles de detrás
      row.appendChild(b);
      return b;
    };
    for (const chars of ROWS) {
      const row = document.createElement('div');
      row.className = 'gp-osk-row';
      for (const c of chars) key(row, c, () => write(shift ? c.toUpperCase() : c)).dataset.char = c;
      osk.appendChild(row);
    }
    const row = document.createElement('div');
    row.className = 'gp-osk-row';
    key(row, T('Mayús', 'Shift'), () => { shift = !shift; paintKeyboard(); }, 'wide');
    key(row, T('Espacio', 'Space'), () => write(' '), 'wider');
    key(row, T('Borrar', 'Delete'), () => write('', true), 'wide');
    key(row, T('Listo', 'Done'), () => {
      const f = oskTarget;
      closeKeyboard();
      if (f) f.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true, cancelable: true }));
    }, 'wide');
    osk.appendChild(row);
    document.body.appendChild(osk);
  }

  // ------------------------------------------------------------------ ayuda según el mando
  const isPlayStation = id => /054c|dualsense|dualshock|playstation|wireless controller/i.test(id || '');
  function showHint(id) {
    if (!hint) {
      hint = document.createElement('div');
      hint.className = 'gp-hint';
      hint.setAttribute('role', 'status');
      document.body.appendChild(hint);
    }
    const ps = isPlayStation(id);
    const [a, b, y, lb, rb, lt, rt] = ps ? ['✕', '○', '△', 'L1', 'R1', 'L2', 'R2'] : ['A', 'B', 'Y', 'LB', 'RB', 'LT', 'RT'];
    hint.textContent = a + T(' pulsar', ' select') + ' · ' + b + T(' atrás', ' back') + ' · ' + T('stick derecho ratón', 'right stick mouse') +
      ' · ' + lb + '/' + rb + T(' pestañas', ' tabs') + ' · ' + lt + '/' + rt + T(' desplazar', ' scroll') + ' · ' + y + T(' buscar', ' search');
    hint.classList.add('show');
    clearTimeout(showHint.timer);
    showHint.timer = setTimeout(() => hint.classList.remove('show'), 7000);
  }

  // ------------------------------------------------------------------ lectura del mando
  const BUTTON = { a: 0, b: 1, x: 2, y: 3, lb: 4, rb: 5, lt: 6, rt: 7, select: 8, start: 9, up: 12, down: 13, left: 14, right: 15 };
  const curve = v => (Math.abs(v) < DEAD ? 0 : Math.sign(v) * Math.pow((Math.abs(v) - DEAD) / (1 - DEAD), 1.7));
  function edge(name, down, now, repeat) {
    if (!down) { const was = held[name]; held[name] = false; return was ? 'up' : ''; }
    if (!held[name]) { held[name] = true; nextRepeat[name] = now + REPEAT_FIRST; return 'down'; }
    if (repeat && now >= nextRepeat[name]) { nextRepeat[name] = now + REPEAT_NEXT; return 'down'; }
    return '';
  }
  function frame(now) {
    raf = 0;
    const pads = Array.from(navigator.getGamepads ? navigator.getGamepads() : []).filter(Boolean);
    if (!pads.length) { stop(); return; }
    raf = requestAnimationFrame(frame);
    const dt = Math.min(0.05, (now - (last || now)) / 1000);
    last = now;
    if (document.hidden || !document.hasFocus()) {  // jugando, el mando es del juego
      for (const k of Object.keys(held)) held[k] = false;
      pressedOn = null;
      return;
    }
    const active = pads.find(p => p.buttons.some(b => b.pressed) || p.axes.some(v => Math.abs(v) > 0.5));
    if (active && (!pad || pad.index !== active.index)) { pad = active; showHint(active.id); }
    const p = (pad && pads.find(x => x.index === pad.index)) || pads[0];
    const on = name => !!(p.buttons[BUTTON[name]] && p.buttons[BUTTON[name]].pressed);
    const ax = i => p.axes[i] || 0;

    const rx = curve(ax(2)), ry = curve(ax(3));
    if (rx || ry) moveCursor(rx, ry, dt);

    const lx = ax(0), ly = ax(1), flat = Math.abs(lx) > Math.abs(ly);
    for (const [name, dx, dy, stick] of [['left', -1, 0, flat && lx < -0.55], ['right', 1, 0, flat && lx > 0.55], ['up', 0, -1, !flat && ly < -0.55], ['down', 0, 1, !flat && ly > 0.55]]) {
      if (edge(name, on(name) || stick, now, true) === 'down') move(dx, dy);
    }
    const a = edge('a', on('a'), now);
    if (a === 'down') press(); else if (a === 'up') release();
    if (edge('b', on('b'), now) === 'down') back();
    if (edge('lb', on('lb'), now, true) === 'down') tabStep(-1);
    if (edge('rb', on('rb'), now, true) === 'down') tabStep(1);
    if (on('lt')) scrollBy(0, -900 * dt);
    if (on('rt')) scrollBy(0, 900 * dt);
    if (edge('x', on('x'), now, true) === 'down' && osk && !osk.hidden) write('', true);
    if (edge('y', on('y'), now) === 'down') { const s = $('#searchBtn'); if (s && layer() === document.body) { s.click(); setTimeout(() => openKeyboard($('#searchInput')), 250); } }
    if (edge('start', on('start'), now) === 'down' && layer() === document.body) {
      const home = document.querySelector('#tabs .tab[data-tab="home"]');
      if (home) home.click();
      const play = $('#btnLaunch');
      if (play) { mode = 'focus'; showCursor(false); setFocus(play, true); }  // solo lo señala: lanzar es con A
    }
    if (edge('select', on('select'), now) === 'down') showHint(p.id);
  }

  function start() {
    if (!cursor) {
      cursor = document.createElement('div');
      cursor.className = 'gp-cursor';
      cursor.hidden = true;
      cursor.innerHTML = '<svg viewBox="0 0 24 24" width="28" height="28"><path d="M3 2l7.5 19 2.6-7.9L21 10.5z"/></svg>';
      document.body.appendChild(cursor);
    }
    if (!raf) { last = 0; raf = requestAnimationFrame(frame); }
  }
  function stop() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    pad = null;
    pressedOn = null;
    leave();
    if (hint) hint.classList.remove('show');
  }
  function leave() {  // al volver al ratón de verdad no queda nada marcado
    if (focused) { focused.classList.remove('gp-focus'); focused = null; }
    document.querySelectorAll('.gp-hover').forEach(n => n.classList.remove('gp-hover'));
    if (cursor) cursor.hidden = true;
    mode = 'focus';
  }

  window.addEventListener('gamepadconnected', ev => { start(); showHint(ev.gamepad.id); });
  window.addEventListener('gamepaddisconnected', () => { if (!Array.from(navigator.getGamepads()).some(Boolean)) stop(); });
  window.addEventListener('mousemove', ev => { if (ev.isTrusted && (focused || (cursor && !cursor.hidden))) { leave(); if (osk) osk.hidden = true; } }, { passive: true });

  // flechas del teclado: mismo recorrido, sin pisar campos de texto, deslizadores ni el modo Reorganizar
  window.addEventListener('keydown', ev => {
    const dir = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key];
    if (!dir || ev.defaultPrevented || ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    const at = document.activeElement;
    if (textField(at) || (at && at.matches && at.matches('select,input[type="range"],input[type="radio"]'))) return;
    if (document.documentElement.classList.contains('lay-edit') || document.body.classList.contains('lay-edit') || $('.cpick:not([hidden]),#search.open')) return;
    ev.preventDefault();
    if (!focused && at && at !== document.body && at.getClientRects().length) focused = at;
    move(dir[0], dir[1]);
  });

  if (navigator.getGamepads && Array.from(navigator.getGamepads()).some(Boolean)) start();
})();
