/* Tras actualizar, la primera vez que se abre Bease: ventana con lo nuevo. Se cierra con un botón y no vuelve. */
(() => {
  'use strict';
  const KEY = 'bease.seenVersion', MAX = 6;
  const en = () => document.documentElement.lang === 'en';
  const T = (es, english) => (en() ? english : es);

  const compare = (a, b) => {
    const x = String(a).split('.').map(Number), y = String(b).split('.').map(Number);
    for (let i = 0; i < Math.max(x.length, y.length); i++) {
      const d = (x[i] || 0) - (y[i] || 0);
      if (d) return d;
    }
    return 0;
  };
  // lo publicado desde la última versión vista; sin dato previo, solo la actual
  const entries = (log, seen, current) => (log || [])
    .filter(e => e && e.version && compare(e.version, current) <= 0 && (seen ? compare(e.version, seen) > 0 : e.version === current))
    .sort((a, b) => compare(b.version, a.version));

  const busy = () => {
    const intro = document.getElementById('intro');
    if (intro && !intro.classList.contains('gone') && intro.getClientRects().length) return true;
    return !!document.querySelector('.modal.show, .wizard.show, #launchVeil.show');
  };

  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    return el;
  }

  function show(list, current) {
    const modal = node('div', 'modal whatsnew');
    modal.id = 'whatsNew';
    const card = node('div', 'modal-card glass');
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-modal', 'true');
    card.setAttribute('aria-labelledby', 'whatsNewTitle');
    const title = node('h3', '', T('Bease se ha actualizado', 'Bease has been updated'));
    title.id = 'whatsNewTitle';
    card.append(title, node('div', 'wn-version', 'v' + current));
    const body = node('div', 'wn-body');
    for (const e of list.slice(0, MAX)) {
      body.appendChild(node('h4', '', (list.length > 1 ? 'v' + e.version + ' · ' : '') + (e.title || '')));
      const ul = node('ul');
      for (const change of (Array.isArray(e.changes) ? e.changes : [])) ul.appendChild(node('li', '', String(change)));
      body.appendChild(ul);
    }
    if (list.length > MAX) body.appendChild(node('p', '', T('Hay más cambios en la pestaña Actualizar.', 'More changes in the Update tab.')));
    const actions = node('div', 'modal-actions');
    const ok = node('button', 'btn btn-primary btn-mini', T('Entendido', 'Got it'));
    ok.type = 'button';
    ok.dataset.close = '';
    ok.dataset.sfx = 'close';
    actions.appendChild(ok);
    card.append(body, actions);
    modal.appendChild(card);
    document.body.appendChild(modal);

    const onKey = (ev) => {
      ev.stopPropagation();  // con el aviso abierto, el teclado no llega a lo que hay debajo
      if (ev.key === 'Escape') { ev.preventDefault(); close(); }
      else if (ev.key === 'Tab') { ev.preventDefault(); ok.focus(); }
    };
    function close() {
      localStorage.setItem(KEY, current);
      window.removeEventListener('keydown', onKey, true);
      modal.classList.remove('show');
      setTimeout(() => modal.remove(), 350);
    }
    ok.addEventListener('click', close);
    window.addEventListener('keydown', onKey, true);
    requestAnimationFrame(() => { modal.classList.add('show'); ok.focus(); });
    setTimeout(() => modal.classList.add('show'), 80);  // por si la ventana aún no pinta fotogramas
  }

  async function start() {
    try {
      const [updates, state] = await Promise.all(['/api/updates', '/api/state'].map(u => fetch(u).then(r => r.json())));
      const current = updates && updates.version;
      if (!current) return;
      const seen = localStorage.getItem(KEY);
      const list = entries(updates.changelog, seen, current);
      // instalación nueva: el asistente ya presenta Bease
      if ((state && state.setup_done === false) || !list.length) { localStorage.setItem(KEY, current); return; }
      const wait = () => { if (busy()) setTimeout(wait, 600); else show(list, current); };
      setTimeout(wait, 1200);
    } catch (_) { /* sin servidor no hay aviso */ }
  }

  start();
})();
