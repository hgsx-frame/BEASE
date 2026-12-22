// AmericasM en Online y Amigos: instalar, jugar y copiar el comando de conexión.
(function () {
  'use strict';
  const $ = (s) => document.querySelector(s);
  let info = null, busy = false;

  async function call(method, body) {
    const res = await fetch('/api/americasm', {
      method, headers: { 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
    });
    return res.json();
  }

  function render(message) {
    const installed = info && info.version;
    const state = $('#amState');
    if (state) {
      state.textContent = busy ? 'Trabajando…' : (installed ? 'Instalado' : 'Sin instalar');
      state.classList.toggle('good', !!installed && !busy);
    }
    const ver = $('#amVersion');
    if (ver) { ver.textContent = installed ? info.version : ''; ver.hidden = !installed; }
    const install = $('#amInstall');
    if (install) { install.textContent = installed ? 'Actualizar AmericasM' : 'Instalar AmericasM'; install.disabled = busy; }
    const reinstall = $('#amReinstall');
    if (reinstall) reinstall.disabled = busy;
    const play = $('#amPlay');
    if (play) {
      play.disabled = busy;
      play.textContent = installed ? 'Jugar con AmericasM' : 'Instalar y jugar con AmericasM';
    }
    const msg = $('#amMessage');
    if (msg && message !== undefined) msg.textContent = message;
  }

  async function refresh() {
    try { info = await call('GET'); } catch (_) { info = null; }
    render();
  }

  async function act(action) {
    if (busy) return;
    busy = true;
    render('');
    let message = '';
    try {
      const r = await call('POST', { action });
      message = r.message || r.error || '';
      if (r.version !== undefined) info = r;
    } catch (_) {
      message = 'No se pudo completar la operación.';
    }
    busy = false;
    render(message);
  }

  function copyCommand() {
    const address = ($('#amAddress').value || '').trim();
    if (!/^[A-Za-z0-9.\-\[\]:]{1,128}$/.test(address)) { render('Escribe la dirección del servidor (ip:puerto).'); return; }
    navigator.clipboard.writeText('connect ' + address)
      .then(() => render('Copiado. En el juego pulsa F8 y pégalo.'))
      .catch(() => render('No se pudo copiar.'));
  }

  document.addEventListener('click', (ev) => {
    const t = ev.target instanceof Element ? ev.target : null;
    if (!t) return;
    if (t.closest('#amInstall')) act(info && info.version ? 'update' : 'install');
    else if (t.closest('#amReinstall')) act('reinstall');
    else if (t.closest('#amPlay')) act('play');
    else if (t.closest('#amCopy')) copyCommand();
    else if (t.closest('#btnFriendsAmericasm')) {
      $('.tabs [data-tab="online"]')?.click();
      $('#btnOnlineModeAmericasm')?.click();
    } else if (t.closest('#btnOnlineModeAmericasm')) refresh();
  });
})();
