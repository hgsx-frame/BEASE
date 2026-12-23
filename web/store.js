/* Bease arranca cada vez en un puerto distinto y el navegador olvida localStorage: se guarda en disco.
   El servidor deja lo guardado en <body data-ui-store>; este archivo va antes que el resto de scripts. */
(() => {
  'use strict';
  const SKIP = /^bease\.(bootPrefs\.v1|nuevo\.boot|motion)$/;   // copias de arranque: ya las pinta el servidor
  const mine = k => typeof k === 'string' && k.startsWith('bease') && !SKIP.test(k);
  let pending = {}, timer = 0;
  try {
    const saved = JSON.parse(document.body.dataset.uiStore || '{}');
    for (const k of Object.keys(saved)) if (mine(k)) localStorage.setItem(k, saved[k]);
  } catch (_) { /* sin datos guardados */ }

  function flush() {
    clearTimeout(timer);
    if (!Object.keys(pending).length) return;
    const body = JSON.stringify({ changes: pending });
    pending = {};
    fetch('/api/uistore', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body }).catch(() => { /* cerrando */ });
  }
  function note(k, v) {
    pending[k] = v;
    clearTimeout(timer);
    timer = setTimeout(flush, 150);
  }
  const proto = Storage.prototype, set = proto.setItem, remove = proto.removeItem;
  proto.setItem = function (k, v) { set.call(this, k, v); if (this === window.localStorage && mine(k)) note(k, String(v)); };
  proto.removeItem = function (k) { remove.call(this, k); if (this === window.localStorage && mine(k)) note(k, null); };
  window.addEventListener('pagehide', flush);
  document.addEventListener('visibilitychange', () => { if (document.hidden) flush(); });
})();
