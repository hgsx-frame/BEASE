/* Experimental: cursor y color de Bease también en Windows (ver bease_windows.py). */
(() => {
  'use strict';
  const applied = { cursor: false, colour: false };
  const views = { cursor: null, colour: null };
  const timers = { cursor: 0, colour: 0 };
  const t = s => (document.documentElement.lang === 'en' && EN[s]) || s;
  const EN = {
    'Aplicar en Windows': 'Apply to Windows', 'Restaurar como estaba': 'Restore previous',
    'Aplicado en Windows.': 'Applied to Windows.', 'Sin aplicar.': 'Not applied.',
    'Cursor de Windows (experimental)': 'Windows cursor (experimental)', 'Color en Windows (experimental)': 'Windows colour (experimental)',
    'Pone la forma, color, tamaño y brillo de este cursor en todo el PC, y crece sobre los botones. Las estelas, el giro y los efectos solo se ven en Bease.': 'Puts this cursor shape, colour, size and glow on the whole PC, and it grows over buttons. Trails, spin and effects only show inside Bease.',
    'Usa tu color propio como color de énfasis de Windows. Puede que haya que cerrar sesión para verlo en todo.': 'Uses your colour as the Windows accent colour. You may need to sign out to see it everywhere.',
    'Elige antes una forma que no sea «Sistema».': 'Pick a shape other than «System» first.',
    'Elige antes un color propio.': 'Pick your own colour first.', 'No se ha podido cambiar Windows.': 'Could not change Windows.',
  };

  const ownColour = () => {
    const rgb = document.body.style.getPropertyValue('--accent-rgb').split(',').map(n => parseInt(n, 10));
    return rgb.length === 3 && rgb.every(n => n >= 0 && n <= 255) ? '#' + rgb.map(n => n.toString(16).padStart(2, '0')).join('') : '';
  };

  async function send(body) {
    try {
      const res = await fetch('/api/windows', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      return (await res.json()).ok === true;
    } catch (_) { return false; }
  }

  function paint(part, message) {
    const v = views[part];
    if (!v) return;
    v.state.textContent = t(message || (applied[part] ? 'Aplicado en Windows.' : 'Sin aplicar.'));
    v.restore.disabled = !applied[part];
    v.apply.classList.toggle('active', applied[part]);
  }

  async function apply(part) {
    let body;
    if (part === 'cursor') {
      const images = window.BeaseCursor && window.BeaseCursor.windowsImages();
      if (!images) { paint(part, 'Elige antes una forma que no sea «Sistema».'); return; }
      body = Object.assign({ action: 'cursor_apply' }, images);
    } else {
      const colour = ownColour();
      if (!colour) { paint(part, 'Elige antes un color propio.'); return; }
      body = { action: 'colour_apply', colour };
    }
    const ok = await send(body);
    if (ok) applied[part] = true;
    paint(part, ok ? '' : 'No se ha podido cambiar Windows.');
  }

  async function restore(part) {
    clearTimeout(timers[part]);
    const ok = await send({ action: part + '_restore' });
    if (ok) applied[part] = false;
    paint(part, ok ? '' : 'No se ha podido cambiar Windows.');
  }

  // con la opción puesta, Windows sigue al último cursor o color elegido
  function follow(part, delay) {
    if (!applied[part]) return;
    clearTimeout(timers[part]);
    timers[part] = setTimeout(() => apply(part), delay);
  }

  function section(part, title, text) {
    const row = document.createElement('div');
    row.className = 'pop-row col winsys';
    const info = document.createElement('div');
    info.className = 'pop-info';
    const strong = document.createElement('strong');
    strong.textContent = t(title);
    const small = document.createElement('span');
    small.textContent = t(text);
    const state = document.createElement('span');
    state.setAttribute('role', 'status');
    info.append(strong, small, state);
    const chips = document.createElement('div');
    chips.className = 'pop-chips';
    const make = (label, fn) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip-btn';
      b.textContent = t(label);
      b.addEventListener('click', fn);
      chips.appendChild(b);
      return b;
    };
    views[part] = { state, apply: make('Aplicar en Windows', () => apply(part)), restore: make('Restaurar como estaba', () => restore(part)) };
    row.append(info, chips);
    paint(part);
    return row;
  }

  window.BeaseWindows = {
    cursorSection: host => host.appendChild(section('cursor', 'Cursor de Windows (experimental)',
      'Pone la forma, color, tamaño y brillo de este cursor en todo el PC, y crece sobre los botones. Las estelas, el giro y los efectos solo se ven en Bease.')),
  };

  function init() {
    const solid = document.documentElement.getAttribute('data-ui') === 'solid';
    const host = document.getElementById(solid ? 'lookCard' : 'ambPop');
    if (host) {
      host.appendChild(section('colour', 'Color en Windows (experimental)',
        'Usa tu color propio como color de énfasis de Windows. Puede que haya que cerrar sesión para verlo en todo.'));
    }
    document.addEventListener('bease:cursor', () => follow('cursor', 900));
    new MutationObserver(() => { if (ownColour()) follow('colour', 1500); }).observe(document.body, { attributes: true, attributeFilter: ['style'] });
    fetch('/api/windows').then(r => r.json()).then(data => {
      applied.cursor = data.cursor === true;
      applied.colour = data.colour === true;
      paint('cursor');
      paint('colour');
      follow('cursor', 3000);  // si Bease cambia cómo dibuja el cursor, Windows se pone al día
    }).catch(() => { /* sin estado: se queda en «Sin aplicar» */ });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
