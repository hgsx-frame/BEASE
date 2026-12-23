/* Bease · sonidos sintetizados con Web Audio (sin archivos).
   Expone solo window.SFX = { play, setEnabled, setVolume, setPack, unlock }. */
(() => {
  'use strict';

  const SILENCE = 0.0001;
  const LEAD = 0.006;   // s: margen para que el ataque no quede en el pasado
  const LATE_MS = 250;  // si el contexto tarda más en reanudarse, el sonido se descarta
  const TRIM = 0.9;     // techo de salida después del compresor

  let ctx = null, bus = null, master = null, noise = null;
  let enabled = true, volume = 0.7, pack = 'suave';
  const lastPlayed = new Map();

  const clock = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());
  const has = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

  // ------------------------------------------------------------ piezas básicas

  // ganancia con ataque lineal y caída exponencial, ya conectada al bus
  function envelope(t, peak, attack, decay) {
    const g = ctx.createGain();
    g.gain.setValueAtTime(SILENCE, t);
    g.gain.linearRampToValueAtTime(Math.max(SILENCE, peak), t + attack);
    g.gain.exponentialRampToValueAtTime(SILENCE, t + attack + decay);
    g.connect(bus);
    return g;
  }

  function oscillator(type, freq, t, end, out) {
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(freq, t);
    o.connect(out);
    o.start(t);
    o.stop(end);
    return o;
  }

  // suelta la rama del grafo cuando su fuente termina
  function release(source, node) {
    source.onended = () => { try { node.disconnect(); } catch (_) { /* noop */ } };
  }

  // ------------------------------------------------------------ instrumentos
  // voz(inicio, frecuencia en Hz, fuerza 0..1, duración relativa)

  // suave: toque redondo de seno, una octava abajo y con ataque mullido
  function suave(t, f, vel, len) {
    const base = f * 0.5;
    const decay = 0.085 * len;
    const g = envelope(t, 0.125 * vel, 0.01, decay);
    const o = oscillator('sine', base * 1.06, t, t + 0.01 + decay + 0.02, g);
    o.frequency.exponentialRampToValueAtTime(base, t + 0.03);
    release(o, g);
  }

  // teclas: chasquido de ruido filtrado (el interruptor) y un cuerpo muy corto (la carcasa)
  function teclas(t, f, vel, len) {
    const snap = 0.014 + 0.006 * len;
    const src = ctx.createBufferSource();
    src.buffer = noise;
    const band = ctx.createBiquadFilter();
    band.type = 'bandpass';
    band.frequency.setValueAtTime(1400 + f * 2.2, t);
    band.Q.setValueAtTime(1.6, t);
    const g = envelope(t, 0.34 * vel, 0.001, snap);
    src.connect(band);
    band.connect(g);
    src.start(t, Math.random() * 0.3);
    src.stop(t + snap + 0.01);
    release(src, g);

    const body = 0.024 + 0.012 * len;
    const bg = envelope(t, 0.07 * vel, 0.002, body);
    release(oscillator('triangle', f * 0.35, t, t + 0.002 + body + 0.02, bg), bg);
  }

  // gota: seno breve cuyo tono cae
  function gota(t, f, vel, len) {
    const decay = 0.05 + 0.035 * len;
    const g = envelope(t, 0.12 * vel, 0.003, decay);
    const o = oscillator('sine', f * 1.7, t, t + 0.003 + decay + 0.02, g);
    o.frequency.exponentialRampToValueAtTime(f * 0.7, t + 0.02 + 0.045 * Math.min(len, 1.5));
    release(o, g);
  }

  // cinta: dos sierras desafinadas bajo un paso bajo, con un leve vaivén de afinación
  function cinta(t, f, vel, len) {
    const base = f * 0.5;
    const attack = 0.014, decay = 0.13 * len;
    const end = t + attack + decay + 0.03;
    const g = envelope(t, 0.072 * vel, attack, decay);
    const low = ctx.createBiquadFilter();
    low.type = 'lowpass';
    low.Q.setValueAtTime(0.7, t);
    low.frequency.setValueAtTime(base * 5, t);
    low.frequency.exponentialRampToValueAtTime(base * 1.8, end);
    low.connect(g);
    const wow = ctx.createGain();
    wow.gain.setValueAtTime(12, t); // cents
    oscillator('sine', 5.5, t, end, wow);
    for (const cents of [-8, 8]) {
      const o = oscillator('sawtooth', base, t, end, low);
      o.detune.setValueAtTime(cents, t);
      wow.connect(o.detune);
      release(o, g);
    }
  }

  // piano: eléctrico por FM (la moduladora se apaga antes que la nota) con brillo de lengüeta
  function piano(t, f, vel, len) {
    const decay = Math.min(0.85, 0.24 * len);
    const end = t + 0.004 + decay + 0.03;
    const g = envelope(t, 0.1 * vel, 0.004, decay);
    const carrier = oscillator('sine', f, t, end, g);
    const depth = ctx.createGain();
    depth.gain.setValueAtTime(f * 1.4, t);
    depth.gain.exponentialRampToValueAtTime(f * 0.08, t + Math.min(decay, 0.18));
    depth.connect(carrier.frequency);
    oscillator('sine', f, t, end, depth);
    release(carrier, g);

    const tine = envelope(t, 0.016 * vel, 0.001, 0.035);
    release(oscillator('sine', f * 5, t, t + 0.06, tine), tine);
  }

  // pulso: golpe grave muy corto; el barrido inicial le da ataque en altavoces pequeños
  function pulso(t, f, vel, len) {
    const base = Math.max(65, Math.min(340, f / 4.5));
    const decay = 0.04 + 0.025 * len;
    const g = envelope(t, 0.22 * vel, 0.002, decay);
    const o = oscillator('sine', base * 2.6, t, t + 0.002 + decay + 0.02, g);
    o.frequency.exponentialRampToValueAtTime(base, t + 0.022);
    release(o, g);

    const edge = envelope(t, 0.04 * vel, 0.001, 0.012);
    release(oscillator('triangle', base * 6, t, t + 0.03, edge), edge);
  }

  const PACKS = { suave, teclas, gota, cinta, piano, pulso };

  // ------------------------------------------------------------ gestos
  const A3 = 220, C4 = 261.63, DS4 = 311.13, E4 = 329.63, G4 = 392, A4 = 440, C5 = 523.25,
    D5 = 587.33, E5 = 659.25, G5 = 783.99, A5 = 880, C6 = 1046.5, E6 = 1318.5, G6 = 1568;

  // notes: [Hz, inicio en s, fuerza, duración relativa]; gap: ms mínimos entre repeticiones
  const KINDS = {
    click: { gap: 45, notes: [[E5, 0, 0.9, 1]] },
    tick: { gap: 40, notes: [[C6, 0, 0.4, 0.5]] },
    winclick: { gap: 80, notes: [[A4, 0, 0.75, 0.9]] },
    select: { gap: 55, notes: [[A5, 0, 0.75, 0.9]] },
    tab: { gap: 80, notes: [[G4, 0, 0.7, 0.9], [D5, 0.045, 0.8, 1.1]] },
    toggle: { gap: 70, notes: [[D5, 0, 0.85, 0.8], [D5, 0.065, 0.55, 0.8]] },
    toggleOn: { gap: 70, notes: [[C5, 0, 0.8, 0.9], [G5, 0.065, 0.95, 1.2]] },
    toggleOff: { gap: 70, notes: [[G5, 0, 0.8, 0.9], [C5, 0.065, 0.8, 1.2]] },
    open: { gap: 100, notes: [[E4, 0, 0.65, 1], [A4, 0.04, 0.7, 1], [E5, 0.08, 0.75, 1.3]] },
    close: { gap: 100, notes: [[E5, 0, 0.7, 0.9], [A4, 0.05, 0.65, 1.1]] },
    save: { gap: 220, notes: [[C5, 0, 0.8, 1.2], [E5, 0.085, 0.8, 1.2], [G5, 0.17, 0.9, 2.2]] },
    sparkle: { gap: 220, notes: [[G5, 0, 0.55, 1], [C6, 0.055, 0.55, 1], [E6, 0.11, 0.55, 1], [G6, 0.165, 0.5, 1.8]] },
    error: { gap: 180, notes: [[DS4, 0, 1, 1.3], [A3, 0.12, 1, 2]] },
    launch: { gap: 700, notes: [[C4, 0, 0.6, 1.4], [G4, 0.085, 0.7, 1.4], [C5, 0.17, 0.75, 1.6], [E5, 0.255, 0.8, 1.8], [G5, 0.34, 0.85, 2.8]] },
    launchDone: { gap: 500, notes: [[G5, 0, 0.75, 1.4], [E5, 0.08, 0.55, 2.8], [C6, 0.08, 0.75, 2.8]] },
    stop: { gap: 350, notes: [[G5, 0, 0.75, 1.1], [E5, 0.085, 0.7, 1.2], [C5, 0.17, 0.65, 1.5], [G4, 0.255, 0.65, 2.4]] },
  };

  // ------------------------------------------------------------ motor
  function build() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    try {
      const c = new AC();
      const input = c.createGain();
      const comp = c.createDynamicsCompressor();
      comp.threshold.value = -12;
      comp.knee.value = 6;
      comp.ratio.value = 12;
      comp.attack.value = 0.003;
      comp.release.value = 0.12;
      const out = c.createGain();
      out.gain.value = volume * TRIM;
      input.connect(comp);
      comp.connect(out);
      out.connect(c.destination);
      const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * 0.5), c.sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
      ctx = c; bus = input; master = out; noise = buffer;
    } catch (_) { /* sin audio: play() no hace nada */ }
  }

  function resume() {
    try { return Promise.resolve(ctx.resume()).catch(() => {}); } catch (_) { return Promise.resolve(); }
  }

  function render(name) {
    const voice = PACKS[pack];
    const t0 = ctx.currentTime + LEAD;
    try {
      for (const [f, at, vel, len] of KINDS[name].notes) voice(t0 + at, f, vel, len);
    } catch (_) { /* un fallo de audio nunca debe romper la interfaz */ }
  }

  function unlock() {
    if (!ctx || ctx.state === 'closed') build();
    if (ctx && ctx.state !== 'running') resume();
  }

  function play(kind) {
    // pasar el ratón no suena en esta edición
    if (kind === 'hover' || !ctx || !enabled || volume <= 0) return;
    const name = has(KINDS, kind) ? kind : 'click';
    const at = clock();
    if (at - (lastPlayed.get(name) ?? -Infinity) < KINDS[name].gap) return;
    lastPlayed.set(name, at);
    if (ctx.state === 'running') { render(name); return; }
    // suspendido: si se programara ahora, todo lo acumulado sonaría de golpe al reanudar
    resume().then(() => {
      if (enabled && ctx.state === 'running' && clock() - at < LATE_MS) render(name);
    });
  }

  function setEnabled(value) {
    enabled = !!value;
  }

  function setVolume(value) {
    const v = Number(value);
    if (!Number.isFinite(v)) return;
    volume = Math.max(0, Math.min(1, v));
    if (!master) return;
    try { master.gain.setTargetAtTime(volume * TRIM, ctx.currentTime, 0.02); } catch (_) { /* noop */ }
  }

  function setPack(id) {
    pack = has(PACKS, id) ? id : 'suave';
  }

  // el navegador solo permite crear o reanudar audio dentro de un gesto del usuario
  const GESTURES = ['pointerdown', 'pointerup', 'keydown'];
  function onGesture() {
    unlock();
    if (ctx && ctx.state === 'running') {
      for (const type of GESTURES) document.removeEventListener(type, onGesture, true);
    }
  }
  if (typeof document !== 'undefined') {
    for (const type of GESTURES) document.addEventListener(type, onGesture, true);
  }

  // Genera el sonido de un gesto con el paquete actual, para el menu del juego.
  function renderCue(name, seconds) {
    const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    const c = new OAC(1, Math.ceil(44100 * seconds), 44100);
    const live = { ctx, bus, master, noise };
    try {
      const input = c.createGain();
      const comp = c.createDynamicsCompressor();
      comp.threshold.value = -12; comp.knee.value = 6; comp.ratio.value = 12; comp.attack.value = 0.003; comp.release.value = 0.12;
      const out = c.createGain();
      out.gain.value = TRIM;
      input.connect(comp); comp.connect(out); out.connect(c.destination);
      const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * 0.5), c.sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
      ctx = c; bus = input; noise = buffer;
      for (const [f, at, vel, len] of KINDS[name].notes) PACKS[pack](LEAD + at, f, vel, len);
    } finally {
      ({ ctx, bus, master, noise } = live);
    }
    return c.startRendering();
  }

  window.SFX = { play, setEnabled, setVolume, setPack, unlock, renderCue };
})();
