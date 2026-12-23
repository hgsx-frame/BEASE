/* Buscador de la barra superior: indexa lo que hay pintado en cada pestaña y salta hasta ello. */
(() => {
  'use strict';
  const box = document.getElementById('search');
  if (!box) return;
  const btn = document.getElementById('searchBtn');
  const input = document.getElementById('searchInput');
  const list = document.getElementById('searchList');
  const SOURCES = 'h1,h2,h3,h4,strong,label,button,summary,[class*="title"],[class*="name"],[class*="label"]';
  const ROWS = '.pop-row,.setting-row,.opt-row,li,[class*="-row"],[class*="-item"],.card';
  const recentBtn = document.getElementById('searchRecent');
  const recentList = document.getElementById('recentList');
  const MAX = 12;
  let results = [], sel = 0, recent = [];

  const tabs = document.getElementById('tabs');
  // Solid lleva el menú a un lado: el buscador no estrecha las pestañas ni hay indicador que recolocar.
  const SOLID = document.documentElement.dataset.ui === 'solid';
  // Las pestañas cambian de ancho: se recoloca solo el indicador. Un 'resize' falso repintaba la guirnalda y movía la barra.
  const relayout = () => { if (!SOLID) document.dispatchEvent(new CustomEvent('bease:tabs-resized')); };
  // En modo icono el nombre solo se ve como ayuda al pasar el ratón.
  const nameTabs = on => {
    if (SOLID) return;
    tabs.querySelectorAll('.tab[data-tab]').forEach(el => {
      if (on) el.title = el.textContent.replace(/\s+/g, ' ').trim();
      else el.removeAttribute('title');
    });
  };
  const fold = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const t = s => (window.BeaseI18n ? window.BeaseI18n.translate(s, document.documentElement.lang) : s);

  // Oculto dentro de su pestaña (no cuenta que la pestaña no esté activa).
  function hidden(el, panel) {
    for (let n = el; n && n !== panel; n = n.parentElement) {
      if (n.hidden || n.classList.contains('hidden')) return !/^onlineSub/.test(n.id);
    }
    return false;
  }

  function buildIndex() {
    const out = [], seen = new Set();
    const add = (title, extra, tab, tabName, el) => {
      const key = tab.dataset.tab + '|' + fold(title);
      if (title.length < 2 || title.length > 80 || !/[a-zA-Z0-9]/.test(title) || seen.has(key)) return;
      seen.add(key);
      out.push({ title, extra, tab, tabName, el, hay: fold(title + ' ' + extra), head: fold(title) });
    };
    document.querySelectorAll('#tabs .tab[data-tab]').forEach(tab => {
      const panel = document.getElementById('panel-' + tab.dataset.tab);
      if (!panel) return;
      const tabName = clean(tab.textContent);
      add(tabName, '', tab, tabName, null);
      panel.querySelectorAll(SOURCES).forEach(el => {
        // Los valores de un ajuste y las cajas que ya traen su propio título no son resultados.
        if (el.matches('.chip-btn,.seg-btn') || el.querySelector('strong,h2,h3,h4') || hidden(el, panel)) return;
        const copy = el.cloneNode(true);
        copy.querySelectorAll('small,code,svg,[class*="key"],[class*="badge"]').forEach(n => n.remove());
        const title = clean(copy.textContent);
        const row = el.closest(ROWS);
        const extra = clean((row || el).textContent).slice(0, 240);
        add(title, extra, tab, tabName, el);
      });
    });
    return out;
  }

  function search(q) {
    const words = fold(clean(q)).split(' ').filter(Boolean);
    if (!words.length) return [];
    return buildIndex()
      .filter(r => words.every(w => r.hay.includes(w) || fold(r.tabName).includes(w)))
      .map(r => ({ r, score: (r.head.startsWith(words[0]) ? 0 : r.head.includes(words[0]) ? 1 : 2) + (r.el ? 0 : -1) }))
      .sort((a, b) => a.score - b.score || a.r.title.length - b.r.title.length)
      .slice(0, MAX).map(x => x.r);
  }

  function select(i) {
    sel = results.length ? (i + results.length) % results.length : 0;
    [...list.querySelectorAll('.search-item')].forEach((li, n) => {
      li.setAttribute('aria-selected', n === sel ? 'true' : 'false');
      if (n === sel) li.scrollIntoView({ block: 'nearest' });
    });
  }

  function render() {
    showRecent(false);
    results = search(input.value);
    list.textContent = '';
    list.hidden = !clean(input.value);
    if (!results.length) {
      const li = document.createElement('li');
      li.className = 'search-empty';
      li.textContent = t('Sin resultados');
      list.appendChild(li);
      return;
    }
    results.forEach((r, i) => {
      const li = document.createElement('li');
      li.className = 'search-item';
      li.setAttribute('role', 'option');
      const a = document.createElement('span'), b = document.createElement('small');
      a.textContent = r.title;
      b.textContent = r.tabName;
      li.append(a, b);
      li.addEventListener('mousedown', ev => { ev.preventDefault(); if (window.SFX) window.SFX.play('select'); go(i); });
      li.addEventListener('mousemove', () => { if (sel !== i) select(i); });
      list.appendChild(li);
    });
    select(0);
  }

  async function sync(body) {
    try {
      const res = await fetch('/api/search/recent', body
        ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
      const j = await res.json();
      if (j.ok) recent = j.items;
    } catch (_) { /* sin servidor no hay historial */ }
  }

  function showRecent(on) {
    recentList.hidden = !on;
    recentBtn.setAttribute('aria-expanded', on ? 'true' : 'false');
    if (!on) return;
    list.hidden = true;
    recentList.textContent = '';
    const row = (cls, title, note, fn) => {
      const li = document.createElement('li'), a = document.createElement('span'), b = document.createElement('small');
      li.className = cls;
      a.textContent = title;
      b.textContent = note;
      li.append(a, b);
      if (fn) li.addEventListener('mousedown', ev => { ev.preventDefault(); if (window.SFX) window.SFX.play('select'); fn(); });
      recentList.appendChild(li);
    };
    recent.forEach(x => {
      // Si ese apartado ya no está pintado, al menos se abre su pestaña.
      let tab = tabs.querySelector('.tab[data-tab="' + CSS.escape(x.tab) + '"]');
      // Guardado en una pestaña que solo tiene la otra edición: se busca dónde está en esta.
      if (!tab) tab = (buildIndex().find(r => r.title === x.title || r.title === shownTitle(x.title)) || {}).tab;
      if (!tab) return;
      // Se busca al pulsar: los ajustes se repintan y un elemento guardado antes puede no estar ya.
      // El historial lo comparten las dos ediciones, donde el apartado puede estar en pestañas distintas.
      row('search-item', x.title, clean(tab.textContent), () => {
        const all = buildIndex();
        const same = r => r.title === x.title || r.title === shownTitle(x.title);
        visit(all.find(r => r.tab === tab && same(r)) || all.find(same) || { title: x.title, tab, el: null });
      });
    });
    if (!recentList.children.length) row('search-empty', t('Aún no hay búsquedas'), '');
    else row('search-item recent-clear', t('Borrar historial'), '', async () => { await sync({ clear: true }); showRecent(true); });
  }

  function go(i) {
    if (results[i]) visit(results[i]);
  }

  // Las búsquedas se guardan en español para que sirvan en los dos idiomas.
  function spanishTitle(title) {
    const i18n = window.BeaseI18n;
    if (!i18n || i18n.getLang() !== 'en') return title;
    return Object.keys(i18n.dict).find(k => i18n.dict[k] === title) || title;
  }
  function shownTitle(title) {
    const i18n = window.BeaseI18n;
    return i18n ? i18n.translate(title, i18n.getLang()) : title;
  }

  function visit(r) {
    sync({ tab: r.tab.dataset.tab, title: spanishTitle(r.title) });
    close();
    r.tab.click();
    document.dispatchEvent(new CustomEvent('bease:search-go', { detail: r.el }));
    const el = r.el;
    if (!el || !el.isConnected) return;
    for (let n = el.parentElement; n; n = n.parentElement) if (n.tagName === 'DETAILS') n.open = true;
    const sub = el.closest('[id^="onlineSub"]');
    if (sub) document.querySelector('[data-online-mode="' + sub.id.slice(9).toLowerCase() + '"]')?.click();
    const target = el.closest(ROWS) || el;
    requestAnimationFrame(() => {
      target.scrollIntoView({ block: 'center', behavior: 'smooth' });
      target.classList.remove('search-hit');
      void target.offsetWidth;
      target.classList.add('search-hit');
      setTimeout(() => target.classList.remove('search-hit'), 2600);
    });
  }

  function open() {
    if (box.classList.contains('open')) { input.focus(); return; }
    box.classList.add('open');
    btn.setAttribute('aria-expanded', 'true');
    input.tabIndex = 0;
    nameTabs(true);
    relayout();
    document.dispatchEvent(new CustomEvent('bease:search-open'));
    input.focus({ preventScroll: true });
    sync();
  }

  function close() {
    if (!box.classList.contains('open')) return;
    box.classList.remove('open');
    btn.setAttribute('aria-expanded', 'false');
    input.tabIndex = -1;
    input.value = '';
    input.blur();
    list.hidden = true;
    list.textContent = '';
    results = [];
    showRecent(false);
    nameTabs(false);
    relayout();
  }

  btn.addEventListener('click', () => (box.classList.contains('open') ? close() : open()));
  input.addEventListener('input', render);
  recentBtn.addEventListener('click', () => showRecent(recentList.hidden));
  input.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowDown') { ev.preventDefault(); select(sel + 1); }
    else if (ev.key === 'ArrowUp') { ev.preventDefault(); select(sel - 1); }
    else if (ev.key === 'Enter') { ev.preventDefault(); go(sel); }
    else if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); close(); btn.focus(); }
  });
  document.addEventListener('pointerdown', ev => { if (!box.contains(ev.target) && (SOLID || !tabs.contains(ev.target))) close(); });
  tabs.addEventListener('click', close);
  document.addEventListener('keydown', ev => {
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'k' && !document.querySelector('.modal.show, .curdlg:not([hidden])')) {
      ev.preventDefault();
      open();
    }
  });
})();
