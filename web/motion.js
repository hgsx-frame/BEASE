/* Tipos de animación de la interfaz y de la ventana. Los estilos están en motion.css. */
(() => {
  'use strict';

  const ANIM_STYLES = ['default', 'fundido', 'deslizar', 'zoom', 'rebote', 'voltear', 'desenfoque', 'cascada'];
  const WIN_FX = ['default', 'fundido', 'zoom', 'persiana', 'deslizar', 'voltear', 'circulo', 'pixel'];
  const STORE = 'bease.motion';
  const CLOSE_MS = 520, OPEN_MS = 1400;
  const root = document.documentElement;
  const look = { anim_style: 'default', win_fx: 'default' };
  let closeTimer = 0, openTimer = 0, demoTimer = 0;

  const motionOff = () => root.classList.contains('no-motion') || root.classList.contains('anim-off')
    || !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  function apply(next) {
    if (!next) return;
    if (ANIM_STYLES.includes(next.anim_style)) look.anim_style = next.anim_style;
    if (WIN_FX.includes(next.win_fx)) look.win_fx = next.win_fx;
    root.setAttribute('data-anim-style', look.anim_style);
    root.setAttribute('data-win-fx', look.win_fx);
    try { localStorage.setItem(STORE, JSON.stringify(look)); } catch (_) { /* sin almacenamiento */ }
  }

  function replayAnim() {
    const targets = Array.from(document.querySelectorAll('.panel.active, .popover.show, .modal.show, .profile-dd-list:not([hidden])'));
    if (!targets.length) return;
    clearTimeout(demoTimer);
    targets.forEach(el => { el.classList.remove('bm-demo'); el.classList.add('bm-reset'); });
    void root.offsetWidth;   // sin reflujo el navegador no reinicia la animación
    targets.forEach(el => {
      el.classList.remove('bm-reset');
      if (el.classList.contains('popover')) el.classList.add('bm-demo');
    });
    demoTimer = setTimeout(() => targets.forEach(el => el.classList.remove('bm-demo')), 1500);
  }

  function replayWindow() {
    // un cierre real en curso no se toca
    if (root.classList.contains('fx-close') && !root.classList.contains('bm-preview')) return;
    clearTimeout(closeTimer);
    clearTimeout(openTimer);
    root.classList.remove('fx-open', 'fx-close');
    void root.offsetWidth;
    root.classList.add('bm-preview', 'bm-settled', 'fx-close');
    const host = window.pywebview && window.pywebview.api;   // la prueba funde tambien el fondo
    if (host && host.fade_close) host.fade_close(CLOSE_MS, look.win_fx === 'fundido' ? 0 : 0.3);
    closeTimer = setTimeout(() => {
      root.classList.remove('fx-close');
      root.classList.add('fx-open');
      if (host && host.fade_open) host.fade_open(260);
      openTimer = setTimeout(() => root.classList.remove('fx-open', 'bm-preview'), OPEN_MS);
    }, CLOSE_MS);
  }

  // Devuelve false si las animaciones están desactivadas y no hay nada que enseñar.
  function preview(kind) {
    if (motionOff()) return false;
    if (kind === 'win') replayWindow();
    else replayAnim();
    return true;
  }

  window.BeaseMotion = { apply, preview, styles: ANIM_STYLES.slice(), windowFx: WIN_FX.slice() };

  document.addEventListener('click', (ev) => {
    const b = ev.target && ev.target.closest && ev.target.closest('[data-motion-test]');
    if (!b || b.disabled) return;
    preview(b.getAttribute('data-motion-test'));
  });

  // Lo guardado cubre el arranque de Solid, que anima antes de que lleguen las preferencias.
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORE)); } catch (_) { /* valor ilegible */ }
  apply(saved);
  apply(window.__beaseLook);
})();
