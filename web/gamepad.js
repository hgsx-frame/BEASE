/* Bease con mando (Xbox y PlayStation): ratón virtual con el stick izquierdo, desplazamiento con el derecho,
   foco con la cruceta, teclado en pantalla para los campos de texto. Solo actúa con la ventana de Bease en primer plano. */
(() => {
  'use strict';
  const DEAD = 0.22, CURSOR_SPEED = 1100, SCROLL_SPEED = 1400, REPEAT_FIRST = 380, REPEAT_NEXT = 120;
  const FOCUSABLE = 'button,a[href],input:not([type="hidden"]),select,textarea,summary,[role="button"],[role="tab"],[role="option"],[role="switch"],[tabindex]:not([tabindex="-1"]),label.switch,.gp-target';
  // la capa abierta de más arriba se queda con el mando
  const LAYERS = ['.gp-osk:not([hidden])', '#launchVeil.show', '.cpick:not([hidden])', '#ddMenu.open', '#ddMenu[aria-hidden="false"]', '.modal.show', '.wizard.show', '.curdlg:not([hidden])', '#ambPop[aria-hidden="false"]'];
  const CLOSERS = '[data-close],.modal-close,.mw-modal-close,#modalCancel,#ambClose,#wizSkip,.curdlg-close,#fbClose,#helperClose,#visualFixClose,#updPopLater,#launchSkip,[aria-label="Cerrar"]';
  let blind = false;  // tras volver a la ventana, lo que ya estaba pulsado no cuenta
  let chorded = false;  // L1/R1 usados en el atajo de abrir o cerrar el juego: no cambian de pestaña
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
    if (osk && osk.contains(el)) return;  // sin pointerdown: cerraría el selector de color que hay detrás
    fire(el, 'pointerdown', { button: 0, buttons: 1 });
    fire(el, 'mousedown', { button: 0, buttons: 1 });
  }
  function release() {
    const el = pressedOn;
    pressedOn = null;
    if (!el || !el.isConnected) return;
    const end = mode === 'cursor' ? under() : el;
    if (!(osk && osk.contains(el))) {
      fire(end, 'pointerup', { button: 0 });
      fire(end, 'mouseup', { button: 0 });
    }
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
        const close = before.querySelector(CLOSERS);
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
    key(row, T('Borrar', 'Delete'), () => write('', true), 'wide').dataset.key = 'erase';
    const done = key(row, T('Listo', 'Done'), () => {
      const f = oskTarget;
      closeKeyboard();
      if (f && f.id === 'searchInput') {  // no saltar al primer resultado: que se elija
        const first = document.querySelector('#searchList .search-item');
        if (first) setFocus(first, true);
        return;
      }
      if (f) f.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true, cancelable: true }));
    }, 'wide');
    done.dataset.key = 'done';
    osk.appendChild(row);
    document.body.appendChild(osk);
  }

  // ------------------------------------------------------------------ iconos según el mando
  // «Xbox Wireless Controller» también contiene «Wireless Controller»: Xbox se descarta primero
  const isPlayStation = id => !/xbox|xinput|045e/i.test(id || '') && /054c|dualsense|dualshock|playstation|wireless controller/i.test(id || '');
  let family = 'xbox', using = false, badges = null, badgeAt = 0;
  const disc = body => '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" style="fill:#171a21;stroke:rgba(255,255,255,.35);stroke-width:1"/>' + body + '</svg>';
  const line = (colour, d) => disc('<path d="' + d + '" style="fill:none;stroke:' + colour + ';stroke-width:2;stroke-linecap:round;stroke-linejoin:round"/>');
  const letter = (colour, ch) => disc('<text x="12" y="16.4" text-anchor="middle" style="font:800 12.5px Segoe UI,sans-serif;stroke:none;fill:' + colour + '">' + ch + '</text>');
  const shoulder = text => '<svg viewBox="0 0 32 24" class="wide" aria-hidden="true"><rect x="1" y="3" width="30" height="18" rx="7" style="fill:#171a21;stroke:rgba(255,255,255,.35);stroke-width:1"/><text x="16" y="16" text-anchor="middle" style="font:800 10.5px Segoe UI,sans-serif;stroke:none;fill:#fff">' + text + '</text></svg>';
  const GLYPHS = {
    ps: {
      a: line('#7aa2ff', 'M8 8l8 8M16 8l-8 8'), b: line('#ff6b6b', 'M12 6.5a5.5 5.5 0 1 0 .01 0z'),
      x: line('#e58bd0', 'M7.5 7.5h9v9h-9z'), y: line('#3fd0a4', 'M12 6l6 10.5H6z'),
      lb: shoulder('L1'), rb: shoulder('R1'), start: line('#fff', 'M8 9h8M8 12h8M8 15h8'),
    },
    xbox: {
      a: letter('#8bd04a', 'A'), b: letter('#ff5f57', 'B'), x: letter('#4aa3ff', 'X'), y: letter('#ffc531', 'Y'),
      lb: shoulder('LB'), rb: shoulder('RB'), start: line('#fff', 'M8 9h8M8 12h8M8 15h8'),
    },
  };
  const glyph = name => GLYPHS[family][name];

  function setFamily(id) {
    const next = isPlayStation(id) ? 'ps' : 'xbox';
    if (next !== family && badges) badges.textContent = '';
    family = next;
  }
  function onTop(el) {  // no se marca lo que queda tapado por una ventana
    const c = centre(el);
    const hit = document.elementFromPoint(c.x, c.y);
    return !!hit && (el === hit || el.contains(hit) || hit.contains(el));
  }
  function wanted() {
    const list = [];
    const add = (name, el, fx, fy) => { if (el && visible(el) && onTop(el)) list.push([name, el, fx, fy]); };
    const scope = layer();
    if (scope === document.body) {
      add('y', $('#searchBtn'), 1, 1);
      add('start', $('#btnLaunch'), 1, 0);
      const tabs = Array.from(document.querySelectorAll('#tabs [role="tab"], #tabs .tab')).filter(visible);
      if (tabs.length > 1) {
        const first = tabs[0], end = tabs[tabs.length - 1];
        const column = end.getBoundingClientRect().top > first.getBoundingClientRect().bottom;
        add('lb', first, column ? 1 : 0, 0);
        add('rb', end, 1, column ? 1 : 0);
      }
    } else if (scope === osk) {
      add('x', osk.querySelector('[data-key="erase"]'), 1, 0);
      add('b', osk.querySelector('[data-key="done"]'), 1, 0);
    } else {
      add('b', scope.querySelector(CLOSERS), 1, 0);
    }
    const at = current();
    if (at && mode === 'focus') add('a', at, 1, 1);
    return list;
  }
  function paintBadges() {
    if (!badges) {
      badges = document.createElement('div');
      badges.className = 'gp-badges';
      badges.setAttribute('aria-hidden', 'true');
      document.body.appendChild(badges);
    }
    const list = using ? wanted() : [];
    while (badges.children.length > list.length) badges.lastChild.remove();
    list.forEach(([name, el, fx, fy], i) => {
      let node = badges.children[i];
      if (!node) node = badges.appendChild(document.createElement('span'));
      if (node.dataset.name !== name || !node.firstChild) { node.dataset.name = name; node.innerHTML = glyph(name); }
      const r = el.getBoundingClientRect();
      const x = Math.min(window.innerWidth - 16, Math.max(16, r.left + r.width * fx));
      const y = Math.min(window.innerHeight - 14, Math.max(14, r.top + r.height * fy));
      node.style.transform = 'translate(' + x + 'px,' + y + 'px) translate(-50%,-50%)';
    });
  }

  function showHint(id) {
    if (!hint) {
      hint = document.createElement('div');
      hint.className = 'gp-hint';
      hint.setAttribute('role', 'status');
      document.body.appendChild(hint);
    }
    setFamily(id);
    const part = (names, text) => '<span>' + names.map(glyph).join('') + text + '</span>';
    hint.innerHTML = part(['a'], T('Pulsar', 'Select')) + part(['b'], T('Atrás', 'Back')) + part([], T('Stick izq.: ratón', 'Left stick: mouse')) + part([], T('Stick der.: desplazar', 'Right stick: scroll')) +
      part(['lb', 'rb'], T('Pestañas', 'Tabs')) + part(['y'], T('Buscar', 'Search'));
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
      blind = true;
      pressedOn = null;
      return;
    }
    const active = pads.find(p => p.buttons.some(b => b.pressed) || p.axes.some(v => Math.abs(v) > 0.5));
    if (active) { using = true; if (!pad || pad.index !== active.index) { pad = active; showHint(active.id); } }
    const p = (pad && pads.find(x => x.index === pad.index)) || pads[0];
    const on = name => !!(p.buttons[BUTTON[name]] && p.buttons[BUTTON[name]].pressed);
    const ax = i => p.axes[i] || 0;
    if (blind) {  // primer fotograma con foco: hay que soltar antes de que algo vuelva a contar
      blind = false;
      for (const name of Object.keys(BUTTON)) { held[name] = on(name); nextRepeat[name] = Infinity; }
      chorded = on('lb') || on('rb');
      return;
    }

    const lx = curve(ax(0)), ly = curve(ax(1));
    if (lx || ly) moveCursor(lx, ly, dt);

    // al menos un píxel por fotograma: con el stick apenas inclinado también avanza
    const step = v => (v ? Math.sign(v) * Math.max(1, Math.round(Math.abs(v) * SCROLL_SPEED * dt)) : 0);
    const rx = curve(ax(2)), ry = curve(ax(3));
    if (ry) scrollBy(0, step(ry));
    if (rx && Math.abs(rx) > Math.abs(ry)) scrollBy(step(rx), 0);

    for (const [name, dx, dy] of [['left', -1, 0], ['right', 1, 0], ['up', 0, -1], ['down', 0, 1]]) {
      if (edge(name, on(name), now, true) === 'down') move(dx, dy);
    }
    const a = edge('a', on('a'), now);
    if (a === 'down') press(); else if (a === 'up') release();
    if (edge('b', on('b'), now) === 'down') back();
    // la pestaña cambia al soltar, para que mantener L1+R1+L2+R2 no las vaya pasando
    const bumpers = on('lb') || on('rb');
    if (bumpers && (on('lt') || on('rt') || (on('lb') && on('rb')))) chorded = true;
    if (edge('lb', on('lb'), now) === 'up' && !chorded) tabStep(-1);
    if (edge('rb', on('rb'), now) === 'up' && !chorded) tabStep(1);
    if (!bumpers) chorded = false;
    if (edge('x', on('x'), now, true) === 'down' && osk && !osk.hidden) write('', true);
    if (edge('y', on('y'), now) === 'down') { const s = $('#searchBtn'); if (s && layer() === document.body) { if (!$('#search.open')) s.click(); setTimeout(() => openKeyboard($('#searchInput')), 250); } }
    if (edge('start', on('start'), now) === 'down' && layer() === document.body) {
      const home = document.querySelector('#tabs .tab[data-tab="home"]');
      if (home) home.click();
      const play = $('#btnLaunch');
      if (play) { mode = 'focus'; showCursor(false); setFocus(play, true); }  // solo lo señala: lanzar es con A
    }
    if (edge('select', on('select'), now) === 'down') showHint(p.id);
    if (now >= badgeAt) { badgeAt = now + 120; paintBadges(); }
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
    using = false;
    pad = null;
    if (badges) badges.textContent = '';
    if (focused) { focused.classList.remove('gp-focus'); focused = null; }
    document.querySelectorAll('.gp-hover').forEach(n => n.classList.remove('gp-hover'));
    if (cursor) cursor.hidden = true;
    mode = 'focus';
  }

  window.addEventListener('blur', () => { blind = true; });
  window.addEventListener('gamepadconnected', ev => { start(); showHint(ev.gamepad.id); });
  window.addEventListener('gamepaddisconnected', () => { if (!Array.from(navigator.getGamepads()).some(Boolean)) stop(); });
  window.addEventListener('mousemove', ev => { if (ev.isTrusted && (using || focused || (cursor && !cursor.hidden))) { leave(); if (osk) osk.hidden = true; } }, { passive: true });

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
