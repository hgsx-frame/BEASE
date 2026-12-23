/* Personalizar el orden de cada pestaña y widgets de inicio (Snow y Solid).
   Se guarda con /api/layout. No depende de app.js: solo mira el DOM. */
(() => {
  'use strict';
  const root = document.documentElement;
  const main = document.querySelector('main');
  if (!main || window.BeaseLayout) return;
  const SOLID = root.dataset.ui === 'solid';
  const DESIGN = SOLID ? 'solid' : 'snow';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));

  // Contenedores cuyos hijos se pueden reordenar, además de la propia pestaña.
  const CONTAINERS = ['.home-grid', '.home-side', '.stat-grid', '.quick-grid', '.monitor-grid', '.online-actions',
    '#onlineSubMenyoo', '#onlineSubSixm', '#onlineSubAmericasm', '.sixm-grid', '.friends-bease-grid', '.friends-top',
    '#modsLocalView', '#settingsGroups', '.settings-grid', '#layWidgets'];
  // Las columnas de Ajustes (Solid) comparten huecos: una tarjeta puede pasar de una a otra.
  const ITEMS = { '.settings-grid': ':scope > .settings-col > *' };
  // Piezas fijas: cabeceras, avisos y navegación interna.
  const FIXED = '.page-head,.panel-head,.banner,.online-banner,.friends-login-banner,.dirty-note,.online-subtabs,' +
    '#modsSegment,#homeNotices,#onlineSubMenyoo,#onlineSubSixm,#onlineSubAmericasm,#modsLocalView,#modwebsPanel,' +
    '.settings-col,script,style,template';
  // Títulos sueltos que viajan con el bloque que les sigue.
  const HEADS = '.section-title,.changelog-head-row,.friends-discord-head,.field-label,#modsSummary,#updNote';
  const KEEP = '#btnLaunch,#btnSave,#layWidgets';   // lo imprescindible se mueve pero no se oculta
  const STATE_CLASS = /^(active|hidden|collapsed|open|tilt|good|bad|warn|busy|bump|lay-.*)$/;

  const WIDGETS = {
    clock: 'Reloj', notes: 'Notas', hours: 'Horas jugadas', pc: 'Tu PC', perf: 'Último rendimiento', friends: 'Amigos jugando'
  };

  const ICON = {
    up: '<path d="m6 15 6-6 6 6"/>', down: '<path d="m6 9 6 6 6-6"/>',
    eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="2.8"/>',
    off: '<path d="M4 4l16 16M9.5 5.8A9 9 0 0 1 12 5.5c6 0 9.500 6.5 9.500 6.5a17 17 0 0 1-2.700 3.400M6 7.400A17 17 0 0 0 2.500 12S6 18.500 12 18.500a9 9 0 0 0 3.500-.700"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    grip: '<path d="M4 8h16M4 16h16M9 4 7 6M12 3v18M3 12h18"/>'
  };
  const svg = n => '<svg viewBox="0 0 24 24" aria-hidden="true">' + ICON[n] + '</svg>';
  const sfx = k => { try { if (window.SFX) window.SFX.play(k); } catch (_) { /* noop */ } };

  let data = {};          // todo lo guardado, incluido el otro diseño
  let cur = blank();      // lo de este diseño (en edición es el borrador)
  let loaded = false, editing = false, dirtyNotes = false, noteTimer = 0;
  const info = new WeakMap();   // elemento -> { seq, key }

  function blank() { return { tabs: [], panels: {}, widgets: [] }; }
  const clone = o => JSON.parse(JSON.stringify(o));

  // ------------------------------------------------------------------ guardar y leer
  async function request(method, body, keepalive) {
    try {
      const opts = { method, headers: {}, keepalive: !!keepalive };
      if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
      const res = await fetch('/api/layout', opts);
      return await res.json();
    } catch (_) { return { ok: false }; }
  }
  async function load() {
    if (loaded) return true;
    const r = await request('GET');
    if (!r || !r.ok) return false;
    data = r.layout && typeof r.layout === 'object' ? r.layout : {};
    const d = data[DESIGN] && typeof data[DESIGN] === 'object' ? data[DESIGN] : {};
    cur = {
      tabs: Array.isArray(d.tabs) ? d.tabs : [],
      panels: d.panels && typeof d.panels === 'object' ? d.panels : {},
      widgets: Array.isArray(d.widgets) ? d.widgets.filter(w => WIDGETS[w]) : []
    };
    loaded = true;
    schedule();
    return true;
  }
  function toast(msg) {
    const el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('good'); el.classList.add('bad', 'show');
    setTimeout(() => el.classList.remove('show'), 3400);
  }
  async function save(keepalive) {
    if (!loaded) return;
    data[DESIGN] = editing ? data[DESIGN] : clone(cur);
    data.v = 1;
    const r = await request('POST', { layout: data }, keepalive);
    if (!r || !r.ok) toast('No se pudo guardar el orden.');
  }
  function flushNotes(keepalive) {
    if (!dirtyNotes) return;
    clearTimeout(noteTimer);
    dirtyNotes = false;
    save(keepalive);
  }

  // ------------------------------------------------------------------ bloques
  const activePanel = () => $('main > .panel.active') || $('main .panel.active');

  function containersOf(panel) {
    const list = [{ el: panel, id: '.' }];
    for (const sel of CONTAINERS) {
      $$(sel, panel).forEach((el, i) => list.push({ el, id: sel + (i ? ':' + i : ''), items: ITEMS[sel] }));
    }
    return list;
  }

  function unitsOf(c) {
    const kids = c.items ? $$(c.items, c.el) : Array.from(c.el.children);
    const units = [];
    let heads = [];
    for (const el of kids) {
      if (el.matches(HEADS)) { heads.push(el); continue; }
      if (el.matches(FIXED) || (el.id === 'layWidgets' && !el.children.length)) { heads = []; continue; }
      units.push({ el, nodes: heads.concat(el) });
      heads = [];
    }
    // posición original y clave estable, fijadas la primera vez que se ve cada bloque
    const fresh = units.every(u => !info.has(u.el));
    let last = -1;
    const used = new Set(units.map(u => info.has(u.el) ? info.get(u.el).key : null));
    units.forEach((u, i) => {
      let m = info.get(u.el);
      if (!m) {
        const base = keyOf(u.el);
        let key = base;
        for (let n = 2; used.has(key); n++) key = base + '*' + n;
        used.add(key);
        m = { seq: fresh ? i : last + 0.001, key };
        info.set(u.el, m);
      }
      last = m.seq;
      u.key = m.key;
      u.seq = m.seq;
    });
    return units;
  }

  function keyOf(el) {
    if (el.dataset.w) return 'w:' + el.dataset.w;
    if (el.id) return '#' + el.id;
    const row = el.querySelector('[data-key]');
    if (row) return 'k:' + row.dataset.key;
    const inner = el.querySelector('[id]');
    if (inner) return '~' + inner.id;
    if (el.dataset.goTab) return 'go:' + el.dataset.goTab;
    return 'c:' + Array.from(el.classList).filter(x => !STATE_CLASS.test(x)).join('.');
  }

  function savedFor(panelId, cid, create) {
    let p = cur.panels[panelId];
    if (!p) { if (!create) return null; p = cur.panels[panelId] = {}; }
    let c = p[cid];
    if (!c && create) c = p[cid] = { order: [], hidden: [] };
    return c || null;
  }

  function desired(units, saved) {
    const byDefault = units.slice().sort((a, b) => a.seq - b.seq);
    if (!saved || !Array.isArray(saved.order) || !saved.order.length) return byDefault;
    const out = saved.order.map(k => units.find(u => u.key === k)).filter(Boolean);
    // lo que no estaba guardado (bloques nuevos) va detrás de su vecino original
    byDefault.forEach((u, i) => {
      if (out.includes(u)) return;
      const prev = i ? out.indexOf(byDefault[i - 1]) : -1;
      out.splice(prev + 1, 0, u);
    });
    return out;
  }

  // Coloca las unidades en los huecos que ya ocupan; si nada cambia no toca el DOM.
  function place(units, order) {
    if (units.every((u, i) => u === order[i])) return false;
    const marks = units.map(u => {
      const m = document.createComment('lay');
      u.nodes[0].parentNode.insertBefore(m, u.nodes[0]);
      return m;
    });
    units.forEach(u => u.nodes.forEach(n => n.remove()));
    order.forEach((u, i) => {
      u.nodes.forEach(n => marks[i].parentNode.insertBefore(n, marks[i]));
      marks[i].remove();
    });
    return true;
  }

  function applyPanel(panel) {
    let custom = false;
    const all = [];
    for (const c of containersOf(panel)) {
      const saved = savedFor(panel.id, c.id);
      let units = unitsOf(c);
      const order = desired(units, saved);
      place(units, order);
      if (saved && (saved.order || []).length) custom = true;
      for (const u of order) {
        u.container = c;
        u.off = !!(saved && (saved.hidden || []).includes(u.key)) && !u.el.matches(KEEP) && !u.el.querySelector(KEEP);
        u.nodes.forEach(n => n.classList.toggle('lay-off', u.off));
        all.push(u);
      }
    }
    panel.toggleAttribute('data-lay-custom', custom);
    return all;
  }

  function applyTabs() {
    const tabs = $('#tabs');
    if (!tabs) return;
    const units = $$(':scope > .tab', tabs).map((el, i) => {
      if (!info.has(el)) info.set(el, { seq: i, key: el.dataset.tab });
      return { el, nodes: [el], key: info.get(el).key, seq: info.get(el).seq };
    });
    if (place(units, desired(units, { order: cur.tabs }))) document.dispatchEvent(new CustomEvent('bease:tabs-resized'));
  }

  // ------------------------------------------------------------------ sincronizar
  let observer = null, blocks = [], pending = false;

  function sync() {
    pending = false;
    const panel = activePanel();
    syncWidgets();
    applyTabs();
    blocks = panel ? applyPanel(panel) : [];
    if (editing) syncTools();
    syncTimers();
    if (observer) observer.takeRecords();   // lo que acabamos de mover no vuelve a disparar
  }
  function schedule() {
    if (pending) return;
    pending = true;
    queueMicrotask(sync);
  }

  // ------------------------------------------------------------------ interfaz de edición
  const fab = document.createElement('button');
  fab.type = 'button';
  fab.className = 'lay-fab';
  fab.title = 'Reorganizar (Ctrl+E)';
  fab.innerHTML = svg('grip') + '<span>Reorganizar</span>';
  fab.addEventListener('click', () => setEditing(true));

  const layer = document.createElement('div');
  layer.className = 'lay-layer';

  const bar = document.createElement('div');
  bar.className = 'lay-bar';
  bar.setAttribute('role', 'toolbar');
  bar.setAttribute('aria-label', 'Reorganizar');
  bar.innerHTML =
    '<span class="lay-hint">Arrastra los bloques o las pestañas</span>' +
    '<span class="lay-group"><span>Pestaña actual</span>' +
    '<button type="button" data-lay="tabprev" title="Subir en el menú" aria-label="Subir en el menú">' + svg('up') + '</button>' +
    '<button type="button" data-lay="tabnext" title="Bajar en el menú" aria-label="Bajar en el menú">' + svg('down') + '</button></span>' +
    '<span class="lay-add"><button type="button" data-lay="add" aria-haspopup="true" aria-expanded="false">Añadir widget</button>' +
    '<span class="lay-menu" hidden></span></span>' +
    '<button type="button" data-lay="resettabs">Restablecer menú</button>' +
    '<button type="button" data-lay="reset">Restablecer</button>' +
    '<button type="button" class="lay-done" data-lay="done">Listo</button>';
  const addMenu = $('.lay-menu', bar);

  function fillAddMenu() {
    addMenu.textContent = '';
    const free = Object.keys(WIDGETS).filter(w => !cur.widgets.includes(w));
    if (!free.length) {
      const s = document.createElement('span');
      s.textContent = 'Ya están todos añadidos';
      addMenu.appendChild(s);
      return;
    }
    for (const id of free) {
      const b = document.createElement('button');
      b.type = 'button';
      b.dataset.add = id;
      b.textContent = WIDGETS[id];
      addMenu.appendChild(b);
    }
  }
  function openAddMenu(open) {
    if (open) fillAddMenu();
    addMenu.hidden = !open;
    $('[data-lay="add"]', bar).setAttribute('aria-expanded', open ? 'true' : 'false');
  }

  bar.addEventListener('click', ev => {
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.dataset.add) {
      cur.widgets.push(b.dataset.add);
      openAddMenu(false);
      const home = $('#tabs .tab[data-tab="home"]');
      if (home && !home.classList.contains('active')) home.click();
      schedule();
      return;
    }
    const act = b.dataset.lay;
    if (act === 'add') { openAddMenu(addMenu.hidden); return; }
    openAddMenu(false);
    if (act === 'done') setEditing(false);
    else if (act === 'reset') { const p = activePanel(); if (p) delete cur.panels[p.id]; schedule(); }
    else if (act === 'resettabs') { cur.tabs = []; schedule(); }
    else if (act === 'tabprev' || act === 'tabnext') moveTab($('#tabs .tab.active'), act === 'tabprev' ? -1 : 1);
  });

  const tools = new Map();   // bloque -> barrita
  function syncTools() {
    const wanted = blocks.filter(u => u.el.getClientRects().length);
    for (const [el, t] of tools) {
      if (!wanted.some(u => u.el === el)) { t.remove(); tools.delete(el); el.classList.remove('lay-block'); }
    }
    const focused = document.activeElement;
    wanted.forEach((u, i) => {
      u.el.classList.add('lay-block');
      let t = tools.get(u.el);
      if (!t) {
        t = document.createElement('div');
        t.className = 'lay-tool';
        tools.set(u.el, t);
      }
      const widget = u.el.dataset.w;
      const keep = u.el.matches(KEEP) || !!u.el.querySelector(KEEP);
      const sig = [widget || '', keep, u.off].join();
      if (t.dataset.sig !== sig) {
        t.dataset.sig = sig;
        const btn = (act, icon, label) => '<button type="button" data-act="' + act + '" title="' + label + '" aria-label="' + label + '">' + svg(icon) + '</button>';
        t.innerHTML = btn('up', 'up', 'Mover antes') + btn('down', 'down', 'Mover después') +
          (widget ? btn('remove', 'x', 'Quitar widget') : keep ? '' : btn('hide', u.off ? 'off' : 'eye', u.off ? 'Mostrar bloque' : 'Ocultar bloque'));
      }
      t._unit = u;
      if (layer.children[i] !== t) layer.insertBefore(t, layer.children[i] || null);
    });
    if (focused && layer.contains(focused) && document.activeElement !== focused) focused.focus();
    position();
  }

  function position() {
    if (!editing) return;
    const box = main.getBoundingClientRect();
    for (const [el, t] of tools) {
      const r = el.getBoundingClientRect();
      const visible = r.bottom > box.top + 24 && r.top < box.bottom - 12;
      t.classList.toggle('lay-away', !visible);
      // los bloques que contienen otros llevan sus botones a la izquierda para no taparse
      const parent = blocks.some(u => u.el !== el && el.contains(u.el));
      const top = Math.max(box.top, Math.min(r.top + 4, box.bottom - t.offsetHeight));
      const left = parent ? r.left + 4 : r.right - t.offsetWidth - 4;
      t.style.transform = 'translate(' + Math.round(left) + 'px,' + Math.round(top) + 'px)';
    }
  }

  function remember(c) {
    const panel = activePanel();
    if (!panel) return;
    savedFor(panel.id, c.id, true).order = unitsOf(c).map(u => u.key);
  }

  function move(u, dir) {
    const units = unitsOf(u.container);
    const i = units.findIndex(x => x.el === u.el);
    let j = i + dir;
    while (units[j] && !units[j].el.getClientRects().length) j += dir;
    if (i < 0 || !units[j]) return;
    const order = units.slice();
    order.splice(j, 0, order.splice(i, 1)[0]);
    place(units, order);
    remember(u.container);
    sync();
    const t = tools.get(u.el);
    if (t) {
      u.el.scrollIntoView({ block: 'nearest' });
      const b = $('[data-act="' + (dir < 0 ? 'up' : 'down') + '"]', t);
      if (b) b.focus();
      position();
    }
  }

  layer.addEventListener('click', ev => {
    const b = ev.target.closest('button');
    if (!b) return;
    const t = b.closest('.lay-tool'), u = t._unit, act = b.dataset.act;
    if (act === 'up' || act === 'down') { move(u, act === 'up' ? -1 : 1); return; }
    if (act === 'remove') {
      cur.widgets = cur.widgets.filter(w => w !== u.el.dataset.w);
    } else if (act === 'hide') {
      const panel = activePanel();
      const s = savedFor(panel.id, u.container.id, true);
      s.hidden = u.off ? (s.hidden || []).filter(k => k !== u.key) : (s.hidden || []).concat(u.key);
    }
    sync();
  });
  layer.addEventListener('focusin', ev => {
    const t = ev.target.closest('.lay-tool');
    if (t && t._unit) { t._unit.el.scrollIntoView({ block: 'nearest' }); position(); }
  });

  function moveTab(tab, dir) {
    if (!tab) return;
    const list = $$('#tabs > .tab');
    const order = list.map(t => t.dataset.tab);
    const i = list.indexOf(tab), j = i + dir;
    if (i < 0 || j < 0 || j >= list.length) return;
    order.splice(j, 0, order.splice(i, 1)[0]);
    cur.tabs = order;
    applyTabs();
    if (observer) observer.takeRecords();
  }

  // los cambios se guardan sobre la marcha: cerrar la ventana sin pulsar «Listo» no los pierde
  let draftTimer = 0, lastDraft = '';
  function saveDraft(keepalive) {
    if (!editing) return;
    const now = JSON.stringify(cur);
    if (now === lastDraft) return;
    lastDraft = now;
    data[DESIGN] = clone(cur);
    save(keepalive);
  }

  function setEditing(on) {
    if (on === editing) return;
    if (on) {
      if (!loaded) { load().then(ok => { if (ok) setEditing(true); else toast('No se pudo cargar el orden guardado.'); }); return; }
      flushNotes();
      data[DESIGN] = clone(cur);
      editing = true;
      lastDraft = JSON.stringify(cur);
      draftTimer = setInterval(saveDraft, 800);
      root.classList.add('lay-edit');
      document.body.append(layer, bar);
      sync();
      setTimeout(position, 450);
    } else {
      endDrag();
      clearInterval(draftTimer);
      editing = false;
      root.classList.remove('lay-edit');
      openAddMenu(false);
      layer.remove(); bar.remove(); layer.textContent = ''; tools.clear();
      $$('.lay-block').forEach(el => el.classList.remove('lay-block'));
      sync();
      data[DESIGN] = clone(cur);
      save();
    }
  }

  // ------------------------------------------------------------------ arrastrar
  let drag = null, swallow = false;

  function startDrag(ev) {
    swallow = false;
    if (!editing || ev.button !== 0 || !(ev.target instanceof Element)) return;
    if (ev.target.closest('.lay-bar, .lay-layer')) return;
    const tab = ev.target.closest('#tabs > .tab');
    if (tab) {
      drag = { el: tab, tab: true, x: ev.clientX, y: ev.clientY, moved: false, last: null };
      return;
    }
    if (!main.contains(ev.target) || ev.target.closest('.online-subtabs, #modsSegment, summary')) return;
    let el = ev.target, unit = null;
    while (el && el !== main && !unit) { unit = blocks.find(u => u.nodes.includes(el)); el = el.parentElement; }
    if (!unit) return;
    ev.preventDefault();
    drag = { el: unit.el, unit, tab: false, x: ev.clientX, y: ev.clientY, moved: false, last: null };
  }

  function onMove(ev) {
    if (!drag) return;
    if (!drag.moved) {
      if (Math.hypot(ev.clientX - drag.x, ev.clientY - drag.y) < 6) return;
      drag.moved = true;
      drag.el.classList.add('lay-drag');
      root.classList.add('lay-dragging');
    }
    ev.preventDefault();
    const panel = activePanel();
    if (panel && !drag.tab) {
      const r = panel.getBoundingClientRect();
      if (ev.clientY < r.top + 50) panel.scrollTop -= 14;
      else if (ev.clientY > r.bottom - 50) panel.scrollTop += 14;
    }
    const hit = document.elementFromPoint(ev.clientX, ev.clientY);
    if (!hit) return;
    const units = drag.tab
      ? $$('#tabs > .tab').map(el => ({ el, nodes: [el] }))
      : unitsOf(drag.unit.container);
    const from = units.findIndex(u => u.el === drag.el);
    const to = units.findIndex(u => u.nodes.some(n => n.contains(hit)));
    if (to === from) drag.last = null;
    if (from < 0 || to < 0 || to === from || units[to].el === drag.last) return;
    drag.last = units[to].el;
    if (drag.tab) {
      moveTab(drag.el, to - from);
    } else {
      const order = units.slice();
      order.splice(to, 0, order.splice(from, 1)[0]);
      place(units, order);
      remember(drag.unit.container);
      if (observer) observer.takeRecords();
    }
    position();
  }

  function endDrag() {
    if (!drag) return;
    swallow = drag.moved;
    drag.el.classList.remove('lay-drag');
    root.classList.remove('lay-dragging');
    drag = null;
    if (swallow) { sfx('toggle'); schedule(); }
  }

  window.addEventListener('pointerdown', startDrag, true);
  window.addEventListener('pointermove', onMove, { capture: true, passive: false });
  window.addEventListener('pointerup', endDrag, true);
  window.addEventListener('pointercancel', endDrag, true);
  window.addEventListener('dragstart', ev => { if (editing) ev.preventDefault(); }, true);

  // Mientras se edita, los controles de la página no actúan.
  window.addEventListener('click', ev => {
    if (!editing || !(ev.target instanceof Element)) return;
    const t = ev.target;
    const dragged = swallow;
    swallow = false;
    if (t.closest('.lay-bar, .lay-layer')) return;
    openAddMenu(false);
    const allowed = !main.contains(t) || t.closest('.online-subtabs, #modsSegment, summary');
    if (dragged || !allowed) { ev.preventDefault(); ev.stopImmediatePropagation(); return; }
    setTimeout(schedule, 0);
  }, true);

  window.addEventListener('keydown', ev => {
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && !ev.shiftKey && String(ev.key).toLowerCase() === 'e') {
      if ($('.modal.show, .wizard.show, .curdlg:not([hidden])')) return;
      ev.preventDefault();
      if (!ev.repeat) setEditing(!editing);
      return;
    }
    if (!editing || $('.modal.show')) return;
    if (ev.key === 'Escape') {
      if (ev.target instanceof Element && ev.target.closest('#search')) return;  // cierra antes el buscador
      ev.preventDefault(); ev.stopImmediatePropagation();
      if (!addMenu.hidden) openAddMenu(false); else setEditing(false);
    } else if (ev.altKey && /^Arrow/.test(ev.key) && ev.target instanceof Element && ev.target.matches('#tabs > .tab')) {
      ev.preventDefault(); ev.stopImmediatePropagation();
      moveTab(ev.target, ev.key === 'ArrowUp' || ev.key === 'ArrowLeft' ? -1 : 1);
      ev.target.focus();
    }
  }, true);

  // El buscador puede llevar a un bloque oculto: se enseña un momento.
  document.addEventListener('bease:search-go', ev => {
    sync();  // una pestaña aún sin visitar no tiene todavía marcados sus bloques ocultos
    for (let el = ev.detail; el && el.classList; el = el.parentElement) {  // también bloques ocultos anidados
      if (!el.classList.contains('lay-off')) continue;
      const off = el;
      off.classList.add('lay-reveal');
      setTimeout(() => off.classList.remove('lay-reveal'), 9000);
    }
  });

  // ------------------------------------------------------------------ widgets
  const live = { state: null, pc: null, friends: null };
  let clockTimer = 0, dataTimer = 0, tick = 0, fetching = false;

  function syncWidgets() {
    const home = $('#panel-home');
    if (!home) return;
    let box = $('#layWidgets');
    if (!box) {
      if (!cur.widgets.length) return;
      box = document.createElement('div');
      box.id = 'layWidgets';
      home.appendChild(box);
    }
    for (const el of Array.from(box.children)) if (!cur.widgets.includes(el.dataset.w)) el.remove();
    let added = false;
    for (const id of cur.widgets) {
      if ($('[data-w="' + id + '"]', box)) continue;
      const el = document.createElement('div');
      el.className = 'card lay-widget' + (SOLID ? '' : ' glass');
      el.dataset.w = id;
      el.innerHTML = '<span class="lay-title">' + WIDGETS[id] + '</span>' + widgetBody(id);
      box.appendChild(el);
      if (id === 'notes') bindNotes(el);
      renderWidget(el);
      added = true;
    }
    if (added) refreshData(true);
  }

  function widgetBody(id) {
    if (id === 'notes') return '<textarea class="lay-notes" maxlength="4000" spellcheck="false" placeholder="Escribe aquí tus notas…" aria-label="Notas"></textarea>';
    if (id === 'clock') return '<strong class="lay-big" data-f="time" data-no-i18n></strong><span class="lay-sub" data-f="date" data-no-i18n></span>';
    if (id === 'hours') return '<strong class="lay-big" data-f="hours" data-no-i18n>—</strong><span class="lay-sub">Con Bease abierto</span>';
    if (id === 'pc') return '<strong class="lay-mid" data-f="gpu">—</strong><dl><dt>VRAM</dt><dd data-f="vram" data-no-i18n>—</dd><dt>RAM</dt><dd data-f="ram" data-no-i18n>—</dd></dl>';
    if (id === 'perf') return '<strong class="lay-big" data-f="fps" data-no-i18n>—</strong><dl><dt>VRAM</dt><dd data-f="used" data-no-i18n>—</dd></dl><span class="lay-sub">De la última sesión de VODKA</span>';
    return '<strong class="lay-big" data-f="count" data-no-i18n>—</strong><span class="lay-sub" data-f="names">—</span>';
  }

  function set(el, field, text) {
    const n = $('[data-f="' + field + '"]', el);
    if (n && n._v !== text) { n._v = text; n.textContent = text; }
  }
  const num = v => typeof v === 'number' && Number.isFinite(v);

  function renderWidget(el) {
    const id = el.dataset.w;
    const s = live.state, log = (s && s.log) || {};
    if (id === 'clock') {
      const now = new Date(), loc = window.LANG === 'en' ? 'en-US' : 'es-ES';
      set(el, 'time', now.toLocaleTimeString(loc, { hour: '2-digit', minute: '2-digit' }));
      set(el, 'date', now.toLocaleDateString(loc, { weekday: 'long', day: 'numeric', month: 'long' }));
    } else if (id === 'notes') {
      const t = $('textarea', el), v = typeof data.notes === 'string' ? data.notes : '';
      if (t && document.activeElement !== t && t.value !== v) t.value = v;
    } else if (id === 'hours' && s) {
      const m = Math.floor((Number(s.playtime_s) || 0) / 60);
      set(el, 'hours', m < 60 ? m + ' min' : Math.floor(m / 60) + ' h ' + (m % 60) + ' m');
    } else if (id === 'pc' && live.pc) {
      set(el, 'gpu', live.pc.gpu || 'No detectada');
      set(el, 'vram', live.pc.vram_gb ? live.pc.vram_gb + ' GB' : '—');
      set(el, 'ram', live.pc.ram_gb ? live.pc.ram_gb + ' GB' : '—');
    } else if (id === 'perf' && s) {
      const c = log.card || {};
      set(el, 'fps', num(log.fps) ? log.fps.toFixed(1) + ' FPS' : '—');
      set(el, 'used', num(c.card_mb) ? Math.round(c.card_mb) + (num(c.budget_mb) ? ' / ' + Math.round(c.budget_mb) : '') + ' MB' : '—');
    } else if (id === 'friends' && live.friends) {
      const playing = live.friends.filter(f => f && f.playing);
      set(el, 'count', String(playing.length));
      const names = playing.slice(0, 4).map(f => f.card_name || f.alias || f.name || '?').join(', ');
      set(el, 'names', names || (live.friends.length ? 'Nadie jugando ahora' : 'Aún no tienes amigos Bease'));
    }
  }
  const renderAll = () => $$('#layWidgets > [data-w]').forEach(renderWidget);

  function bindNotes(el) {
    const t = $('textarea', el);
    t.addEventListener('input', () => {
      data.notes = t.value;
      dirtyNotes = true;
      clearTimeout(noteTimer);
      noteTimer = setTimeout(flushNotes, 900);
    });
    t.addEventListener('blur', () => flushNotes());
    t.addEventListener('keydown', ev => { if (!ev.ctrlKey) ev.stopPropagation(); });
  }

  async function getJson(path) {
    try { const r = await (await fetch(path)).json(); return r && r.ok ? r : null; } catch (_) { return null; }
  }
  const paused = () => document.hidden || root.classList.contains('fx-paused');
  const homeShown = () => { const h = $('#panel-home'); return !!h && h.classList.contains('active'); };

  async function refreshData(force) {
    if (fetching || paused() || !homeShown()) return;
    const has = id => cur.widgets.includes(id);
    const n = tick++;
    fetching = true;
    try {
      if (has('hours') || has('perf')) { const r = await getJson('/api/state'); if (r) live.state = r; }
      if (has('pc') && !live.pc) { const r = await getJson('/api/detect'); if (r && r.hardware) live.pc = r.hardware; }
      if (has('friends') && (force || n % 2 === 0)) {
        const r = await getJson('/api/online/state');
        if (r) live.friends = ((r.bease_friends && r.bease_friends.items) || []).filter(x => x && x.pub);
      }
    } finally { fetching = false; }
    renderAll();
  }

  function syncTimers() {
    const run = cur.widgets.length > 0 && !paused() && homeShown();
    if (run && !clockTimer) {
      renderAll();
      clockTimer = setInterval(() => $$('#layWidgets > [data-w="clock"]').forEach(renderWidget), 1000);
      dataTimer = setInterval(() => refreshData(false), 10000);
      setTimeout(() => refreshData(true), 0);
    } else if (!run && clockTimer) {
      clearInterval(clockTimer); clearInterval(dataTimer);
      clockTimer = dataTimer = 0;
    }
  }

  // ------------------------------------------------------------------ arranque
  function placeFab() {
    const foot = $('.footer');
    const h = foot ? Math.max(0, window.innerHeight - foot.getBoundingClientRect().top) : 0;
    fab.style.bottom = bar.style.bottom = (h ? h + 8 : 16) + 'px';
  }

  root.classList.add('lay-ready');
  document.body.appendChild(fab);
  observer = new MutationObserver(schedule);
  observer.observe(main, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'open'] });
  const nav = $('#tabs');
  if (nav) observer.observe(nav, { childList: true });
  new MutationObserver(() => syncTimers()).observe(root, { attributes: true, attributeFilter: ['class'] });
  document.addEventListener('visibilitychange', () => { if (document.hidden) flushNotes(true); syncTimers(); });
  window.addEventListener('pagehide', () => { saveDraft(true); flushNotes(true); });
  window.addEventListener('resize', () => { placeFab(); position(); }, { passive: true });
  document.addEventListener('scroll', position, { capture: true, passive: true });
  main.addEventListener('animationend', position);
  if ('ResizeObserver' in window) {
    const ro = new ResizeObserver(() => { placeFab(); position(); });
    const foot = $('.footer');
    if (foot) ro.observe(foot);
    ro.observe(main);
  }
  placeFab();
  load().then(ok => { if (!ok) setTimeout(load, 3000); });

  window.BeaseLayout = { toggle: () => setEditing(!editing), isEditing: () => editing };
})();
