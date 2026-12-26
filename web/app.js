/* Bease · interfaz v0.2.0. Un solo script para Snow Edition (index.html) y Solid Edition (solid.html) */
(() => {
  'use strict';

  // Solid Edition: menú lateral, sin intro, nieve ni efectos.
  const SOLID = document.documentElement.dataset.ui === 'solid';
  const PAGE_DESIGN = SOLID ? 'solid' : 'snow';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const wait = (ms) => new Promise(res => setTimeout(res, ms));

  // ------------------------------------------------------------------ etiquetas
  const QUALITY_LABELS = { low: 'Bajo', medium: 'Medio', high: 'Alto', ultra: 'Ultra' };
  const DLSS_LABELS = {
    'default': 'Automático', native: 'Nativo (DLAA)', 'ultra quality': 'Ultra calidad', quality: 'Calidad',
    balanced: 'Equilibrado', performance: 'Rendimiento', 'ultra performance': 'Ultra rendimiento',
  };
  const FG_LABELS = { off: 'Desactivado', '2x': '2x', '3x': '3x', '4x': '4x' };
  const TEX_LABELS = { full: 'Completo', '1 level down': '1 nivel menos', '2 levels down': '2 niveles menos' };
  const SHARP_LABELS = { off: 'Desactivado' };
  const REFLEX_LABELS = { off: 'Desactivado', on: 'On', boost: 'Boost' };
  const EXTRA_LABELS = {
    borderless: 'Sin bordes (pantalla completa)', windowed: 'Ventana', auto: 'Automático', always: 'Siempre',
    linear: 'Lineal', quadratic: 'Cuadrática', dlss: 'DLSS', fsr: 'FSR', xess: 'XeSS', rcas: 'RCAS', cas: 'CAS',
    performance: 'Rendimiento', balanced: 'Equilibrado', quality: 'Calidad',
  };
  const QUALITY_KEYS = new Set(['global_illumination_quality', 'reflection_quality', 'mirror_quality', 'volumetrics_quality',
    'volumetrics_lighting_quality', 'water_quality', 'water_lighting_quality', 'water_simulation_quality',
    'water_surface_wave_sim_quality', 'water_tessellation_quality', 'directional_shadow_quality', 'lighting_quality',
    'local_shadow_quality', 'particle_quality', 'subsurface_scatter_quality', 'texture_quality', 'bvh_quality',
    'decal_quality', 'deepsurface_quality', 'fur_display_quality', 'hair_simulation_quality', 'texture_streaming_quality',
    'pom_quality', 'shadow_alpha_shadow_quality', 'tree_quality', 'imposter_quality', 'timecycle_quality']);

  function labelFor(key, value) {
    const map = {
      upscaler_mode: DLSS_LABELS, frame_generation: FG_LABELS, texture_detail: TEX_LABELS,
      upscaler_sharpening: SHARP_LABELS, reflex: REFLEX_LABELS,
    }[key];
    if (map && map[value] !== undefined) return map[value];
    if (value === 'on') return 'Activado';
    if (value === 'off') return 'Desactivado';
    if (QUALITY_KEYS.has(key) && QUALITY_LABELS[value]) return QUALITY_LABELS[value];
    if (EXTRA_LABELS[value] !== undefined && !(key === 'display_mode' && value === 'windowed')) return EXTRA_LABELS[value];
    return value ?? '—';
  }
  // etiqueta de una opción concreta de un desplegable
  function choiceLabel(key, value) {
    if (key === 'display_mode') return value === 'borderless' ? 'Sin bordes (pantalla completa)' : 'Ventana';
    if (key === 'resolution') return value;
    if (key === 'upscaler') return value === 'off' ? 'Desactivado (nativo)' : ({ dlss: 'DLSS', fsr: 'FSR', xess: 'XeSS' }[value] || value);
    if (key === 'frame_generator') return ({ dlss: 'DLSS', fsr: 'FSR' }[value] || value);
    return labelFor(key, value);
  }

  const ICONS = {
    image: '<svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><circle cx="9" cy="10" r="1.6"/><path d="m4.5 17 4.7-4.3 3.3 3 2.8-2.4 4.2 3.7"/></svg>',
    light: '<svg viewBox="0 0 24 24"><path d="M12 3v2.4M5.2 6.2l1.7 1.7M18.8 6.2l-1.7 1.7M3 13h2.4M18.6 13H21"/><circle cx="12" cy="13" r="4.2"/><path d="M9.5 20h5"/></svg>',
    speed: '<svg viewBox="0 0 24 24"><path d="M4.5 17a8.5 8.5 0 1 1 15 0"/><path d="m12 13 4-3.5"/><circle cx="12" cy="13" r="1.4"/></svg>',
    sliders: '<svg viewBox="0 0 24 24"><path d="M4 7h8M16 7h4M4 12h3M11 12h9M4 17h7M15 17h5"/><circle cx="14" cy="7" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="13" cy="17" r="2"/></svg>',
    flask: '<svg viewBox="0 0 24 24"><path d="M9 3h6M10 3v6l-4.6 8.2A2 2 0 0 0 7.1 20h9.8a2 2 0 0 0 1.7-2.8L14 9V3"/><path d="M8.5 15h7"/></svg>',
  };

  const SCHEMA = [
    {
      title: 'Imagen y escalado', icon: 'image',
      items: [
        { key: 'upscaler', label: 'FSR 4', hint: 'Reescalador de AMD. Usa FSR 4 si tu Radeon y su driver lo admiten; si no, FSR 3.1.', type: 'dropdown', amdOnly: true,
          options: [{ value: 'fsr', label: 'FSR 4' }, { value: 'xess', label: 'XeSS' }, { value: 'off', label: 'Desactivado (nativo)' }] },
        { key: 'upscaler_mode', label: 'Escalado (DLSS)', hint: 'Resolución interna antes de reescalar a 1920x1080. Equilibrado = 1120x624.', type: 'dropdown' },
        { key: 'frame_generation', label: 'Generación de fotogramas', hint: 'Fotogramas intermedios (no suben los fps base, sí los presentados).', type: 'dropdown' },
        { key: 'upscaler_sharpening', label: 'Nitidez (RCAS)', hint: 'Filtro de nitidez posterior al escalado.', type: 'dropdown' },
        { key: 'texture_detail', label: 'Detalle de texturas', hint: 'Baja niveles de mip para liberar VRAM; clave en tarjetas de 8 GB.', type: 'dropdown' },
      ],
    },
    {
      title: 'Luz, reflejos y agua', icon: 'light',
      items: [
        { key: 'global_illumination_quality', label: 'Iluminación global (GI)', hint: 'En Ultra los reflejos se trazan a resolución completa del render.', type: 'dropdown' },
        { key: 'reflection_quality', label: 'Calidad de reflejos', hint: 'Reflejos de coches, cristales y superficies.', type: 'dropdown' },
        { key: 'volumetrics_quality', label: 'Volumétricos', hint: 'Niebla, lluvia y haces de luz.', type: 'dropdown' },
        { key: 'volumetrics_lighting_quality', label: 'Luz volumétrica', hint: 'Calidad de la iluminación de niebla y faros.', type: 'dropdown' },
        { key: 'volumetrics_raymarch_resolution_unclamped', label: 'Raymarch a resolución completa', hint: 'Volumétricos sin recorte de resolución; más definición y más coste.', type: 'toggle' },
        { key: 'ray_reconstruction', label: 'Ray Reconstruction', hint: 'Desruidado DLSS de reflejos/sombras RT. No mejora reflejos de baja resolución.', type: 'toggle' },
        { key: 'water_quality', label: 'Calidad del agua', hint: 'Superficie y simulación del agua.', type: 'dropdown' },
        { key: 'water_reflection_ssr', label: 'Reflejos SSR en agua', hint: 'Reflejos por trazado de pantalla sobre el agua.', type: 'toggle' },
      ],
    },
    {
      title: 'Respuesta y rendimiento', icon: 'speed',
      items: [
        { key: 'reflex', label: 'NVIDIA Reflex', hint: 'Reduce la latencia; Boost mantiene el reloj alto.', type: 'dropdown' },
        { key: 'frame_warp', label: 'Reflex 2 · Frame Warp', hint: 'Corrige la vista según tu cámara antes de presentar.', type: 'toggle' },
        { key: 'motion_blur', label: 'Motion blur', hint: 'Desenfoque de movimiento del motor.', type: 'toggle' },
        { key: 'rain_fix', label: 'Rain Fix', hint: 'Arreglo oficial de lluvia de VODKA.', type: 'toggle' },
        { key: '__stream_budget', label: 'Stream budget (Series X)', hint: 'Presupuesto de streaming en el lanzador de Series X; menor = menos VRAM.', type: 'number' },
      ],
    },
  ];

  const DEFAULT_PREFS = {
    christmas: true, sounds: true, volume: 0.7, snow: true, theme: 'light-blue', ui_size: 'normal', ui_resize: false, lang: 'es',
    ui_design: 'snow', menu_sync: true, font_pack: SOLID ? 'clara' : 'turbo', sound_pack: SOLID ? 'suave' : 'snow',
    overlay_style: 'classic', overlay_theme: 'auto', overlay_lang: 'auto',
    overlay_scale: 100, overlay_position: 'center', overlay_logo: true, overlay_radius: 18, overlay_shadow: true,
    accent: '', btn_shape: 'default', btn_style: 'default', anim: 'full', anim_style: 'default', win_fx: 'default',
    wallpaper: 'default',   // una preferencia que no esté aquí se pierde al volver a leerlas del servidor
    wall_c1: '', wall_c2: '', wall_c3: '', wall_bg: '', wall_mouse: 'attract', wall_click: 'ripple', wall_speed: 'normal', wall_amount: 'normal',
  };
  const THEME_KEYS = ['light-blue', 'light-pink', 'light-green', 'dark-blue', 'dark-pink', 'dark-green'];
  const THEME_ALIASES = {
    light: 'light-blue', dark: 'dark-blue', bubblegum: 'light-pink', lime: 'light-green',
    bease: 'light-blue', 'bease-light': 'light-blue', 'bease-dark': 'dark-blue',
  };
  const THEME_LABELS = {
    'light-blue': 'Claro · Azul', 'light-pink': 'Claro · Rosa', 'light-green': 'Claro · Verde',
    'dark-blue': 'Oscuro · Azul', 'dark-pink': 'Oscuro · Rosa', 'dark-green': 'Oscuro · Verde',
  };
  function normalizeTheme(v) {
    if (THEME_KEYS.indexOf(v) >= 0) return v;
    if (typeof v === 'string' && Object.prototype.hasOwnProperty.call(THEME_ALIASES, v)) return THEME_ALIASES[v];
    return 'light-blue';
  }
  function normalizeOvTheme(v) {
    if (v === 'auto') return 'auto';
    if (THEME_KEYS.indexOf(v) >= 0) return v;
    if (typeof v === 'string' && Object.prototype.hasOwnProperty.call(THEME_ALIASES, v)) return THEME_ALIASES[v];
    return 'auto';
  }
  function themeAccent(v) {
    const m = /-(blue|pink|green)$/.exec(normalizeTheme(v));
    return m ? m[1] : 'blue';
  }
  function applyThemeLogos() {
    paintLogos(logoSrc());
    syncWindowIcon();
  }
  // con color propio el servidor tiñe el icono; sin él, el del tema
  function logoSrc() {
    const own = /^#[0-9a-f]{6}$/.test(prefs.accent || '') ? prefs.accent.slice(1) : '';
    if (own) return 'assets/icon.png?f=' + (SOLID ? 'anvil' : 'bease') + '&c=' + own;
    return (SOLID ? 'assets/anvil-' : 'assets/bease-') + themeAccent(prefs.theme) + '.png';
  }
  function paintLogos(src) {
    for (const img of $$('img.brand-logo, img.tb-logo, img.intro-logo')) {
      if (img.getAttribute('src') !== src) img.setAttribute('src', src);
    }
    const icon = $('link[rel="icon"]');
    if (icon && icon.getAttribute('href') !== src) icon.setAttribute('href', src);
  }
  let logoTimer = 0;
  const BOOT_PREFS_KEY = SOLID ? 'bease.nuevo.boot' : 'bease.bootPrefs.v1';
  const BOOT_PREF_FIELDS = ['ui_size', 'ui_resize', 'theme', 'font_pack', 'lang', 'sound_pack', 'volume', 'accent', 'btn_shape', 'btn_style', 'anim', 'anim_style', 'win_fx', 'wallpaper',
    'wall_c1', 'wall_c2', 'wall_c3', 'wall_bg', 'wall_mouse', 'wall_click', 'wall_speed', 'wall_amount'].concat(SOLID ? [] : ['christmas', 'snow']);
  function readBootPrefs() {
    try {
      const raw = localStorage.getItem(BOOT_PREFS_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null;
      return normalizeLoadedPrefs(parsed);
    } catch (_) { return null; }
  }
  function saveBootPrefs() {
    try {
      const out = {};
      for (const k of BOOT_PREF_FIELDS) out[k] = prefs[k];
      out.theme = normalizeTheme(prefs.theme);
      out.lang = prefs.lang === 'en' ? 'en' : 'es';
      localStorage.setItem(BOOT_PREFS_KEY, JSON.stringify(out));
    } catch (_) { /* noop */ }
  }
  function normalizeLoadedPrefs(raw) {
    const src = (raw && typeof raw === 'object') ? raw : {};
    const out = { ...DEFAULT_PREFS };
    for (const k of Object.keys(DEFAULT_PREFS)) {
      if (Object.prototype.hasOwnProperty.call(src, k)) out[k] = src[k];
    }
    out.theme = normalizeTheme(src.theme);
    out.overlay_theme = normalizeOvTheme(src.overlay_theme);
    if (src.ui_design !== 'snow' && src.ui_design !== 'solid') out.ui_design = PAGE_DESIGN;
    if (SOLID) {
      // El servidor manda font_pack_solid/sound_pack_solid; la copia de arranque ya trae los de Solid en font_pack/sound_pack.
      const pick = (labels, ...values) => values.find(v => Object.prototype.hasOwnProperty.call(labels, v));
      out.font_pack = pick(FONT_LABELS, src.font_pack_solid, src.font_pack, DEFAULT_PREFS.font_pack);
      out.sound_pack = pick(SOUND_LABELS, src.sound_pack_solid, src.sound_pack, DEFAULT_PREFS.sound_pack);
    }
    return out;
  }
  // En memoria las dos ediciones usan font_pack/sound_pack; Solid los guarda en el servidor con el sufijo _solid.
  const SERVER_PREF_KEYS = SOLID ? { font_pack: 'font_pack_solid', sound_pack: 'sound_pack_solid' } : {};
  function toServerPrefs(changes) {
    return Object.fromEntries(Object.entries(changes).map(([k, v]) => [SERVER_PREF_KEYS[k] || k, v]));
  }
  const FONT_LABELS = SOLID
    ? { clara: 'Clara', firme: 'Firme', humana: 'Humana', libro: 'Libro', codigo: 'Código', fina: 'Fina' }
    : { turbo: 'Turbo', elegante: 'Elegante', moderna: 'Moderna', terminal: 'Terminal', ligera: 'Ligera' };
  const SOUND_LABELS = { suave: 'Suave', pulso: 'Pulso', snow: 'Nieve', wood: 'Marimba', bubble: 'Burbujas', retro: 'Retro 8-bit' };

  // ------------------------------------------------------------------ estado global
  let LANG = 'es';
  window.LANG = LANG;
  function t(text) {
    if (text === null || text === undefined) return '';
    const src = String(text);
    try {
      if (window.BeaseI18n && typeof window.BeaseI18n.translate === 'function') {
        return window.BeaseI18n.translate(src, LANG);
      }
    } catch (_) { /* noop */ }
    return src;
  }
  let state = null;
  let catalog = [];
  let catalogAllowed = {};
  let prefs = { ...DEFAULT_PREFS, ui_design: PAGE_DESIGN };
  let draft = {};
  let draftStream = null;
  let profile = 'x';
  let activeTab = 'home';
  let backups = [];
  let backupsLoaded = false;
  let updatesData = null;
  let updateCheck = null;
  let modalAction = null;
  let settingsBuilt = false;
  let f10Built = false;
  let f10Filter = 'all';
  let f10Query = '';
  let rawLoaded = false;
  let rawDirty = false;
  let rawStale = false;
  let toastTimer = 0;
  let introTimer = 0;
  let introFinished = false;
  let launching = false;
  let volumeTimer = 0;
  // v0.3.7: hardware, presets, partidas, mods, VODKA incluido y asistente
  let cfgInfo = null;
  let hwReport = null;
  let hwLoading = false;
  let presetsList = [];
  let presetsLoaded = false;
  // v0.3.7: configuraciones personalizadas de settings.ini
  let customConfigs = [];
  let customConfigsLoaded = false;
  let customConfigsError = false;
  let customActive = { id: '', modified: false };
  let customConfigMode = 'create';
  let customConfigEditingId = null;
  let customConfigSubmitting = false;
  let savesState = null;
  let savesLoaded = false;
  let modsState = null;
  let modsLoaded = false;
  let vodkaStatus = null;
  let wizard = { open: false, step: 0, first: false, theme: 'light-blue', font: SOLID ? 'clara' : 'snow', sound: SOLID ? 'suave' : 'snow', preset: null, origGta: '', origVodka: '', origSaves: '', savesTouched: false, packUltimate: false, packVice: false, packsTouched: false, hw: null };
  let wizInited = false;

  // ------------------------------------------------------------------ launcher generico (VODKA, Tequila, LARP, GUI/custom)
  function normalizeLauncher(src) {
    const root = (src && typeof src === 'object') ? src : {};
    let l = (root.launcher && typeof root.launcher === 'object') ? root.launcher : null;
    if (!l) {
      const found = !!root.vodka_found;
      l = {
        found,
        dir: root.launcher_dir || root.vodka_dir || '',
        exe: found ? 'vodka.exe' : '',
        kind: found ? 'vodka' : '',
        name: found ? 'VODKA' : '—',
        version: root.vodka_version || '',
        mode: 'cli', cli_family: true,
        launchers: root.launchers || {},
      };
    }
    const found = l.found !== undefined ? !!l.found : !!(l.dir || l.exe || l.name);
    let name = l.name;
    if (!name || (!found && (name === '-' || name === '—')) || name === '-' || name === '—') {
      if (!found) name = '—';
      else if (l.kind === 'tequila') name = 'Tequila';
      else if (l.kind === 'larp') name = 'LARP';
      else if (l.kind === 'bogdy') name = 'VIctory Bogdy';
      else if (l.kind === 'vodka') name = 'VODKA';
      else name = 'Launcher';
    }
    return {
      found,
      dir: l.dir || '',
      exe: l.exe || '',
      exe_path: l.exe_path || '',
      kind: l.kind || '',
      name,
      version: l.version || '',
      mode: l.mode || '',
      cli_family: l.cli_family !== false,
      supports: l.supports || {},
      launchers: l.launchers || root.launchers || {},
      configuredKind: root.launcher_kind || '',
      configuredExe: root.launcher_exe || '',
    };
  }
  function launcherDisplayName(l) {
    if (l && l.found && l.name && l.name !== '—' && l.name !== '-') return l.name;
    return 'Launcher';
  }
  function launcherLabelFrom(l) {
    const nm = launcherDisplayName(l);
    return (l && l.version) ? nm + ' ' + l.version : nm;
  }
  function launcherFromState() {
    if (state) return normalizeLauncher(state);
    if (cfgInfo) return normalizeLauncher(cfgInfo);
    return null;
  }
  function launcherLabel() {
    const l = launcherFromState();
    return l ? launcherLabelFrom(l) : 'Launcher —';
  }
  function launcherName() {
    const l = state ? normalizeLauncher(state) : null;
    if (l && l.found && l.name && l.name !== '—') return l.name;
    return 'VODKA';
  }
  function launchNameUpper() { return String(launcherName()).toUpperCase(); }
  function launcherVersionFromState() {
    if (!state) return '';
    const l = normalizeLauncher(state);
    return l.version || state.vodka_version || '';
  }
  function applyLauncherVersionUI() {
    const l = state ? normalizeLauncher(state) : null;
    const label = l ? launcherLabelFrom(l) : 'Launcher —';
    const ver = l ? (l.version || state.vodka_version || '') : '';
    const tb = $('#tbVer') || $('.tb-ver');
    if (tb) {
      const v = (state && state.version) ? state.version : '0.7';
      const s = 'v' + v + ' · ' + label;
      if (tb.textContent !== s) tb.textContent = s;
    }
    const fv = $('#footVodka');
    if (fv && fv.textContent !== label) fv.textContent = label;
    // con un launcher propio se esconde lo que solo entiende VODKA (ver layout.css)
    document.documentElement.classList.toggle('own-launcher', !!(state && state.launcher && state.launcher.own));
    const sub = $('#btnLaunch .btn-labels small');
    if (sub && !launching) {
      const s = SOLID ? label : label + ' · clima dinámico';
      if (sub.textContent !== s) sub.textContent = s;
    }
  }
  function launcherKindForUi(info, l) {
    const raw = String((info && info.launcher_kind) || (l && l.found ? l.kind : '') || 'auto').toLowerCase();
    if (raw === 'vodka' || raw === 'tequila' || raw === 'bogdy') return raw;
    if (!raw || raw === 'auto') return 'auto';
    return 'custom';
  }

  // ------------------------------------------------------------------ utilidades
  async function api(path, method = 'GET', body) {
    try {
      const opts = { method, headers: {} };
      if (body !== undefined) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
      const res = await fetch(path, opts);
      return await res.json();
    } catch (err) {
      return { ok: false, error: t('Sin conexión con Bease: ') + err };
    }
  }

  let sfxCount = 0;
  function sfx(kind) { if (kind !== 'hover') sfxCount++; try { if (window.SFX) window.SFX.play(kind); } catch (_) { /* noop */ } }

  function toast(msg, kind = '') {
    const el = $('#toast');
    if (!el) return;
    el.textContent = t(msg);
    el.classList.remove('bad', 'good');
    if (kind === 'bad') el.classList.add('bad');
    else if (kind === 'good') el.classList.add('good');
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 3400);
  }

  function parseVersion(v) {
    const parts = String(v == null ? '' : v).match(/\d+/g) || [];
    return parts.slice(0, 4).map(n => parseInt(n, 10));
  }
  function versionAtLeast(a, b) {
    const pa = parseVersion(a), pb = parseVersion(b);
    const len = Math.max(pa.length, pb.length);
    for (let i = 0; i < len; i++) {
      const x = pa[i] || 0, y = pb[i] || 0;
      if (x !== y) return x > y;
    }
    return true;
  }
  function fmt(n, digits = 1) {
    if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
    return Number(n).toFixed(digits);
  }
  function fmtInt(n) {
    if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
    return Math.round(Number(n)).toLocaleString(LANG === 'en' ? 'en-US' : 'es-ES');
  }
  function setVal(target, text) {
    const el = typeof target === 'string' ? $(target) : target;
    if (!el) return;
    const s = String(text);
    if (el.textContent !== s) {
      el.textContent = s;
      if (SOLID) return;
      el.classList.remove('bump');
      void el.offsetWidth;
      el.classList.add('bump');
      setTimeout(() => el.classList.remove('bump'), 560);
    }
  }
  function escapeHtml(s) {
    return String(s ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  }
  function showToast(msg, kind) { toast(msg, kind); }

  // ------------------------------------------------------------------ desplegable personalizado
  const dropdowns = new Map();
  const DD_CHEV = '<svg viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>';
  const DD_CHECK = '<svg class="dd-check" viewBox="0 0 24 24"><path d="m5 12.5 4.4 4.4L19 7.3"/></svg>';
  let openDD = null; // { inst, items, active }

  function registerDropdown(inst) {
    if (!dropdowns.has(inst.key)) dropdowns.set(inst.key, []);
    dropdowns.get(inst.key).push(inst);
  }

  function createDropdown(key, customOptions) {
    const el = document.createElement('div');
    el.className = 'dropdown';
    el.tabIndex = 0;
    el.setAttribute('role', 'combobox');
    el.setAttribute('aria-haspopup', 'listbox');
    el.setAttribute('aria-expanded', 'false');
    el.dataset.key = key;
    el.innerHTML = '<span class="dd-value"></span><span class="dd-chev">' + DD_CHEV + '</span>';
    const valueEl = el.querySelector('.dd-value');
    const allowed = customOptions ? null : ((state && state.allowed && state.allowed[key]) || catalogAllowed[key] || []);
    const inst = {
      el, key,
      options: customOptions ? customOptions.slice() : allowed.map(v => ({ value: v, label: choiceLabel(key, v) })),
      value: undefined,
      onChange: null,
      setValue(v) {
        inst.value = v;
        const found = inst.options.find(o => o.value === v);
        valueEl.textContent = found ? found.label : 'Sin definir';
        el.classList.toggle('empty', !found);
      },
      setDisabled(d) {
        el.classList.toggle('disabled', d);
        el.tabIndex = d ? -1 : 0;
        el.setAttribute('aria-disabled', d ? 'true' : 'false');
        if (d && openDD && openDD.inst === inst) closeDropdown(true);
      },
    };
    el.addEventListener('pointerdown', (ev) => {
      if (el.classList.contains('disabled')) return;
      ev.preventDefault();
      ev.stopPropagation();
      if (openDD && openDD.inst === inst) { closeDropdown(); return; }
      openDropdown(inst);
    });
    el.addEventListener('keydown', (ev) => {
      if (el.classList.contains('disabled')) return;
      if (ev.key === 'Enter' || ev.key === ' ' || ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        ev.preventDefault();
        ev.stopPropagation();
        if (openDD && openDD.inst === inst) return;
        openDropdown(inst);
        if (ev.key === 'ArrowUp' && openDD) setDDActive(openDD.items.length - 1, true, true);
      }
    });
    registerDropdown(inst);
    return inst;
  }

  function setDDActive(idx, scroll, quiet = false) {
    if (!openDD) return;
    const n = openDD.items.length;
    if (!n) return;
    idx = ((idx % n) + n) % n;
    openDD.active = idx;
    openDD.items.forEach((it, i) => it.classList.toggle('active', i === idx));
    const it = openDD.items[idx];
    if (scroll && it) { try { it.scrollIntoView({ block: 'nearest' }); } catch (_) { /* noop */ } }
    if (!quiet) sfx('hover');
  }

  function openDropdown(inst) {
    const menu = $('#ddMenu');
    if (!menu) return;
    closeDropdown(true);
    menu.innerHTML = '';
    inst.options.forEach((o, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dd-opt';
      btn.tabIndex = -1;
      btn.setAttribute('role', 'option');
      btn.dataset.value = o.value;
      const lab = document.createElement('span');
      lab.className = 'dd-opt-label';
      lab.textContent = o.label;
      btn.appendChild(lab);
      btn.insertAdjacentHTML('beforeend', DD_CHECK);
      if (o.value === inst.value) { btn.classList.add('selected'); btn.setAttribute('aria-selected', 'true'); }
      btn.addEventListener('pointerenter', () => { if (openDD) setDDActive(idx, false); });
      btn.addEventListener('pointerdown', (ev) => { ev.preventDefault(); ev.stopPropagation(); });
      btn.addEventListener('click', (ev) => { ev.preventDefault(); ev.stopPropagation(); chooseDD(idx); });
      menu.appendChild(btn);
    });
    const selIdx = Math.max(0, inst.options.findIndex(o => o.value === inst.value));
    // medir y colocar (fixed) sin recortes
    const r = inst.el.getBoundingClientRect();
    const gap = 7;
    const maxW = Math.min(440, Math.max(180, window.innerWidth - 16));
    menu.style.display = 'block';
    menu.style.visibility = 'hidden';
    menu.style.left = '0px';
    menu.style.top = '0px';
    menu.style.bottom = 'auto';
    menu.style.minWidth = Math.min(r.width, maxW) + 'px';
    menu.style.width = 'max-content';
    menu.style.maxWidth = maxW + 'px';
    menu.style.maxHeight = 'none';
    menu.classList.remove('open', 'up');
    const natural = Math.min(maxW, Math.max(menu.offsetWidth, 180));
    menu.style.width = natural + 'px';
    const below = window.innerHeight - r.bottom - gap - 10;
    const above = r.top - gap - 10;
    const placeUp = below < 210 && above > below;
    const maxH = Math.max(120, Math.min(370, placeUp ? above : below));
    menu.style.maxHeight = maxH + 'px';
    const left = Math.max(8, Math.min(window.innerWidth - natural - 8, r.left));
    menu.style.left = left + 'px';
    if (placeUp) {
      menu.classList.add('up');
      menu.style.top = 'auto';
      menu.style.bottom = (window.innerHeight - r.top + gap) + 'px';
    } else {
      menu.style.bottom = 'auto';
      menu.style.top = (r.bottom + gap) + 'px';
    }
    menu.style.visibility = '';
    menu.style.display = '';
    void menu.offsetWidth;
    menu.classList.add('open');
    menu.setAttribute('aria-hidden', 'false');
    inst.el.classList.add('open');
    inst.el.setAttribute('aria-expanded', 'true');
    openDD = { inst, items: Array.from(menu.children), active: selIdx };
    setDDActive(selIdx, true, true);
    sfx('open');
  }

  function closeDropdown(silent = false) {
    if (!openDD) return;
    const inst = openDD.inst;
    openDD = null;
    const menu = $('#ddMenu');
    if (menu) {
      menu.classList.remove('open', 'up');
      menu.setAttribute('aria-hidden', 'true');
    }
    inst.el.classList.remove('open');
    inst.el.setAttribute('aria-expanded', 'false');
    if (!silent) sfx('close');
  }

  function chooseDD(idx) {
    if (!openDD) return;
    const { inst, items } = openDD;
    const val = items[idx] ? items[idx].dataset.value : undefined;
    closeDropdown(true);
    try { inst.el.focus({ preventScroll: true }); } catch (_) { /* noop */ }
    if (val === undefined) return;
    if (inst.onChange) {
      if (inst.value === val) { sfx('tick'); return; }
      inst.setValue(val);
      inst.onChange(val);
      sfx('select');
      return;
    }
    if ((draft[inst.key] ?? '') === val) { sfx('tick'); return; }
    draft[inst.key] = val;
    syncDropdownKey(inst.key);
    sfx('select');
    updateDirtyUI();
  }

  function syncDropdownKey(key) {
    const list = dropdowns.get(key);
    if (!list) return;
    for (const inst of list) inst.setValue(draft[key]);
  }

  // ------------------------------------------------------------------ ajustes (borrador común)
  function isDirty() {
    if (!state) return false;
    for (const key of Object.keys(state.allowed || {})) {
      if ((draft[key] ?? '') !== (state.settings[key] ?? '')) return true;
    }
    return draftStream !== (state.stream_budget ?? 2600);
  }

  function diffChanges() {
    const changes = {};
    if (!state) return changes;
    for (const key of Object.keys(state.allowed || {})) {
      if ((draft[key] ?? '') !== (state.settings[key] ?? '')) changes[key] = draft[key];
    }
    return changes;
  }

  function updateDirtyUI() {
    if (!state) return;
    const running = !!state.game_running;
    const dirty = isDirty() && !running;
    for (const id of ['#btnSave', '#btnDiscard', '#btnSaveF10', '#btnDiscardF10']) {
      const b = $(id);
      if (b) b.disabled = !dirty;
    }
    const n1 = $('#dirtyNote'), n2 = $('#dirtyNoteF10');
    if (n1) n1.classList.toggle('show', dirty);
    if (n2) n2.classList.toggle('show', dirty);
    $$('.setting-row[data-key]').forEach(row => {
      const key = row.dataset.key;
      if (key === '__stream_budget') return;
      row.classList.toggle('modified', (draft[key] ?? '') !== (state.settings[key] ?? ''));
    });
    if (f10Built && activeTab === 'freedom') applyF10Filter();
    else if (f10Built) updateF10CountOnly();
  }

  function updateF10CountOnly() {
    if (!state) return;
    let changed = 0;
    for (const s of catalog) if ((draft[s.key] ?? '') !== (state.settings[s.key] ?? '')) changed++;
    const badge = $('#f10ChangedBadge');
    if (badge) { badge.textContent = changed ? String(changed) : ''; badge.classList.toggle('show', changed > 0); }
  }

  // Llega un estado nuevo. Si settings.ini cambió fuera de Bease (F10 jugando, por ejemplo), la pantalla
  // lo recoge; solo se conserva como «sin guardar» lo que se tocó aquí.
  function adoptState(next) {
    const prev = state;
    state = next;
    if (!prev || !next) return;
    const before = prev.settings || {};
    const merged = { ...(next.settings || {}) };
    for (const key of Object.keys(prev.allowed || {})) {
      if ((draft[key] ?? '') !== (before[key] ?? '')) merged[key] = draft[key];
    }
    draft = merged;
    if (draftStream === (prev.stream_budget ?? 2600)) draftStream = next.stream_budget ?? 2600;
  }

  function syncSettingsUI(force = false) {
    if (!state) return;
    const running = !!state.game_running;
    if (force) {
      draft = { ...(state.settings || {}) };
      draftStream = state.stream_budget ?? 2600;
    }
    for (const [, list] of dropdowns) for (const inst of list) if (!inst.onChange) inst.setValue(draft[inst.key]);
    $$('#settingsGroups input[type="checkbox"][data-key]').forEach(chk => { chk.checked = draft[chk.dataset.key] === 'on'; });
    const inp = $('#streamBudgetInput');
    if (inp && document.activeElement !== inp) inp.value = draftStream;
    $$('.chip-btn[data-budget]').forEach(c => c.classList.toggle('active', parseInt(c.dataset.budget, 10) === draftStream));
    for (const [, list] of dropdowns) for (const inst of list) inst.setDisabled(running);
    $$('#settingsGroups input[type="checkbox"][data-key], #streamBudgetInput, .chip-btn[data-budget]').forEach(el => { el.disabled = running; });
    for (const id of ['#settingsBanner', '#f10Banner']) {
      const b = $(id);
      if (b) b.classList.toggle('hidden', !running);
    }
    const rawEditor = $('#rawEditor'), btnSaveRaw = $('#btnSaveRaw'), btnReloadRaw = $('#btnReloadRaw');
    if (rawEditor) rawEditor.disabled = running;
    if (btnSaveRaw) btnSaveRaw.disabled = running || !rawLoaded || !rawDirty;
    if (btnReloadRaw) btnReloadRaw.disabled = running;
    if (running) closeDropdown(true);
    updateDirtyUI();
  }

  // ------------------------------------------------------------------ construir Ajustes
  function buildSettings() {
    const host = $('#settingsGroups');
    if (!host || settingsBuilt) return;
    host.innerHTML = '';
    for (const group of SCHEMA) {
      const wrap = document.createElement('div');
      wrap.className = 'settings-group';
      const title = document.createElement('div');
      title.className = 'group-title';
      title.innerHTML = (ICONS[group.icon] || '') + '<span>' + escapeHtml(group.title) + '</span>';
      const card = document.createElement('div');
      card.className = 'group-card glass';

      for (const item of group.items) {
        const row = document.createElement('div');
        row.className = 'setting-row';
        row.dataset.key = item.key;
        if (item.amdOnly) { row.dataset.amdOnly = '1'; row.hidden = !vendorIsAmd(); }
        const info = document.createElement('div');
        info.className = 'setting-info';
        info.innerHTML = '<strong>' + escapeHtml(item.label) + '</strong><span>' + escapeHtml(item.hint) + '</span>';
        const ctrl = document.createElement('div');
        ctrl.className = 'setting-control';

        if (item.type === 'dropdown') {
          const inst = createDropdown(item.key, item.options);
          ctrl.appendChild(inst.el);
        } else if (item.type === 'toggle') {
          const sw = document.createElement('label');
          sw.className = 'switch';
          sw.innerHTML = '<input type="checkbox" data-key="' + item.key + '"><span class="slider"></span>';
          ctrl.appendChild(sw);
        } else if (item.type === 'number') {
          const nw = document.createElement('div');
          nw.className = 'number-wrap';
          for (const val of [2200, 2600, 3000, 3200]) {
            const chip = document.createElement('button');
            chip.type = 'button';
            chip.className = 'chip-btn';
            chip.dataset.budget = String(val);
            chip.dataset.sfx = 'select';
            chip.textContent = String(val);
            chip.addEventListener('click', () => {
              const inp = $('#streamBudgetInput');
              if (inp && !inp.disabled) { inp.value = val; }
              draftStream = val;
              $$('.chip-btn[data-budget]').forEach(c => c.classList.toggle('active', parseInt(c.dataset.budget, 10) === val));
              updateDirtyUI();
            });
            nw.appendChild(chip);
          }
          const inp = document.createElement('input');
          inp.type = 'number';
          inp.step = '100';
          inp.min = '1024';
          inp.max = '8192';
          inp.id = 'streamBudgetInput';
          inp.addEventListener('input', () => {
            const v = parseInt(inp.value, 10);
            draftStream = Number.isFinite(v) ? v : null;
            $$('.chip-btn[data-budget]').forEach(c => c.classList.toggle('active', parseInt(c.dataset.budget, 10) === draftStream));
            updateDirtyUI();
          });
          nw.appendChild(inp);
          ctrl.appendChild(nw);
        }
        row.appendChild(info);
        row.appendChild(ctrl);
        card.appendChild(row);
      }
      wrap.appendChild(title);
      wrap.appendChild(card);
      host.appendChild(wrap);
    }
    settingsBuilt = true;
  }

  // ------------------------------------------------------------------ construir Config libre (F10)
  function buildF10Row(s) {
    const row = document.createElement('div');
    row.className = 'setting-row f10-row';
    row.dataset.key = s.key;
    row.dataset.page = s.page;
    row.dataset.search = (s.key + ' ' + s.label + ' ' + s.about + ' ' + s.choices.map(c => choiceLabel(s.key, c)).join(' ')).toLowerCase();
    const info = document.createElement('div');
    info.className = 'setting-info';
    const strong = document.createElement('strong');
    strong.appendChild(document.createTextNode(s.label));
    const chip = document.createElement('code');
    chip.className = 'key-chip';
    chip.textContent = s.key;
    strong.appendChild(chip);
    const about = document.createElement('span');
    about.textContent = s.about;
    info.appendChild(strong);
    info.appendChild(about);
    const ctrl = document.createElement('div');
    ctrl.className = 'setting-control';
    const inst = createDropdown(s.key);
    inst.el.dataset.f10 = '1';
    ctrl.appendChild(inst.el);
    row.appendChild(info);
    row.appendChild(ctrl);
    return row;
  }

  function buildF10() {
    const host = $('#f10List');
    if (!host || !state) return;
    host.innerHTML = '';
    const groups = [
      { id: 'picture', title: 'Imagen y rendimiento · menú F10', hint: 'Lo que ves en el menú F10 del juego', icon: ICONS.sliders },
      { id: 'untested', title: 'Sin probar · F10', hint: 'Opciones avanzadas que VODKA no ha medido', icon: ICONS.flask },
    ];
    for (const g of groups) {
      const items = catalog.filter(s => s.page === g.id);
      if (!items.length) continue;
      const wrap = document.createElement('div');
      wrap.className = 'f10-group ' + g.id + (g.id === 'untested' ? ' collapsed' : '');
      wrap.dataset.group = g.id;
      const isToggle = g.id === 'untested';
      const head = document.createElement(isToggle ? 'button' : 'div');
      head.className = 'f10-group-head';
      if (isToggle) head.type = 'button';
      let inner = '<span class="g-ico">' + g.icon + '</span><span class="g-title">' + escapeHtml(g.title) + '</span><span class="g-count">' + items.length + ' ajustes</span>';
      if (isToggle) inner += '<span class="g-hint"><span class="g-hint-text">Mostrar</span><svg class="g-chev" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg></span>';
      head.innerHTML = inner;
      if (isToggle) {
        head.dataset.sfx = 'none';
        head.addEventListener('click', () => {
          wrap.classList.toggle('collapsed');
          updateF10CollapseLabels();
          sfx(wrap.classList.contains('collapsed') ? 'toggleOff' : 'toggleOn');
        });
      }
      const body = document.createElement('div');
      body.className = 'f10-body glass';
      for (const s of items) body.appendChild(buildF10Row(s));
      wrap.appendChild(head);
      wrap.appendChild(body);
      host.appendChild(wrap);
    }
    const empty = document.createElement('div');
    empty.className = 'f10-empty';
    empty.id = 'f10Empty';
    empty.hidden = true;
    empty.textContent = 'No hay ajustes que coincidan con la búsqueda.';
    host.appendChild(empty);
    f10Built = true;
    const total = $('#f10Total');
    if (total) total.textContent = String(catalog.length);
    applyF10Filter();
    updateF10CollapseLabels();
  }

  function applyCatalogTexts() {
    if (!f10Built) return;
    const map = new Map(catalog.map(s => [s.key, s]));
    $$('#f10List .f10-row').forEach(row => {
      const s = map.get(row.dataset.key);
      if (!s) return;
      row.dataset.search = (s.key + ' ' + s.label + ' ' + s.about + ' ' + (Array.isArray(s.choices) ? s.choices : []).map(c => choiceLabel(s.key, c)).join(' ')).toLowerCase();
      const strong = row.querySelector('.setting-info > strong');
      if (strong && strong.firstChild && strong.firstChild.nodeType === 3) strong.firstChild.nodeValue = s.label || '';
      const about = row.querySelector('.setting-info > span');
      if (about) about.textContent = s.about || '';
    });
    applyF10Filter();
  }

  function updateF10CollapseLabels() {
    const g = $('#f10List .f10-group.untested');
    if (!g) return;
    const hint = g.querySelector('.g-hint-text');
    if (hint) hint.textContent = g.classList.contains('collapsed') ? 'Mostrar' : 'Ocultar';
  }

  function applyF10Filter() {
    if (!f10Built) return;
    const terms = f10Query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const filter = f10Filter;
    let visibleTotal = 0;
    for (const group of $$('#f10List .f10-group')) {
      const gid = group.dataset.group;
      let gVisible = 0;
      for (const row of group.querySelectorAll('.f10-row')) {
        const key = row.dataset.key;
        const changed = (draft[key] ?? '') !== ((state && state.settings[key]) ?? '');
        const matchQ = terms.every(w => row.dataset.search.includes(w));
        const matchF = filter === 'all' || (filter === 'picture' && gid === 'picture') || (filter === 'untested' && gid === 'untested') || (filter === 'changed' && changed);
        const show = matchQ && matchF;
        row.hidden = !show;
        if (show) { gVisible++; visibleTotal++; }
      }
      group.classList.toggle('hidden', gVisible === 0);
      const forceOpen = filter === 'untested' || filter === 'changed';
      group.classList.toggle('force-open', forceOpen);
      group.classList.toggle('searching', terms.length > 0);
    }
    const empty = $('#f10Empty');
    if (empty) {
      empty.hidden = visibleTotal > 0;
      if (!visibleTotal) empty.textContent = filter === 'changed' ? 'No hay ajustes modificados todavía. Cambia algún valor y aparecerán aquí.' : 'No hay ajustes que coincidan con la búsqueda.';
    }
    const countEl = $('#f10Count');
    if (countEl) countEl.textContent = visibleTotal + ' de ' + catalog.length + ' ajustes';
    updateF10CountOnly();
  }

  // ------------------------------------------------------------------ editor libre (texto)
  function clearRawWarnings() { const w = $('#rawWarnings'); if (w) w.innerHTML = ''; }
  function pushRawWarning(kind, msg) {
    const w = $('#rawWarnings');
    if (!w) return;
    const d = document.createElement('div');
    d.className = 'issue' + (kind === 'ok' ? ' ok' : kind === 'bad' ? ' bad' : '');
    d.textContent = msg;
    w.appendChild(d);
  }
  function updateRawNote() {
    const note = $('#rawNote');
    if (!note) return;
    note.textContent = rawStale
      ? 'Hay cambios sin guardar en este editor. El settings.ini del disco cambió después: pulsa «Recargar» para descartar el borrador o «Guardar texto» para aplicar tu versión.'
      : 'Se guarda con copia de seguridad automática. Bloqueado con VODKA abierto.';
  }
  function rawDraftWarningText() {
    return rawDirty ? '\n\nTienes cambios sin guardar en el editor de texto libre: se conservarán, pero no incluirán este cambio. Recárgalo después si quieres ver el settings.ini actualizado.' : '';
  }
  // ---- qué ha cambiado, para los avisos de cambios sin guardar
  function settingName(key) {
    // primero el nombre que se ve en Gráficos/Ajustes; el catálogo F10 (en inglés) para el resto
    const found = SCHEMA.reduce((all, g) => all.concat(g.items), []).find(s => s.key === key && (!s.amdOnly || vendorIsAmd()))
      || catalog.find(s => s.key === key);
    return found && found.label ? t(found.label) : key;
  }
  function changeLines(list) {
    const MAX = 40;
    const value = (key, v) => {
      const unset = v === undefined || v === '' || v === 'default';
      if (unset && key !== 'upscaler_mode') return t('Sin definir');
      return t(String(choiceLabel(key, unset ? 'default' : v)));
    };
    const lines = list.slice(0, MAX).map(c => '• ' + settingName(c.key) + ': ' + value(c.key, c.before) + ' → ' + value(c.key, c.after));
    if (list.length > MAX) lines.push(LANG === 'en' ? '… and ' + (list.length - MAX) + ' more' : '… y ' + (list.length - MAX) + ' más');
    return lines.join('\n');
  }
  // lo tocado en pantalla y aún sin guardar en settings.ini
  function draftChanges() {
    if (!state) return [];
    const list = Object.entries(diffChanges()).map(([key, after]) => ({ key, before: state.settings[key], after }));
    const stream = state.stream_budget ?? 2600;
    if (draftStream !== stream) list.push({ key: '__stream_budget', before: String(stream), after: draftStream === null ? '' : String(draftStream) });
    return list;
  }
  // Aplicar un modo o una configuración relee settings.ini y descarta lo que no se haya guardado.
  function dirtyDraftWarningText() {
    if (!isDirty()) return '';
    const where = SOLID ? (LANG === 'en' ? 'Graphics' : 'Gráficos') : (LANG === 'en' ? 'Settings' : 'Ajustes');
    return '\n\n' + (LANG === 'en'
      ? 'You have unsaved changes in ' + where + '. They will be lost if you apply this:'
      : 'Tienes cambios sin guardar en ' + where + ': se perderán al aplicarlo:') + '\n' + changeLines(draftChanges());
  }
  // lo cambiado desde que se cargó el perfil en uso (por ejemplo con F10) y que el perfil no tiene guardado
  async function profileChangesText() {
    const r = await api('/api/custom_configs');
    const active = r && r.ok && r.active;
    if (!active || !active.modified || !Array.isArray(active.changes) || !active.changes.length) return '';
    const cfg = (r.configs || []).find(c => String(c.id) === String(active.id));
    const name = cfg ? String(cfg.name || '') : '';
    return '\n\n' + (LANG === 'en'
      ? 'Changed since you loaded “' + name + '” and not saved in that profile:'
      : 'Cambiado desde que cargaste «' + name + '» y sin guardar en ese perfil:') + '\n' + changeLines(active.changes);
  }
  function markRawDirty() {
    rawDirty = true;
    const b = $('#btnSaveRaw');
    if (b) b.disabled = !rawLoaded || !rawDirty || !!(state && state.game_running);
  }
  async function loadRaw() {
    const ta = $('#rawEditor');
    if (!ta) return;
    ta.placeholder = 'Cargando settings.ini…';
    const r = await api('/api/settings/raw');
    clearRawWarnings();
    if (!r.ok) {
      ta.value = '';
      ta.placeholder = 'No se pudo leer settings.ini';
      pushRawWarning('bad', r.error || 'No se pudo leer settings.ini.');
      rawLoaded = false;
      return;
    }
    ta.value = r.text || '';
    rawLoaded = true;
    rawDirty = false;
    rawStale = false;
    updateRawNote();
    const b = $('#btnSaveRaw');
    if (b) b.disabled = true;
  }
  async function saveRaw() {
    if (!state || state.game_running) { toast('Cierra VODKA antes de guardar settings.ini.', 'bad'); sfx('error'); return; }
    const ta = $('#rawEditor');
    if (!ta) return;
    if (rawStale) {
      openModal({
        title: '¿Guardar el borrador antiguo?',
        text: 'settings.ini cambió en el disco después de que abrieras el editor. Si guardas ahora, tu texto sustituirá esos cambios.\n\nPulsa «Recargar» si prefieres descartar el borrador y ver el settings.ini actual.',
        confirm: 'Guardar mi texto igualmente', cancel: 'Cancelar',
        onConfirm: () => { rawStale = false; saveRaw(); },
      });
      return;
    }
    const btn = $('#btnSaveRaw');
    if (btn) btn.disabled = true;
    clearRawWarnings();
    const r = await api('/api/settings/raw', 'POST', { text: ta.value });
    if (!r.ok) {
      pushRawWarning('bad', r.error || 'No se pudo guardar settings.ini.');
      toast(r.error || 'No se pudo guardar settings.ini.', 'bad');
      sfx('error');
      if (btn) btn.disabled = false;
      return;
    }
    pushRawWarning('ok', r.message || 'settings.ini guardado.');
    (r.warnings || []).forEach(w => pushRawWarning('warn', w));
    if (typeof r.text === 'string') { ta.value = r.text; }
    rawDirty = false;
    rawStale = false;
    updateRawNote();
    sfx('save');
    toast(r.message || 'settings.ini guardado.', 'good');
    if (window.BeaseFX) window.BeaseFX.burst(window.innerWidth / 2, window.innerHeight * 0.42, { count: 28, power: 430, life: 0.9 });
    await refreshState(true);
    if (btn) btn.disabled = !rawDirty;
  }

  // ------------------------------------------------------------------ preferencias de ambiente
  function updateVolUI() {
    const vol = Math.round((Number(prefs.volume) || 0) * 100);
    const rng = $('#rngVolume'), lab = $('#volLabel');
    if (rng) { rng.value = String(vol); rng.style.setProperty('--fill', vol + '%'); }
    if (lab) lab.textContent = vol + '%';
    const c1 = $('#chkChristmas'), c2 = $('#chkSounds'), c3 = $('#chkSnow');
    if (c1) c1.checked = !!prefs.christmas;
    if (c2) c2.checked = !!prefs.sounds;
    if (c3) c3.checked = !!prefs.snow;
    const btnX = $('#btnChristmas');
    if (btnX) {
      btnX.setAttribute('aria-pressed', prefs.christmas ? 'true' : 'false');
      btnX.title = (prefs.christmas ? 'Desactivar' : 'Activar') + ' el modo navideño';
    }
    const theme = normalizeTheme(prefs.theme);
    $$('#themeSeg [data-theme]').forEach(b => {
      const on = b.dataset.theme === theme;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    syncUiSize();
    $$('#fontPackChips [data-font]').forEach(b => b.classList.toggle('active', b.dataset.font === (prefs.font_pack || DEFAULT_PREFS.font_pack)));
    $$('#soundPackChips [data-sound]').forEach(b => b.classList.toggle('active', b.dataset.sound === (prefs.sound_pack || DEFAULT_PREFS.sound_pack)));
    const fl = $('#fontPackLabel'); if (fl) fl.textContent = FONT_LABELS[prefs.font_pack] || FONT_LABELS[DEFAULT_PREFS.font_pack];
    const sl = $('#soundPackLabel'); if (sl) sl.textContent = SOUND_LABELS[prefs.sound_pack] || SOUND_LABELS[DEFAULT_PREFS.sound_pack];
    syncWizStyle();
  }

  // el tamano solo se puede cambiar en la ventana propia de Bease (no en el respaldo de Edge/Chrome)
  function uiSizeApi() {
    const a = window.pywebview && window.pywebview.api;
    return a && typeof a.apply_ui_size === 'function' ? a : null;
  }

  function syncUiSize() {
    const cur = prefs.ui_size || 'normal';
    const can = !!uiSizeApi();
    $$('.ui-size-row').forEach(row => { row.hidden = !can; });
    const free = can && prefs.ui_resize === true;
    document.body.classList.toggle('can-resize', free);
    const sw = $('#wizResize'); if (sw) sw.checked = prefs.ui_resize === true;
    const full = $('#btnWizFull'); if (full) full.hidden = !free;
    $$('[data-ui-size]').forEach(b => {
      const on = b.dataset.uiSize === cur;
      b.classList.toggle('active', on);
      b.classList.toggle('selected', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    syncWinMode();
  }

  function syncWinMode() {
    const cur = isBigWindow() ? 'full' : (prefs.ui_resize === true ? 'resize' : 'preset');
    $$('[data-win-mode]').forEach(b => {
      const on = b.dataset.winMode === cur;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  async function setWinMode(mode) {
    if (mode === 'preset') {
      if (prefs.ui_resize === true || isBigWindow()) await setUiResize(false);
    } else if (mode === 'resize') {
      if (prefs.ui_resize !== true) await setUiResize(true);
      else if (isBigWindow()) await windowCall('toggle_maximize');   // vuelve al tamaño que tenías
    } else if (!isBigWindow()) {
      // pantalla completa necesita la ventana modificable: se activa sola
      if (prefs.ui_resize !== true) await setUiResize(true);
      if (prefs.ui_resize === true) await windowCall('toggle_maximize');
    }
    syncWinMode();
  }

  async function setUiSize(size) {
    if ((prefs.ui_size || 'normal') === size && windowMode === 'preset') return;
    if (!(await persistPrefs({ ui_size: size }))) return;
    const a = uiSizeApi();
    if (a) { await a.apply_ui_size(); showWindowMode('preset'); }
  }

  async function setUiResize(on) {
    if (await persistPrefs({ ui_resize: on })) {
      const a = uiSizeApi();
      if (a) { await a.apply_ui_size(); showWindowMode('preset'); }
    }
    syncUiSize();
  }

  function initUiSizeEvents() {
    const sw = $('#wizResize'); if (sw) sw.addEventListener('change', () => setUiResize(sw.checked));
    $$('[data-ui-size]').forEach(b => b.addEventListener('click', () => setUiSize(b.dataset.uiSize)));
    $$('[data-win-mode]').forEach(b => b.addEventListener('click', () => setWinMode(b.dataset.winMode)));
    window.addEventListener('pywebviewready', syncUiSize);
    syncUiSize();
  }

  function syncLangSelectors() {
    const cur = prefs.lang === 'en' ? 'en' : 'es';
    $$('#langSeg [data-lang]').forEach(b => {
      const on = b.dataset.lang === cur;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#wizLangGrid [data-wiz-lang]').forEach(b => {
      const on = b.dataset.wizLang === cur;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  }

  function applyPrefs() {
    const nextLang = prefs.lang === 'en' ? 'en' : 'es';
    prefs.lang = nextLang;
    LANG = nextLang;
    window.LANG = LANG;
    document.documentElement.lang = LANG;
    document.title = LANG === 'en' ? 'Bease · VODKA Control 0.7' : 'Bease · VODKA Control 0.7';
    if (window.BeaseI18n && typeof window.BeaseI18n.setLang === 'function') window.BeaseI18n.setLang(LANG);
    if (!SOLID) {
      document.body.classList.toggle('christmas-on', !!prefs.christmas);
      document.body.classList.toggle('snow-off', !prefs.snow);
    }
    prefs.theme = normalizeTheme(prefs.theme);
    for (const t of THEME_KEYS) {
      document.body.classList.toggle('theme-' + t, prefs.theme === t);
    }
    applyThemeLogos();
    applyLook();
    if (activeTab === 'monitor') drawSparkline();
    for (const f of Object.keys(FONT_LABELS)) document.body.classList.toggle('font-' + f, (FONT_LABELS[prefs.font_pack] ? prefs.font_pack : DEFAULT_PREFS.font_pack) === f);
    if (window.SFX) {
      if (window.SFX.setPack) window.SFX.setPack(prefs.sound_pack || DEFAULT_PREFS.sound_pack);
      window.SFX.setEnabled(!!prefs.sounds); window.SFX.setVolume(prefs.volume);
    }
    updateVolUI();
    syncDesignUI();
    syncLangSelectors();
    syncOverlayUI();
    if (window.BeaseFX) window.BeaseFX.setDust(!!prefs.christmas);
    if (prefs.christmas) buildGarland();
    saveBootPrefs();
    const chkMenu = $('#chkMenuSync'); if (chkMenu) chkMenu.checked = prefs.menu_sync !== false;
    syncMenuSounds();
  }

  // ------------------------------------------------------------------ apariencia: color propio, botones y animaciones
  const ACCENT_VARS = ['--accent', '--accent-hi', '--accent-ink', '--accent-edge', '--accent-rgb', '--blue', '--blue-bright',
    '--blue-deep', '--blue-ink', '--blue-soft', '--edge-accent', '--gold-1', '--gold-2', '--gold-3', '--gold-4', '--gold-grad'];
  function accentVars(hex, dark) {
    const rgb = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
    const mix = (to, k) => '#' + rgb.map(c => Math.round(c + (to - c) * k).toString(16).padStart(2, '0')).join('');
    const lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2];
    if (SOLID) {
      return { '--accent': hex, '--accent-hi': dark ? mix(255, .35) : mix(0, .22), '--accent-ink': lum > 135 ? '#0b0d10' : '#ffffff',
        '--accent-edge': mix(0, .38), '--accent-rgb': rgb.join(', ') };
    }
    const deep = dark ? mix(255, .45) : mix(0, .3);
    return { '--blue': hex, '--blue-bright': mix(255, .3), '--blue-deep': deep, '--blue-ink': dark ? mix(255, .7) : mix(0, .55),
      '--blue-soft': dark ? mix(16, .75) : mix(255, .88), '--accent-rgb': rgb.join(', '), '--edge-accent': mix(0, .52),
      '--gold-1': deep, '--gold-2': hex, '--gold-3': mix(255, .3), '--gold-4': dark ? mix(16, .75) : mix(255, .88),
      '--gold-grad': 'linear-gradient(100deg, ' + deep + ' 0%, ' + hex + ' 28%, ' + mix(255, .3) + ' 48%, ' + hex + ' 72%, ' + deep + ' 100%)' };
  }
  // fondos que existen en Snow; los demás son de Solid (los dibuja wallfx.js)
  const SNOW_WALLS = ['default', 'aurora', 'stars', 'photo'];
  const WALL_KEYS = ['wall_c1', 'wall_c2', 'wall_c3', 'wall_bg'];
  const WALL_PALETTES = {
    auto: ['', '', '', ''],
    neon: ['#00f0ff', '#ff2bd6', '#a3ff12', '#0a0618'],
    sunset: ['#ff7a45', '#ff3d81', '#8b5cf6', '#1a0b1f'],
    ocean: ['#22d3ee', '#3b82f6', '#14b8a6', '#04121f'],
    forest: ['#4ade80', '#a3e635', '#059669', '#06140d'],
    fire: ['#ff4d1f', '#ffb020', '#ff1f4b', '#170604'],
    ice: ['#e0f7ff', '#7dd3fc', '#a5b4fc', '#0a1424'],
    candy: ['#ff8fc7', '#a78bfa', '#67e8f9', '#1d0f24'],
    galaxy: ['#8b5cf6', '#3b82f6', '#ec4899', '#070514'],
    mono: ['#ffffff', '#b9c0cc', '#7d8593', '#08090b'],
  };
  let wallStamp = 0;   // cambia al elegir otra foto, para que no se quede la anterior
  async function chooseWallpaper() {
    // «Mi foto» usa la que ya hay; si no hay ninguna, o ya estaba puesta, pide otra
    let have = false;
    if (prefs.wallpaper !== 'photo') {
      try { have = (await fetch('/api/wallpaper', { cache: 'no-store' })).ok; } catch (_) { have = false; }
    }
    if (!have) {
      const p = await pickNative('file', '', 'image');
      if (!p) return;
      const r = await api('/api/wallpaper', 'POST', { path: p });
      if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo usar la foto.', 'bad'); return; }
      wallStamp = Date.now();
    }
    persistPrefs({ wallpaper: 'photo' });   // ya aplica el cambio, y lo deshace si no se guarda
  }

  function applyLook() {
    const body = document.body, root = document.documentElement;
    // Liquid Glass y la mayoría de fondos son solo de Solid; en Snow se ve lo normal y la preferencia se conserva
    const shape = !SOLID && prefs.btn_shape === 'liquid' ? 'default' : prefs.btn_shape;
    const chosen = prefs.wallpaper || 'default';
    const wall = SOLID || SNOW_WALLS.includes(chosen) ? chosen : 'default';
    ['square', 'pill', 'liquid'].forEach(v => body.classList.toggle('btn-shape-' + v, shape === v));
    ['flat', 'outline', 'neon'].forEach(v => body.classList.toggle('btn-style-' + v, prefs.btn_style === v));
    ['soft', 'off'].forEach(v => root.classList.toggle('anim-' + v, prefs.anim === v));
    ACCENT_VARS.forEach(name => body.style.removeProperty(name));
    const own = /^#[0-9a-f]{6}$/.test(prefs.accent || '') ? prefs.accent : '';
    if (own) Object.entries(accentVars(own, prefs.theme.indexOf('dark') === 0)).forEach(([k, v]) => body.style.setProperty(k, v));
    window.__beaseLook = { anim_style: prefs.anim_style, win_fx: prefs.win_fx };
    if (window.BeaseMotion) window.BeaseMotion.apply(window.__beaseLook);
    root.dataset.wall = wall;
    if (prefs.wallpaper === 'photo') root.style.setProperty('--wall-photo', 'url("/api/wallpaper?v=' + wallStamp + '")');
    syncWallOptions(wall);
    ['btn_shape', 'btn_style', 'anim', 'anim_style', 'win_fx', 'wallpaper', 'wall_mouse', 'wall_click', 'wall_speed', 'wall_amount'].forEach(key => $$('[data-look="' + key + '"]').forEach(b => {
      const value = key === 'btn_shape' ? shape : key === 'wallpaper' ? wall : prefs[key];
      b.classList.toggle('active', b.dataset.value === value);
    }));
    $$('[data-accent]').forEach(b => b.classList.toggle('active', b.dataset.accent === own));
    const pick = $('#accentPicker'); if (pick && own) pick.value = own;
    const logo = logoSrc();  // se calcula ya: en la vista previa del selector prefs.accent vuelve atrás enseguida
    clearTimeout(logoTimer);
    logoTimer = setTimeout(() => { paintLogos(logo); syncWindowIcon(); }, 90);  // al arrastrar el selector no se pide un icono por píxel
    // la palabra «Actualizar» tambien es «Refrescar» en otros botones: esta se traduce aparte
    $$('[data-updates-label]').forEach(el => { el.textContent = LANG === 'en' ? 'Update' : 'Actualizar'; });
  }

  // colores, ratón y clic del fondo animado: se enseñan solo cuando hay uno puesto
  function syncWallOptions(wall) {
    window.__beaseWall = { c1: prefs.wall_c1, c2: prefs.wall_c2, c3: prefs.wall_c3, bg: prefs.wall_bg,
      mouse: prefs.wall_mouse, click: prefs.wall_click, speed: prefs.wall_speed, amount: prefs.wall_amount };
    window.dispatchEvent(new Event('bease-wall'));
    $$('[data-wall-options]').forEach(el => { el.hidden = wall === 'default' || wall === 'photo'; });
    $$('[data-wall-color]').forEach(el => { if (/^#[0-9a-f]{6}$/.test(prefs[el.dataset.wallColor] || '')) el.value = prefs[el.dataset.wallColor]; else el.value = el.defaultValue; });
    $$('[data-wall-palette]').forEach(b => {
      const set = WALL_PALETTES[b.dataset.wallPalette];
      b.classList.toggle('active', !!set && WALL_KEYS.every((k, i) => (prefs[k] || '') === set[i]));
    });
  }

  function initLookEvents() {
    document.addEventListener('click', (ev) => {
      const el = ev.target instanceof Element ? ev.target.closest('[data-look], [data-accent], [data-wall-palette]') : null;
      if (!el) return;
      if (el.dataset.wallPalette) {
        const set = WALL_PALETTES[el.dataset.wallPalette];
        if (set) persistPrefs(Object.fromEntries(WALL_KEYS.map((k, i) => [k, set[i]])));
        return;
      }
      if (el.dataset.look === 'wallpaper' && el.dataset.value === 'photo') chooseWallpaper();
      else if (el.dataset.look) persistPrefs({ [el.dataset.look]: el.dataset.value });
      else persistPrefs({ accent: el.dataset.accent });
    });
    $$('[data-wall-color]').forEach(field => {
      const key = field.dataset.wallColor;
      field.addEventListener('input', () => { const before = prefs[key]; prefs[key] = field.value.toLowerCase(); applyLook(); prefs[key] = before; });
      field.addEventListener('change', () => persistPrefs({ [key]: field.value.toLowerCase() }));
    });
    const pick = $('#accentPicker');
    if (pick) {
      pick.addEventListener('input', () => { const before = prefs.accent; prefs.accent = pick.value.toLowerCase(); applyLook(); prefs.accent = before; });
      pick.addEventListener('change', () => { menuSoundsSent = ''; persistPrefs({ accent: pick.value.toLowerCase() }); });
    }
  }

  // ------------------------------------------------------------------ en segundo plano todo se para
  function initBackgroundPause() {
    const root = document.documentElement;
    const sync = () => {
      const away = document.hidden || !document.hasFocus();
      root.classList.toggle('fx-paused', away);
      if (!away) pollState();
    };
    window.addEventListener('blur', () => root.classList.add('fx-paused'));
    window.addEventListener('focus', sync);
    document.addEventListener('visibilitychange', sync);
  }

  let audioReady = false;
  function unlockAudio() {
    if (audioReady || !window.SFX) return;
    audioReady = true;
    window.SFX.setEnabled(!!prefs.sounds);
    window.SFX.setVolume(prefs.volume);
    window.SFX.unlock();
  }

  // ------------------------------------------------------------------ sala por relay
  let relayTimer = 0;
  async function createRelayRoom() {
    const btn = $('#btnCreateRelay');
    const createBtn = $('#btnCreateRoom');
    if (!btn || btn.disabled || onlineRoomBusy) return;
    const busy = (on) => { onlineRoomBusy = on; btn.disabled = on; if (createBtn) createBtn.disabled = on; };
    busy(true);
    const password = String(($('#roomPass') || {}).value || ''), cheats = !!(($('#roomCheats') || {}).checked);
    const r = await api('/api/online/room/relay', 'POST', { password, cheats });
    if (!r || !r.ok) {
      busy(false);
      toast((r && (r.message || r.error)) || 'No se pudo crear la sala.', 'bad'); sfx('error');
      return;
    }
    setStatusText('#createRoomStatus', t('Abriendo el juego: el código aparece aquí cuando cargue.'), '');
    const until = Date.now() + 300000;
    clearInterval(relayTimer);
    relayTimer = setInterval(async () => {
      const s = await api('/api/online/relay', 'GET');
      const done = s && s.ready;
      if (!done && Date.now() < until) return;
      clearInterval(relayTimer);
      busy(false);
      if (done && s.code) {
        const open = password.trim() ? '' : ' · ' + t('Sin contraseña: cualquiera con el código puede entrar.');
        setStatusText('#createRoomStatus', t('Código de la sala:') + ' ' + s.code + open, 'good');
        const reg = await api('/api/online/room/register', 'POST', { code: s.code, password, cheats });
        if (reg && reg.ok && reg.room) {
          if (onlineState) { onlineState.room = reg.room; onlineState.pending_join = null; }
          renderOnline(); renderFriends(); loadOnline(true);
          await copyInvite(reg.room.invite_code || s.code);
        } else if (await copyText(s.code, true)) toast('Código copiado. Tu amigo lo pega en «Unirse por código».', 'good');
        sfx('save');
      } else {
        setStatusText('#createRoomStatus', (done && s.error) || t('El juego no ha devuelto ningún código.'), 'bad');
        sfx('error');
      }
    }, 2000);
  }

  // ------------------------------------------------------------------ sonidos del menu del juego
  // nombre en el menu -> gesto de la interfaz
  const MENU_CUES = {
    focus_in: 'open', nav_up_down: 'select', nav_left_right: 'winclick', select: 'click',
    back: 'close', text_arrive: 'sparkle', error: 'error',
  };
  let menuSoundsSent = '';

  function wavBase64(audio) {
    const data = audio.getChannelData(0);
    let end = data.length;
    while (end > 1 && Math.abs(data[end - 1]) < 0.001) end -= 1;
    const bytes = new Uint8Array(44 + end * 2);
    const view = new DataView(bytes.buffer);
    const text = (at, s) => { for (let i = 0; i < s.length; i++) bytes[at + i] = s.charCodeAt(i); };
    text(0, 'RIFF'); view.setUint32(4, 36 + end * 2, true); text(8, 'WAVE'); text(12, 'fmt ');
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, audio.sampleRate, true); view.setUint32(28, audio.sampleRate * 2, true);
    view.setUint16(32, 2, true); view.setUint16(34, 16, true); text(36, 'data'); view.setUint32(40, end * 2, true);
    for (let i = 0; i < end; i++) view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, data[i])) * 32767, true);
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }

  // en cola: si el paquete cambia a mitad, el ultimo envio es el que queda
  let menuSoundsQueue = Promise.resolve();
  function syncMenuSounds() { menuSoundsQueue = menuSoundsQueue.then(sendMenuSounds); }
  async function sendMenuSounds() {
    const engine = window.SFX; // el mismo nombre en los dos disenos
    const design = SOLID ? 'solid' : 'snow';
    const key = design + ':' + prefs.sound_pack;
    if (!prefs.menu_sync || key === menuSoundsSent || !engine || !engine.renderCue) return;
    menuSoundsSent = key;
    try {
      engine.setPack(prefs.sound_pack || DEFAULT_PREFS.sound_pack);
      const files = {};
      // se programan todos seguidos: asi el paquete no puede cambiar a mitad
      const jobs = Object.entries(MENU_CUES).map(([cue, kind]) => [cue, engine.renderCue(kind, 1.6)]);
      for (const [cue, job] of jobs) files[cue] = wavBase64(await job);
      const r = await api('/api/menu_sync/sounds', 'POST', { design, files });
      if (!r || !r.ok) menuSoundsSent = '';
    } catch (_) { menuSoundsSent = ''; }
  }

  async function persistPrefs(changes, beforeOverride) {
    const before = beforeOverride ? { ...beforeOverride } : { ...prefs };
    Object.assign(prefs, changes);
    applyPrefs();
    const r = await api('/api/prefs', 'POST', { changes: toServerPrefs(changes) });
    if (!r || !r.ok) {
      prefs = before;
      applyPrefs();
      toast((r && r.error) || 'No se pudieron guardar las preferencias.', 'bad');
      sfx('error');
      return false;
    }
    prefs = normalizeLoadedPrefs(r.prefs);
    applyPrefs();
    return true;
  }

  // ------------------------------------------------------------------ diseño de interfaz (Snow / Solid)
  let designBusy = false;
  function syncDesignUI() {
    $$('[data-design]').forEach(b => {
      const on = b.dataset.design === prefs.ui_design;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  }

  // El servidor entrega index.html o solid.html según la preferencia: basta con guardarla y recargar.
  async function switchDesign(design) {
    if (designBusy || launching) return;
    designBusy = true;
    const r = await api('/api/prefs', 'POST', { changes: { ui_design: design } });
    if (r && r.ok) {
      if (document.documentElement.classList.contains('no-motion')) { location.reload(); return; }
      coverAndReload();
      return;
    }
    designBusy = false;
    toast((r && r.error) || 'No se pudo cambiar el diseño de interfaz.', 'bad');
    sfx('error');
  }

  // Un circulo sale del icono, tapa la ventana y en la otra edicion se recoge hacia su icono.
  function coverAndReload() {
    const logo = $$('[data-design-toggle]').find(b => b.offsetWidth > 0);
    const box = logo ? logo.getBoundingClientRect() : null;
    const spot = {
      x: box ? Math.round(box.left + box.width / 2) : 24,
      y: box ? Math.round(box.top + box.height / 2) : 24,
      // Snow pinta su fondo con degradados: su color de fondo es transparente y el circulo no se veia
      bg: /theme-light/.test(document.body.className) ? '#eef2f7' : '#0d0e10',
    };
    const own = getComputedStyle(document.body).backgroundColor;
    if (own !== 'rgba(0, 0, 0, 0)' && own !== 'transparent') spot.bg = own;
    try { sessionStorage.setItem('bease.swap', JSON.stringify(spot)); } catch (_) { /* noop */ }
    const root = document.documentElement;
    root.style.setProperty('--sx', spot.x + 'px');
    root.style.setProperty('--sy', spot.y + 'px');
    root.style.setProperty('--swap-bg', spot.bg);
    root.classList.add('design-swap', 'design-swap-in', 'fx-paused');   // para la nieve: el circulo va fluido
    try { hostApi('set_theme_icon', windowIconAccent()); } catch (_) { /* noop */ }
    setTimeout(() => location.reload(), 380);
  }

  function uncoverDesign() {
    const root = document.documentElement;
    if (!root.classList.contains('design-swap')) return;
    const logo = $$('[data-design-toggle]').find(b => b.offsetWidth > 0);
    if (logo) {
      const box = logo.getBoundingClientRect();
      root.style.setProperty('--sx', Math.round(box.left + box.width / 2) + 'px');
      root.style.setProperty('--sy', Math.round(box.top + box.height / 2) + 'px');
    }
    root.classList.add('design-swap-out');
    setTimeout(() => root.classList.remove('design-swap', 'design-swap-out'), 520);
  }

  function requestDesign(design) {
    if (design !== 'snow' && design !== 'solid') return;
    if (launching || (design === PAGE_DESIGN && design === prefs.ui_design)) return;
    if (!isDirty() && !rawDirty) { switchDesign(design); return; }
    openModal({
      title: '¿Cambiar el diseño de interfaz?',
      text: 'Tienes cambios sin guardar: se perderán al cambiar de diseño.' + (isDirty() ? '\n\n' + changeLines(draftChanges()) : ''),
      confirm: 'Cambiar diseño', cancel: 'Cancelar',
      onConfirm: () => switchDesign(design),
    });
  }

  function initDesignEvents() {
    document.addEventListener('click', async (ev) => {
      const btn = ev.target instanceof Element ? ev.target.closest('[data-bease-friend-invite]') : null;
      if (!btn || btn.disabled) return;
      btn.disabled = true;
      const r = await api('/api/online/friends/invite', 'POST', { pub: btn.dataset.beaseFriendInvite });
      btn.disabled = false;
      toast((r && (r.message || r.error)) || 'No se pudo enviar la invitación.', r && r.ok ? 'good' : 'bad');
      sfx(r && r.ok ? 'select' : 'error');
      if (r && r.error === 'no_room') switchTab('online');
    });
    document.addEventListener('click', (ev) => {
      const el = ev.target instanceof Element ? ev.target.closest('[data-design]') : null;
      if (el && !el.disabled) requestDesign(el.dataset.design);
      else if (ev.target instanceof Element && ev.target.closest('[data-design-toggle]')) requestDesign(SOLID ? 'snow' : 'solid');
    });
  }

  function setChristmas(next) {
    next = !!next;
    const prev = !!prefs.christmas;
    if (next === prev) { updateVolUI(); return; }
    prefs.christmas = next;
    applyPrefs();
    if (next) {
      sfx('xmasOn');
      if (window.BeaseFX) {
        window.BeaseFX.setDust(true);
        window.BeaseFX.burst(window.innerWidth / 2, 92, { count: 36, power: 470, angle: Math.PI / 2, spread: 150, life: 1.1, gravity: 520 });
      }
    } else {
      sfx('xmasOff');
    }
    api('/api/prefs', 'POST', { changes: { christmas: next } }).then(r => {
      if (r && r.ok) { prefs = normalizeLoadedPrefs(r.prefs); applyPrefs(); }
      else { prefs.christmas = prev; applyPrefs(); toast('No se pudo guardar el modo navideño.', 'bad'); }
    });
  }

  function openPopover() {
    const p = $('#ambPop');
    if (!p) return;
    p.classList.add('show');
    p.setAttribute('aria-hidden', 'false');
    const b = $('#btnAmbience'); if (b) b.setAttribute('aria-expanded', 'true');
  }
  function closePopover(silent = false) {
    const p = $('#ambPop');
    if (!p || !p.classList.contains('show')) return;
    p.classList.remove('show');
    p.setAttribute('aria-hidden', 'true');
    const b = $('#btnAmbience'); if (b) b.setAttribute('aria-expanded', 'false');
    if (!silent) sfx('close');
  }

  function initAmbienceEvents() {
    const btn = $('#btnAmbience');
    if (btn) btn.addEventListener('click', () => {
      const p = $('#ambPop');
      if (p && p.classList.contains('show')) closePopover();
      else { openPopover(); sfx('open'); }
    });
    const close = $('#ambClose');
    if (close) close.addEventListener('click', () => closePopover(true));
    const bX = $('#btnChristmas');
    if (bX) bX.addEventListener('click', () => setChristmas(!prefs.christmas));
    const c1 = $('#chkChristmas');
    if (c1) c1.addEventListener('change', () => setChristmas(c1.checked));
    const cm2 = $('#chkMenuSync');
    if (cm2) cm2.addEventListener('change', () => { menuSoundsSent = ''; persistPrefs({ menu_sync: cm2.checked }); });
    const c2 = $('#chkSounds');
    if (c2) c2.addEventListener('change', () => {
      if (c2.checked) {
        prefs.sounds = true;
        applyPrefs();
        unlockAudio();
        sfx('toggleOn');
      } else {
        sfx('toggleOff');
        prefs.sounds = false;
        applyPrefs();
      }
      persistPrefs({ sounds: !!c2.checked });
    });
    const c3 = $('#chkSnow');
    if (c3) c3.addEventListener('change', () => {
      prefs.snow = c3.checked;
      applyPrefs();
      sfx(c3.checked ? 'toggleOn' : 'toggleOff');
      persistPrefs({ snow: !!c3.checked });
    });
    const rng = $('#rngVolume');
    if (rng) {
      rng.addEventListener('input', () => {
        const v = Math.max(0, Math.min(100, Number(rng.value) || 0));
        prefs.volume = v / 100;
        rng.style.setProperty('--fill', v + '%');
        const lab = $('#volLabel'); if (lab) lab.textContent = v + '%';
        if (window.SFX) window.SFX.setVolume(prefs.volume);
        clearTimeout(volumeTimer);
        volumeTimer = setTimeout(() => persistPrefs({ volume: prefs.volume }), 280);
      });
      rng.addEventListener('change', () => {
        clearTimeout(volumeTimer);
        sfx('tick');
        persistPrefs({ volume: prefs.volume });
      });
    }
    const test = $('#btnTestSound');
    if (test) test.addEventListener('click', () => {
      if (!prefs.sounds) { toast('Los sonidos están desactivados. Actívalos para probarlos.', 'bad'); return; }
      unlockAudio();
      if (window.SFX) { window.SFX.setEnabled(true); window.SFX.setVolume(prefs.volume); }
      sfx('sparkle');
      setTimeout(() => sfx('save'), 260);
    });
    const themeBtns = $$('#themeSeg [data-theme]');
    const pickTheme = (raw) => {
      const th = normalizeTheme(raw);
      if (normalizeTheme(prefs.theme) === th) return;
      unlockAudio();
      sfx(th.indexOf('dark-') === 0 ? 'toggleOn' : 'toggle');
      // persistPrefs aplica al instante y revierte prefs/clases si el POST falla.
      persistPrefs({ theme: th });
    };
    themeBtns.forEach(b => b.addEventListener('click', () => pickTheme(b.dataset.theme)));
    themeBtns.forEach((b, i) => b.addEventListener('keydown', (ev) => {
      if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End'].indexOf(ev.key) < 0) return;
      ev.preventDefault();
      let ni = i;
      if (ev.key === 'Home') ni = 0;
      else if (ev.key === 'End') ni = themeBtns.length - 1;
      else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') ni = (i - 1 + themeBtns.length) % themeBtns.length;
      else ni = (i + 1) % themeBtns.length;
      themeBtns[ni].focus();
      pickTheme(themeBtns[ni].dataset.theme);
    }));
    $$('#fontPackChips [data-font]').forEach(b => b.addEventListener('click', () => {
      const f = b.dataset.font || DEFAULT_PREFS.font_pack;
      if ((prefs.font_pack || DEFAULT_PREFS.font_pack) === f) return;
      prefs.font_pack = f; applyPrefs();
      sfx('tick');
      persistPrefs({ font_pack: f });
    }));
    $$('#soundPackChips [data-sound]').forEach(b => b.addEventListener('click', () => {
      const s = b.dataset.sound || DEFAULT_PREFS.sound_pack;
      if ((prefs.sound_pack || DEFAULT_PREFS.sound_pack) === s) return;
      unlockAudio();
      prefs.sound_pack = s; applyPrefs();
      if (prefs.sounds) sfx('sparkle');
      persistPrefs({ sound_pack: s });
    }));
  }

  let langBusy = false;
  let langRefreshSeq = 0;
  async function refreshLanguageData() {
    const seq = ++langRefreshSeq;
    const want = LANG;
    const stale = () => seq !== langRefreshSeq || LANG !== want;
    const [catR, preR, updR, detR] = await Promise.all([
      api('/api/catalog'), api('/api/presets'), api('/api/updates'), api('/api/detect'),
    ]);
    if (stale()) return;
    if (catR && catR.ok && Array.isArray(catR.settings)) {
      catalog = catR.settings;
      catalogAllowed = catR.allowed || catalogAllowed;
      applyCatalogTexts();
    }
    if (preR && preR.ok && Array.isArray(preR.presets)) { presetsList = preR.presets; presetsLoaded = true; }
    if (detR && detR.ok) hwReport = detR;
    if (hwReport) { renderHardwareHome(); renderWizHardware(); }
    renderPresetGrids();
    if (wizard.open) { renderWizSummary(); renderWizSaves(); }
    if (updR && updR.ok) {
      updatesData = { ...(updatesData || {}), ...updR };
      renderChangelog(updR.changelog || []);
    }
    await refreshState(false);
    if (stale()) return;
    loadOnline(false);
    loadVodkaStatus();
    mwRefreshCatalogLang();
    refreshMigrateLang();
  }

  async function setLanguage(next) {
    next = next === 'en' ? 'en' : 'es';
    if (prefs.lang === next) { syncLangSelectors(); return; }
    if (langBusy) return;
    langBusy = true;
    try {
      unlockAudio();
      sfx('select');
      const ok = await persistPrefs({ lang: next });
      if (ok) await refreshLanguageData();
    } finally {
      langBusy = false;
      syncLangSelectors();
    }
  }

  function initLangEvents() {
    const bind = (selector, attr) => {
      $$(selector).forEach(b => {
        if (b.dataset.langBound === '1') return;
        b.dataset.langBound = '1';
        b.addEventListener('click', () => { setLanguage(b.dataset[attr]); });
        b.addEventListener('keydown', (ev) => {
          if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight' && ev.key !== 'ArrowUp' && ev.key !== 'ArrowDown') return;
          const group = b.closest('[role="radiogroup"]');
          if (!group) return;
          const items = $$('[data-lang], [data-wiz-lang]', group);
          const i = items.indexOf(b);
          if (i < 0) return;
          ev.preventDefault();
          const ni = (i + ((ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') ? -1 : 1) + items.length) % items.length;
          items[ni].focus();
          setLanguage(items[ni].dataset.lang || items[ni].dataset.wizLang);
        });
      });
    };
    bind('#langSeg [data-lang]', 'lang');
    bind('#wizLangGrid [data-wiz-lang]', 'wizLang');
  }

  // ------------------------------------------------------------------ overlay del juego (overlay 2)
  const OV_THEME_KEYS = THEME_KEYS;
  const OV_LANG_KEYS = ['auto', 'es', 'en'];
  const OV_POS_KEYS = ['center', 'top-left', 'top-right', 'bottom-left', 'bottom-right'];
  const OV_LIGHT_NEUTRALS = { bg: '#f7f8fb', elevated: '#ffffff', surface: '#eef1f6', hover: '#e2e7ef', border: '#d9e1ec', borderStrong: '#c2cddc', fg: '#0f172a', muted: '#334155', subtle: '#64748b', ok: '#0f9d74', warn: '#8a6d00', danger: '#e0483d', stage: 'linear-gradient(160deg, #f2f4f8, #fbfcfe)' };
  const OV_DARK_NEUTRALS = { bg: '#0f1115', elevated: '#16191e', surface: '#1e2229', hover: '#272c35', border: '#343b46', borderStrong: '#4c5666', fg: '#ffffff', muted: '#d3dae5', subtle: '#98a2b3', ok: '#4ade80', warn: '#e8d44d', danger: '#ff7b70', stage: 'linear-gradient(160deg, #1a1d23, #0f1115)' };
  const OV_PALETTES = {
    'light-blue': Object.assign({}, OV_LIGHT_NEUTRALS, { accent: '#1f66ff' }),
    'light-pink': Object.assign({}, OV_LIGHT_NEUTRALS, { accent: '#c81e86' }),
    'light-green': Object.assign({}, OV_LIGHT_NEUTRALS, { accent: '#3f7300' }),
    'dark-blue': Object.assign({}, OV_DARK_NEUTRALS, { accent: '#4d8dff' }),
    'dark-pink': Object.assign({}, OV_DARK_NEUTRALS, { accent: '#ec4fb2' }),
    'dark-green': Object.assign({}, OV_DARK_NEUTRALS, { accent: '#7dc41e' }),
  };
  const OV_CLASSIC_PALETTE = { bg: '#ffffff', elevated: '#ffffff', surface: '#eef3fb', hover: '#e3edfc', border: '#cfdaec', borderStrong: '#a8c0e6', fg: '#141a23', muted: '#475569', subtle: '#64748b', accent: '#1f66ff', ok: '#0f9d74', warn: '#8a6d00', danger: '#e0483d', stage: 'linear-gradient(160deg, #eef2f8, #ffffff)' };

  function overlayPrefsEffective() {
    const style = prefs.overlay_style === 'bease' ? 'bease' : 'classic';
    const appTheme = normalizeTheme(prefs.theme);
    const othemePref = ['auto'].concat(THEME_KEYS).includes(normalizeOvTheme(prefs.overlay_theme)) ? normalizeOvTheme(prefs.overlay_theme) : 'auto';
    const theme = othemePref === 'auto' ? appTheme : othemePref;
    const olangPref = OV_LANG_KEYS.includes(prefs.overlay_lang) ? prefs.overlay_lang : 'auto';
    const lang = olangPref === 'auto' ? (prefs.lang === 'en' ? 'en' : 'es') : olangPref;
    let scale = Number(prefs.overlay_scale); if (!Number.isFinite(scale)) scale = 100; scale = Math.max(75, Math.min(150, Math.round(scale)));
    const pos = OV_POS_KEYS.includes(prefs.overlay_position) ? prefs.overlay_position : 'center';
    const logo = prefs.overlay_logo !== false;
    let radius = Number(prefs.overlay_radius); if (!Number.isFinite(radius)) radius = 18; radius = Math.max(0, Math.min(24, Math.round(radius)));
    const shadow = prefs.overlay_shadow !== false;
    return { style, appTheme, othemePref, theme, olangPref, lang, scale, pos, logo, radius, shadow };
  }

  function renderOverlayPreview(ov) {
    const stage = $('#ovStage'), card = $('#ovPreviewCard');
    if (!stage || !card) return;
    const vars = (pal, radius, scale, shadow) => {
      card.style.setProperty('--ov-bg', pal.bg);
      card.style.setProperty('--ov-elevated', pal.elevated);
      card.style.setProperty('--ov-surface', pal.surface);
      card.style.setProperty('--ov-hover', pal.hover);
      card.style.setProperty('--ov-border', pal.border);
      card.style.setProperty('--ov-border-strong', pal.borderStrong);
      card.style.setProperty('--ov-fg', pal.fg);
      card.style.setProperty('--ov-muted', pal.muted);
      card.style.setProperty('--ov-subtle', pal.subtle);
      card.style.setProperty('--ov-accent', pal.accent);
      card.style.setProperty('--ov-ok', pal.ok);
      card.style.setProperty('--ov-warn', pal.warn);
      card.style.setProperty('--ov-danger', pal.danger);
      card.style.setProperty('--ov-radius', radius + 'px');
      card.style.setProperty('--ov-scale', String(scale / 100));
      card.style.setProperty('--ov-shadow', shadow ? '0 8px 20px -10px rgba(0, 0, 0, .45)' : 'none');
      stage.style.setProperty('--ov-stage-bg', pal.stage);
    };
    if (ov.style === 'classic') {
      stage.dataset.style = 'classic';
      stage.dataset.pos = 'center';
      stage.dataset.shadow = '1';
      vars(OV_CLASSIC_PALETTE, 8, 100, true);
      const es = LANG !== 'en';
      const tabs = es ? ['Ajustes', 'Pantalla'] : ['Settings', 'Display'];
      const rows = es
        ? [['Calidad', 'Alta'], ['DLSS', 'Sí'], ['Límite FPS', '60']]
        : [['Quality', 'High'], ['DLSS', 'On'], ['FPS limit', '60']];
      card.innerHTML = '<div class="ovp">' +
        '<div class="ovp-head"><span class="ovp-logo">VODKA</span><span class="ovp-title">' + (es ? 'Overlay 1' : 'Overlay 1') + '</span></div>' +
        '<div class="ovp-tabs"><span class="ovp-tab active">' + tabs[0] + '</span><span class="ovp-tab">' + tabs[1] + '</span></div>' +
        '<div class="ovp-rows">' + rows.map((r, i) => '<div class="ovp-row' + (i === 0 ? ' selected' : '') + '"><span class="ovp-label">' + r[0] + '</span><span class="ovp-val">' + r[1] + '</span></div>').join('') + '</div>' +
        '<div class="ovp-foot"><span>' + (es ? 'Blanco · negro · azul' : 'White · black · blue') + '</span><span>F10</span></div></div>';
      stage.setAttribute('aria-label', t('Vista previa del overlay 1'));
      return;
    }
    const pal = OV_PALETTES[ov.theme] || OV_PALETTES['light-blue'];
    stage.dataset.style = 'bease';
    stage.dataset.pos = ov.pos;
    stage.dataset.shadow = ov.shadow ? '1' : '0';
    vars(pal, ov.radius, ov.scale, ov.shadow);
    const es = ov.lang === 'es';
    const tabs = es ? ['Gráficos', 'Pantalla'] : ['Graphics', 'Display'];
    const rows = es
      ? [['Trazado de rayos', 'Sí', 'chip'], ['Escalado', 'DLSS 5', ''], ['Generación de fotogramas', '3x', '']]
      : [['Ray tracing', 'On', 'chip'], ['Upscaling', 'DLSS 5', ''], ['Frame generation', '3x', '']];
    const logo = ov.logo ? '<span class="ovp-logo">BEASE</span>' : '<span></span>';
    card.innerHTML = '<div class="ovp">' +
      '<div class="ovp-head">' + logo + '<span class="ovp-title">' + (es ? 'Ajustes de juego' : 'Game settings') + '</span></div>' +
      '<div class="ovp-accent"></div>' +
      '<div class="ovp-tabs"><span class="ovp-tab active">' + tabs[0] + '</span><span class="ovp-tab">' + tabs[1] + '</span></div>' +
      '<div class="ovp-rows">' + rows.map((r, i) => '<div class="ovp-row' + (i === 0 ? ' selected' : '') + '"><span class="ovp-label">' + r[0] + '</span>' + (r[2] === 'chip' ? '<span class="ovp-chip ok">' + r[1] + '</span>' : '<span class="ovp-val">' + r[1] + '</span>') + '</div>').join('') + '</div>' +
      '<div class="ovp-foot"><span>F10 · ' + (es ? 'cerrar' : 'close') + '</span><span>' + (es ? 'Overlay 2' : 'Overlay 2') + '</span></div></div>';
    stage.setAttribute('aria-label', t('Vista previa del overlay 2'));
  }

  function syncOverlayUI() {
    const ov = overlayPrefsEffective();
    $$('#ovStyleGrid [data-overlay-style]').forEach(b => {
      const on = b.dataset.overlayStyle === ov.style;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#ovThemeSeg [data-ov-theme]').forEach(b => {
      const on = b.dataset.ovTheme === ov.othemePref;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#ovLangSeg [data-ov-lang]').forEach(b => {
      const on = b.dataset.ovLang === ov.olangPref;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#ovPosSeg [data-ov-pos]').forEach(b => {
      const on = b.dataset.ovPos === ov.pos;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#wizOverlayGrid [data-wiz-overlay]').forEach(b => {
      const on = b.dataset.wizOverlay === ov.style;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    const controls = $('#ovControls'), note = $('#ovClassicNote');
    if (controls) controls.hidden = ov.style !== 'bease';
    if (note) note.hidden = ov.style === 'bease';
    const sc = $('#ovScale');
    if (sc) {
      sc.value = String(ov.scale);
      sc.style.setProperty('--fill', Math.round((ov.scale - 75) / 75 * 100) + '%');
      sc.setAttribute('aria-valuetext', ov.scale + '%');
    }
    const scv = $('#ovScaleVal'); if (scv) scv.textContent = ov.scale + '%';
    const rd = $('#ovRadius');
    if (rd) {
      rd.value = String(ov.radius);
      rd.style.setProperty('--fill', Math.round(ov.radius / 24 * 100) + '%');
      rd.setAttribute('aria-valuetext', ov.radius + ' px');
    }
    const rdv = $('#ovRadiusVal'); if (rdv) rdv.textContent = ov.radius + ' px';
    const lg = $('#ovLogo'); if (lg) { lg.checked = ov.logo; lg.setAttribute('aria-checked', ov.logo ? 'true' : 'false'); }
    const sh = $('#ovShadow'); if (sh) { sh.checked = ov.shadow; sh.setAttribute('aria-checked', ov.shadow ? 'true' : 'false'); }
    renderOverlayPreview(ov);
  }

  function initOverlayEvents() {
    const bindRadioGroup = (sel, attr, onPick) => {
      const btns = $$(sel);
      btns.forEach(b => {
        if (b.dataset.ovBound === '1') return;
        b.dataset.ovBound = '1';
        b.addEventListener('click', () => onPick(b.dataset[attr]));
        b.addEventListener('keydown', (ev) => {
          if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End'].indexOf(ev.key) < 0) return;
          ev.preventDefault();
          const i = btns.indexOf(b);
          let ni = i;
          if (ev.key === 'Home') ni = 0;
          else if (ev.key === 'End') ni = btns.length - 1;
          else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') ni = (i - 1 + btns.length) % btns.length;
          else ni = (i + 1) % btns.length;
          btns[ni].focus();
          onPick(btns[ni].dataset[attr]);
        });
      });
    };
    const setOv = (key, val) => {
      if ((prefs[key] || '') === val) { syncOverlayUI(); return; }
      unlockAudio();
      sfx('select');
      persistPrefs({ [key]: val });
    };
    bindRadioGroup('#ovStyleGrid [data-overlay-style]', 'overlayStyle', (v) => setOv('overlay_style', v === 'bease' ? 'bease' : 'classic'));
    bindRadioGroup('#wizOverlayGrid [data-wiz-overlay]', 'wizOverlay', (v) => setOv('overlay_style', v === 'bease' ? 'bease' : 'classic'));
    bindRadioGroup('#ovThemeSeg [data-ov-theme]', 'ovTheme', (v) => setOv('overlay_theme', v));
    bindRadioGroup('#ovLangSeg [data-ov-lang]', 'ovLang', (v) => setOv('overlay_lang', v));
    bindRadioGroup('#ovPosSeg [data-ov-pos]', 'ovPos', (v) => setOv('overlay_position', v));
    const lg = $('#ovLogo');
    if (lg && lg.dataset.ovBound !== '1') {
      lg.dataset.ovBound = '1';
      lg.addEventListener('change', () => {
        sfx(lg.checked ? 'toggleOn' : 'toggleOff');
        persistPrefs({ overlay_logo: !!lg.checked });
      });
    }
    const sh = $('#ovShadow');
    if (sh && sh.dataset.ovBound !== '1') {
      sh.dataset.ovBound = '1';
      sh.addEventListener('change', () => {
        sfx(sh.checked ? 'toggleOn' : 'toggleOff');
        persistPrefs({ overlay_shadow: !!sh.checked });
      });
    }
    const bindRange = (sel, key, lo, hi, labelSel, fmt) => {
      const el = $(sel);
      if (!el || el.dataset.ovBound === '1') return;
      el.dataset.ovBound = '1';
      let before = null;
      const norm = (raw) => Math.max(lo, Math.min(hi, Math.round(Number(raw))));
      el.addEventListener('input', () => {
        if (!before) before = { ...prefs };
        const v = norm(el.value);
        prefs[key] = v;
        el.style.setProperty('--fill', Math.round((v - lo) / (hi - lo) * 100) + '%');
        el.setAttribute('aria-valuetext', fmt(v));
        const lab = $(labelSel); if (lab) lab.textContent = fmt(v);
        renderOverlayPreview(overlayPrefsEffective());
      });
      el.addEventListener('change', () => {
        const snap = before; before = null;
        const v = norm(el.value);
        sfx('tick');
        if (snap) { prefs[key] = v; persistPrefs({ [key]: v }, snap); }
        else persistPrefs({ [key]: v });
      });
    };
    bindRange('#ovScale', 'overlay_scale', 75, 150, '#ovScaleVal', (v) => v + '%');
    bindRange('#ovRadius', 'overlay_radius', 0, 24, '#ovRadiusVal', (v) => v + ' px');
  }

  // ------------------------------------------------------------------ guirnalda y bolas navideñas
  let garlandW = 0;
  function buildGarland() {
    const wire = $('#garlandWire'), bulbs = $('#garlandBulbs'), wrap = $('#garlandWrap');
    if (!wire || !bulbs || !wrap) return;
    const W = Math.max(360, Math.round(wrap.clientWidth || window.innerWidth || 1000));
    if (garlandW === W && bulbs.childElementCount) return;
    garlandW = W;
    const H = 92, yTop = 6, sag = 30;
    const swags = Math.max(3, Math.min(7, Math.round(W / 360)));
    const segW = W / swags;
    const yAt = (x) => {
      const u = Math.min(0.99999, Math.max(0, x / segW));
      const t = u - Math.floor(u);
      return yTop + sag * Math.sin(Math.PI * t);
    };
    let d = 'M 0 ' + yTop;
    for (let s = 0; s < swags; s++) {
      const x0 = s * segW, x1 = (s + 1) * segW, xm = (x0 + x1) / 2;
      d += ' Q ' + xm.toFixed(1) + ' ' + (yTop + sag * 2).toFixed(1) + ' ' + x1.toFixed(1) + ' ' + yTop;
    }
    wire.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    wire.setAttribute('preserveAspectRatio', 'none');
    wire.innerHTML =
      '<path d="' + d + '" fill="none" stroke="rgba(16,52,130,.28)" stroke-width="4.5" stroke-linecap="round" transform="translate(0,2.5)"/>' +
      '<path d="' + d + '" fill="none" stroke="#2a5db0" stroke-width="2.4" stroke-linecap="round"/>' +
      '<path d="' + d + '" fill="none" stroke="#9cc8ff" stroke-width="1" stroke-linecap="round" opacity=".75" transform="translate(0,-1)"/>';

    const palette = [
      ['#ffe07a', '#f0a500', 'rgba(255,200,70,.92)'],
      ['#8fc2ff', '#1f66ff', 'rgba(90,160,255,.92)'],
      ['#ff8a8a', '#d61f33', 'rgba(255,92,92,.88)'],
      ['#8fc2ff', '#1f66ff', 'rgba(90,160,255,.92)'],
      ['#ffffff', '#cfe3ff', 'rgba(225,238,255,.92)'],
      ['#ffe07a', '#f0a500', 'rgba(255,200,70,.92)'],
      ['#7cf0b8', '#0f9d74', 'rgba(90,230,165,.85)'],
      ['#ff8a8a', '#d61f33', 'rgba(255,92,92,.88)'],
    ];
    const n = Math.max(14, Math.round((W - 20) / 46));
    let html = '';
    for (let i = 0; i < n; i++) {
      const x = 10 + (W - 20) * (i + 0.5) / n;
      const y = yAt(x) + 2.5;
      const p = palette[i % palette.length];
      const delay = (-((i * 0.37) % 2.8)).toFixed(2);
      html += '<span class="bulb" style="left:' + x.toFixed(1) + 'px;top:' + y.toFixed(1) + 'px;--c:' + p[0] + ';--c2:' + p[1] + ';--g:' + p[2] + ';--d:' + delay + 's"></span>';
    }
    bulbs.innerHTML = html;

    // bolas colgantes: en los picos entre arcadas y en el centro de cada arcada
    const balls = [];
    for (let s = 1; s < swags; s++) {
      balls.push({ x: s * segW, y: yTop, len: 16 + ((s * 9) % 13), size: 23 + ((s * 5) % 8) });
    }
    for (let s = 0; s < swags; s++) {
      const cx = (s + 0.5) * segW;
      if (cx < 250) continue; // no tapar la marca ni el título en la esquina izquierda
      balls.push({ x: cx, y: yTop + sag, len: 9 + ((s * 7) % 9), size: 19 + ((s * 4) % 7) });
    }
    const ballBg = [
      'radial-gradient(circle at 34% 28%, #fff 0%, #ff8a8a 26%, #e0243a 62%, #8f0d20 100%)',
      'radial-gradient(circle at 34% 28%, #fffbe8 0%, #ffe07a 26%, #e0a41f 62%, #8a5a08 100%)',
      'radial-gradient(circle at 34% 28%, #fff 0%, #8fc2ff 26%, #2464ea 62%, #0b2f9a 100%)',
    ];
    let bh = '';
    balls.forEach((b, i) => {
      const sway = (4.6 + (i % 4) * 0.55).toFixed(2);
      const delay = (-(i * 0.9)).toFixed(2);
      bh += '<div class="xmas-ball" style="left:' + (b.x - 16).toFixed(1) + 'px;top:' + b.y.toFixed(1) + 'px;width:32px;--len:' + b.len + 'px;--bs:' + b.size + 'px;--sway:' + sway + 's;animation-delay:' + delay + 's">' +
        '<div class="xstring"></div><div class="xcap"></div><div class="xball" style="--bg:' + ballBg[i % ballBg.length] + '"></div></div>';
    });
    let oldBalls = wrap.querySelector('.xmas-balls');
    if (!oldBalls) { oldBalls = document.createElement('div'); oldBalls.className = 'xmas-balls'; wrap.appendChild(oldBalls); }
    oldBalls.innerHTML = bh;
  }

  let resizeTimer = 0;
  function onWinResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      positionIndicator();
      garlandW = 0;
      if (prefs.christmas) buildGarland(); else garlandW = 0;
      if (activeTab === 'monitor') drawSparkline();
    }, 120);
  }

  // ------------------------------------------------------------------ animaciones de la ventana
  const motionOff = () => document.documentElement.classList.contains('no-motion') || document.documentElement.classList.contains('anim-off')
    || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  function playOpenFx() {
    const root = document.documentElement;
    if (motionOff() || root.classList.contains('design-swap')) return;   // el cambio de diseño ya tiene la suya
    root.classList.add('fx-open');
    setTimeout(() => root.classList.remove('fx-open'), 1400);
  }

  function initWindowFx() {
    if (!SOLID) return;
    document.documentElement.classList.add('fx-solid');
    playOpenFx();
    document.addEventListener('click', (ev) => {
      const b = ev.target.closest && ev.target.closest('button, .btn, [role="tab"]');
      if (!b || motionOff() || b.disabled || b.closest('[data-design-toggle]')) return;
      b.classList.remove('fx-kick');
      void b.offsetWidth;   // reinicia la animación si se pulsa seguido
      b.classList.add('fx-kick');
      setTimeout(() => b.classList.remove('fx-kick'), 600);
    }, true);
  }

  // ------------------------------------------------------------------ intro
  function finishIntro(fromClick) {
    if (introFinished) return;
    introFinished = true;
    clearTimeout(introTimer);
    document.body.classList.remove('booting');
    document.body.classList.add('ready');
    if (!SOLID) playOpenFx();   // Solid la lanza nada más cargar; en Snow sale al irse la intro
    if (fromClick) { unlockAudio(); sfx('sparkle'); }
    setTimeout(() => { const i = $('#intro'); if (i) i.classList.add('gone'); }, 950);
    if (pendingFeedback) scheduleFeedback(1300);
    scheduleStartupUpdate();
    // primera apertura: asistente de configuración (tras desvanecerse la intro; Solid no tiene)
    setTimeout(maybeOpenWizard, SOLID ? 0 : 1250);
  }
  function maybeOpenWizard() {
    if (state && !state.setup_done && !wizard.open) openWizard(true);
  }
  let introDataReady = false;
  function setShellInert(on) {
    for (const el of $$('.topbar, main, .footer')) el.inert = on;
  }
  // Se engancha antes de cargar datos: un clic salta la intro aunque el servidor aún no haya respondido.
  function initIntroSkip() {
    const intro = $('#intro');
    if (!intro) return;
    const skip = () => {
      if (introFinished) return;
      document.body.classList.add('intro-skipped');
      // sin datos todavía: se ve la interfaz pero no se puede tocar (ni suena con las preferencias por defecto)
      if (!introDataReady) setShellInert(true);
      finishIntro(introDataReady);
    };
    intro.addEventListener('pointerdown', (ev) => { ev.preventDefault(); skip(); });
    const onKey = (ev) => {
      if (introFinished) { window.removeEventListener('keydown', onKey); return; }
      if (ev.key === 'Enter' || ev.key === ' ' || ev.key === 'Escape') { ev.preventDefault(); skip(); window.removeEventListener('keydown', onKey); }
    };
    window.addEventListener('keydown', onKey);
  }
  function runIntro() {
    introDataReady = true;
    setShellInert(false);
    // viniendo del otro diseño no se repite la intro: se destapa
    if (document.documentElement.classList.contains('design-swap')) { document.body.classList.add('intro-skipped'); finishIntro(false); setTimeout(uncoverDesign, 120); return; }
    // saltada durante la carga: el asistente esperaba a tener el estado
    if (introFinished) { setTimeout(maybeOpenWizard, 700); return; }
    if (!$('#intro') || document.documentElement.classList.contains('no-motion')) { finishIntro(false); return; }
    introTimer = setTimeout(() => finishIntro(false), 2350);
  }

  // ------------------------------------------------------------------ pestañas
  function positionIndicator() {
    const ind = $('#tabIndicator'), act = $('#tabs .tab.active');
    if (!ind || !act) return;
    ind.style.width = act.offsetWidth + 'px';
    ind.style.transform = 'translateX(' + act.offsetLeft + 'px)';
  }

  function switchTab(name, opts = {}) {
    const tab = $('#tabs .tab[data-tab="' + name + '"]');
    const panel = $('#panel-' + name);
    if (!tab || !panel) return;
    if (!opts.silent && activeTab === name) { positionIndicator(); return; }
    closeDropdown(true);
    closePopover(true);
    activeTab = name;
    $$('#tabs .tab').forEach(t => {
      const on = t === tab;
      t.classList.toggle('active', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
    });
    $$('main .panel').forEach(p => p.classList.toggle('active', p === panel));
    panel.scrollTop = 0;
    if (name === 'settings') {
      if (SOLID) {
        // Gráficos de Solid: también lleva los modos recomendados y las configuraciones guardadas.
        if (!presetsList.length) loadPresets(); else renderPresetGrids();
        loadCustomConfigs();
      } else loadMenyooCaps();
    }
    if (name === 'launchers') { loadVodkaStatus(); loadLaunchers(); }
    if (name === 'appearance') { loadMenyooCaps(); syncDsUi(); }
    positionIndicator();
    if (name === 'home') { if (!hwReport) loadHardware(false); if (!presetsLoaded) loadPresets(); }
    if (name === 'mods') loadMods();
    if (name === 'backups') { loadSaves(); if (!backupsLoaded) loadBackups(); else renderBackups(); }
    if (name === 'updates') { if (!updatesData) loadUpdatesData(); loadVodkaStatus(); if (!SOLID) loadLaunchers(); }
    if (name === 'freedom') { if (!rawLoaded) loadRaw(); applyF10Filter(); }
    if (name === 'monitor') { if (SOLID && !hwReport) loadHardware(false); renderMonitor(state && state.log); }
    if (name === 'online' || name === 'friends') loadOnline(true);
    if (name === 'online' && onlineSubMode === 'sixm') loadSixm(true);
    recordView();
  }

  // ------------------------------------------------------------------ atrás y adelante (botones laterales del ratón)
  const NAV_MAX = 50;
  const navBack = [], navForward = [];
  let navHere = null, navMoving = false;

  function currentView() {
    let sub = '';
    if (activeTab === 'online') sub = onlineSubMode;
    else if (activeTab === 'mods') sub = $('#modsSegExplore')?.getAttribute('aria-pressed') === 'true' ? 'explore' : 'local';
    return { tab: activeTab, sub };
  }

  function recordView() {
    if (navMoving) return;
    const view = currentView();
    if (navHere && navHere.tab === view.tab && navHere.sub === view.sub) return;
    if (navHere) {
      navBack.push(navHere);
      if (navBack.length > NAV_MAX) navBack.shift();
      navForward.length = 0;
    }
    navHere = view;
  }

  function showView(view) {
    navMoving = true;
    try {
      switchTab(view.tab);
      if (view.tab === 'online') $('.online-subtab[data-online-mode="' + view.sub + '"]')?.click();
      if (view.tab === 'mods') $(view.sub === 'explore' ? '#modsSegExplore' : '#modsSegLocal')?.click();
    } finally { navMoving = false; }
  }

  function navigateHistory(step) {
    if ($('#modal')?.classList.contains('show')) { if (step < 0) closeModal(); return; }
    if ($('.modal.show, .wizard.show, .curdlg:not([hidden]), #launchVeil.show')) return;  // con un diálogo abierto no se cambia la página de detrás
    const from = step < 0 ? navBack : navForward, to = step < 0 ? navForward : navBack;
    if (!from.length) return;
    const view = from.pop();
    to.push(navHere);
    navHere = view;
    showView(view);
  }

  function initHistoryNav() {
    navHere = currentView();
    // 3 = atrás, 4 = adelante; se anulan los tres eventos para que WebView2 no navegue por su cuenta
    for (const type of ['mousedown', 'mouseup', 'auxclick']) {
      window.addEventListener(type, (ev) => {
        if (ev.button !== 3 && ev.button !== 4) return;
        ev.preventDefault();
        if (type === 'mouseup') navigateHistory(ev.button === 3 ? -1 : 1);
      }, true);
    }
    window.addEventListener('keydown', (ev) => {
      if (ev.key !== 'BrowserBack' && ev.key !== 'BrowserForward') return;
      ev.preventDefault();
      navigateHistory(ev.key === 'BrowserBack' ? -1 : 1);
    });
  }

  function initTabs() {
    const tabs = $('#tabs');
    if (!tabs) return;
    document.addEventListener('bease:tabs-resized', () => {
      const ind = $('#tabIndicator');
      if (!ind) return;
      ind.style.transition = 'none';
      positionIndicator();
      void ind.offsetWidth;
      ind.style.transition = '';
    });
    // La tarjeta de rendimiento solo se pliega en Snow (Solid no tiene el botón).
    const perfCard = $('#perfCard'), perfToggle = $('#btnPerfToggle');
    if (perfCard && perfToggle) {
      const openPerf = open => {
        perfCard.classList.toggle('collapsed', !open);
        perfToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      };
      perfToggle.addEventListener('click', () => openPerf(perfCard.classList.contains('collapsed')));
      // El buscador puede llevar a algo de dentro: se despliega antes de desplazarse.
      document.addEventListener('bease:search-go', e => { if (perfCard.contains(e.detail)) openPerf(true); });
    }
    // En ventanas estrechas el menú de Solid queda solo con iconos: el nombre se ve al pasar el ratón.
    if (SOLID) $$('#tabs .tab').forEach(el => { el.title = el.textContent.replace(/\s+/g, ' ').trim(); });
    // El buscador necesita pintado lo que normalmente se carga al abrir cada pestaña.
    document.addEventListener('bease:search-open', () => {
      if (!rawLoaded) loadRaw();
      if (!updatesData) loadUpdatesData();
      if (!presetsLoaded) loadPresets();
      loadMods(); loadLaunchers();
    });
    tabs.addEventListener('click', (ev) => {
      const t = ev.target instanceof Element ? ev.target.closest('.tab[data-tab]') : null;
      if (t) switchTab(t.dataset.tab);
    });
    tabs.addEventListener('keydown', (ev) => {
      // El menú de Solid es vertical.
      const next = ev.key === 'ArrowRight' || (SOLID && ev.key === 'ArrowDown');
      if (!next && ev.key !== 'ArrowLeft' && !(SOLID && ev.key === 'ArrowUp')) return;
      const list = $$('#tabs .tab');
      const i = list.indexOf(document.activeElement);
      if (i < 0) return;
      ev.preventDefault();
      const ni = (i + (next ? 1 : -1) + list.length) % list.length;
      list[ni].focus();
      switchTab(list[ni].dataset.tab);
    });
    const goF = $('#btnGoFreedom'); if (goF) goF.addEventListener('click', () => switchTab('freedom'));
    const goM = $('#btnGoMonitor'); if (goM) goM.addEventListener('click', () => switchTab('monitor'));
    window.addEventListener('resize', onWinResize, { passive: true });
  }

  // ------------------------------------------------------------------ modal
  function openModal(opts) {
    const m = $('#modal');
    if (!m) return;
    const t0 = (s0) => (typeof window.BeaseI18n === 'object' && window.BeaseI18n ? window.BeaseI18n.translate(String(s0), LANG) : String(s0));
    const t = $('#modalTitle'), x = $('#modalText'), ok = $('#modalConfirm'), cancel = $('#modalCancel');
    if (t) t.textContent = t0(opts.title || '¿Seguro?');
    if (x) x.textContent = opts.text || '';
    if (ok) ok.textContent = t0(opts.confirm || 'Confirmar');
    if (cancel) cancel.textContent = t0(opts.cancel || 'Cancelar');
    modalAction = typeof opts.onConfirm === 'function' ? opts.onConfirm : null;
    m.classList.add('show');
    m.setAttribute('aria-hidden', 'false');
    setTimeout(() => { try { if (ok) ok.focus({ preventScroll: true }); } catch (_) { /* noop */ } }, 70);
  }
  function closeModal() {
    const m = $('#modal');
    if (!m || !m.classList.contains('show')) { modalAction = null; return; }
    m.classList.remove('show');
    m.setAttribute('aria-hidden', 'true');
    modalAction = null;
  }
  function initModal() {
    const m = $('#modal');
    if (!m) return;
    const ok = $('#modalConfirm'), cancel = $('#modalCancel');
    if (ok) ok.addEventListener('click', () => {
      const act = modalAction;
      closeModal();
      if (act) { try { act(); } catch (_) { /* noop */ } }
    });
    if (cancel) cancel.addEventListener('click', () => closeModal());
    m.addEventListener('pointerdown', (ev) => { if (ev.target === m) closeModal(); });
  }

  // ------------------------------------------------------------------ ventana nativa
  function hostApi(name, ...args) {
    try {
      if (window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function') {
        return window.pywebview.api[name](...args);
      }
    } catch (_) { /* noop */ }
    return null;
  }

  let lastWindowIconAccent = '';
  function windowIconAccent() {
    return /^#[0-9a-f]{6}$/.test(prefs.accent || '') ? prefs.accent : themeAccent(prefs.theme);
  }
  function syncWindowIcon(force) {
    const accent = windowIconAccent();
    if (!force && accent === lastWindowIconAccent) return;
    const p = hostApi('set_theme_icon', accent);
    if (p === null || p === undefined) return;
    lastWindowIconAccent = accent;
    if (typeof p.then === 'function') p.catch(() => { /* host sin set_theme_icon */ });
  }


  function closeApp() {
    const go = () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || typeof api.close !== 'function') { toast('Cierra esta ventana para salir de Bease.', ''); return; }
      const root = document.documentElement;
      if (root.classList.contains('fx-close')) return;   // ya se está cerrando
      const animate = !motionOff();
      if (animate) {
        root.classList.remove('fx-open'); root.classList.add('fx-close');
        // el fondo de la ventana es nativo: se funde a la vez; con otros efectos, hacia el final
        hostApi('fade_close', 520, root.getAttribute('data-win-fx') === 'fundido' ? 0 : 0.3);
      }
      // si la ventana no llega a cerrarse, la interfaz vuelve
      setTimeout(() => {
        Promise.resolve(hostApi('close')).catch(() => root.classList.remove('fx-close'));
        setTimeout(() => root.classList.remove('fx-close'), 2500);
      }, animate ? 540 : 0);
    };
    if (state && !state.game_running && isDirty()) {
      openModal({
        title: '¿Cerrar Bease?',
        text: 'Tienes cambios sin guardar en la configuración. Si cierras ahora se descartarán.\n\n' + changeLines(draftChanges()),
        confirm: 'Cerrar de todos modos', cancel: 'Seguir aquí', onConfirm: go,
      });
    } else go();
  }

  // ventana: maximizar, F11 y estirar desde los bordes (solo en la ventana propia de Bease)
  let windowMode = 'preset';
  const isBigWindow = () => windowMode === 'max' || windowMode === 'full';

  function showWindowMode(mode) {
    if (typeof mode !== 'string') return;
    windowMode = mode;
    const big = isBigWindow();
    document.body.classList.toggle('win-max', big);
    const b = $('#winMax'); if (b) b.title = big ? 'Restaurar ventana' : 'Pantalla completa';
    const w = $('#btnWizFull'); if (w) w.textContent = big ? 'Restaurar ventana' : 'Pantalla completa';
    syncWinMode();
  }

  async function windowCall(name, arg) {
    const a = window.pywebview && window.pywebview.api;
    if (!a || typeof a[name] !== 'function') return;
    try { showWindowMode(await (arg === undefined ? a[name]() : a[name](arg))); } catch (_) { /* la ventana se esta cerrando */ }
  }

  function bindWindowDrag(drag) {
    let lastDown = 0, lastX = 0, lastY = 0;
    drag.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0 || !document.body.classList.contains('host')) return;
      if (ev.target.closest('[data-design-toggle]')) return;   // el icono no arrastra: cambia de diseño
      ev.preventDefault();
      // doble clic de verdad: rapido y sin que la ventana se haya movido entre los dos
      const still = Math.abs(ev.screenX - lastX) + Math.abs(ev.screenY - lastY) < 6;
      if (ev.timeStamp - lastDown < 400 && still && prefs.ui_resize === true) { lastDown = 0; windowCall('toggle_maximize'); return; }
      lastDown = ev.timeStamp; lastX = ev.screenX; lastY = ev.screenY;
      if (!isBigWindow()) { hostApi('start_drag'); return; }
      const x = ev.screenX, y = ev.screenY;
      const move = (e) => {
        if (Math.abs(e.screenX - x) + Math.abs(e.screenY - y) < 6) return;
        stop();
        showWindowMode('preset');
        windowCall('start_drag');   // devuelve el modo real (preset o estirada)
      };
      const stop = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', stop); };
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', stop);
    });
  }

  function initWindowControls() {
    // Snow arrastra por #tbDrag; Solid además por la marca del menú lateral (data-drag).
    new Set([$('#tbDrag'), ...$$('[data-drag]')].filter(Boolean)).forEach(bindWindowDrag);
    $$('.win-grip').forEach(g => g.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      windowCall('start_resize', g.dataset.edge);
    }));
    ['#winMax', '#btnWizFull'].forEach(sel => { const b = $(sel); if (b) b.addEventListener('click', () => windowCall('toggle_maximize')); });
    window.addEventListener('keydown', (ev) => {
      if (ev.key !== 'F11' || !document.body.classList.contains('can-resize')) return;
      ev.preventDefault();
      windowCall('toggle_fullscreen');
    });
    const bMin = $('#winMin'), bClose = $('#winClose');
    if (bMin) bMin.addEventListener('click', () => { hostApi('minimize'); });
    if (bClose) bClose.addEventListener('click', closeApp);
    window.addEventListener('pywebviewready', () => {
      document.body.classList.add('host');
      hostApi('fade_open', motionOff() ? 0 : 260);
      syncWindowIcon(true);
      windowCall('window_state');
      setTimeout(() => { positionIndicator(); }, 80);
    });
  }

  // ------------------------------------------------------------------ perfil y lanzamiento
  const profileName = () => ({ x: 'Series X', s: 'Series S', ps5: 'PS5 Pro' })[profile];

  function setProfile(p, silent = false) {
    profile = p === 's' || p === 'ps5' ? p : 'x';
    $$('#profileSeg .seg-btn').forEach(b => {
      const on = b.dataset.profile === profile;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    try { localStorage.setItem('bease.profile', profile); } catch (_) { /* noop */ }
    renderLaunchState();
    if (!silent) { /* el sonido lo pone la delegación (data-sfx=toggle) */ }
  }

  // El último perfil jugado lo guarda el servidor: sin esto, abrir y darle a Jugar quitaría PS5 Pro.
  let lastConsoleApplied = false;
  function renderLaunchState() {
    if (!state) return;
    if (!lastConsoleApplied) {
      lastConsoleApplied = true;
      if (state.last_console && state.last_console !== profile) { setProfile(state.last_console, true); return; }
    }
    const running = !!state.game_running;
    const lab = $('#launchLabel'), btn = $('#btnLaunch'), sub = $('#btnLaunch .btn-labels small');
    const lbl = profileName();
    const lname = launcherName();
    if (lab) lab.textContent = launching ? 'Lanzando…' : (running ? lname + ' en ejecución' : 'Jugar · ' + lbl + (onlineActive() ? ' · Online' : ''));
    const hrs = $('#playHours');
    if (hrs) {
      const mins = Math.floor(((state && state.playtime_s) || 0) / 60);
      hrs.textContent = mins < 60 ? mins + ' min' : Math.floor(mins / 60) + ' h ' + (mins % 60) + ' m';
    }
    if (sub) sub.textContent = launching ? 'Preparando el lanzador' : SOLID ? launcherLabel() : launcherLabel() + ' · clima dinámico';
    if (btn) { btn.disabled = running || launching; btn.classList.toggle('busy', launching); }
    const stop = $('#btnStop'); if (stop) stop.disabled = !running && !launching;
    const cb = $('#btnHomeCheats');
    if (cb) {
      const online = onlineActive();
      cb.disabled = running || launching || online;
      cb.title = online
        ? 'En una sala online los cheats los controla la sala, no este botón.'
        : 'Activa el menú completo de Menyoo al jugar en solitario.';
      const lab = $('#homeCheatsLabel');
      const st = onlineState && (onlineState.room || onlineState.pending_join);
      if (lab) lab.textContent = !online ? 'Cheats: ' + (homeCheatsOn ? 'ON' : 'OFF')
        : st && typeof st.cheats === 'boolean' ? 'Cheats de la sala: ' + (st.cheats ? 'ON' : 'OFF') : 'Cheats: según la sala';
    }
  }

  let homeCheatsOn = localStorage.getItem('bease.homeCheats') === '1';
  function renderHomeCheats() {
    const cb = $('#btnHomeCheats'), lab = $('#homeCheatsLabel');
    if (cb) cb.setAttribute('aria-pressed', homeCheatsOn ? 'true' : 'false');
    if (lab) lab.textContent = 'Cheats: ' + (homeCheatsOn ? 'ON' : 'OFF');
    const box = $('#roomCheats');
    if (box) box.checked = homeCheatsOn;
  }
  function initHomeCheats() {
    renderHomeCheats();
    const cb = $('#btnHomeCheats');
    if (cb) cb.addEventListener('click', () => {
      homeCheatsOn = !homeCheatsOn;
      localStorage.setItem('bease.homeCheats', homeCheatsOn ? '1' : '0');
      renderHomeCheats();
      toast(homeCheatsOn ? 'Cheats activados para la próxima partida en solitario.' : 'Cheats desactivados.', homeCheatsOn ? 'good' : '');
    });
  }

  function setLaunchVeil(on) {
    const v = $('#launchVeil');
    if (!v) return;
    v.classList.toggle('show', !!on);
    v.setAttribute('aria-hidden', on ? 'false' : 'true');
  }

  function resetLaunchVeil(lbl) {
    const card = $('#launchVeil .launch-card');
    if (card) card.classList.remove('success', 'error');
    const t = $('#launchTitle'), s = $('#launchSub');
    if (t) t.textContent = 'Iniciando ' + launchNameUpper();
    if (s) s.textContent = SOLID ? 'Perfil ' + lbl : 'Perfil ' + lbl + ' · clima dinámico';
    $$('#launchSteps .lstep').forEach((el, i) => {
      el.classList.remove('done'); el.classList.toggle('active', i === 0);
      if (i === 1) { const tx = el.querySelector('span:last-child'); if (tx) tx.textContent = 'Arrancando ' + launchNameUpper(); }
    });
    const bar = $('#launchBarFill'); if (bar) bar.style.width = '8%';
  }

  function setVeilStep(activeIdx, pct, title, sub) {
    $$('#launchSteps .lstep').forEach((el, i) => {
      el.classList.toggle('done', i < activeIdx);
      el.classList.toggle('active', i === activeIdx);
    });
    const bar = $('#launchBarFill'); if (bar && pct != null) bar.style.width = pct + '%';
    if (title) { const t = $('#launchTitle'); if (t) t.textContent = title; }
    if (sub) { const s = $('#launchSub'); if (s) s.textContent = sub; }
  }

  function failLaunch(msg) {
    const card = $('#launchVeil .launch-card');
    if (card) { card.classList.remove('success'); card.classList.add('error'); }
    const t = $('#launchTitle'), s = $('#launchSub'), bar = $('#launchBarFill');
    if (t) t.textContent = 'No se pudo iniciar';
    if (s) s.textContent = msg;
    if (bar) bar.style.width = '100%';
    sfx('error');
    toast(msg, 'bad');
    launching = false;
    renderLaunchState();
    setTimeout(() => {
      setLaunchVeil(false);
      const c = $('#launchVeil .launch-card'); if (c) c.classList.remove('error');
    }, 3600);
  }

  async function launchGame() {
    if (launching || !state) return;
    if (state.game_running) { toast(launcherName() + ' ya está abierto.', ''); sfx('tick'); return; }
    const mm = state.menyoo || (onlineState && onlineState.menyoo) || null;
    if (onlineActive() && mm && mm.installed === false) {
      toast('Menyoo DX12 es obligatorio para jugar online. Instálalo en mods desde Bease.', 'bad');
      sfx('error');
      switchTab('online');
      setTimeout(() => {
        const gate = $('#onlineMenyooGate');
        if (gate) {
          try { gate.scrollIntoView({ block: 'nearest' }); } catch (_) { /* noop */ }
          const btn = $('#onlineMenyooGate [data-menyoo-install]');
          if (btn && !btn.disabled) { try { btn.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
        }
      }, 80);
      return;
    }
    const lbl = profileName();
    launching = true;
    renderLaunchState();
    resetLaunchVeil(lbl);
    setLaunchVeil(true);
    sfx('launch');
    const sleep = (ms) => new Promise(res => setTimeout(res, ms));
    try {
      await sleep(500);
      setVeilStep(1, 34);
      const launchBody = { console: profile };
      if (!onlineActive()) launchBody.cheats = homeCheatsOn;
      const r = await api('/api/launch', 'POST', launchBody);
      if (!r || !r.ok) { failLaunch((r && (r.message || r.error)) || ('No se pudo lanzar ' + launcherName() + '.')); return; }
      await sleep(480);
      setVeilStep(2, 58, 'Arrancando ' + launchNameUpper());
      let up = false;
      for (let i = 0; i < 40; i++) {
        await sleep(750);
        const st = await api('/api/state');
        if (st && st.ok) {
          adoptState(st);
          if (st.game_running) { up = true; break; }
          if (i === 5) { const bar = $('#launchBarFill'); if (bar) bar.style.width = '72%'; }
          if (i === 12) {
            const bar = $('#launchBarFill'); if (bar) bar.style.width = '82%';
            const s = $('#launchSub'); if (s) s.textContent = 'Cargando el juego · ' + profileName();
          }
          if (i === 22) { const bar = $('#launchBarFill'); if (bar) bar.style.width = '92%'; }
        }
      }
      if (!up) {
        failLaunch(launcherName() + ' tardó demasiado en aparecer. Revisa el lanzador o espera unos segundos.');
        setTimeout(() => refreshState(false), 1500);
        return;
      }
      setVeilStep(3, 100, launchNameUpper() + ' en marcha', profileName() + (SOLID ? '' : ' · clima dinámico') + ' · buena partida');
      const card = $('#launchVeil .launch-card'); if (card) card.classList.add('success');
      sfx('launchDone');
      if (window.BeaseFX) window.BeaseFX.celebrate();
      await sleep(1750);
      setLaunchVeil(false);
      launching = false;
      await refreshState(false);
      renderAll();
    } catch (err) {
      failLaunch('Error inesperado al lanzar: ' + err);
    }
  }

  function stopGame() {
    if (!state || !state.game_running) { toast(launcherName() + ' no está abierto.', ''); sfx('tick'); return; }
    const lname = launcherName();
    openModal({
      title: '¿Detener ' + lname + '?',
      text: 'Se pedirá a ' + lname + ' que se cierre de forma normal. Si tienes una partida en curso, guárdala antes.',
      confirm: 'Detener juego', cancel: 'Cancelar',
      onConfirm: async () => {
        sfx('stop');
        const r = await api('/api/stop', 'POST', {});
        if (r && r.ok) {
          toast(r.message || (lname + ' se está cerrando.'), 'good');
          setTimeout(() => refreshState(false), 1100);
          setTimeout(() => refreshState(false), 3200);
        } else {
          toast((r && r.message) || ('No se pudo detener ' + lname + '.'), 'bad');
          sfx('error');
        }
      },
    });
  }

  // el atajo del mando: lo mismo que Jugar, salvo que haya una ventana esperando respuesta
  window.BeasePlay = () => {
    if (!state || launching || $('.modal.show, .wizard.show, .curdlg:not([hidden]), #launchVeil.show')) return;
    switchTab('home');
    launchGame();
  };

  function initLaunchEvents() {
    const b = $('#btnLaunch'); if (b) b.addEventListener('click', launchGame);
    const s = $('#btnStop'); if (s) s.addEventListener('click', stopGame);
    const skip = $('#launchSkip'); if (skip) skip.addEventListener('click', () => setLaunchVeil(false));
    $$('#profileSeg .seg-btn').forEach(btn => btn.addEventListener('click', () => {
      lastConsoleApplied = true;
      setProfile(btn.dataset.profile);
      // Se guarda al elegir (no solo al jugar): el puerto cambia en cada arranque y localStorage se pierde.
      api('/api/console', 'POST', { console: profile });
    }));
    let saved = 'x';
    try { saved = localStorage.getItem('bease.profile') || 'x'; } catch (_) { /* noop */ }
    setProfile(saved, true);
    lastConsoleApplied = false;
  }

  // ------------------------------------------------------------------ errores visuales
  // Cada entrada es un fallo conocido y el ajuste que lo arregla; `ok` son los valores con los que ya no ocurre.
  const VISUAL_FIXES = [
    { id: 'gi_flicker', label: 'Las sombras parpadean', key: 'global_illumination_quality', value: 'high', ok: ['high', 'ultra'],
      text: 'Ocurre con la iluminación global (GI) en Low. La solución es ponerla en High.' },
    { id: 'dark_edges', label: 'Salen bloques cuadrados en los bordes de la pantalla', key: 'dark_edges', value: 'on', ok: ['on'],
      text: 'Pasa cuando «Dark screen edges» está en Off (opción experimental). La solución es ponerlo en On.' },
    { id: 'tex_blur', label: 'Las texturas se ven borrosas', key: 'texture_detail', value: 'full', ok: ['full'],
      text: 'Pasa cuando «Texture detail» baja uno o dos niveles. La solución es ponerlo en Full.' },
    { id: 'mip_bias', label: 'Todo se ve borroso, como desenfocado', key: 'manual_mip_bias', value: '0', ok: ['0', '-0.5', '-1', '-2'],
      text: 'Pasa cuando «Texture level bias» es mayor que 0 (más borroso). La solución es dejarlo en 0.' },
    { id: 'motion_smear', label: 'Se ve borroso o con estelas al mover la cámara', key: 'motion_blur', value: 'off', ok: ['off'],
      text: 'Es el desenfoque de movimiento (motion blur). La solución es ponerlo en Off.' },
    { id: 'popin', label: 'Los objetos y la hierba aparecen de golpe a lo lejos', key: 'draw_scale', value: '100%', ok: ['100%', '125%', '150%'],
      text: 'Pasa cuando «Draw distance scale» está por debajo de 100%: los objetos y la hierba se dibujan más cerca. La solución es ponerlo en 100%.' },
    { id: 'empty_street', label: 'Hay pocos coches o la calle se ve vacía', key: 'traffic_density', value: '100%', ok: ['100%', '125%', '150%'],
      text: 'Pasa cuando «Traffic density» está por debajo de 100%. La solución es ponerla en 100%.' },
    { id: 'car_tex', label: 'Los coches tienen texturas feas o planas', key: 'vehicle_max_texture_quality', value: 'ultra', ok: ['high', 'ultra'],
      text: 'Pasa cuando «Vehicle texture limit» está en Low o Medium. La solución es ponerlo en Ultra.' },
    { id: 'shadow_pix', label: 'Las sombras del sol salen pixeladas o cortadas', key: 'directional_shadow_quality', value: 'high', ok: ['high', 'ultra'],
      text: 'Pasa cuando «Sun shadow quality» está en Low o Medium. La solución es ponerla en High.' },
  ];

  function visualFixPicked() {
    const sel = $('#visualFixSelect');
    return VISUAL_FIXES.find(f => sel && f.id === sel.value) || null;
  }

  function renderVisualFix() {
    const out = $('#visualFixText'), btn = $('#visualFixApply');
    if (!out || !btn) return;
    const tr = (s) => window.BeaseI18n ? window.BeaseI18n.translate(s, LANG) : s;
    const fix = visualFixPicked();
    let note = '', can = false;
    if (fix) {
      const cur = state && state.settings ? String(state.settings[fix.key] || '') : '';
      if (!state) note = 'Todavía no se han leído tus ajustes.';
      else if (fix.ok.includes(cur)) note = 'Ya lo tienes aplicado. Si sigue pasando, la causa es otra.';
      else if (state.game_running) note = 'Cierra VODKA para aplicar la solución.';
      else can = true;
      out.textContent = tr(fix.text) + (note ? '\n\n' + tr(note) : '');
    } else out.textContent = '';
    btn.disabled = !can;
  }

  function setVisualFixOpen(open) {
    const m = $('#visualFixModal'), sel = $('#visualFixSelect');
    if (!m || !sel) return;
    if (open) {
      const tr = (s) => window.BeaseI18n ? window.BeaseI18n.translate(s, LANG) : s;
      sel.innerHTML = '';
      sel.add(new Option(tr('Elige el error…'), ''));
      VISUAL_FIXES.forEach(f => sel.add(new Option(tr(f.label), f.id)));
      renderVisualFix();
    }
    m.classList.toggle('show', open);
    m.setAttribute('aria-hidden', open ? 'false' : 'true');
  }

  async function applyVisualFix() {
    const fix = visualFixPicked();
    if (!fix || !state || state.game_running) return;
    const btn = $('#visualFixApply');
    btn.disabled = true;
    const r = await api('/api/settings', 'POST', { changes: { [fix.key]: fix.value } });
    if (!r || !r.ok) { toast((r && (r.error || r.message)) || 'No se pudieron guardar los ajustes.', 'bad'); sfx('error'); renderVisualFix(); return; }
    // si hay cambios sin guardar en Ajustes, se conservan
    const dirty = isDirty();
    if (dirty) draft[fix.key] = fix.value;
    await refreshState(!dirty);
    if (dirty) { syncDropdownKey(fix.key); updateDirtyUI(); }
    setVisualFixOpen(false);
    toast('Solución aplicada. Se verá al abrir el juego.', 'good');
    sfx('save');
  }

  function setHelperOpen(open) {
    const m = $('#helperModal');
    if (!m) return;
    m.classList.toggle('show', open);
    m.setAttribute('aria-hidden', open ? 'false' : 'true');
  }

  function initHelperEvents() {
    const on = (sel, fn) => { const el = $(sel); if (el) el.addEventListener('click', fn); };
    on('#btnHelper', () => setHelperOpen(true));
    $$('[data-go-tab]').forEach(b => b.addEventListener('click', () => {
      const tab = $('#tabs .tab[data-tab="' + b.dataset.goTab + '"]');
      if (tab) tab.click();
    }));
    on('#helperClose', () => setHelperOpen(false));
    on('#helperSetup', () => { setHelperOpen(false); openWizard(false); });
    on('#helperProblems', () => {
      setHelperOpen(false);
      switchTab('monitor');
      setTimeout(() => $('#monSolver')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 350);
    });
    on('#helperOptimize', () => {
      setHelperOpen(false);
      switchTab('monitor');
      setTimeout(() => {
        $('#monOptimize')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        scanOptimize();
      }, 350);
    });
    const m = $('#helperModal');
    if (m) m.addEventListener('click', (ev) => { if (ev.target === m) setHelperOpen(false); });
    document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && m && m.classList.contains('show')) setHelperOpen(false); });
  }

  function initVisualFixEvents() {
    initHelperEvents();
    initUiSizeEvents();
    const open = $('#btnVisualFix'); if (open) open.addEventListener('click', () => setVisualFixOpen(true));
    const close = $('#visualFixClose'); if (close) close.addEventListener('click', () => setVisualFixOpen(false));
    const sel = $('#visualFixSelect'); if (sel) sel.addEventListener('change', renderVisualFix);
    const ok = $('#visualFixApply'); if (ok) ok.addEventListener('click', applyVisualFix);
    const m = $('#visualFixModal'); if (m) m.addEventListener('click', (ev) => { if (ev.target === m) setVisualFixOpen(false); });
    document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && m && m.classList.contains('show')) setVisualFixOpen(false); });
  }

  // ------------------------------------------------------------------ guardar / descartar
  async function saveSettings() {
    if (!state) return;
    if (state.game_running) { toast('Cierra VODKA antes de guardar la configuración.', 'bad'); sfx('error'); return; }
    const changes = diffChanges();
    const streamChanged = draftStream !== (state.stream_budget ?? 2600);
    if (!Object.keys(changes).length && !streamChanged) { sfx('tick'); return; }
    if (streamChanged) {
      const v = Number(draftStream);
      if (!Number.isFinite(v) || v < 1024 || v > 8192) {
        toast('El stream budget debe ser un número entre 1024 y 8192 MB.', 'bad');
        sfx('error');
        return;
      }
    }
    const msgs = [];
    if (Object.keys(changes).length) {
      const r = await api('/api/settings', 'POST', { changes });
      if (!r || !r.ok) {
        toast((r && (r.error || r.message)) || 'No se pudieron guardar los ajustes.', 'bad');
        sfx('error');
        return;
      }
      msgs.push(r.message || 'Ajustes guardados.');
    }
    if (streamChanged) {
      const r2 = await api('/api/stream_budget', 'POST', { value: Math.round(Number(draftStream)) });
      if (!r2 || !r2.ok) {
        toast((r2 && r2.message) || 'No se pudo guardar el stream budget.', 'bad');
        sfx('error');
        await refreshState(true);
        return;
      }
      msgs.push(r2.message || 'Stream budget actualizado.');
    }
    sfx('save');
    toast(msgs.join(' ') || 'Guardado.', 'good');
    if (window.BeaseFX) window.BeaseFX.burst(window.innerWidth / 2, window.innerHeight * 0.36, { count: 30, power: 470, life: 0.95 });
    await refreshState(true);
    if (SOLID) loadPresets(); // las tarjetas de modos están en la misma página: que no queden desfasadas
  }

  function discardChanges() {
    if (!state) return;
    syncSettingsUI(true);
    renderLaunchState();
    toast('Cambios descartados.', '');
  }

  function initSettingsEvents() {
    initVisualFixEvents();
    const save = $('#btnSave'); if (save) save.addEventListener('click', saveSettings);
    const disc = $('#btnDiscard'); if (disc) disc.addEventListener('click', discardChanges);
    const saveF = $('#btnSaveF10'); if (saveF) saveF.addEventListener('click', saveSettings);
    const discF = $('#btnDiscardF10'); if (discF) discF.addEventListener('click', discardChanges);
    const host = $('#settingsGroups');
    if (host) host.addEventListener('change', (ev) => {
      const chk = ev.target instanceof Element ? ev.target.closest('input[type="checkbox"][data-key]') : null;
      if (!chk || chk.disabled) return;
      draft[chk.dataset.key] = chk.checked ? 'on' : 'off';
      sfx(chk.checked ? 'toggleOn' : 'toggleOff');
      updateDirtyUI();
    });
  }

  // ------------------------------------------------------------------ config libre (búsqueda y filtros)
  function initF10Events() {
    const search = $('#f10Search'), clear = $('#f10SearchClear');
    if (search) search.addEventListener('input', () => {
      f10Query = search.value || '';
      if (clear) clear.classList.toggle('show', !!f10Query);
      applyF10Filter();
    });
    if (clear) clear.addEventListener('click', () => {
      if (search) { search.value = ''; search.focus(); }
      f10Query = '';
      clear.classList.remove('show');
      applyF10Filter();
    });
    const filters = $('#f10Filters');
    if (filters) filters.addEventListener('click', (ev) => {
      const b = ev.target instanceof Element ? ev.target.closest('[data-filter]') : null;
      if (!b) return;
      f10Filter = b.dataset.filter || 'all';
      $$('#f10Filters [data-filter]').forEach(x => x.classList.toggle('active', x === b));
      applyF10Filter();
    });
  }

  // ------------------------------------------------------------------ editor libre
  function initRawEvents() {
    const ta = $('#rawEditor');
    if (ta) ta.addEventListener('input', () => { if (rawLoaded) markRawDirty(); });
    const reload = $('#btnReloadRaw');
    if (reload) reload.addEventListener('click', () => {
      if (rawDirty) {
        openModal({
          title: '¿Descartar el texto?',
          text: 'El texto que has escrito en el editor no se ha guardado. Se volverá a cargar el settings.ini actual.',
          confirm: 'Recargar', cancel: 'Seguir editando',
          onConfirm: () => { rawDirty = false; rawStale = false; updateRawNote(); loadRaw(); },
        });
      } else loadRaw();
    });
    const save = $('#btnSaveRaw');
    if (save) save.addEventListener('click', saveRaw);
    const details = $('#rawDetails');
    if (details) details.addEventListener('toggle', () => { if (details.open && !rawLoaded) loadRaw(); });
  }

  // ------------------------------------------------------------------ copias de seguridad
  function fmtSize(bytes) {
    const n = Number(bytes) || 0;
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1048576).toFixed(1) + ' MB';
  }

  async function loadBackups() {
    backupsLoaded = true;
    const r = await api('/api/backups');
    if (!r || !r.ok) {
      backups = [];
      renderBackups();
      toast((r && r.error) || 'No se pudieron cargar las copias.', 'bad');
      return;
    }
    backups = Array.isArray(r.backups) ? r.backups : [];
    renderBackups();
  }

  function renderBackups() {
    const host = $('#backupList');
    if (!host) return;
    host.innerHTML = '';
    if (!backups.length) {
      const empty = document.createElement('div');
      empty.className = 'backup-empty glass-soft';
      empty.textContent = 'Todavía no hay copias de settings.ini. Se crean automáticamente al guardar cambios o al restaurar.';
      host.appendChild(empty);
      return;
    }
    const running = !!(state && state.game_running);
    const ico = '<svg viewBox="0 0 24 24"><path d="M4 8c0-2 3.6-3.5 8-3.5S20 6 20 8s-3.6 3.5-8 3.5S4 10 4 8Z"/><path d="M4 8v8c0 2 3.6 3.5 8 3.5s8-1.5 8-3.5V8"/><path d="M4 12c0 2 3.6 3.5 8 3.5s8-1.5 8-3.5"/></svg>';
    backups.forEach((b) => {
      const row = document.createElement('div');
      row.className = 'backup-row glass tilt';
      const icon = document.createElement('span');
      icon.className = 'backup-ico';
      icon.innerHTML = ico;
      const info = document.createElement('div');
      info.className = 'backup-info';
      const strong = document.createElement('strong');
      strong.textContent = b.name;
      strong.title = b.name;
      const meta = document.createElement('span');
      meta.textContent = (b.date || '') + ' · ' + fmtSize(b.size);
      info.appendChild(strong);
      info.appendChild(meta);
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn btn-ghost btn-mini';
      btn.dataset.sfx = 'click';
      btn.textContent = 'Restaurar';
      btn.disabled = running;
      btn.addEventListener('click', () => confirmRestore(b));
      row.appendChild(icon);
      row.appendChild(info);
      row.appendChild(btn);
      host.appendChild(row);
    });
  }

  function confirmRestore(b) {
    openModal({
      title: '¿Restaurar esta copia?',
      text: 'Se sustituirá settings.ini por la copia:\n' + b.name + '\n(' + (b.date || '') + ')\n\nAntes se guardará una copia del estado actual. Se aplica al relanzar VODKA.' + rawDraftWarningText(),
      confirm: 'Restaurar copia', cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/restore', 'POST', { name: b.name });
        if (!r || !r.ok) { toast((r && r.message) || 'No se pudo restaurar la copia.', 'bad'); sfx('error'); return; }
        sfx('save');
        toast(r.message || 'Copia restaurada.', 'good');
        await refreshState(true);
        loadBackups();
      },
    });
  }

  // ------------------------------------------------------------------ novedades / actualizaciones
  function fmtDate(iso) {
    const m = String(iso || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? m[3] + '/' + m[2] + '/' + m[1] : (iso || '');
  }

  function renderChangelog(list) {
    const host = $('#changelogList');
    if (!host) return;
    host.innerHTML = '';
    const items = Array.isArray(list) ? list : [];
    if (!items.length) {
      const empty = document.createElement('div');
      empty.className = 'backup-empty glass-soft';
      empty.textContent = 'Sin historial de cambios todavía.';
      host.appendChild(empty);
      return;
    }
    items.forEach((e, i) => {
      const art = document.createElement('article');
      art.className = 'changelog-item glass tilt' + (i === 0 ? ' latest' : '');
      const head = document.createElement('div');
      head.className = 'changelog-head';
      const ver = document.createElement('span');
      ver.className = 'cl-version';
      ver.textContent = 'v' + (e.version || '—');
      const date = document.createElement('span');
      date.className = 'cl-date';
      date.textContent = fmtDate(e.date);
      head.appendChild(ver);
      head.appendChild(date);
      if (i === 0) {
        const chip = document.createElement('span');
        chip.className = 'stat-chip';
        chip.textContent = 'Última';
        head.appendChild(chip);
      }
      const title = document.createElement('h4');
      title.textContent = e.title || 'Cambios';
      const ul = document.createElement('ul');
      (Array.isArray(e.changes) ? e.changes : []).forEach(c => {
        const li = document.createElement('li');
        li.textContent = String(c);
        ul.appendChild(li);
      });
      art.appendChild(head);
      art.appendChild(title);
      if (ul.children.length) art.appendChild(ul);
      host.appendChild(art);
    });
  }

  function setUpdateStatus(msg, cls, isHtml = false) {
    const el = $('#updateStatus');
    if (!el) return;
    el.className = 'update-status' + (cls ? ' ' + cls : '');
    if (isHtml) el.innerHTML = msg;
    else el.textContent = msg;
  }

  function applyUpdatesData(r) {
    if (!r || !r.ok) return;
    updatesData = r;
    const vb = $('#updateVersion'); if (vb) vb.textContent = 'v' + (r.version || '—');
    const fv = $('#footVersion'); if (fv) fv.textContent = 'v' + (r.version || '—');
    const av = $('#updBeaseVer'); if (av) av.textContent = 'v' + (r.version || '—');
    renderChangelog(r.changelog || []);
    setUpdateStatus((r.config && r.config.manifest_url)
      ? 'Pulsa «Buscar actualizaciones» para comprobar si hay una versión nueva de Bease.'
      : 'Este paquete no tiene canal de actualizaciones configurado.', '');
    const note = $('#updNote');
    if (note) note.textContent = 'Las actualizaciones de Bease se descargan en la carpeta de datos y se aplican conservando tus ajustes, mods y partidas.';
  }

  let lastCheck = null;

  function renderUpdBoxes(check) {
    const curB = (state && state.version) || (check && check.current) || '0.7';
    const av = $('#updBeaseVer'); if (av) av.textContent = 'v' + curB;
    const fv = $('#footVodka'); if (fv) fv.textContent = launcherLabel();
    const tb = $('#tbVer');
    if (tb) tb.textContent = 'v' + curB + ' · ' + launcherLabel();
    const box = (which, cur, info) => {
      const st = $('#updBeaseStatus');
      const btn = $('#btnUpdBease');
      if (!st) return;
      if (!info || !info.latest || !check) {
        st.className = 'upd-status'; st.textContent = 'Sin comprobar.';
        if (btn) btn.disabled = true;
        return;
      }
      if (info.behind) {
        st.className = 'upd-status available';
        st.innerHTML = 'Nueva versión <strong>v' + escapeHtml(info.latest) + '</strong> disponible (tienes v' + escapeHtml(cur) + ').' + (info.notes ? ' ' + escapeHtml(info.notes) : '');
        if (btn) btn.disabled = !info.download_url;
      } else {
        st.className = 'upd-status good';
        st.textContent = 'Al día · v' + cur + ' (el repositorio ofrece v' + info.latest + ').';
        if (btn) btn.disabled = true;
      }
    };
    box('bease', curB, check && check.bease);
  }

  async function loadUpdatesData() {
    const r = await api('/api/updates');
    applyUpdatesData(r);
  }

  async function checkUpdates() {
    const url = updatesData && updatesData.config && updatesData.config.manifest_url;
    if (!url) { setUpdateStatus('Este paquete no tiene canal de actualizaciones configurado.', 'bad'); sfx('error'); return; }
    const btn = $('#btnCheckUpdates');
    if (btn) btn.disabled = true;
    setUpdateStatus('Buscando actualizaciones de Bease…', '');
    const r = await api('/api/update/check', 'POST', { manifest_url: url });
    if (btn) btn.disabled = false;
    if (!r || !r.ok) {
      setUpdateStatus('No se pudo comprobar: ' + ((r && r.error) || 'error desconocido') + '.', 'bad');
      lastCheck = null; renderUpdBoxes(null);
      sfx('error');
      return;
    }
    if (Array.isArray(r.changelog) && r.changelog.length) renderChangelog(r.changelog);
    updatesData = { ...(updatesData || {}), version: r.current, changelog: r.changelog };
    const bVer = $('#updateVersion'); if (bVer) bVer.textContent = 'v' + (r.current || '—');
    lastCheck = r;
    renderUpdBoxes(r);
    renderHomeNotices();
    if (!r.latest) { setUpdateStatus('El manifiesto no indica ninguna versión.', 'bad'); sfx('error'); return; }
    const bBehind = !!(r.bease && r.bease.behind);
    if (bBehind) {
      let html = 'Bease: nueva versión <strong>v' + escapeHtml(r.bease.latest) + '</strong> (tienes v' + escapeHtml(r.bease.current) + '). ';
      html += r.bease.download_url ? 'Usa «Descargar y aplicar» en la tarjeta correspondiente.' : 'El manifiesto aún no incluye enlace de descarga.';
      setUpdateStatus(html, 'available', true);
      sfx('sparkle');
    } else {
      setUpdateStatus('Estás al día · Bease v' + escapeHtml(r.current) + ' (el repositorio ofrece Bease v' + escapeHtml(r.latest) + ').', 'good');
      sfx('toggleOn');
    }
  }

  function setBoxStatus(which, text, cls) {
    const st = $('#updBeaseStatus');
    if (!st) return;
    st.className = 'upd-status' + (cls ? ' ' + cls : '');
    st.textContent = text;
  }

  function applyBeaseUpdate() {
    const info = lastCheck && lastCheck.bease;
    if (!info || !info.behind || !info.download_url) { toast('No hay una actualización de Bease disponible.', 'bad'); sfx('error'); return; }
    openModal({
      title: 'Actualizar Bease a v' + info.latest,
      text: 'Se descargará la nueva versión, Bease se cerrará, sustituirá sus archivos por los nuevos y se volverá a abrir solo en unos segundos. Tus ajustes, mods y partidas se conservan.',
      confirm: 'Descargar y actualizar', cancel: 'Cancelar',
      onConfirm: async () => {
        const btn = $('#btnUpdBease'); if (btn) btn.disabled = true;
        setBoxStatus('bease', 'Descargando Bease v' + info.latest + '…', '');
        sfx('save');
        const dl = await api('/api/update/download', 'POST', { target: 'bease', url: info.download_url });
        if (!dl || !dl.ok) {
          setBoxStatus('bease', 'No se pudo descargar: ' + ((dl && dl.error) || 'error') + '.', 'bad');
          if (btn) btn.disabled = false;
          toast((dl && dl.error) || 'No se pudo descargar la actualización.', 'bad'); sfx('error'); return;
        }
        setBoxStatus('bease', 'Aplicando Bease v' + info.latest + '… Bease se reiniciará en unos segundos.', '');
        const ap = await api('/api/update/apply_bease', 'POST', { path: dl.path });
        if (!ap || !ap.ok) {
          setBoxStatus('bease', 'No se pudo aplicar: ' + ((ap && ap.error) || 'error') + '.', 'bad');
          if (btn) btn.disabled = false;
          toast((ap && ap.error) || 'No se pudo aplicar la actualización.', 'bad'); sfx('error'); return;
        }
        setBoxStatus('bease', (ap.message || 'Actualización lista.') + ' Bease se cierra y se vuelve a abrir solo.', 'good');
        setTimeout(() => { api('/api/shutdown', 'POST', {}); }, 2500);
        toast(ap.message || 'Bease se reiniciará para actualizarse.', 'good');
        sfx('sparkle');
      },
    });
  }

  // ------------------------------------------------------------------ aviso de versión nueva al abrir
  let startupUpdate = null;  // resultado pendiente de enseñar (la intro aún no ha terminado)
  let startupUpdateTimer = 0;

  async function checkUpdateOnStart() {
    const r = await api('/api/update/check', 'POST', {});
    if (!r || !r.ok) return;  // sin conexión no se molesta
    lastCheck = r;
    if (Array.isArray(r.changelog) && r.changelog.length) renderChangelog(r.changelog);
    renderUpdBoxes(r);
    renderHomeNotices();
    if (!r.bease || !r.bease.behind || !r.bease.download_url) return;
    startupUpdate = r;
    if (introFinished) scheduleStartupUpdate();
  }

  function scheduleStartupUpdate() {
    if (!startupUpdate) return;
    clearTimeout(startupUpdateTimer);
    // después de que el asistente de primera apertura se haya abierto, para quedar encima y con el foco
    startupUpdateTimer = setTimeout(showStartupUpdate, 1500);
  }

  function showStartupUpdate() {
    const r = startupUpdate, m = $('#updatePopup');
    if (!r || !m) return;
    startupUpdate = null;
    const cur = r.bease.current, latest = r.bease.latest;
    const ok = $('#updPopNow'), later = $('#updPopLater'), st = $('#updPopStatus'), list = $('#updPopList');
    $('#updPopCur').textContent = 'v' + cur;
    $('#updPopNew').textContent = 'v' + latest;
    list.textContent = '';
    (r.changelog || [])
      .filter((e) => e && e.title && e.version && !versionAtLeast(cur, e.version) && versionAtLeast(latest, e.version))
      .slice(0, 4)
      .forEach((e) => { const li = document.createElement('li'); li.textContent = e.title; list.appendChild(li); });
    let busy = false;     // instalando: ya no se puede cerrar ni cancelar
    let loading = false;  // descargando: se puede cancelar
    let cancelled = false;
    let warned = false;
    const say = (text, cls) => { st.hidden = false; st.className = 'upd-status' + (cls ? ' ' + cls : ''); st.textContent = text; };
    const close = () => {
      if (busy) return;
      if (loading) cancelled = true;
      m.classList.remove('show');
      m.setAttribute('aria-hidden', 'true');
      window.removeEventListener('keydown', onKey, true);
    };
    // mientras el aviso está abierto, el teclado no llega a lo que hay debajo
    const onKey = (ev) => {
      ev.stopPropagation();
      if (ev.key === 'Escape') { ev.preventDefault(); close(); return; }
      if (ev.key === 'Tab') { ev.preventDefault(); (document.activeElement === ok ? later : ok).focus(); }
    };
    ok.onclick = async () => {
      if (busy || loading) return;
      if (!warned && state && !state.game_running && isDirty()) {
        warned = true;
        say('Tienes cambios sin guardar y se perderán. Pulsa otra vez para actualizar igualmente.', 'bad');
        return;
      }
      loading = true;
      cancelled = false;
      ok.disabled = true;
      later.textContent = t('Cancelar');
      say('Descargando la actualización…', '');
      let res = await api('/api/update/download', 'POST', { target: 'bease', url: r.bease.download_url });
      loading = false;
      if (cancelled) return;
      if (res && res.ok) {
        busy = true;
        later.disabled = true;
        res = await api('/api/update/apply_bease', 'POST', { path: res.path });
      }
      if (!res || !res.ok) {
        busy = false;
        ok.disabled = later.disabled = false;
        later.textContent = t('Más tarde');
        ok.textContent = 'Reintentar';
        say((res && res.error) || 'No se pudo actualizar.', 'bad');
        sfx('error');
        return;
      }
      say('Instalando… Bease se cierra y se vuelve a abrir solo.', 'good');
      sfx('sparkle');
      setTimeout(() => { api('/api/shutdown', 'POST', {}); }, 2500);
    };
    later.onclick = close;
    window.addEventListener('keydown', onKey, true);
    m.classList.add('show');
    m.setAttribute('aria-hidden', 'false');
    sfx('sparkle');
    // el foco va a «Más tarde»: un Enter que iba a otra parte no debe instalar nada
    setTimeout(() => { try { later.focus({ preventScroll: true }); } catch (_) { /* noop */ } }, 70);
  }

  function initUpdatesEvents() {
    const b = $('#btnCheckUpdates'); if (b) b.addEventListener('click', checkUpdates);
    const bb = $('#btnUpdBease'); if (bb) bb.addEventListener('click', applyBeaseUpdate);
  }

  // ------------------------------------------------------------------ carpeta del launcher
  function applyConfigInfo(info) {
    if (!info) return;
    cfgInfo = info;
    const l = normalizeLauncher(info);
    const ok = l.found;
    const sum = $('#vodkaDirSummary');
    if (sum) sum.textContent = ok ? (launcherLabelFrom(l) + ' · ' + (l.dir || '—')) : 'No se detectó ningún launcher';
    const inp = $('#vodkaDirInput');
    if (inp && document.activeElement !== inp) inp.value = l.dir || info.launcher_dir || info.vodka_dir || '';
    const kindSel = $('#launcherKindSelect');
    if (kindSel) kindSel.value = launcherKindForUi(info, l);
    if (launcherKindDD) launcherKindDD.setValue(kindSel ? kindSel.value : 'auto');
    const exeInp = $('#launcherExeInput');
    if (exeInp && document.activeElement !== exeInp) exeInp.value = info.launcher_exe || '';
    const note = $('#vodkaDirNote');
    if (note) {
      note.className = 'raw-note ' + (ok ? 'good' : 'bad');
      note.textContent = ok
        ? launcherLabelFrom(l) + ' (' + (l.exe || 'launcher') + ') detectado en esta carpeta. Lanzar y editar ajustes usará este launcher.'
        : 'No se encontró ningún launcher aquí. Indica la carpeta que contiene vodka.exe, tequila.exe u otro launcher.';
    }
    const det = $('#folderDetails');
    if (det && !ok) det.open = true;
    syncDsUi();
  }

  function launcherFormPayload() {
    const inp = $('#vodkaDirInput'), kindSel = $('#launcherKindSelect'), exeInp = $('#launcherExeInput');
    return {
      launcher_dir: (inp && inp.value ? inp.value : '').trim(),
      launcher_kind: (kindSel && kindSel.value) || 'auto',
      launcher_exe: (exeInp && exeInp.value ? exeInp.value : '').trim(),
    };
  }

  async function saveVodkaDir(payload) {
    const body = (payload && typeof payload === 'object') ? payload : {
      launcher_dir: String(payload == null ? '' : payload).trim(),
      launcher_kind: ($('#launcherKindSelect') && $('#launcherKindSelect').value) || 'auto',
      launcher_exe: ($('#launcherExeInput') && $('#launcherExeInput').value.trim()) || '',
    };
    const r = await api('/api/config', 'POST', body);
    if (!r || !r.ok) {
      if (r && (r.launcher || typeof r.launcher_dir === 'string' || typeof r.vodka_dir === 'string')) applyConfigInfo(r);
      toast((r && (r.message || r.error)) || 'No se pudo guardar la carpeta.', 'bad'); sfx('error');
      return r;
    }
    toast(r.message || 'Carpeta guardada.', 'good');
    sfx('toggleOn');
    await refreshConfig();
    await refreshState(true);
    await loadVodkaStatus();
    return r;
  }

  let launcherKindDD = null;
  function initLauncherKindDropdown() {
    const host = $('#launcherKindCsel');
    if (!host) return;
    const sel = $('#launcherKindSelect');
    const options = Array.from(sel ? sel.options : []).map(o => ({ value: o.value, label: o.textContent }));
    const inst = createDropdown('launcherKind', options.length ? options : [
      { value: 'auto', label: 'Auto' }, { value: 'vodka', label: 'VODKA' },
      { value: 'tequila', label: 'Tequila' }, { value: 'bogdy', label: 'VIctory Bogdy' }, { value: 'custom', label: 'Otro' },
    ]);
    inst.onChange = (v) => { if (sel) sel.value = v; };
    inst.setValue((sel && sel.value) || 'auto');
    host.appendChild(inst.el);
    launcherKindDD = inst;
  }

  function initConfigEvents() {
    const save = $('#btnSaveVodkaDir'), auto = $('#btnAutoVodkaDir'), inp = $('#vodkaDirInput');
    const kindSel = $('#launcherKindSelect'), exeInp = $('#launcherExeInput');
    initLauncherKindDropdown();
    if (save && inp) save.addEventListener('click', () => saveVodkaDir(launcherFormPayload()));
    if (auto) auto.addEventListener('click', () => {
      if (inp) inp.value = '';
      if (kindSel) kindSel.value = 'auto';
      if (launcherKindDD) launcherKindDD.setValue('auto');
      if (exeInp) exeInp.value = '';
      saveVodkaDir({ launcher_dir: '', launcher_kind: 'auto', launcher_exe: '' });
    });
    const onEnter = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); saveVodkaDir(launcherFormPayload()); } };
    if (inp) inp.addEventListener('keydown', onEnter);
    if (exeInp) exeInp.addEventListener('keydown', onEnter);
  }

  // ------------------------------------------------------------------ valoración (4.º/5.º arranque)
  let pendingFeedback = false;
  let feedbackTimer = 0;

  function showFeedback() {
    const m = $('#feedbackModal');
    if (!m) return;
    m.classList.add('show');
    m.setAttribute('aria-hidden', 'false');
    setTimeout(() => { const b = $('#fbYes'); if (b) { try { b.focus({ preventScroll: true }); } catch (_) { /* noop */ } } }, 90);
  }

  function hideFeedback() {
    const m = $('#feedbackModal');
    if (!m) return;
    m.classList.remove('show');
    m.setAttribute('aria-hidden', 'true');
  }

  function scheduleFeedback(delay) {
    clearTimeout(feedbackTimer);
    feedbackTimer = setTimeout(showFeedback, delay);
  }

  async function checkFeedback() {
    const r = await api('/api/feedback');
    if (!r || !r.ok || !r.show) return;
    pendingFeedback = true;
    if (introFinished) scheduleFeedback(700);
  }

  async function voteFeedback(vote) {
    hideFeedback();
    sfx('click');
    const r = await api('/api/feedback', 'POST', { vote });
    if (r && r.ok) { toast(r.message || '¡Gracias por tu voto!', 'good'); sfx('sparkle'); }
    else { toast((r && r.error) || 'No se pudo registrar el voto.', 'bad'); sfx('error'); }
  }

  function initFeedbackEvents() {
    const m = $('#feedbackModal');
    if (!m) return;
    const yes = $('#fbYes'), no = $('#fbNo'), close = $('#fbClose');
    if (yes) yes.addEventListener('click', () => voteFeedback('yes'));
    if (no) no.addEventListener('click', () => voteFeedback('no'));
    if (close) close.addEventListener('click', hideFeedback);
    m.addEventListener('pointerdown', (ev) => { if (ev.target === m) hideFeedback(); });
    m.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') hideFeedback(); });
  }

  // ------------------------------------------------------------------ exportar logs
  async function exportLogs() {
    const btn = $('#btnExportLogs');
    if (btn) btn.disabled = true;
    toast('Empaquetando logs y configuración…', '');
    const r = await api('/api/export_logs', 'POST', {});
    if (btn) btn.disabled = false;
    if (!r || !r.ok) { toast((r && r.error) || 'No se pudieron exportar los logs.', 'bad'); sfx('error'); return; }
    sfx('save');
    const kb = r.size >= 1048576 ? (r.size / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(r.size / 1024)) + ' KB';
    toast('Logs exportados: ' + r.name, 'good');
    if (window.BeaseFX) window.BeaseFX.burst(window.innerWidth / 2, window.innerHeight * 0.36, { count: 26, power: 430, life: 0.85 });
    openModal({
      title: 'Logs exportados',
      text: 'ZIP creado: ' + r.name + ' (' + kb + ', ' + (Array.isArray(r.files) ? r.files.length : 0) + ' archivos).\nCarpeta: ' + r.dir,
      confirm: 'Abrir carpeta', cancel: 'Cerrar',
      onConfirm: () => { api('/api/open_exports', 'POST', { path: r.path }); },
    });
  }

  function syncBogdyCacheButton() {
    const b = $('#btnBogdyCache');
    if (b) b.style.display = state && state.launcher && state.launcher.kind === 'bogdy' ? '' : 'none';
  }

  function clearBogdyCache() {
    openModal({
      title: 'Limpiar caché de Bogdy',
      text: 'Prueba esto si el juego se cierra al cargar los pipelines. La caché se aparta y el juego crea otra, así que el próximo arranque tardará más y puede haber tirones en las primeras partidas.',
      confirm: 'Limpiar', cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/bogdy/clear_cache', 'POST', {});
        if (!r || !r.ok) { toast((r && r.error) || 'No se pudo limpiar la caché.', 'bad'); sfx('error'); return; }
        toast(r.message, 'good'); sfx('save');
      },
    });
  }

  function initExportEvents() {
    const bc = $('#btnBogdyCache'); if (bc) bc.addEventListener('click', clearBogdyCache);
    const b = $('#btnExportLogs'); if (b) b.addEventListener('click', exportLogs);
    const r = $('#btnRefreshMonitor');
    if (r) r.addEventListener('click', async () => {
      await refreshState(false);
      renderMonitor(state && state.log);
      toast(SOLID ? 'Rendimiento actualizado.' : 'Monitor actualizado.', '');
      sfx('select');
    });
    const solver = $('#monSolver');
    if (solver) solver.addEventListener('click', (ev) => {
      const fix = ev.target instanceof Element ? ev.target.closest('[data-mon-fix]') : null;
      if (fix && !fix.disabled) { applyIssueFix(fix); return; }
      const btn = ev.target instanceof Element ? ev.target.closest('[data-mon-action]') : null;
      if (!btn || btn.disabled) return;
      const act = btn.dataset.monAction;
      if (act === 'settings') switchTab('settings');
      else if (act === 'raw') switchTab('freedom');
      else if (act === 'backups') switchTab('backups');
      else if (act === 'mods') switchTab('mods');
      else if (act === 'logs') exportLogs();
    });
    const ce = $('#btnConfigExport'); if (ce) ce.addEventListener('click', exportConfig);
    const cm = $('#btnConfigMigrate'); if (cm) cm.addEventListener('click', openMigrate);
    initMigrateEvents();
  }

  // ------------------------------------------------------------------ exportar configuración
  let menyooCapsWired = false;
  async function loadMenyooCaps() {
    const npc = $('#inMenyooNpcCap'), veh = $('#inMenyooVehCap'), btn = $('#btnMenyooCaps'), note = $('#menyooCapsNote');
    if (!npc || !veh || !btn || !note) return;
    if (!menyooCapsWired) {
      menyooCapsWired = true;
      btn.addEventListener('click', async () => {
        const n = Number(npc.value), v = Number(veh.value);
        if (npc.value === '' || veh.value === '' || !Number.isInteger(n) || !Number.isInteger(v) || n < 0 || v < 0 || n > 64 || v > 64) {
          toast('Pon un número entero entre 0 y 64.', 'bad'); sfx('error'); return;
        }
        btn.disabled = true;
        const r = await api('/api/menyoo/caps', 'POST', { npc_sync_cap: n, veh_sync_cap: v });
        btn.disabled = false;
        if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudieron guardar los límites.', 'bad'); sfx('error'); return; }
        toast(r.message || 'Límites guardados.', 'good');
        loadMenyooCaps();
      });
    }
    const r = await api('/api/menyoo/caps');
    if (!r || !r.ok) { note.textContent = 'No se pudo leer menyooConfig.ini.'; return; }
    if (document.activeElement !== npc) npc.value = r.npc_sync_cap == null ? '' : r.npc_sync_cap;
    if (document.activeElement !== veh) veh.value = r.veh_sync_cap == null ? '' : r.veh_sync_cap;
    npc.disabled = veh.disabled = btn.disabled = !!r.running;
    note.textContent = r.running ? 'Cierra el juego para poder cambiarlos.'
      : (r.exists ? 'Se aplican al abrir el juego.' : 'Menyoo aún no ha creado su archivo; se creará al guardar.');
  }

  async function exportConfig() {
    const btn = $('#btnConfigExport');
    if (btn) { btn.disabled = true; btn.classList.add('busy'); btn.innerHTML = '<span class="spin"></span> Exportando…'; }
    const r = await api('/api/config/export', 'POST', {});
    if (btn) { btn.disabled = false; btn.classList.remove('busy'); btn.innerHTML = '<svg viewBox="0 0 24 24"><path d="M12 4v10M8 10l4 4 4-4M5 19h14"/></svg> Exportar configuración'; }
    if (!r || !r.ok) {
      toast((r && (r.message || r.error)) || 'No se pudo exportar la configuración.', 'bad');
      sfx('error');
      return;
    }
    sfx('save');
    const kb = r.size >= 1048576 ? (r.size / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round((Number(r.size) || 0) / 1024)) + ' KB';
    toast('Configuración exportada: ' + (r.name || 'ZIP'), 'good');
    if (window.BeaseFX) window.BeaseFX.burst(window.innerWidth / 2, window.innerHeight * 0.36, { count: 22, power: 400, life: 0.8 });
    openModal({
      title: 'Configuración exportada',
      text: 'ZIP creado: ' + (r.name || '—') + ' (' + kb + ', ' + (Array.isArray(r.files) ? r.files.length : 0) + ' archivos).\nCarpeta: ' + (r.dir || '—'),
      confirm: 'Abrir carpeta', cancel: 'Cerrar',
      onConfirm: () => { api('/api/open_exports', 'POST', { path: r.path }); },
    });
  }

  // ------------------------------------------------------------------ migrar configuración
  function migrateBlank() {
    return { open: false, loading: false, scanning: false, loadingPreview: false, applying: false, sources: [], profiles: [], selected: null, preview: null, error: '', previewError: '', applyError: '', path: '', scanMsg: '', scanOk: false, scannedKind: '' };
  }
  let migrate = migrateBlank();

  function migrateKey(p) {
    return [p && p.source || '', p && p.profile || '', p && p.path || ''].join('|');
  }

  function migrateProfileLabel(p) {
    const kinds = { miolauncher: 'MioLauncherVI', vodka: 'VODKA', bease: 'Bease', custom: 'Carpeta analizada', scan: 'Carpeta analizada', none: 'Carpeta analizada' };
    const kind = p.source === 'scan' ? (p.kind || 'scan') : (p.source || p.kind || '');
    return kinds[kind] || kind || 'Perfil';
  }

  function migrateProfileHtml(p) {
    const key = migrateKey(p);
    const sel = migrate.selected && migrateKey(migrate.selected) === key;
    const usable = p.importable !== false;
    const meta = p.meta && typeof p.meta === 'object' ? Object.keys(p.meta).slice(0, 2).map(k => String(p.meta[k])).filter(Boolean).join(' · ') : '';
    return '<button class="migrate-profile' + (sel ? ' active' : '') + (usable ? '' : ' disabled') + '" type="button" data-mig-key="' + escapeHtml(key) + '" data-sfx="select" aria-pressed="' + (sel ? 'true' : 'false') + '"' + (usable ? '' : ' disabled') + '>' +
      '<span class="migrate-profile-main"><strong>' + escapeHtml(p.profile || 'Perfil') + '</strong>' +
      '<small>' + escapeHtml(migrateProfileLabel(p)) + (p.kind && p.kind !== p.source ? ' · ' + escapeHtml(p.kind) : '') + (p.path ? ' · ' + escapeHtml(p.path) : '') + '</small>' +
      (meta ? '<small>' + escapeHtml(meta) + '</small>' : '') +
      (usable ? '' : '<small class="migrate-reason">' + escapeHtml(p.reason || 'No importable') + '</small>') +
      '</span>' +
      '<span class="issue-chip ' + (usable ? 'ok' : 'bad') + '">' + (usable ? 'Importable' : 'No importable') + '</span>' +
      '</button>';
  }

  function migratePreviewHtml() {
    if (migrate.loadingPreview) return '<div class="migrate-loading"><span class="spin"></span> Calculando vista previa…</div>';
    if (migrate.previewError) return '<div class="migrate-alert bad">' + escapeHtml(migrate.previewError) + '</div>';
    const pv = migrate.preview;
    if (!pv) return '';
    const applyErr = migrate.applyError ? '<div class="migrate-alert bad">' + escapeHtml(migrate.applyError) + '</div>' : '';
    const changes = Array.isArray(pv.changes) ? pv.changes : [];
    const skipped = Array.isArray(pv.skipped) ? pv.skipped : [];
    const applyN = changes.filter(c => c && c.status === 'apply').length;
    const sameN = changes.filter(c => c && c.status === 'same').length;
    const invN = changes.filter(c => c && c.status === 'invalid').length;
    const rows = changes.map(c => {
      if (!c || typeof c !== 'object') return '';
      const st = c.status === 'apply' ? 'apply' : c.status === 'same' ? 'same' : 'invalid';
      const stTxt = st === 'apply' ? 'Se aplica' : st === 'same' ? 'Igual' : 'No válido';
      return '<tr class="mig-row ' + st + '"><td><code>' + escapeHtml(c.key || '') + '</code></td>' +
        '<td>' + escapeHtml(c.current == null || c.current === '' ? '—' : String(c.current)) + '</td>' +
        '<td>' + escapeHtml(c.imported == null || c.imported === '' ? '—' : String(c.imported)) + '</td>' +
        '<td><span class="mig-status ' + st + '">' + stTxt + '</span></td></tr>';
    }).join('');
    let out = applyErr + '<div class="migrate-preview-head">' +
      '<strong>Vista previa: ' + escapeHtml(pv.profile || (pv.source || 'configuración')) + '</strong>' +
      '<span class="mig-counts"><span class="mig-status apply">' + applyN + ' por aplicar</span> <span class="mig-status same">' + sameN + ' iguales</span>' + (invN ? ' <span class="mig-status invalid">' + invN + ' no válidos</span>' : '') + '</span>' +
      '</div>';
    if (rows) {
      out += '<div class="migrate-table-wrap"><table class="migrate-table"><thead><tr><th>Clave</th><th>Actual</th><th>Importado</th><th>Estado</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
    } else {
      out += '<div class="migrate-empty">No hay claves importables en esta fuente.</div>';
    }
    if (skipped.length) {
      out += '<div class="migrate-skipped"><strong>Omitidos (' + skipped.length + ')</strong><ul>' +
        skipped.slice(0, 24).map(s => '<li>' + escapeHtml((s && (s.key || '') + (s.value != null ? ' = ' + s.value : '') + (s.reason ? ' · ' + s.reason : '')) || '') + '</li>').join('') + '</ul></div>';
    }
    out += '<div class="migrate-alert warn">Antes de aplicar se guarda una copia de seguridad de <code>settings.ini</code>. Cierra VODKA antes de migrar.</div>';
    return out;
  }

  function renderMigrate() {
    const body = $('#migrateBody'), foot = $('#migrateFoot');
    if (!body || !foot) return;
    let html = '';
    if (migrate.loading) {
      body.innerHTML = '<div class="migrate-loading"><span class="spin"></span> Buscando configuraciones de MioLauncherVI y VODKA…</div>';
      foot.innerHTML = '<span class="migrate-foot-note">Solo lectura sobre las fuentes.</span><button class="btn btn-ghost btn-mini" id="btnMigrateCancel2" type="button" data-sfx="close">Cerrar</button>';
      bindMigrateCancel();
      return;
    }
    if (migrate.error) html += '<div class="migrate-alert bad">' + escapeHtml(migrate.error) + '</div>';

    const sources = migrate.sources.length ? migrate.sources : (migrate.profiles.some(p => p.source !== 'scan') ? [{ id: 'fuentes', label: 'Fuentes detectadas', profiles: migrate.profiles.filter(p => p.source !== 'scan') }] : []);
    html += '<section class="migrate-section"><h4>Fuentes detectadas</h4>';
    if (!sources.length) {
      html += '<div class="migrate-empty">No se detectaron configuraciones automáticamente. Usa «¿Está en otra carpeta?» para buscarla.</div>';
    } else {
      sources.forEach(src => {
        if (!src) return;
        const profs = migrate.profiles.filter(p => p.source === src.id || (src.profiles || []).some(q => q && q.profile === p.profile && q.path === p.path));
        const found = src.found !== false && profs.length > 0;
        html += '<div class="migrate-source' + (found ? '' : ' empty') + '">' +
          '<div class="migrate-source-head"><strong>' + escapeHtml(src.label || src.id || 'Fuente') + '</strong><span class="otag ' + (found ? 'good' : '') + '">' + (found ? profs.length + (profs.length === 1 ? ' perfil' : ' perfiles') : 'No encontrada') + '</span></div>';
        if (profs.length) html += '<div class="migrate-profiles">' + profs.map(migrateProfileHtml).join('') + '</div>';
        html += '</div>';
      });
    }
    html += '</section>';

    html += '<section class="migrate-section"><h4>¿Está en otra carpeta?</h4>' +
      '<div class="migrate-find-row">' +
      '<input id="configMigratePath" class="mods-input" type="text" spellcheck="false" autocomplete="off" placeholder="Carpeta de VODKA, MioLauncherVI o perfil (ej. C:\\...\\data\\7952987A)" value="' + escapeHtml(migrate.path || '') + '">' +
      '<button class="btn btn-ghost btn-mini" id="btnConfigMigratePick" type="button" data-sfx="click">Buscar carpeta…</button>' +
      '<button class="btn btn-primary btn-mini" id="btnConfigMigrateScan" type="button" data-sfx="click"' + (migrate.scanning ? ' disabled' : '') + '>' + (migrate.scanning ? '<span class="spin"></span> Analizando…' : 'Analizar') + '</button>' +
      '</div>';
    if (migrate.scanMsg) html += '<div class="migrate-alert ' + (migrate.scanOk ? 'good' : 'warn') + '">' + escapeHtml(migrate.scanMsg) + '</div>';
    const scanProfs = migrate.profiles.filter(p => p && p.source === 'scan');
    if (scanProfs.length) html += '<div class="migrate-profiles migrate-scan-profiles">' + scanProfs.map(migrateProfileHtml).join('') + '</div>';
    html += '</section>';

    html += '<section class="migrate-section"><h4>Resultado</h4><div id="migratePreview" class="migrate-preview">' + migratePreviewHtml() + '</div></section>';
    body.innerHTML = html;

    const sel = migrate.selected;
    const gameOn = !!(state && state.game_running);
    const canApply = !!(sel && migrate.preview && !migrate.previewError && !migrate.applying && !migrate.loadingPreview && !gameOn);
    foot.innerHTML = '<span class="migrate-foot-note">' +
      (gameOn ? 'Cierra VODKA para poder migrar la configuración.' : sel ? 'Seleccionado: ' + escapeHtml(sel.profile || sel.path || '') + ' · solo lectura hasta aplicar.' : 'Elige un perfil para ver la vista previa.') +
      '</span><div class="migrate-foot-actions">' +
      '<button class="btn btn-ghost btn-mini" id="btnMigrateCancel" type="button" data-sfx="close">Cancelar</button>' +
      '<button class="btn btn-primary btn-mini" id="btnMigrateApply" type="button" data-sfx="none"' + (canApply ? '' : ' disabled') + '>' + (migrate.applying ? '<span class="spin"></span> Migrando…' : 'Migrar configuración') + '</button></div>';
  }

  function bindMigrateCancel() {
    const c = $('#btnMigrateCancel, #btnMigrateCancel2');
    if (c) c.addEventListener('click', () => closeMigrate());
  }

  async function openMigrate() {
    const m = $('#migrateModal');
    if (!m) return;
    migrate = migrateBlank();
    migrate.open = true;
    migrate.loading = true;
    m.classList.add('show');
    m.setAttribute('aria-hidden', 'false');
    renderMigrate();
    const r = await api('/api/config/migrate/sources');
    migrate.loading = false;
    if (!r || !r.ok) {
      migrate.error = (r && (r.message || r.error)) || 'No se pudieron detectar las configuraciones.';
      renderMigrate();
      return;
    }
    migrate.sources = Array.isArray(r.sources) ? r.sources : [];
    migrate.profiles = [];
    migrate.sources.forEach(src => {
      if (!src) return;
      (Array.isArray(src.profiles) ? src.profiles : []).forEach(p => {
        if (p && typeof p === 'object') migrate.profiles.push(Object.assign({ source: src.id }, p));
      });
    });
    renderMigrate();
  }

  function closeMigrate(silent) {
    const m = $('#migrateModal');
    if (!m) return;
    m.classList.remove('show');
    m.setAttribute('aria-hidden', 'true');
    migrate = migrateBlank();
    if (!silent) sfx('close');
  }

  async function refreshMigrateLang() {
    if (!migrate.open || migrate.loading || migrate.applying || migrate.loadingPreview) return;
    const pathInp = $('#configMigratePath');
    if (pathInp && pathInp.value !== migrate.path) migrate.path = pathInp.value;
    const want = LANG;
    const selKey = migrate.selected ? migrateKey(migrate.selected) : '';
    const scanProfs = migrate.profiles.filter(p => p && p.source === 'scan');
    const r = await api('/api/config/migrate/sources');
    if (LANG !== want || !migrate.open || migrate.loading || migrate.applying) return;
    if (r && r.ok) {
      migrate.sources = Array.isArray(r.sources) ? r.sources : [];
      const list = [];
      migrate.sources.forEach(src => {
        if (!src) return;
        (Array.isArray(src.profiles) ? src.profiles : []).forEach(p => {
          if (p && typeof p === 'object') list.push(Object.assign({ source: src.id }, p));
        });
      });
      migrate.profiles = list.concat(scanProfs);
      migrate.error = '';
    }
    const sel = selKey ? migrate.profiles.find(p => migrateKey(p) === selKey) : null;
    if (sel) {
      migrate.selected = sel;
      const payload = sel.source && sel.source !== 'scan' && sel.profile != null ? { source: sel.source, profile: sel.profile } : { path: sel.path };
      const pr = await api('/api/config/migrate', 'POST', payload);
      if (LANG !== want || !migrate.open || migrate.selected !== sel) return;
      if (pr && pr.ok) { migrate.preview = pr; migrate.previewError = ''; }
      else { migrate.preview = null; migrate.previewError = (pr && (pr.message || pr.error)) || migrate.previewError; }
    }
    if (migrate.open) renderMigrate();
  }

  async function scanMigrateFolder() {
    const inp = $('#configMigratePath');
    const path = String(inp ? inp.value : migrate.path || '').trim();
    migrate.path = path;
    if (!path) { toast('Escribe o elige la carpeta que quieres analizar.', 'bad'); sfx('error'); if (inp) inp.focus(); return; }
    if (migrate.scanning) return;
    migrate.scanning = true;
    renderMigrate();
    const r = await api('/api/config/migrate/scan', 'POST', { path });
    migrate.scanning = false;
    if (!r || !r.ok) {
      migrate.scanOk = false;
      migrate.scanMsg = (r && (r.message || r.error)) || 'No se pudo analizar la carpeta indicada.';
      renderMigrate();
      return;
    }
    const found = (Array.isArray(r.profiles) ? r.profiles : []).filter(p => p && typeof p === 'object')
      .map(p => Object.assign({ source: 'scan' }, p));
    migrate.profiles = migrate.profiles.filter(p => p.source !== 'scan').concat(found);
    if (migrate.selected && migrate.selected.source === 'scan') {
      migrate.selected = null;
      migrate.preview = null;
      migrate.previewError = '';
      migrate.applyError = '';
    }
    migrate.scannedKind = r.kind || '';
    migrate.scanOk = found.length > 0;
    migrate.scanMsg = found.length
      ? 'Carpeta analizada (' + (r.kind || 'custom') + '): ' + found.length + (found.length === 1 ? ' perfil encontrado.' : ' perfiles encontrados.')
      : 'No se encontraron configuraciones en esa carpeta.';
    renderMigrate();
  }

  async function previewMigrateProfile(sel) {
    if (!sel) return;
    migrate.selected = sel;
    migrate.preview = null;
    migrate.previewError = '';
    migrate.applyError = '';
    migrate.loadingPreview = true;
    migrate.applying = false;
    renderMigrate();
    const payload = sel.source && sel.source !== 'scan' && sel.profile != null ? { source: sel.source, profile: sel.profile } : { path: sel.path };
    const r = await api('/api/config/migrate', 'POST', payload);
    migrate.loadingPreview = false;
    if (!r || !r.ok) {
      migrate.preview = null;
      migrate.previewError = (r && (r.message || r.error)) || 'No se pudo preparar la vista previa.';
      renderMigrate();
      return;
    }
    migrate.preview = r;
    migrate.previewError = '';
    renderMigrate();
  }

  async function applyMigrate() {
    const sel = migrate.selected;
    if (!sel || !migrate.preview || migrate.previewError || migrate.applying) return;
    if (state && state.game_running) { toast('Cierra VODKA antes de migrar la configuración.', 'bad'); sfx('error'); renderMigrate(); return; }
    migrate.applying = true;
    migrate.applyError = '';
    renderMigrate();
    const payload = sel.source && sel.source !== 'scan' && sel.profile != null ? { source: sel.source, profile: sel.profile } : { path: sel.path };
    payload.apply = true;
    const r = await api('/api/config/migrate', 'POST', payload);
    migrate.applying = false;
    if (!r || !r.ok) {
      const msg = (r && (r.message || r.error)) || 'No se pudo migrar la configuración.';
      migrate.applyError = msg;
      toast(msg, 'bad');
      sfx('error');
      renderMigrate();
      return;
    }
    sfx('save');
    const applied = Number(r.applied) || 0;
    const omitted = Array.isArray(r.skipped) ? r.skipped.length : 0;
    const same = Number(r.same) || 0;
    closeMigrate(true);
    toast('Configuración migrada: ' + applied + ' aplicados · ' + same + ' iguales' + (omitted ? ' · ' + omitted + ' omitidos' : '') + '.', 'good');
    await refreshState(true);
    if (rawLoaded && !rawDirty) loadRaw();
  }

  function initMigrateEvents() {
    const m = $('#migrateModal');
    if (!m || m.__migBound) return;
    m.__migBound = true;
    const closer = $('#migrateClose');
    if (closer) closer.addEventListener('click', () => closeMigrate());
    m.addEventListener('pointerdown', (ev) => { if (ev.target === m) closeMigrate(); });
    m.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { ev.preventDefault(); closeMigrate(); } });
    m.addEventListener('click', (ev) => {
      const t = ev.target instanceof Element ? ev.target : null;
      if (!t) return;
      const prof = t.closest('[data-mig-key]');
      if (prof && !prof.disabled) {
        const key = prof.dataset.migKey;
        const sel = migrate.profiles.find(p => migrateKey(p) === key);
        if (sel) previewMigrateProfile(sel);
        return;
      }
      const pick = t.closest('#btnConfigMigratePick');
      if (pick) {
        const inp = $('#configMigratePath');
        browseFolder('#configMigratePath', (inp && inp.value) || '', 'Escribe la carpeta en el cuadro de texto y pulsa Analizar.');
        return;
      }
      if (t.closest('#btnConfigMigrateScan')) { scanMigrateFolder(); return; }
      if (t.closest('#btnMigrateApply')) { applyMigrate(); return; }
      if (t.closest('#btnMigrateCancel, #btnMigrateCancel2')) { closeMigrate(); return; }
    });
    m.addEventListener('input', (ev) => {
      const t = ev.target;
      if (t && t.id === 'configMigratePath') migrate.path = t.value;
    });
  }

  // ------------------------------------------------------------------ inicio y monitor
  function renderStatus() {
    if (!state) return;
    const running = !!state.game_running;
    const pill = $('#statusPill'), txt = $('#statusText');
    if (pill) pill.classList.toggle('running', running);
    if (txt) txt.textContent = running ? (launcherName() + ' abierto') : 'En espera';
  }

  function vramState(c, ratio) {
    const level = c.level || 0;
    const over = c.over_target_samples || 0;
    const share = c.budget_samples ? over / c.budget_samples : 0;
    if (level > 0 || ratio >= 1 || share >= 0.05) return 'bad';
    if ((c.at_budget_samples || 0) > 0 || over > 0 || ratio > 0.9) return 'warn';
    return 'good';
  }
  function vramChipText(c, vState) {
    if (vState === 'bad') return (c.level || 0) > 0 ? 'Nivel ' + c.level : 'Sobre el presupuesto';
    if (vState === 'warn') return 'Al límite';
    return 'Estable';
  }

  function syncHeroWidth() {
    const seg = $('.profile-block .segmented');
    const hero = $('.hero-actions');
    if (!seg || !hero) return;
    const w = Math.round(seg.getBoundingClientRect().width);
    if (w > 0) hero.style.width = w + 'px';
  }

  // El panel de avisos no debe crecer más que la columna de botones: si hay
  // varios avisos a la vez (VODKA sin instalar + Menyoo + errores...) se
  // desplaza el resto de la interfaz. Se limita a la altura real de
  // .hero-actions y, si no caben, se hace scroll dentro del propio panel.
  function syncNoticesHeight() {
    const hero = $('.hero-actions');
    const notices = $('#homeNotices');
    if (!hero || !notices) return;
    const h = Math.round(hero.getBoundingClientRect().height);
    if (h > 0) notices.style.maxHeight = h + 'px';
  }

  function renderHome() {
    if (!state) return;
    syncHeroWidth();
    const log = state.log || {};
    const has = !!log.exists;
    const upd = String(log.updated || '');
    setVal($('#homeUpdated'), has && upd.length >= 16 ? 'Último dato ' + upd.slice(11, 16) : (has ? 'Sesión detectada' : 'Sin sesión aún'));
    const fps = typeof log.fps === 'number' ? log.fps : null;
    const ms = typeof log.ms_frame === 'number' ? log.ms_frame : null;
    setVal($('#homeFps'), fps !== null ? fmt(fps, 1) : '—');
    setVal($('#homeMs'), ms !== null ? fmt(ms, 1) + ' ms / fotograma' : '— ms / fotograma');
    const fgMap = { '2x': 2, '3x': 3, '4x': 4 };
    const fgSetting = state.settings ? state.settings.frame_generation : '';
    let fgMult = fgMap[fgSetting] || (typeof log.frame_gen === 'number' && log.frame_gen > 1 ? log.frame_gen : 1);
    setVal($('#homePresented'), fps !== null ? fmtInt(fps * fgMult) : '—');
    setVal($('#homeFg'), fgMult > 1 ? 'FG ' + fgMult + 'x · ' + fgMult + '× base' : 'FG desactivado');

    const card = log.card || null;
    const vramEl = $('#homeVram'), chip = $('#homeVramChip'), bar = $('#homeVramBar'), foot = $('#homeHeadroom');
    if (card && card.card_mb != null) {
      const html = fmtInt(card.card_mb) + ' <span>/ ' + (card.budget_mb != null ? fmtInt(card.budget_mb) : '—') + ' MB</span>';
      if (vramEl && vramEl.innerHTML !== html) vramEl.innerHTML = html;
      const ratio = card.budget_mb ? Math.max(0, Math.min(1, card.card_mb / card.budget_mb)) : 0;
      const vState = vramState(card, ratio);
      if (bar) {
        bar.style.width = (ratio * 100).toFixed(1) + '%';
        bar.className = 'bar-fill' + (vState === 'bad' ? ' bad' : vState === 'warn' ? ' warn' : '');
      }
      if (chip) {
        chip.textContent = vramChipText(card, vState);
        chip.className = 'stat-chip ' + vState;
      }
      if (foot) foot.textContent = 'Margen mínimo ' + fmtInt(card.min_headroom_mb) + ' MB · objetivo ' + fmtInt(card.target_mb) + ' MB';
    } else {
      if (vramEl) vramEl.innerHTML = '— <span>/ — MB</span>';
      if (bar) { bar.style.width = '0%'; bar.className = 'bar-fill'; }
      if (chip) { chip.textContent = 'Sin datos'; chip.className = 'stat-chip'; }
      if (foot) foot.textContent = 'Sin datos de memoria en el log';
    }

    const fd = beaseFriendsData();
    const playing = fd.items.filter(x => x && x.playing);
    setVal($('#homeFriends'), playing.length
      ? playing.slice(0, 3).map(x => x.card_name || x.alias || x.name || 'Amigo').join(', ') + (playing.length > 3 ? ' y ' + (playing.length - 3) + ' más' : '')
      : (fd.items.length ? 'Nadie jugando ahora' : 'Aún no tienes amigos Bease'));
    const fChip = $('#homeFriendsChip');
    if (fChip) {
      fChip.textContent = playing.length ? (playing.length === 1 ? '1 jugando' : playing.length + ' jugando') : (fd.items.length ? '0 jugando' : 'Sin amigos');
      fChip.className = 'stat-chip' + (playing.length ? ' good' : '');
    }
    const fFoot = $('#homeFriendsFoot');
    if (fFoot) fFoot.textContent = fd.items.length ? (fd.items.length === 1 ? '1 amigo Bease' : fd.items.length + ' amigos Bease') : 'Añade amigos en la pestaña Amigos';
    renderHomeNotices();
  }

  function collectHomeNotices() {
    const items = [];
    const l = normalizeLauncher(cfgInfo || {});
    if (!l.found) {
      items.push(SOLID
        ? { text: 'No se detecta VODKA. Configúralo en Launchers.', tab: 'launchers', kind: 'warn' }
        : { text: 'No se detecta VODKA. Configúralo en Ajustes.', tab: 'settings', kind: 'warn' });
    }
    if (cfgInfo && cfgInfo.other_data) {
      items.push({ text: 'También hay partidas en otra carpeta: ' + cfgInfo.other_data, tab: 'backups', kind: 'info' });
    }
    if (lastCheck && lastCheck.bease && lastCheck.bease.behind) {
      items.push({ text: 'Actualización de Bease disponible: v' + lastCheck.bease.latest + '.', tab: 'updates', kind: 'info' });
    }
    const wl = vodkaStatus && vodkaStatus.launcher;
    const mm = state && (state.menyoo || (onlineState && onlineState.menyoo));
    if (mm && mm.installed === false) {
      items.push({ text: 'Menyoo DX12 no está instalado (necesario para jugar online).', tab: 'mods', kind: 'warn' });
    }
    const log = state && state.log;
    if (log && Array.isArray(log.issues) && log.issues.some(x => x && x.severity === 'bad')) {
      items.push({ text: SOLID ? 'La última sesión tuvo errores. Revisa Rendimiento.' : 'La última sesión tuvo errores. Revisa el Monitor.', tab: 'monitor', kind: 'bad' });
    }
    return items;
  }

  function renderHomeNotices() {
    const host = $('#homeNotices');
    if (!host) return;
    const items = collectHomeNotices();
    host.innerHTML = '';
    host.classList.toggle('single-ok', !items.length);
    if (!items.length) {
      const row = document.createElement('div');
      row.className = 'home-notice ok';
      row.innerHTML = '<svg viewBox="0 0 24 24"><path d="m5 12.5 4.4 4.4L19 7.3" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg><span>Todo en orden.</span>';
      host.appendChild(row);
      syncNoticesHeight();
      return;
    }
    items.slice(0, 3).forEach(it => {
      const row = document.createElement('button');
      row.type = 'button';
      row.className = 'home-notice ' + (it.kind || 'info');
      row.innerHTML = '<svg viewBox="0 0 24 24"><path d="M12 8v5M12 16h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg><span>' + escapeHtml(it.text) + '</span>';
      row.title = it.text;
      row.addEventListener('click', () => switchTab(it.tab));
      host.appendChild(row);
    });
    syncNoticesHeight();
  }

  // ------------------------------------------------------------------ optimizar
  const OPT_KINDS = {
    browser: 'Navegador: las pestañas gastan mucha memoria', chat: 'Chat o llamadas en segundo plano',
    media: 'Música o vídeo', store: 'Tienda de juegos en segundo plano',
    sync: 'Sincroniza archivos y usa disco y red', capture: 'Grabación o captura (ciérrala si no grabas)',
    overlay: 'Overlay que puede molestar al juego', extra: 'Extra que puedes cerrar para jugar',
    download: 'Descargas: usan disco y red', other: 'Otra app abierta',
  };

  function renderOptimize(apps) {
    const host = $('#optList');
    if (!host) return;
    if (!apps.length) {
      host.innerHTML = '<div class="mini-note">No hay apps de más abiertas.</div>';
      return;
    }
    host.replaceChildren(...apps.map((app, i) => {
      const row = document.createElement('div');
      row.className = 'opt-row';
      row.style.setProperty('--i', Math.min(i, 12));
      row.innerHTML = '<span class="opt-text"><strong>' + escapeHtml(app.name) + '</strong><small>' +
        escapeHtml(OPT_KINDS[app.kind] || OPT_KINDS.other) + '</small></span><span class="opt-mem">' +
        fmtInt(app.mb) + ' MB</span><button type="button" class="btn btn-ghost btn-mini" data-sfx="click"></button>';
      const btn = row.querySelector('button');
      btn.dataset.force = app.window ? '' : '1';
      btn.textContent = app.window ? 'Cerrar' : 'Forzar cierre';
      btn.addEventListener('click', () => closeOptimizeApp(app, row, btn));
      return row;
    }));
  }

  async function scanOptimize() {
    const btn = $('#btnOptScan'), host = $('#optList');
    if (!btn || !host) return;
    btn.disabled = true;
    host.innerHTML = '<div class="mini-note">Escaneando…</div>';
    // el brillo va en la lista: animar la tarjeta reiniciaría su entrada de pestaña
    host.classList.add('scanning');
    // el escaneo es casi instantáneo: un mínimo para que el brillo se vea
    const [r] = await Promise.all([api('/api/optimize/scan'), new Promise(done => setTimeout(done, 600))]);
    host.classList.remove('scanning');
    btn.disabled = false;
    if (r && r.ok && Array.isArray(r.apps)) renderOptimize(r.apps);
    else host.innerHTML = '<div class="mini-note">No se pudo escanear.</div>';
  }

  function closeOptimizeApp(app, row, btn) {
    const run = async (force) => {
      btn.disabled = true;
      const r = await api('/api/optimize/close', 'POST', { exe: app.exe, force });
      btn.disabled = false;
      toast((r && (r.message || r.error)) || 'No se pudo cerrar.', r && r.ok ? 'good' : 'bad');
      if (r && (r.closed || r.found === false)) {
        row.remove();
        if (!$('#optList .opt-row')) renderOptimize([]);
      } else if (r && r.found) {
        btn.dataset.force = '1';
        btn.textContent = 'Forzar cierre';
      }
    };
    if (!btn.dataset.force) { run(false); return; }
    openModal({
      title: '¿Forzar el cierre de ' + app.name + '?',
      text: 'Se termina la app al momento: lo que no hayas guardado en ella se pierde.',
      confirm: 'Forzar cierre',
      cancel: 'Cancelar',
      onConfirm: () => run(true),
    });
  }

  function renderMonitor(log) {
    syncBogdyCacheButton();
    if (!state) return;
    log = log || state.log || {};
    const has = !!log.exists;
    const upd = String(log.updated || '');
    setVal($('#monUpdated'), has && upd.length >= 16 ? 'Log ' + upd.slice(11, 16) : (has ? 'Sesión' : 'Sin datos'));
    const fps = typeof log.fps === 'number' ? log.fps : null;
    const ms = typeof log.ms_frame === 'number' ? log.ms_frame : null;
    setVal($('#monFps'), fps !== null ? fmt(fps, 1) : '—');
    setVal($('#monMs'), fps !== null
      ? fmt(ms, 1) + ' ms por fotograma · ' + (Array.isArray(log.fps_history) ? log.fps_history.length : 0) + ' muestras'
      : 'Sin datos de la sesión');

    const c = log.card || null;
    const bar = $('#monVramBar'), chip = $('#monLevel'), chips = $('#monChips');
    if (c && c.card_mb != null) {
      setVal($('#monCard'), fmtInt(c.card_mb) + ' MB');
      setVal($('#monBudget'), fmtInt(c.budget_mb) + ' MB');
      setVal($('#monHeadroom'), c.min_headroom_mb != null ? fmtInt(c.min_headroom_mb) + ' MB' : '—');
      const ratio = c.budget_mb ? Math.max(0, Math.min(1, c.card_mb / c.budget_mb)) : 0;
      const vState = vramState(c, ratio);
      if (bar) { bar.style.width = (ratio * 100).toFixed(1) + '%'; bar.className = 'bar-fill' + (vState === 'bad' ? ' bad' : vState === 'warn' ? ' warn' : ''); }
      if (chip) {
        chip.textContent = vramChipText(c, vState);
        chip.className = 'stat-chip ' + vState;
      }
      if (chips) {
        chips.innerHTML = '';
        const add = (txt, cls) => { const s = document.createElement('span'); s.className = 'stat-chip' + (cls ? ' ' + cls : ''); s.textContent = txt; chips.appendChild(s); };
        if (c.target_mb != null) add('Objetivo ' + fmtInt(c.target_mb) + ' MB');
        const over = c.over_target_samples ?? 0;
        const share = c.budget_samples ? over / c.budget_samples : 0;
        add('Sobre objetivo ' + over + '/' + (c.budget_samples ?? 0), (c.level || 0) > 0 || share >= 0.05 ? 'bad' : over ? 'warn' : 'good');
        add('En presupuesto ' + (c.at_budget_samples ?? 0) + '/' + (c.budget_samples ?? 0), (c.at_budget_samples ? 'warn' : 'good'));
        add('Rechazos ' + (c.refused ?? 0), (c.refused ? 'warn' : 'good'));
      }
    } else {
      setVal($('#monCard'), '—');
      setVal($('#monBudget'), '—');
      setVal($('#monHeadroom'), '—');
      if (bar) { bar.style.width = '0%'; bar.className = 'bar-fill'; }
      if (chip) { chip.textContent = 'Sin datos'; chip.className = 'stat-chip'; }
      if (chips) chips.innerHTML = '';
    }

    const dlss = log.dlss || null;
    let dlssTxt = '—';
    if (dlss) {
      dlssTxt = (dlss.render || '—') + ' → ' + (dlss.output || '—');
      if (dlss.ray_reconstruction) dlssTxt += ' · RR ' + dlss.ray_reconstruction;
    } else if (state.settings && state.settings.upscaler_mode) {
      dlssTxt = choiceLabel('upscaler_mode', state.settings.upscaler_mode) + ' (config)';
    }
    setVal($('#monDlss'), dlssTxt);

    const w = log.water || null;
    let wTxt = '—';
    if (w) {
      const parts = [];
      if (w.traced) parts.push('trazado ' + w.traced);
      if (w.written) parts.push('escrito ' + w.written);
      if (w.full_record === 'true' || w.full_record === '1') parts.push('registro completo');
      wTxt = parts.join(' · ') || w.raw || '—';
    } else if (state.settings && state.settings.reflection_quality) {
      wTxt = choiceLabel('reflection_quality', state.settings.reflection_quality) + (state.settings.water_quality ? ' · Agua ' + choiceLabel('water_quality', state.settings.water_quality) : '') + ' (config)';
    }
    setVal($('#monWater'), wTxt);

    const fgMap = { '2x': 2, '3x': 3, '4x': 4 };
    const fgSetting = state.settings ? state.settings.frame_generation : '';
    const fgMult = fgMap[fgSetting] || 1;
    let fgTxt = '—';
    if (fgSetting) fgTxt = fgMult > 1 ? ('FG ' + fgSetting + (fps !== null ? ' · ~' + fmtInt(fps * fgMult) + ' presentados' : '')) : 'Desactivado';
    setVal($('#monFg'), fgTxt);
    setVal($('#monOutput'), (dlss && dlss.output) || (state.settings && state.settings.resolution) || '—');

    const errs = Array.isArray(log.errors) ? log.errors : [];
    const warns = Number(log.warnings) || 0;
    const hitches = Number(log.hitches) || 0;
    const issuesRaw = Array.isArray(log.issues) ? log.issues : null;
    const issues = issuesRaw || errs.map(e => ({
      id: 'generic_errors', severity: 'bad', title: 'Error en la sesión', detail: String(e), count: 1, examples: [],
      fixes: [{ text: 'Revisa los ajustes y exporta los logs.', action: 'logs' }],
    }));
    const badN = issues.filter(x => x && x.severity === 'bad').length;
    const warnN = issues.filter(x => x && x.severity !== 'bad').length;
    const chipI = $('#monIssuesChip');
    if (chipI) {
      chipI.textContent = (badN ? badN + ' errores' : 'Sin errores') + ' · ' + (issuesRaw ? warnN : warns) + ' avisos';
      chipI.className = 'stat-chip ' + (badN ? 'bad' : ((warnN || warns || hitches) ? 'warn' : 'good'));
    }
    const box = $('#monIssues');
    if (box) {
      box.innerHTML = '';
      box.setAttribute('role', 'list');
      const addLine = (txt, cls) => {
        const d = document.createElement('div');
        d.className = 'issue' + (cls ? ' ' + cls : '');
        d.setAttribute('role', 'listitem');
        d.textContent = txt;
        box.appendChild(d);
      };
      if (!has && !issues.length && !errs.length && !warns && !hitches) {
        addLine('Abre VODKA una vez para analizar la sesión.', 'empty');
      } else if (issuesRaw && !issues.length) {
        addLine('Sin problemas detectados en la última sesión.', 'empty');
      } else {
        issues.slice(0, 12).forEach(it => {
          if (!it || typeof it !== 'object') return;
          const sev = it.severity === 'bad' ? 'bad' : 'warn';
          const d = document.createElement('div');
          d.className = 'issue issue-item ' + sev;
          d.setAttribute('role', 'listitem');
          const head = document.createElement('div');
          head.className = 'issue-head';
          const chip = document.createElement('span');
          chip.className = 'issue-chip ' + sev;
          chip.textContent = sev === 'bad' ? 'Error' : 'Aviso';
          const ttl = document.createElement('strong');
          ttl.className = 'issue-title';
          ttl.textContent = it.title || it.id || 'Aviso';
          head.appendChild(chip);
          head.appendChild(ttl);
          const cnt = Number(it.count) || 0;
          if (cnt > 1) {
            const c = document.createElement('span');
            c.className = 'issue-count';
            c.textContent = '×' + cnt;
            head.appendChild(c);
          }
          d.appendChild(head);
          if (it.detail) {
            const det = document.createElement('div');
            det.className = 'issue-detail';
            det.textContent = String(it.detail);
            d.appendChild(det);
          }
          const exs = Array.isArray(it.examples) ? it.examples.filter(Boolean).slice(0, 3) : [];
          if (exs.length) {
            const ul = document.createElement('ul');
            ul.className = 'issue-examples';
            exs.forEach(x => {
              const li = document.createElement('li');
              li.textContent = String(x);
              ul.appendChild(li);
            });
            d.appendChild(ul);
          }
          box.appendChild(d);
        });
        if (!issuesRaw) {
          if (warns) addLine(warns + ' avisos (WARN) en el log de la sesión.');
          if (hitches) addLine(hitches + ' hitches: fotogramas por encima del umbral de tiempo.');
        }
        if (!box.children.length) {
          if (issuesRaw) addLine('Sin problemas detectados en la última sesión.', 'empty');
          else addLine('Sin errores ni avisos en la última sesión.', 'empty');
        }
      }
    }
    renderMonitorSolver(log, has, issues, issuesRaw);
    drawSparkline();
  }

  const MON_ACTION_LABELS = {
    settings: SOLID ? 'Ir a Gráficos' : 'Ir a Ajustes',
    raw: SOLID ? 'Abrir Avanzado (F10)' : 'Abrir Config libre',
    backups: SOLID ? 'Ver Partidas' : 'Ver Copias',
    mods: 'Ir a Mods',
    logs: 'Exportar logs',
  };

  async function applyIssueFix(btn) {
    btn.disabled = true;
    const r = await api('/api/issues/fix', 'POST', { id: btn.dataset.monFix });
    const ok = !!(r && r.ok);
    toast((r && (r.message || r.error)) || 'No se pudieron aplicar los ajustes.', ok ? 'good' : 'bad');
    sfx(ok ? 'select' : 'error');
    if (ok) btn.textContent = 'Aplicado: se nota al relanzar';
    else btn.disabled = false;
  }
  function renderMonitorSolver(log, has, issues, issuesRaw) {
    const box = $('#monSolverBody'), chip = $('#monSolverChip');
    if (!box) return;
    box.innerHTML = '';
    const list = (Array.isArray(issues) ? issues : []).filter(x => x && typeof x === 'object');
    const badN = list.filter(x => x.severity === 'bad').length;
    if (chip) {
      chip.textContent = list.length ? (list.length + (list.length === 1 ? ' problema' : ' problemas')) : 'Sin problemas';
      chip.className = 'stat-chip ' + (badN ? 'bad' : (list.length ? 'warn' : 'good'));
    }
    if (!has && !list.length) {
      box.innerHTML = '<div class="solver-empty">Abre VODKA una vez para analizar la sesión.</div>';
      return;
    }
    if (!list.length) {
      box.innerHTML = '<div class="solver-empty">Sin problemas detectados en la última sesión.</div>';
      return;
    }
    const diag = log && log.diagnosis && typeof log.diagnosis === 'object' ? log.diagnosis : null;
    if (diag && diag.summary) {
      const p = document.createElement('p');
      p.className = 'solver-summary';
      p.textContent = String(diag.summary);
      box.appendChild(p);
    }
    const wrap = document.createElement('div');
    wrap.className = 'solver-list';
    wrap.setAttribute('role', 'list');
    list.slice(0, 12).forEach(it => {
      const sev = it.severity === 'bad' ? 'bad' : 'warn';
      const item = document.createElement('div');
      item.className = 'solver-item ' + sev;
      item.setAttribute('role', 'listitem');
      const h = document.createElement('div');
      h.className = 'solver-item-head';
      const ch = document.createElement('span');
      ch.className = 'issue-chip ' + sev;
      ch.textContent = sev === 'bad' ? 'Error' : 'Aviso';
      const t = document.createElement('strong');
      t.textContent = it.title || it.id || 'Problema';
      h.appendChild(ch);
      h.appendChild(t);
      item.appendChild(h);
      const fixes = Array.isArray(it.fixes) ? it.fixes.slice(0, 3) : [];
      if (fixes.length) {
        const ol = document.createElement('ol');
        ol.className = 'solver-steps';
        fixes.forEach(fx => {
          if (!fx || typeof fx !== 'object') return;
          const li = document.createElement('li');
          li.className = 'solver-step';
          const txt = document.createElement('span');
          txt.className = 'solver-step-text';
          txt.textContent = String(fx.text || '');
          li.appendChild(txt);
          const act = typeof fx.action === 'string' ? fx.action : '';
          if (MON_ACTION_LABELS[act]) {
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'btn btn-ghost btn-mini solver-btn';
            b.dataset.monAction = act;
            b.dataset.sfx = act === 'logs' ? 'click' : 'tab';
            b.textContent = MON_ACTION_LABELS[act];
            li.appendChild(b);
          }
          ol.appendChild(li);
        });
        if (ol.children.length) item.appendChild(ol);
      }
      const rec = it.recommended && typeof it.recommended === 'object' ? Object.entries(it.recommended) : [];
      const bad = Array.isArray(it.keys) ? it.keys : [];
      const row = document.createElement('div');
      row.className = 'solver-fix';
      if (rec.length || bad.length) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'btn btn-primary btn-mini';
        b.dataset.monFix = String(it.id || '');
        b.dataset.sfx = 'click';
        b.textContent = 'Poner ajustes recomendados';
        const what = document.createElement('small');
        what.textContent = bad.length ? bad.join(', ') : rec.map(([k, v]) => k + ' = ' + v).join(' · ');
        row.appendChild(b);
        row.appendChild(what);
      } else {
        const what = document.createElement('small');
        what.textContent = 'Sin ajuste automático: sigue los pasos.';
        row.appendChild(what);
      }
      item.appendChild(row);
      wrap.appendChild(item);
    });
    box.appendChild(wrap);
  }

  function drawSparkline() {
    const canvas = $('#sparkline');
    if (!canvas) return;
    const w = canvas.clientWidth;
    const h = 120;
    if (!w || w < 20) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const cs = getComputedStyle(document.body);
    const accentRgb = (cs.getPropertyValue('--accent-rgb') || '').trim() || '31, 102, 255';
    const accentBlue = (cs.getPropertyValue('--blue') || '').trim() || '#1f66ff';
    const accentBright = (cs.getPropertyValue('--blue-bright') || '').trim() || '#57a0ff';
    const accentDeep = (cs.getPropertyValue('--blue-deep') || '').trim() || '#0a3fd0';
    const accentMuted = (cs.getPropertyValue('--muted') || '').trim() || '#64748b';
    const family = (SOLID && cs.fontFamily) || '"Segoe UI", sans-serif'; // Solid: el paquete de letras elegido
    ctx.strokeStyle = 'rgba(' + accentRgb + ', .22)';
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 4]);
    for (let i = 1; i <= 3; i++) {
      const y = Math.round(h * i / 4) + 0.5;
      ctx.beginPath(); ctx.moveTo(8, y); ctx.lineTo(w - 8, y); ctx.stroke();
    }
    ctx.setLineDash([]);
    const hist = (state && state.log && Array.isArray(state.log.fps_history)) ? state.log.fps_history : [];
    if (!hist.length) {
      ctx.fillStyle = accentMuted;
      ctx.font = '600 12px ' + family;
      ctx.textAlign = 'center';
      ctx.fillText('Sin historial de fps todavía', w / 2, h / 2 + 4);
      return;
    }
    const data = hist.length === 1 ? [hist[0], hist[0]] : hist;
    const min = Math.min(...data), max = Math.max(...data);
    const pad = Math.max(2, (max - min) * 0.18);
    const lo = Math.max(0, min - pad), hi = max + pad;
    const x0 = 10, x1 = w - 10, y0 = 12, y1 = h - 14;
    const px = (i) => x0 + (x1 - x0) * (i / (data.length - 1));
    const py = (v) => y1 - (y1 - y0) * ((v - lo) / Math.max(0.001, hi - lo));
    ctx.beginPath();
    ctx.moveTo(px(0), py(data[0]));
    for (let i = 1; i < data.length; i++) {
      const mx = (px(i - 1) + px(i)) / 2;
      const my = (py(data[i - 1]) + py(data[i])) / 2;
      ctx.quadraticCurveTo(px(i - 1), py(data[i - 1]), mx, my);
    }
    ctx.lineTo(px(data.length - 1), py(data[data.length - 1]));
    const grad = ctx.createLinearGradient(x0, 0, x1, 0);
    grad.addColorStop(0, accentBright);
    grad.addColorStop(1, accentBlue);
    ctx.strokeStyle = grad;
    ctx.lineWidth = 2.6;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.shadowColor = 'rgba(' + accentRgb + ', .45)';
    ctx.shadowBlur = SOLID ? 0 : 10;
    ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.lineTo(px(data.length - 1), y1);
    ctx.lineTo(px(0), y1);
    ctx.closePath();
    const fill = ctx.createLinearGradient(0, y0, 0, y1);
    fill.addColorStop(0, 'rgba(' + accentRgb + ', .26)');
    fill.addColorStop(1, 'rgba(' + accentRgb + ', 0)');
    ctx.fillStyle = fill;
    ctx.fill();
    const lx = px(data.length - 1), ly = py(data[data.length - 1]);
    ctx.beginPath();
    ctx.arc(lx, ly, 4.2, 0, Math.PI * 2);
    ctx.fillStyle = '#fff';
    ctx.shadowColor = 'rgba(' + accentRgb + ', .85)';
    ctx.shadowBlur = SOLID ? 0 : 12;
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.lineWidth = 2.4;
    ctx.strokeStyle = accentBlue;
    ctx.stroke();
    ctx.fillStyle = accentDeep;
    ctx.font = '700 10px ' + family;
    ctx.textAlign = 'left';
    ctx.fillText(max.toFixed(1) + ' fps', 12, 13);
    ctx.fillText(min.toFixed(1) + ' fps', 12, h - 4);
  }

  // ------------------------------------------------------------------ selectores nativos (pywebview)
  function hasNativePicker() {
    return !!(window.pywebview && window.pywebview.api && (window.pywebview.api.pick_folder || window.pywebview.api.pick_file));
  }

  async function pickNative(kind, start, types) {
    try {
      const api = window.pywebview && window.pywebview.api;
      if (!api) return null;
      const fn = kind === 'folder' ? api.pick_folder : api.pick_file;
      if (typeof fn !== 'function') return null;
      const r = kind === 'folder' ? await fn(String(start || ''), '') : await fn(String(start || ''), '', String(types || 'zip'));
      return r ? String(r) : null;
    } catch (_) { return null; }
  }

  async function browseFolder(inputSel, start, fallbackMsg) {
    const el = $(inputSel);
    if (hasNativePicker()) {
      const p = await pickNative('folder', start);
      if (p && el) { el.value = p; el.dispatchEvent(new Event('input', { bubbles: true })); return p; }
      return null;
    }
    if (el) { el.focus(); try { el.select(); } catch (_) { /* noop */ } }
    if (fallbackMsg) toast(fallbackMsg, '');
    return null;
  }

  async function browseZip(inputSel, start, fallbackMsg) {
    const el = $(inputSel);
    if (hasNativePicker()) {
      const p = await pickNative('file', start, 'zip');
      if (p && el) { el.value = p; el.dispatchEvent(new Event('input', { bubbles: true })); return p; }
      return null;
    }
    if (el) { el.focus(); try { el.select(); } catch (_) { /* noop */ } }
    if (fallbackMsg) toast(fallbackMsg, '');
    return null;
  }

  async function browseArchive(inputSel, start, fallbackMsg) {
    const el = $(inputSel);
    if (hasNativePicker()) {
      const p = await pickNative('file', start, 'archive');
      if (p && el) { el.value = p; el.dispatchEvent(new Event('input', { bubbles: true })); return p; }
      return null;
    }
    if (el) { el.focus(); try { el.select(); } catch (_) { /* noop */ } }
    if (fallbackMsg) toast(fallbackMsg, '');
    return null;
  }

  // ------------------------------------------------------------------ hardware y rendimiento estimado
  async function loadHardware(force = false) {
    if (hwLoading) return hwReport;
    if (hwReport && !force) { renderHardwareHome(); renderWizHardware(); return hwReport; }
    hwLoading = true;
    renderHardwareHome();
    const r = await api('/api/detect' + (force ? '?force=1' : ''));
    hwLoading = false;
    if (!r || !r.ok) { hwReport = null; renderHardwareHome((r && r.error) || ''); renderWizHardware(); return null; }
    hwReport = r;
    $$('.setting-row[data-amd-only]').forEach(row => { row.hidden = !vendorIsAmd(); });
    renderHardwareHome();
    // En Solid los modos están fijos en Gráficos: con la tarjeta detectada cambia cuáles admite AMD.
    if (SOLID) renderPresetGrids();
    renderWizHardware();
    return r;
  }

  function amdReport() {
    return (hwReport && hwReport.amd && typeof hwReport.amd === 'object') ? hwReport.amd : null;
  }
  function vendorIsAmd() {
    const hw = (hwReport && hwReport.hardware) || {};
    const a = amdReport();
    const vendor = String(hw.gpu_vendor || (a && a.vendor) || '').trim().toUpperCase();
    return vendor === 'AMD';
  }
  function amdHomeHtml() {
    const a = amdReport();
    if (!a || !vendorIsAmd()) return '';
    const notes = Array.isArray(a.notes) ? a.notes.filter(Boolean) : [];
    const noteTxt = notes.length ? notes.join(' · ') : 'Soporte AMD experimental. Empieza con FSR y frame generation off; el cristal del coche puede requerir LARP_AMD_GLASS_PREPASS=0.';
    const extra = (a.supported === false)
      ? '<div class="amd-warn" role="alert">VODKA requiere Radeon RX 6000+ y 8 GB VRAM.</div>'
      : '';
    return '<div class="amd-home" data-amd-supported="' + (a.supported === false ? 'false' : 'true') + '">' +
      '<span class="amd-badge" title="' + escapeHtml(a.rdna || 'RDNA2+') + '">AMD RDNA2+ · experimental</span>' +
      '<div class="amd-notes">' + escapeHtml(noteTxt) + '</div>' + extra + '</div>';
  }
  function presetAmdInfo(p) {
    return (p && p.amd && typeof p.amd === 'object') ? p.amd : null;
  }
  function presetAmdBlocked(p) {
    if (!vendorIsAmd() || !p) return false;
    const a = presetAmdInfo(p);
    if (a && a.compatible === false) return true;
    return a ? false : p.id === 'x_ultra';
  }
  function presetAmdReason(p) {
    const a = presetAmdInfo(p);
    if (a && a.reason) return a.reason;
    if (p && p.id === 'x_ultra') return 'El perfil Series X ultra calidad usa DLSS 5 (Neural Rendering) y requiere NVIDIA RTX.';
    return '';
  }

  function renderHwChips(hw) {
    if (!hw) return '';
    const a = amdReport();
    const vendor = hw.gpu_vendor || (a && a.vendor) || '';
    const gpuSubParts = [];
    if (vendor) gpuSubParts.push(String(vendor));
    if (hw.vram_gb) gpuSubParts.push(hw.vram_gb + ' GB VRAM');
    if (hw.driver) gpuSubParts.push('driver ' + hw.driver);
    const chips = [
      ['Tarjeta gráfica', hw.gpu || 'No detectada', gpuSubParts.join(' · ')],
      ['Procesador', hw.cpu || 'No detectado', (hw.cores ? hw.cores + ' núcleos' : '') + (hw.threads ? (hw.cores ? ' · ' : '') + hw.threads + ' hilos' : '')],
      ['Memoria RAM', hw.ram_gb ? hw.ram_gb + ' GB' : '—', hw.os || ''],
      ['Pantalla', hw.resolution ? hw.resolution.replace('x', ' × ') : '—', hw.refresh ? hw.refresh + ' Hz' : ''],
    ];
    return chips.map(c => {
      const sub = c[2] ? '<small>' + escapeHtml(c[2]) + '</small>' : '';
      return '<div class="hw-chip"><span>' + escapeHtml(c[0]) + '</span><strong>' + escapeHtml(c[1]) + '</strong>' + sub + '</div>';
    }).join('');
  }

  // la tabla va plegada; se recuerda si se abrió porque la tarjeta se vuelve a pintar sola
  let perfFoldOpen = false;
  document.addEventListener('toggle', (ev) => {
    if (ev.target.classList && ev.target.classList.contains('perf-fold')) perfFoldOpen = ev.target.open;
  }, true);

  function perfTableHtml(estimates) {
    const list = Array.isArray(estimates) ? estimates : [];
    if (!list.length) return '<div class="mini-note" style="padding:12px">Sin estimaciones disponibles.</div>';
    let rows = '';
    list.forEach(e => {
      const f = Number(e.fps) || 0;
      const vcls = f >= 48 ? 'ok' : f >= 26 ? 'warn' : 'bad';
      const fam = e.family === 's' || (!e.family && e.preset === 's') ? 's' : 'x';
      const pcls = fam === 's' ? 'pf-tag s' : 'pf-tag';
      const bad = escapeHtml(e.badge || e.preset_name || (fam === 's' ? 'Series S' : 'Series X'));
      rows += '<tr><td><span class="' + pcls + '" title="' + escapeHtml(e.preset_name || e.badge || '') + '">' + bad + '</span></td>' +
        '<td>' + escapeHtml(e.label || e.resolution || '') + '<small style="display:block;color:var(--muted);font-size:10.5px">' + escapeHtml(e.resolution || '') + '</small></td>' +
        '<td><strong>' + f + '</strong> fps <small style="color:var(--muted)">· base ' + (Number(e.base_fps) || 0).toFixed(1) + '</small></td>' +
        '<td><span class="pf-verdict ' + vcls + '">' + escapeHtml(e.verdict || '') + '</span></td></tr>';
    });
    return '<details class="perf-fold"' + (perfFoldOpen ? ' open' : '') + '><summary data-sfx="click">Ver FPS estimados</summary>' +
      '<table class="perf-table"><thead><tr><th>Modo</th><th>Resolución</th><th>FPS estimados</th><th>Sensación</th></tr></thead><tbody>' + rows + '</tbody></table></details>';
  }

  function renderHardwareHome(err) {
    const host = $('#homePerfBody');
    if (!host) return;
    if (!hwReport) {
      host.innerHTML = '<div class="mini-note">' + (hwLoading ? 'Detectando componentes del PC…' : escapeHtml(err || 'No se pudieron detectar los componentes. Pulsa «Volver a detectar».')) + '</div>';
      const staleAmd = $('#homeAmdNote'); if (staleAmd) staleAmd.innerHTML = '';
      return;
    }
    const hw = hwReport.hardware || {};
    // Solid ya trae su propio #homePresetGrid en Gráficos (#presetsCard): aquí solo se enlaza.
    const staticPresets = !!$('#presetsCard');
    host.innerHTML =
      '<div class="hw-grid">' + renderHwChips(hw) + '</div>' +
      '<div id="homeAmdNote">' + amdHomeHtml() + '</div>' +
      '<div class="perf-table-wrap glass-soft">' + perfTableHtml(hwReport.estimates) + '</div>' +
      '<div class="mini-note" style="margin-top:8px">' + escapeHtml(hwReport.note || '') + '</div>' +
      '<div class="card-actions" style="margin-top:10px"><span class="mini-note" style="flex:1 1 240px">Modos de juego: se aplican a <code>settings.ini</code> con copia de seguridad. Hay 6 modos disponibles; el lanzador usa el presupuesto de VRAM de su familia (Series X 2600 · Series S 3200).</span>' +
      (staticPresets ? '<button class="btn btn-primary btn-mini" id="btnGoPresets" type="button" data-sfx="tab">Ir a Gráficos</button>' : '') +
      '<button class="btn btn-ghost btn-mini" id="btnOpenWizard2" type="button" data-sfx="click">Abrir asistente</button></div>' +
      (staticPresets ? '' : '<div class="preset-grid" id="homePresetGrid">' + presetsHtml(null) + '</div>');
    const ow = $('#btnOpenWizard2');
    if (ow) ow.addEventListener('click', () => openWizard(false));
    const gp = $('#btnGoPresets');
    if (gp) gp.addEventListener('click', () => switchTab('settings'));
    if (!staticPresets) bindPresetButtons($('#homePresetGrid'));
  }

  // ------------------------------------------------------------------ modos de juego (6 perfiles recomendados)
  async function loadPresets() {
    const r = await api('/api/presets');
    if (r && r.ok && Array.isArray(r.presets)) { presetsList = r.presets; presetsLoaded = true; }
    else { presetsLoaded = true; }
    renderPresetGrids();
    return presetsList;
  }

  // ------------------------------------------------------------------ configuraciones personalizadas
  function localizeConfigsNow(root) {
    try {
      if (LANG === 'en' && window.BeaseI18n && typeof window.BeaseI18n.refresh === 'function') {
        window.BeaseI18n.refresh(root);
      }
    } catch (_) { /* noop */ }
  }

  function customConfigNameSuggestion() {
    const base = t('Mi configuración') || 'Mi configuración';
    const used = new Set(customConfigs.map(c => String((c && c.name) || '').trim().toLowerCase()));
    if (!used.has(base.toLowerCase())) return base;
    for (let i = 2; i < 10000; i++) {
      const cand = base + ' ' + i;
      if (!used.has(cand.toLowerCase())) return cand;
    }
    return base + ' ' + Date.now();
  }

  function customConfigMetaText(c) {
    const n = Number(c && c.count);
    const count = Number.isFinite(n) ? n : (c && c.settings && typeof c.settings === 'object' ? Object.keys(c.settings).length : 0);
    let text = count === 1 ? '1 ajuste' : count + ' ajustes';
    let when = '';
    const raw = c && (c.updated_at || c.created_at);
    if (raw) {
      const d = new Date(String(raw));
      if (!Number.isNaN(d.getTime())) {
        const p = (v) => String(v).padStart(2, '0');
        when = p(d.getDate()) + '/' + p(d.getMonth() + 1) + '/' + d.getFullYear() + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
      }
    }
    if (when) text += ' · actualizada ' + when;
    if (state && state.game_running) text += ' · Cierra VODKA para aplicar';
    return text;
  }

  async function loadCustomConfigs() {
    const r = await api('/api/custom_configs');
    if (r && r.ok && Array.isArray(r.configs)) {
      customConfigs = r.configs;
      if (r.active) customActive = r.active;
      customConfigsLoaded = true;
      customConfigsError = false;
    } else {
      customConfigs = [];
      customConfigsLoaded = true;
      customConfigsError = true;
    }
    renderCustomConfigs();
    return r;
  }

  // perfiles en Inicio: aplicar, renombrar y borrar desde el mismo desplegable
  const ICON_PENCIL = '<svg viewBox="0 0 24 24"><path d="M4 20h4L19 9a2.1 2.1 0 0 0-3-3L5 17z"/><path d="m14.5 7.5 2.5 2.5"/></svg>';
  const ICON_OVERWRITE = '<svg viewBox="0 0 24 24"><path d="M4.5 10a8 8 0 0 1 13.6-3.6L20 8.5"/><path d="M20 3.5v5h-5"/><path d="M19.5 14a8 8 0 0 1-13.6 3.6L4 15.5"/><path d="M4 20.5v-5h5"/></svg>';
  const ICON_TRASH = '<svg viewBox="0 0 24 24"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v6M14 11v6"/></svg>';
  let profileDrawn = '';
  function setProfileMenu(open) {
    const box = $('#homeProfile'); if (!box) return;
    const btn = $('#homeProfileBtn'), list = $('#homeProfileList');
    open = !!open && customConfigs.length > 0;
    box.classList.toggle('open', open);
    if (list) list.hidden = !open;
    if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }

  function renderCustomConfigs() {
    const box = $('#homeProfile'), name = $('#homeProfileName'), list = $('#homeProfileList'), btn = $('#homeProfileBtn');
    if (!box || !name || !list || !btn) return;
    const running = !!(state && state.game_running);
    const sig = JSON.stringify([customConfigs, customActive, running, customConfigsLoaded, customConfigsError, LANG]);
    if (sig === profileDrawn) return;
    profileDrawn = sig;
    const used = customConfigById(customActive.id);
    box.classList.toggle('in-use', !!used && !customActive.modified);
    name.innerHTML = used
      ? '<em>' + escapeHtml(t(customActive.modified ? 'Modificado' : 'En uso')) + '</em><strong data-no-i18n>' + escapeHtml(String(used.name || '')) + '</strong>'
      : escapeHtml(t(customConfigsError ? 'No se pudieron cargar las configuraciones.' : customConfigs.length ? 'Elige un perfil…' : 'No hay perfiles guardados'));
    btn.disabled = !customConfigs.length;
    list.innerHTML = customConfigs.map((c) => {
      const id = escapeHtml(String((c && c.id) || ''));
      const on = String(c.id) === String(customActive.id);
      return '<li class="profile-row' + (on ? ' active' : '') + '">' +
        '<button type="button" class="profile-apply" data-profile="apply" data-config-id="' + id + '" data-sfx="click" title="' + escapeHtml(customConfigMetaText(c)) + '"' + (running ? ' disabled' : '') + '>' +
        '<i aria-hidden="true">' + (on ? '✓' : '') + '</i><span data-no-i18n>' + escapeHtml(String(c.name || '')) + '</span></button>' +
        '<button type="button" class="profile-icon" data-profile="overwrite" data-config-id="' + id + '" data-sfx="click" title="' + escapeHtml(t('Sobrescribir con los ajustes actuales')) + '" aria-label="' + escapeHtml(t('Sobrescribir con los ajustes actuales')) + '">' + ICON_OVERWRITE + '</button>' +
        '<button type="button" class="profile-icon" data-profile="rename" data-config-id="' + id + '" data-sfx="click" title="' + escapeHtml(t('Renombrar')) + '" aria-label="' + escapeHtml(t('Renombrar')) + '">' + ICON_PENCIL + '</button>' +
        '<button type="button" class="profile-icon danger" data-profile="delete" data-config-id="' + id + '" data-sfx="click" title="' + escapeHtml(t('Eliminar')) + '" aria-label="' + escapeHtml(t('Eliminar')) + '">' + ICON_TRASH + '</button>' +
        '</li>';
    }).join('');
    if (!customConfigs.length) setProfileMenu(false);
  }

  function customConfigById(id) {
    return customConfigs.find(c => String(c.id) === String(id)) || null;
  }

  function openCustomConfigModal(mode, id) {
    const m = $('#customConfigModal');
    if (!m) return;
    const rename = mode === 'rename';
    const target = rename ? customConfigById(id) : null;
    if (rename && !target) return;
    customConfigMode = rename ? 'rename' : 'create';
    customConfigEditingId = rename ? target.id : null;
    const title = $('#customConfigModalTitle');
    const hint = $('#customConfigModalHint');
    const input = $('#customConfigName');
    const confirm = $('#btnCustomConfigModalConfirm');
    if (rename) {
      if (title) title.textContent = 'Renombrar configuración';
      if (hint) hint.textContent = 'Escribe el nuevo nombre de la configuración.';
      if (confirm) confirm.textContent = 'Renombrar';
      if (input) input.value = String(target.name || '');
    } else {
      if (title) title.textContent = 'Guardar configuración';
      if (hint) hint.textContent = 'Se guardarán los ajustes válidos de tu settings.ini actual.';
      if (confirm) confirm.textContent = 'Guardar';
      if (input) input.value = customConfigNameSuggestion();
    }
    m.classList.add('show');
    m.setAttribute('aria-hidden', 'false');
    localizeConfigsNow(m);
    setTimeout(() => {
      try { if (input) { input.focus(); input.select(); } } catch (_) { /* noop */ }
    }, 60);
  }

  function closeCustomConfigModal() {
    const m = $('#customConfigModal');
    if (!m) return;
    m.classList.remove('show');
    m.setAttribute('aria-hidden', 'true');
    customConfigEditingId = null;
    customConfigMode = 'create';
  }

  // Un perfil recoge lo que hay en pantalla: lo que esté sin guardar se guarda primero en settings.ini.
  async function saveDraftBeforeProfile() {
    if (!isDirty() || (state && state.game_running)) return true;  // jugando no se escribe: va lo de settings.ini
    await saveSettings();
    return !isDirty();
  }

  async function submitCustomConfigModal() {
    if (customConfigSubmitting) return;
    const m = $('#customConfigModal');
    if (!m || !m.classList.contains('show')) return;
    const input = $('#customConfigName');
    const hint = $('#customConfigModalHint');
    const confirm = $('#btnCustomConfigModalConfirm');
    const name = input ? input.value : '';
    const mode = customConfigMode;
    const id = customConfigEditingId;
    customConfigSubmitting = true;
    if (confirm) confirm.disabled = true;
    try {
      if (mode !== 'rename' && !(await saveDraftBeforeProfile())) return;
      const r = mode === 'rename'
        ? await api('/api/custom_configs', 'POST', { action: 'rename', id: id, name: name })
        : await api('/api/custom_configs', 'POST', { action: 'create', name: name });
      if (r && r.ok) {
        closeCustomConfigModal();
        if (Array.isArray(r.configs)) customConfigs = r.configs;
        if (r.active) customActive = r.active;
        customConfigsLoaded = true;
        customConfigsError = false;
        renderCustomConfigs();
        toast(r.message || (mode === 'rename' ? 'Configuración renombrada.' : 'Configuración guardada.'), 'good');
        sfx('save');
      } else {
        const msg = (r && r.error) || (mode === 'rename' ? 'No se pudo renombrar la configuración.' : 'No se pudo guardar la configuración.');
        if (hint) { hint.textContent = msg; localizeConfigsNow(hint); }
        toast(msg, 'bad');
        sfx('error');
      }
    } finally {
      customConfigSubmitting = false;
      if (confirm) confirm.disabled = false;
    }
  }

  function overwriteCustomConfig(id) {
    const target = customConfigById(id);
    if (!target) return;
    openModal({
      title: '¿Sobrescribir la configuración «' + String(target.name || '') + '»?',
      text: 'Se cambiará lo que tenía guardado por tus ajustes actuales.',
      confirm: 'Sobrescribir',
      cancel: 'Cancelar',
      onConfirm: async () => {
        if (!(await saveDraftBeforeProfile())) return;
        const r = await api('/api/custom_configs', 'POST', { action: 'overwrite', id: target.id });
        if (r && r.ok) {
          if (Array.isArray(r.configs)) customConfigs = r.configs;
          if (r.active) customActive = r.active;
          renderCustomConfigs();
          toast(r.message || 'Configuración guardada.', 'good');
          sfx('save');
        } else {
          toast((r && r.error) || 'No se pudo guardar la configuración.', 'bad');
          sfx('error');
        }
      },
    });
  }

  function deleteCustomConfig(id) {
    const target = customConfigById(id);
    if (!target) return;
    openModal({
      title: '¿Eliminar la configuración «' + String(target.name || '') + '»?',
      text: 'Se eliminará de Bease. Tu settings.ini actual no cambia.',
      confirm: 'Eliminar',
      cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/custom_configs', 'POST', { action: 'delete', id: target.id });
        if (r && r.ok) {
          if (Array.isArray(r.configs)) customConfigs = r.configs;
          else customConfigs = customConfigs.filter(c => String(c.id) !== String(target.id));
          if (r.active) customActive = r.active;
          renderCustomConfigs();
          toast(r.message || 'Configuración eliminada.', 'good');
          sfx('save');
        } else {
          toast((r && r.error) || 'No se pudo eliminar la configuración.', 'bad');
          sfx('error');
        }
      },
    });
  }

  async function applyCustomConfig(id) {
    if (state && state.game_running) {
      toast('Cierra VODKA antes de aplicar una configuración (se edita settings.ini).', 'bad');
      sfx('error');
      return;
    }
    const target = customConfigById(id);
    if (!target) return;
    const pending = await profileChangesText();
    openModal({
      title: '¿Aplicar la configuración «' + String(target.name || '') + '»?',
      text: 'Se aplicarán sus ajustes a settings.ini con copia de seguridad. Se aplica al relanzar VODKA.' + pending + dirtyDraftWarningText() + rawDraftWarningText(),
      confirm: 'Aplicar configuración',
      cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/custom_configs', 'POST', { action: 'apply', id: target.id });
        if (r && r.ok) {
          sfx('save');
          toast(r.message || 'Configuración aplicada.', 'good');
          await refreshState(true);
          loadPresets();
          loadCustomConfigs();
        } else {
          toast((r && r.error) || 'No se pudo aplicar la configuración.', 'bad');
          sfx('error');
        }
      },
    });
  }

  function initCustomConfigsEvents() {
    const box = $('#homeProfile');
    if (box) {
      box.addEventListener('click', (ev) => {
        const el = ev.target instanceof Element ? ev.target : null;
        if (!el) return;
        if (el.closest('#homeProfileBtn')) { setProfileMenu(!box.classList.contains('open')); return; }
        const btn = el.closest('[data-profile]');
        if (!btn || btn.disabled) return;
        const action = btn.dataset.profile, id = btn.dataset.configId;
        setProfileMenu(false);
        if (action === 'apply') applyCustomConfig(id);
        else if (action === 'overwrite') overwriteCustomConfig(id);
        else if (action === 'rename') openCustomConfigModal('rename', id);
        else if (action === 'delete') deleteCustomConfig(id);
      });
      document.addEventListener('pointerdown', (ev) => { if (ev.target instanceof Node && !box.contains(ev.target)) setProfileMenu(false); });
      box.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { setProfileMenu(false); const b = $('#homeProfileBtn'); if (b) b.focus(); } });
    }
    const homeSaveBtn = $('#btnHomeSavePreset');
    if (homeSaveBtn) homeSaveBtn.addEventListener('click', () => openCustomConfigModal('create'));
    const m = $('#customConfigModal');
    if (m) m.addEventListener('pointerdown', (ev) => { if (ev.target === m) closeCustomConfigModal(); });
    const closeBtn = $('#customConfigModalClose');
    const cancelBtn = $('#btnCustomConfigModalCancel');
    const confirmBtn = $('#btnCustomConfigModalConfirm');
    const input = $('#customConfigName');
    if (closeBtn) closeBtn.addEventListener('click', closeCustomConfigModal);
    if (cancelBtn) cancelBtn.addEventListener('click', closeCustomConfigModal);
    if (confirmBtn) confirmBtn.addEventListener('click', () => { submitCustomConfigModal(); });
    if (input) input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); submitCustomConfigModal(); }
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Escape') return;
      const modal = $('#customConfigModal');
      if (modal && modal.classList.contains('show')) { ev.preventDefault(); closeCustomConfigModal(); }
    });
  }

  function presetCardHtml(p, sel) {
    const active = !!p.matches || sel === p.id;
    const fam = p.family === 's' ? 's' : 'x';
    const tag = fam === 's' ? 'pf-tag s' : 'pf-tag';
    const badge = p.badge || (fam === 's' ? 'Series S' : 'Series X');
    const amd = presetAmdInfo(p);
    const showAmd = vendorIsAmd() && !!amd;
    const amdBlocked = presetAmdBlocked(p);
    const amdReason = presetAmdReason(p);
    const stateTxt = amdBlocked ? (amdReason || 'No disponible en AMD') : (p.matches ? 'Coincide con tu settings.ini actual' : (p.differences ? p.differences + ' ajustes distintos de tu settings.ini' : 'Listo para aplicar'));
    const dlss5 = !!(p.settings && p.settings.neural_rendering === 'on');
    const hint = p.hint ? '<p class="preset-hint">' + escapeHtml(p.hint) + '</p>' : '';
    const amdChip = showAmd ? '<span class="stat-chip amd-chip ' + (amd.compatible === false ? 'bad' : 'good') + '" title="' + escapeHtml(amdReason || '') + '">' + (amd.compatible === false ? 'No compatible AMD' : 'Compatible AMD') + '</span>' : '';
    const amdHint = (vendorIsAmd() && (amdReason || amdBlocked)) ? '<p class="preset-hint preset-amd-hint">' + escapeHtml(amdReason || 'No disponible en AMD') + '</p>' : '';
    const btnDisabled = p.matches || amdBlocked;
    const btnText = amdBlocked ? 'No disponible en AMD' : (p.matches ? 'Ya aplicado' : 'Aplicar modo');
    return '<div class="preset-card' + (active ? ' active' : '') + (amdBlocked ? ' amd-blocked' : '') + '" data-preset-card="' + escapeHtml(p.id) + '">' +
      '<h4>' + escapeHtml(p.name) + ' <span class="' + tag + '">' + escapeHtml(badge) + '</span></h4>' +
      '<p>' + escapeHtml(p.summary || '') + '</p>' + hint + amdHint +
      '<div class="preset-meta"><span class="stat-chip">stream budget ' + escapeHtml(String(p.stream_budget || '')) + '</span><span class="stat-chip">' + escapeHtml(p.console || '') + '</span>' +
      (dlss5 ? '<span class="stat-chip dlss5" title="Neural Rendering (DLSS 5) activado en este modo">DLSS 5</span>' : '') +
      amdChip +
      (p.stock ? '<span class="stat-chip" title="Valores de serie de VODKA sin overrides en settings.ini">Sin overrides</span>' : '') +
      (p.matches ? '<span class="stat-chip">Activo ahora</span>' : '') + '</div>' +
      '<div class="card-actions"><button class="btn btn-primary btn-mini" type="button" data-preset-apply="' + escapeHtml(p.id) + '" data-sfx="click"' + (btnDisabled ? ' disabled' : '') + (amdBlocked ? ' title="' + escapeHtml(amdReason || 'No disponible en AMD') + '"' : '') + '>' + btnText + '</button>' +
      '<span class="mini-note" style="flex:1 1 140px">' + escapeHtml(stateTxt) + '</span></div></div>';
  }

  function presetsHtml(sel) {
    if (!presetsList.length) return '<div class="mini-note">Cargando perfiles…</div>';
    return presetsList.map(p => presetCardHtml(p, sel)).join('');
  }

  function renderPresetGrids() {
    const home = $('#homePresetGrid');
    // La fija de Solid solo se repinta si cambia: el buscador guarda referencias a sus tarjetas.
    if (home && SOLID) setHTMLIfChanged(home, presetsHtml(null), bindPresetButtons);
    else if (home) { home.innerHTML = presetsHtml(null); bindPresetButtons(home); }
    const wiz = $('#wizPresetGrid');
    if (wiz) { wiz.innerHTML = presetsHtml(wizard.preset || (presetsList.find(p => p.matches) || {}).id || 'x'); bindPresetButtons(wiz); }
  }

  function bindPresetButtons(scope) {
    if (!scope) return;
    scope.querySelectorAll('[data-preset-apply]').forEach(btn => {
      if (btn.dataset.bound) return;
      btn.dataset.bound = '1';
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        if (scope.id === 'wizPresetGrid') { chooseWizPreset(btn.dataset.presetApply); renderWizSummary(); return; }
        requestApplyPreset(btn.dataset.presetApply);
      });
    });
  }

  async function requestApplyPreset(pid, after) {
    const p = presetsList.find(x => x.id === pid);
    if (!p) return;
    if (presetAmdBlocked(p)) { toast(presetAmdReason(p) || 'Perfil no disponible en AMD.', 'bad'); sfx('error'); return; }
    if (p.matches) { toast('Ese modo ya está aplicado en settings.ini.', ''); return; }
    if (state && state.game_running) { toast('Cierra VODKA antes de cambiar el modo (se edita settings.ini).', 'bad'); sfx('error'); return; }
    const bodyTxt = p.stock
      ? 'Se dejarán los ajustes de serie de VODKA sin overrides en settings.ini' + (p.differences ? ' (se quitarán ' + p.differences + ' claves del archivo)' : '') + '.\nAntes se guarda una copia de seguridad. Se aplica al relanzar VODKA.'
      : 'Se cambiarán ' + (p.differences || 0) + ' ajustes de settings.ini para dejar los valores del perfil ' + p.name + '.\nAntes se guarda una copia de seguridad. Se aplica al relanzar VODKA.';
    const pending = await profileChangesText();
    openModal({
      title: '¿Aplicar el modo ' + p.name + '?',
      text: bodyTxt + pending + dirtyDraftWarningText() + rawDraftWarningText(),
      confirm: 'Aplicar modo', cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/preset/apply', 'POST', { preset: pid });
        if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo aplicar el modo.', 'bad'); sfx('error'); return; }
        sfx('save');
        let okMsg = r.message || 'Modo aplicado.';
        if (r.adapted_for_amd && !/amd/i.test(okMsg)) okMsg += ' Adaptado para AMD.';
        toast(okMsg, 'good');
        if (Array.isArray(r.presets)) { presetsList = r.presets; presetsLoaded = true; }
        await refreshState(true);
        renderPresetGrids();
        if (typeof after === 'function') after(r);
      },
    });
  }

  // ------------------------------------------------------------------ mods
  const MOD_ICONS = {
    plugin: '<path d="M9 3.5h6v3.2a2.3 2.3 0 0 0 0 4.6v9.2H9v-9.2a2.3 2.3 0 0 0 0-4.6z"/><path d="M9 9.5h6"/>',
    folder: '<path d="M3.5 7.5a2 2 0 0 1 2-2h3.6l2 2.2h7.4a2 2 0 0 1 2 2v7.8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    other: '<path d="M6 3.5h8l4 4V20a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1z"/><path d="M14 3.5V8h4"/>',
  };

  async function loadMods() {
    const r = await api('/api/mods');
    if (!r || !r.ok) { modsState = null; renderMods((r && r.error) || ''); return; }
    modsState = r; modsLoaded = true;
    syncMenyooFromModsInfo(r);
    renderMods();
  }

  function syncMenyooFromModsInfo(info) {
    const mm = (info && info.mods && info.mods.menyoo) || (info && info.menyoo) || null;
    if (!mm || typeof mm !== 'object') return;
    if (state) state.menyoo = mm;
    if (onlineState) onlineState.menyoo = mm;
    if (modsState) modsState.menyoo = mm;
  }

  function renderMods(err) {
    const list = $('#modsList'), sum = $('#modsSummary'), ban = $('#modsBanner');
    if (!list) return;
    renderMenyooModsCard();
    if (!modsState) {
      if (sum) sum.textContent = err ? ('No se pudieron cargar los mods: ' + err) : 'Cargando mods…';
      return;
    }
    const running = !!(modsState.game_running || (state && state.game_running));
    if (ban) ban.classList.toggle('hidden', !running);
    const all = $('#modsAllSwitch');
    if (all) {
      all.checked = (modsState.active || 0) > 0;
      all.disabled = running || !((modsState.active || 0) + (modsState.disabled || 0));
    }
    if (sum) {
      const exists = !!modsState.exists;
      sum.textContent = (exists ? ((modsState.active || 0) + ' plugins activos · ' + (modsState.disabled || 0) + ' desactivados · ') : 'La carpeta de mods todavía no existe (se crea al instalar) · ') + 'Carpeta: ' + (modsState.dir || '—');
    }
    list.innerHTML = '';
    const mods = Array.isArray(modsState.mods) ? modsState.mods : [];
    if (!mods.length) {
      const empty = document.createElement('div');
      empty.className = 'mods-empty';
      empty.textContent = modsState.exists ? 'No hay mods en la carpeta de VODKA.' : 'La carpeta de mods todavía no existe. Instala un ZIP o ábrela para crearla.';
      list.appendChild(empty);
      return;
    }
    const icoSvg = (k) => '<svg viewBox="0 0 24 24">' + (MOD_ICONS[k] || MOD_ICONS.other) + '</svg>';
    // Paquetes: todo lo que pertenece a un mismo mod (lo calcula el servidor en `group`) se
    // muestra como una sola entrada, para activar/desactivar o borrar el mod de una vez.
    const groups = new Map();
    mods.forEach(m => {
      const key = m.group || String(m.name).toLowerCase();
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(m);
    });
    groups.forEach((members, key) => {
      if (members.length < 2) {
        const m = members[0];
        const row = document.createElement('div');
        row.className = 'mod-row' + (m.kind === 'folder' ? ' folder' : '') + (m.toggle && !m.enabled ? ' off' : '');
        const ic = document.createElement('span');
        ic.className = 'mod-ico';
        ic.innerHTML = icoSvg(m.kind === 'folder' ? 'folder' : m.kind === 'plugin' ? 'plugin' : 'other');
        const info = document.createElement('div');
        info.className = 'mod-info';
        const strong = document.createElement('strong');
        strong.textContent = m.display || m.name;
        strong.title = m.name;
        const meta = document.createElement('div');
        meta.className = 'mod-meta';
        let badge, bcls;
        if (m.kind === 'folder') { badge = 'Carpeta de datos'; bcls = 'folder'; }
        else if (m.kind === 'plugin') { badge = m.enabled ? 'Activo' : 'Desactivado'; bcls = m.enabled ? 'on' : 'off'; }
        else { badge = m.enabled === false ? 'Desactivado' : 'Archivo'; bcls = m.enabled === false ? 'off' : 'plugin'; }
        const b = document.createElement('span');
        b.className = 'badge ' + bcls;
        b.textContent = badge;
        meta.appendChild(b);
        const sizeS = document.createElement('span');
        sizeS.textContent = (m.kind === 'folder' ? (m.files || 0) + ' archivos · ' : '') + fmtSize(m.size || 0);
        meta.appendChild(sizeS);
        info.appendChild(strong);
        info.appendChild(meta);
        const acts = document.createElement('div');
        acts.className = 'mod-actions';
        if (m.toggle) {
          const tb = document.createElement('button');
          tb.type = 'button';
          tb.className = 'btn btn-ghost btn-mini';
          tb.dataset.sfx = 'toggle';
          tb.textContent = m.enabled ? 'Desactivar' : 'Activar';
          tb.disabled = running;
          tb.addEventListener('click', () => toggleMod(m));
          acts.appendChild(tb);
        }
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'btn btn-ghost btn-mini';
        del.dataset.sfx = 'click';
        del.textContent = 'Borrar';
        del.disabled = running;
        del.addEventListener('click', () => confirmDeleteMod(m));
        acts.appendChild(del);
        row.appendChild(ic);
        row.appendChild(info);
        row.appendChild(acts);
        list.appendChild(row);
        return;
      }
      const toggleable = members.filter(x => x.toggle);
      const anyOff = toggleable.some(x => !x.enabled);
      const allOff = toggleable.length > 0 && toggleable.every(x => !x.enabled);
      const totalSize = members.reduce((s, x) => s + (x.size || 0), 0);
      const row = document.createElement('div');
      row.className = 'mod-row mod-pack' + (allOff ? ' off' : '');
      const ic = document.createElement('span');
      ic.className = 'mod-ico';
      ic.innerHTML = icoSvg(toggleable.length ? 'plugin' : 'other');
      const info = document.createElement('div');
      info.className = 'mod-info';
      const strong = document.createElement('strong');
      strong.textContent = members[0].group_name || key;
      strong.title = members.map(x => x.name).join(', ');
      const meta = document.createElement('div');
      meta.className = 'mod-meta';
      if (toggleable.length) {
        const b = document.createElement('span');
        b.className = 'badge ' + (allOff ? 'off' : 'on');
        b.textContent = allOff ? 'Desactivado' : (anyOff ? 'Parcial' : 'Activo');
        meta.appendChild(b);
      }
      const sizeS = document.createElement('span');
      sizeS.textContent = members.reduce((s, x) => s + (x.files || 1), 0) + ' archivos · ' + fmtSize(totalSize);
      meta.appendChild(sizeS);
      info.appendChild(strong);
      info.appendChild(meta);
      const acts = document.createElement('div');
      acts.className = 'mod-actions';
      if (toggleable.length) {
        const tb = document.createElement('button');
        tb.type = 'button';
        tb.className = 'btn btn-ghost btn-mini';
        tb.dataset.sfx = 'toggle';
        tb.textContent = allOff ? 'Activar' : 'Desactivar';
        tb.disabled = running;
        tb.addEventListener('click', () => toggleModGroup(toggleable, allOff));
        acts.appendChild(tb);
      }
      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'btn btn-ghost btn-mini';
      del.dataset.sfx = 'click';
      del.textContent = 'Borrar';
      del.disabled = running;
      del.addEventListener('click', () => confirmDeleteModGroup(members, strong.textContent));
      acts.appendChild(del);
      row.appendChild(ic);
      row.appendChild(info);
      row.appendChild(acts);
      list.appendChild(row);
    });
  }

  async function setAllMods(ev) {
    const sw = ev.target, on = sw.checked;
    sw.disabled = true;
    const r = await api('/api/mods/all', 'POST', { enabled: on });
    if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo cambiar el mod.', 'bad'); sfx('error'); await loadMods(); return; }
    modsState = r; syncMenyooFromModsInfo(r); renderMods(); renderOnline(); renderFriends();
    toast(r.message || 'Mod actualizado.', 'good'); sfx(on ? 'toggleOn' : 'toggleOff');
  }

  async function toggleModGroup(toggleable, allOff) {
    for (const m of toggleable) {
      if (!!m.enabled === allOff) continue; // ya está en el estado destino
      const r = await api('/api/mods/toggle', 'POST', { name: m.name });
      if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo cambiar ' + m.name + '.', 'bad'); sfx('error'); await loadMods(); return; }
      modsState = r;
    }
    syncMenyooFromModsInfo(modsState); renderMods(); renderOnline(); renderFriends();
    toast('Paquete actualizado.', 'good'); sfx(allOff ? 'toggleOn' : 'toggleOff');
  }

  function confirmDeleteModGroup(members, label) {
    openModal({
      title: '¿Borrar ' + label + ' (' + members.reduce((s, x) => s + (x.files || 1), 0) + ' archivos)?',
      text: 'Se quitarán de la carpeta de mods: ' + members.map(m => m.name).join(', ') + '. Antes se guarda un ZIP de copia de cada uno en mods-backups. Se aplica al abrir VODKA.',
      confirm: 'Borrar paquete', cancel: 'Cancelar',
      onConfirm: async () => {
        for (const m of members) {
          const r = await api('/api/mods/delete', 'POST', { name: m.name });
          if (!r || !r.ok) { toast((r && r.error) || 'No se pudo borrar ' + m.name + '.', 'bad'); sfx('error'); await loadMods(); return; }
          modsState = r;
        }
        syncMenyooFromModsInfo(modsState); renderMods(); renderOnline(); renderFriends();
        toast('Paquete borrado.', 'good'); sfx('click');
      },
    });
  }

  async function toggleMod(m) {
    const r = await api('/api/mods/toggle', 'POST', { name: m.name });
    if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo cambiar el mod.', 'bad'); sfx('error'); return; }
    modsState = r; syncMenyooFromModsInfo(r); renderMods(); renderOnline(); renderFriends();
    toast(r.message || 'Mod actualizado.', 'good'); sfx(m.enabled ? 'toggleOff' : 'toggleOn');
  }

  async function installModFromInput() {
    const inp = $('#modsZipPath'), btn = $('#btnModsInstall');
    const path = inp ? inp.value.trim() : '';
    if (!path) { toast('Escribe o elige la ruta de un archivo, carpeta o ZIP de mod.', 'bad'); sfx('error'); if (inp) inp.focus(); return; }
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spin"></span> Instalando…'; }
    const r = await api('/api/mods/install', 'POST', { path });
    if (btn) { btn.disabled = false; btn.textContent = 'Instalar mod'; }
    if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo instalar el mod.', 'bad'); sfx('error'); return; }
    if (r.mods) { modsState = r; syncMenyooFromModsInfo(r); renderMods(); renderOnline(); renderFriends(); }
    else { await loadMods(); renderOnline(); renderFriends(); }
    if (inp) inp.value = '';
    toast(r.message || 'Mod instalado.', 'good'); sfx('save');
  }

  function confirmDeleteMod(m) {
    openModal({
      title: '¿Borrar ' + (m.display || m.name) + '?',
      text: 'Se quitará de la carpeta de mods. Antes se guarda un ZIP de copia en la carpeta de datos de Bease (mods-backups), así que podrás recuperarlo. Se aplica al abrir VODKA.',
      confirm: 'Borrar mod', cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/mods/delete', 'POST', { name: m.name });
        if (!r || !r.ok) { toast((r && r.error) || 'No se pudo borrar.', 'bad'); sfx('error'); return; }
        if (r.mods) { modsState = r; syncMenyooFromModsInfo(r); renderMods(); renderOnline(); renderFriends(); }
        toast(r.message || 'Mod borrado.', 'good'); sfx('click');
      },
    });
  }

  function initModsEvents() {
    const all = $('#modsAllSwitch'); if (all) all.addEventListener('change', setAllMods);
    const rf = $('#btnModsRefresh'); if (rf) rf.addEventListener('click', () => loadMods());
    const op = $('#btnModsOpen'); if (op) op.addEventListener('click', async () => {
      const r = await api('/api/mods/open', 'POST', {});
      if (!r || !r.ok) { toast((r && r.message) || 'No se pudo abrir la carpeta de mods.', 'bad'); sfx('error'); }
    });
    const pk = $('#btnModsPick'); if (pk) pk.addEventListener('click', () => browseArchive('#modsZipPath', modsState && modsState.dir, 'Escribe la ruta del archivo en el cuadro de texto.'));
    const pkf = $('#btnModsPickFolder'); if (pkf) pkf.addEventListener('click', () => browseFolder('#modsZipPath', modsState && modsState.dir, 'Escribe la ruta de la carpeta en el cuadro de texto.'));
    const ins = $('#btnModsInstall'); if (ins) ins.addEventListener('click', installModFromInput);
    const inp = $('#modsZipPath'); if (inp) inp.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); installModFromInput(); } });
  }

  // ---- webs de mods
  const MW_DEFAULT_SORTS = [
    { id: 'relevance', label: 'Relevancia' },
    { id: 'popular', label: 'Populares' },
    { id: 'newest', label: 'Recientes' },
    { id: 'updated', label: 'Actualizados' },
    { id: 'downloads', label: 'Más descargados' },
    { id: 'likes', label: 'Más gustados' },
    { id: 'rating', label: 'Mejor valorados' },
  ];
  const MW_PLAN_CAP = 100;
  // fuentes dinámicas: se poblan desde /api/modwebs/sources
  let MW_SOURCES_DYN = [];
  let MW_ALLOWED_HOSTS_DYN = ['vicemods.net', 'www.vicemods.net', 'portwatch-vi.xyz', 'www.portwatch-vi.xyz'];
  const mwState = {
    source: 'vicemods', q: '', cat: '', sort: 'relevance',
    verified: false, safe: false, rated: false, vodka: false,
    sources: [],
    items: [], page: 0, hasMore: false, total: null,
    loading: false, loaded: false, catalogSeq: 0, stale: false, offline: false,
    error: '', retryAppend: false, cache: {},
    modalOpen: false, opener: null, detailSeq: 0, detailItem: null, detail: null,
    detailLoading: false, detailError: '',
    selectedFileId: '', preparing: false, prepareError: '',
    token: '', preview: null, committing: false, commitError: '',
  };
  window.__mw = mwState;

  function mwSourceName(id) {
    const s = (mwState.sources && mwState.sources.find ? mwState.sources.find(x => x.id === id) : null) || (MW_SOURCES_DYN.find ? MW_SOURCES_DYN.find(x => x.id === id) : null);
    return s ? s.name : String(id || '');
  }
  function mwKnownUrl(raw) {
    if (typeof raw !== 'string') return '';
    const s = raw.trim();
    if (!/^https:\/\//i.test(s)) return '';
    try {
      const u = new URL(s);
      if (u.protocol !== 'https:' || u.username || u.password) return '';
      const h = u.hostname.toLowerCase();
      const hosts = (mwState.sources && mwState.sources.length) ? mwState.sources.flatMap(x => (x.hosts || [])) : MW_ALLOWED_HOSTS_DYN;
      const ok = hosts.some(d => h === d || h === 'www.' + d);
      return ok ? u.href : '';
    } catch (_) { return ''; }
  }
  function mwMake(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }
  function mwClear(node) { while (node && node.firstChild) node.removeChild(node.firstChild); }
  function mwSpinner() { return mwMake('span', 'spin'); }
  function mwSizeText(n) { return (n === null || n === undefined || n === '' || Number.isNaN(Number(n))) ? '' : fmtSize(n); }
  function mwExternalAnchor(href, text) {
    const a = mwMake('a', 'mw-ext', text);
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer nofollow';
    return a;
  }
  function mwSetCatalogStatus(text, kind) {
    const el = $('#modwebsStatus');
    if (!el) return;
    el.textContent = text || '';
    el.className = 'online-status mw-status' + (kind ? ' ' + kind : '');
  }
  function mwUpdateSourceButtons() {
    $$('#modwebsSources [data-mw-source]').forEach(btn => {
      const on = btn.dataset.mwSource === mwState.source;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  function mwUpdateMore() {
    const more = $('#modwebsMore');
    if (!more) return;
    const show = !!mwState.hasMore;
    more.classList.toggle('hidden', !show);
    more.hidden = !show;
    more.disabled = !!mwState.loading;
  }
  function mwUpdateRetry() {
    const retry = $('#modwebsRetry');
    if (!retry) return;
    const show = !!mwState.error && !mwState.loading;
    retry.classList.toggle('hidden', !show);
    retry.hidden = !show;
    retry.disabled = !!mwState.loading;
  }
  function mwFillSelect(sel, options, value) {
    if (!sel) return;
    mwClear(sel);
    for (const opt of options) {
      const o = document.createElement('option');
      o.value = opt.value;
      o.textContent = opt.label;
      sel.appendChild(o);
    }
    const has = options.some(o => o.value === value);
    sel.value = has ? value : (options[0] ? options[0].value : '');
  }
  function mwFillCombo(listId, labelId, options, value) {
    const list = $(listId);
    const label = $(labelId);
    if (!list) return;
    mwClear(list);
    const first = options[0];
    for (const opt of options) {
      const div = mwMake('div', 'mw-combo-option', opt.label);
      div.setAttribute('role', 'option');
      div.setAttribute('data-value', String(opt.value));
      div.tabIndex = -1;
      div.addEventListener('keydown', (ev) => {
        const step = ev.key === 'ArrowDown' ? 1 : (ev.key === 'ArrowUp' ? -1 : 0);
        if (!step && ev.key !== 'Enter' && ev.key !== ' ' && ev.key !== 'Escape' && ev.key !== 'Tab') return;
        const combo = list.parentElement;
        if (ev.key !== 'Tab') { ev.preventDefault(); ev.stopPropagation(); }
        if (step) { const next = step > 0 ? div.nextElementSibling : div.previousElementSibling; if (next) next.focus(); return; }
        if (ev.key === 'Enter' || ev.key === ' ') div.click();
        else mwCloseCombo('#' + combo.id);
        if (ev.key !== 'Tab') combo.focus();
      });
      if (String(opt.value) === String(value)) { div.setAttribute('aria-selected', 'true'); div.classList.add('mw-combo-selected'); }
      div.addEventListener('click', () => {
        mwSetComboValue(listId, labelId, String(opt.value), opt.label);
        mwCloseCombo(listId.replace(/List$/, ''));
        const key = listId === '#mwComboSortList' ? 'sort' : 'cat';
        if (mwState[key] === String(opt.value)) return;
        mwState[key] = String(opt.value);
        mwLoadCatalog({ append: false });
      });
      list.appendChild(div);
    }
    if (label) {
      const sel = options.find(o => String(o.value) === String(value)) || first;
      label.textContent = sel ? sel.label : String(value || '');
    }
  }
  function mwSetComboValue(listId, labelId, value, labelText) {
    const label = $(labelId);
    if (label) label.textContent = labelText || value || '';
    const list = $(listId);
    if (list) {
      $$('.mw-combo-option', list).forEach(o => {
        const sel = o.getAttribute('data-value') === String(value);
        o.setAttribute('aria-selected', sel ? 'true' : 'false');
        o.classList.toggle('mw-combo-selected', sel);
      });
    }
  }
  function mwOpenCombo(comboId) {
    const combo = $(comboId);
    const list = combo ? combo.querySelector('.mw-combo-list') : null;
    const btn = combo ? combo.querySelector('.mw-combo-btn') : null;
    if (!combo || !list) return;
    for (const other of ['#mwComboCat', '#mwComboSort']) if (other !== comboId) mwCloseCombo(other);
    const expanded = combo.getAttribute('aria-expanded') === 'true';
    combo.setAttribute('aria-expanded', expanded ? 'false' : 'true');
    list.hidden = expanded;
    if (btn) btn.setAttribute('aria-expanded', expanded ? 'false' : 'true');
    if (!expanded) { const cur = list.querySelector('.mw-combo-selected') || list.querySelector('.mw-combo-option'); if (cur) cur.focus(); }
  }
  function mwCloseCombo(comboId) {
    const combo = $(comboId);
    if (!combo) return;
    const list = combo.querySelector('.mw-combo-list');
    const btn = combo.querySelector('.mw-combo-btn');
    combo.setAttribute('aria-expanded', 'false');
    if (list) list.setAttribute('hidden', '');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  }
  function mwApplyCatalogOptions(r) {
    const catOpts = [{ value: '', label: 'Todo' }];
    if (Array.isArray(r.categories) && r.categories.length) {
      for (const c of r.categories) {
        if (!c || c.id === undefined || c.id === null || c.id === '' || c.id === 'all') continue;
        catOpts.push({ value: String(c.id), label: String(c.label || c.id) });
      }
    }
    mwFillCombo('#mwComboCatList', '#mwComboCatLabel', catOpts, mwState.cat);
    const sortList = (Array.isArray(r.sorts) && r.sorts.length) ? r.sorts : MW_DEFAULT_SORTS;
    const sortOpts = sortList.filter(s => s && s.id !== undefined).map(s => ({ value: String(s.id), label: String(s.label || s.id) }));
    if (!sortOpts.length) sortOpts.push(...MW_DEFAULT_SORTS.map(s => ({ value: s.id, label: s.label })));
    mwFillCombo('#mwComboSortList', '#mwComboSortLabel', sortOpts, mwState.sort);
  }
  function mwRenderCards() {
    const list = $('#modwebsList');
    if (!list) return;
    mwClear(list);
    if (!mwState.items.length) {
      const empty = mwMake('div', 'mw-empty', mwState.error ? 'No se pudieron mostrar resultados.' : 'No hay mods para mostrar.');
      list.appendChild(empty);
      return;
    }
    for (const item of mwState.items) {
      if (!item || typeof item !== 'object') continue;
      const card = mwMake('div', 'mw-card');
      card.tabIndex = 0;
      card.setAttribute('role', 'button');
      card.setAttribute('aria-label', 'Ver ficha de ' + String(item.name || 'mod'));
      const top = mwMake('div', 'mw-card-top');
      top.appendChild(mwMake('div', 'mw-card-name', String(item.name || 'Mod sin nombre')));
      const badges = mwMake('div', 'mw-badges');
      badges.appendChild(mwMake('span', 'mw-chip', String(item.source_name || mwSourceName(item.source || mwState.source))));
      const catLabel = item.category_label || item.category || '';
      if (catLabel) badges.appendChild(mwMake('span', 'mw-chip cat', String(catLabel)));
      // badges de confianza
      const ver = item.verified === true ? 'verified' : (item.verification && item.verification.status) || 'unknown';
      const safe = (item.safety && item.safety.status) || 'unknown';
      if (ver === 'verified') badges.appendChild(mwMake('span', 'mw-badge mw-badge-verified', 'Verificado'));
      else if (ver === 'reviewed') badges.appendChild(mwMake('span', 'mw-badge mw-badge-reviewed', 'Revisado'));
      else if (ver === 'community') badges.appendChild(mwMake('span', 'mw-badge mw-badge-community', 'Comunidad'));
      else if (ver === 'unverified') badges.appendChild(mwMake('span', 'mw-badge mw-badge-unverified', 'No verificado'));
      if (safe === 'scanned') badges.appendChild(mwMake('span', 'mw-badge mw-badge-scanned', 'Escaneado'));
      else if (safe === 'safe') badges.appendChild(mwMake('span', 'mw-badge mw-badge-safe', 'Seguro'));
      else if (safe === 'caution') badges.appendChild(mwMake('span', 'mw-badge mw-badge-caution', 'Cuidado'));
      else if (safe === 'danger') badges.appendChild(mwMake('span', 'mw-badge mw-badge-danger', 'Riesgo'));
      // badges dinamicos (code, adult, experimental, etc.)
      if (Array.isArray(item.badges)) {
        for (const b of item.badges) {
          if (!b) continue;
          const key = String(b).toLowerCase();
          let label = key;
          if (key === 'adult') label = '+18';
          else if (key === 'code') label = 'Contiene codigo';
          else if (key === 'experimental') label = 'Experimental';
          else if (key === 'open_source') label = 'Codigo abierto';
          else if (key === 'external') label = 'Externo';
          badges.appendChild(mwMake('span', 'mw-badge mw-badge-dyn', label));
        }
      }
      if (item.works_vodka === true) badges.appendChild(mwMake('span', 'mw-badge-vodka', 'Compatible con VODKA'));
      // valoracion
      const r = (item.rating && item.rating.value !== null && item.rating.value !== undefined) ? item.rating : null;
      if (r) {
        const rc = Number(r.value) || 0;
        const cnt = (r.count && Number(r.count) > 0) ? ' (' + fmtInt(Number(r.count)) + ')' : '';
        badges.appendChild(mwMake('span', 'mw-badge mw-badge-rating', '\u2605 ' + rc.toFixed(1) + cnt));
      }
      top.appendChild(badges);
      card.appendChild(top);
      if (item.summary) card.appendChild(mwMake('p', 'mw-card-sum', String(item.summary)));
      const meta = mwMake('div', 'mw-card-meta');
      if (item.author) meta.appendChild(mwMake('span', '', 'Autor: ' + String(item.author)));
      if (item.version) meta.appendChild(mwMake('span', '', 'Versión: ' + String(item.version)));
      if (item.downloads !== null && item.downloads !== undefined && !Number.isNaN(Number(item.downloads))) meta.appendChild(mwMake('span', '', fmtInt(item.downloads) + ' descargas'));
      if (item.likes !== null && item.likes !== undefined && !Number.isNaN(Number(item.likes))) meta.appendChild(mwMake('span', '', fmtInt(item.likes) + ' likes'));
      card.appendChild(meta);
      const foot = mwMake('div', 'mw-card-foot');
      const openBtn = mwMake('button', 'btn btn-ghost btn-mini', 'Ver ficha');
      openBtn.type = 'button';
      openBtn.setAttribute('data-mw-open', '');
      openBtn.dataset.sfx = 'click';
      foot.appendChild(openBtn);
      card.appendChild(foot);
      card.addEventListener('click', (ev) => {
        const t = ev.target instanceof Element ? ev.target : null;
        const btn = t ? t.closest('button, a') : null;
        if (btn) {
          if (btn.matches('[data-mw-open]')) mwOpenDetail(item, btn);
          return;
        }
        mwOpenDetail(item, card);
      });
      card.addEventListener('keydown', (ev) => {
        if (ev.target !== card) return;
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); mwOpenDetail(item, card); }
      });
      list.appendChild(card);
    }
  }
  async function mwLoadSources() {
    if (mwState.sources.length) return;
    try {
      const r = await api('/api/modwebs/sources');
      if (r && r.ok && Array.isArray(r.sources)) {
        mwState.sources = r.sources;
        MW_SOURCES_DYN = r.sources.map(s => ({ id: s.id, name: s.name }));
        const hosts = [];
        for (const s of r.sources) {
          if (Array.isArray(s.hosts)) hosts.push(...s.hosts);
        }
        if (hosts.length) MW_ALLOWED_HOSTS_DYN = hosts;
        mwRenderSourceButtons();
      }
    } catch (_) { /* noop: fuentes estaticas de respaldo */ }
  }
  function mwRenderSourceButtons() {
    const wrap = $('#modwebsSources');
    if (!wrap) return;
    mwClear(wrap);
    wrap.setAttribute('role', 'group');
    wrap.setAttribute('aria-label', 'Fuente de catalogo');
    const sources = mwState.sources.length ? mwState.sources : [
      { id: 'vicemods', name: 'ViceMods' },
      { id: 'portwatch', name: 'PortWatch' },
    ];
    for (const s of sources) {
      const btn = mwMake('button', 'mw-source', String(s.name || s.id));
      btn.type = 'button';
      btn.dataset.mwSource = String(s.id);
      btn.setAttribute('aria-pressed', (mwState.source === s.id) ? 'true' : 'false');
      btn.dataset.sfx = 'select';
      if (mwState.source === s.id) btn.classList.add('active');
      wrap.appendChild(btn);
    }
  }
  function mwRenderFilterChips() {
    const wrap = $('#modwebsFilters');
    if (!wrap) return;
    const chips = [
      { id: '#mwChipVerified', labelId: '#mwChipVerifiedLabel', key: 'verified', labelOn: 'Verificados', labelOff: 'Verificados' },
      { id: '#mwChipSafe', labelId: '#mwChipSafeLabel', key: 'safe', labelOn: 'Seguros', labelOff: 'Seguros' },
      { id: '#mwChipRated', labelId: '#mwChipRatedLabel', key: 'rated', labelOn: 'Con valoraciones', labelOff: 'Con valoraciones' },
      { id: '#mwChipVodka', labelId: '#mwChipVodkaLabel', key: 'vodka', labelOn: 'Compatibles VODKA', labelOff: 'Compatibles VODKA' },
    ];
    for (const c of chips) {
      const btn = $(c.id);
      const lbl = $(c.labelId);
      if (!btn || !lbl) continue;
      const on = !!mwState[c.key];
      btn.classList.toggle('mw-chip-pressed', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.onclick = () => {
        mwState[c.key] = !mwState[c.key];
        mwRenderFilterChips();
        mwLoadCatalog({ append: false });
      };
    }
  }
  async function mwLoadCatalog(opts = {}) {
    const append = !!opts.append;
    if (append && (mwState.loading || !mwState.hasMore)) return;
    const page = append ? ((Number(mwState.page) || 0) + 1) : 1;
    const seq = ++mwState.catalogSeq;
    mwState.loading = true;
    mwState.error = '';
    mwState.retryAppend = false;
    if (!append) {
      mwState.items = []; mwState.page = 0; mwState.hasMore = false; mwState.stale = false; mwState.offline = false;
      mwSetCatalogStatus('Cargando catalogo...', '');
      mwRenderCards();
      await mwLoadSources();
      mwRenderFilterChips();
    }
    mwUpdateMore(); mwUpdateRetry(); mwUpdateSourceButtons();
    const params = new URLSearchParams();
    params.set('source', mwState.source);
    params.set('q', mwState.q || '');
    params.set('cat', mwState.cat || '');
    params.set('sort', mwState.sort || 'relevance');
    params.set('page', String(page));
    if (mwState.verified) params.set('verified', '1');
    if (mwState.safe) params.set('safe', '1');
    if (mwState.rated) params.set('rated', '1');
    if (mwState.vodka) params.set('vodka', '1');
    const r = await api('/api/modwebs/catalog?' + params.toString());
    if (seq !== mwState.catalogSeq) return;
    mwState.loading = false;
    if (r && r.ok) {
      const list = Array.isArray(r.items) ? r.items : [];
      if (append) {
        const seen = new Set(mwState.items.map(it => String(it && it.source || '') + '|' + String(it && it.id || '')));
        for (const it of list) {
          const k = String(it && it.source || '') + '|' + String(it && it.id || '');
          if (!seen.has(k)) { seen.add(k); mwState.items.push(it); }
        }
      } else {
        mwState.items = list.slice();
      }
      mwState.page = Number(r.page) || page;
      mwState.hasMore = !!r.has_more;
      mwState.total = (typeof r.total === 'number' && !Number.isNaN(r.total)) ? r.total : null;
      mwState.stale = !!r.stale;
      mwState.offline = !!r.offline;
      mwState.loaded = true;
      mwApplyCatalogOptions(r);
      if (mwState.stale || mwState.offline) {
        mwSetCatalogStatus('Sin conexion: mostrando catalogo guardado.' + (mwState.items.length ? '' : ' · 0 resultados'), 'warn');
      } else if (!mwState.items.length) {
        mwSetCatalogStatus(r.message ? String(r.message) : '0 resultados', '');
      } else {
        const n = mwState.total !== null ? mwState.total : mwState.items.length;
        mwSetCatalogStatus(String(n) + (n === 1 ? ' resultado' : ' resultados'), '');
      }
    } else {
      mwState.error = (r && (r.message || r.error)) || 'No se pudo cargar el catalogo.';
      mwState.retryAppend = append && mwState.items.length > 0;
      if (!append) { mwState.items = []; mwState.page = 0; mwState.hasMore = false; mwState.stale = false; mwState.offline = false; }
      mwSetCatalogStatus(mwState.error, 'bad');
    }
    mwRenderCards();
    mwUpdateMore(); mwUpdateRetry(); mwUpdateSourceButtons();
  }

  async function mwRefreshCatalogLang() {
    if (!mwState.loaded) return;
    const want = LANG;
    const pages = Math.max(1, Math.min(10, Number(mwState.page) || 1));
    const seq = ++mwState.catalogSeq;
    mwState.loading = true;
    mwUpdateMore(); mwUpdateRetry(); mwUpdateSourceButtons();
    let merged = [];
    let last = null;
    for (let p = 1; p <= pages; p++) {
      const params = new URLSearchParams();
      params.set('source', mwState.source);
      params.set('q', mwState.q || '');
      params.set('cat', mwState.cat || '');
      params.set('sort', mwState.sort || 'relevance');
      params.set('page', String(p));
      for (const k of ['verified', 'safe', 'rated', 'vodka']) if (mwState[k]) params.set(k, '1');
      const r = await api('/api/modwebs/catalog?' + params.toString());
      if (seq !== mwState.catalogSeq || LANG !== want) return;
      last = r;
      if (!r || !r.ok) { merged = []; break; }
      merged = merged.concat(Array.isArray(r.items) ? r.items : []);
      if (!r.has_more) break;
    }
    mwState.loading = false;
    if (last && last.ok) {
      mwState.items = merged;
      mwState.hasMore = !!last.has_more;
      mwState.total = (typeof last.total === 'number' && !Number.isNaN(last.total)) ? last.total : null;
      mwState.stale = !!last.stale;
      mwState.offline = !!last.offline;
      mwState.error = '';
      mwState.retryAppend = false;
      mwApplyCatalogOptions(last);
      if (mwState.stale || mwState.offline) {
        mwSetCatalogStatus('Sin conexion: mostrando catalogo guardado.' + (mwState.items.length ? '' : ' · 0 resultados'), 'warn');
      } else if (!mwState.items.length) {
        mwSetCatalogStatus(last.message ? String(last.message) : '0 resultados', '');
      } else {
        const n = mwState.total !== null ? mwState.total : mwState.items.length;
        mwSetCatalogStatus(String(n) + (n === 1 ? ' resultado' : ' resultados'), '');
      }
    } else {
      mwState.error = (last && (last.message || last.error)) || 'No se pudo cargar el catalogo.';
      mwSetCatalogStatus(mwState.error, 'bad');
    }
    mwRenderCards();
    mwUpdateMore(); mwUpdateRetry(); mwUpdateSourceButtons();
    if (mwState.modalOpen && mwState.detailItem && mwState.detail && !mwState.preview) await mwRefreshDetailLang();
  }

  async function mwRefreshDetailLang() {
    const item = mwState.detailItem;
    if (!item) return;
    const want = LANG;
    const keepFile = mwState.selectedFileId;
    const params = new URLSearchParams();
    params.set('source', String(item.source || mwState.source));
    params.set('id', String(item.id || ''));
    const r = await api('/api/modwebs/detail?' + params.toString());
    if (LANG !== want || !mwState.modalOpen || mwState.detailItem !== item) return;
    if (!r || !r.ok) return;
    mwState.detail = r;
    const files = (Array.isArray(r.files) ? r.files : []).filter(f => f && f.auto_install === true);
    if (keepFile && files.some(f => String(f.file_id || '') === keepFile)) mwState.selectedFileId = keepFile;
    else mwState.selectedFileId = files.length ? String(files[0].file_id || '') : '';
    if (!mwState.preview) mwRenderModal();
  }

  function mwEnsureFocusInside() {
    const modal = $('#modwebsModal');
    if (!modal || !mwState.modalOpen) return;
    const dlg = $('#modwebsDialog');
    const active = document.activeElement;
    if (dlg && active && dlg.contains(active)) return;
    const closeBtn = $('#modwebsModalClose');
    if (closeBtn) { try { closeBtn.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
  }
  function mwModalFocusables() {
    const dlg = $('#modwebsDialog');
    if (!dlg) return [];
    return $$('a[href], button, input, select, textarea, [tabindex]', dlg).filter(el => {
      if (el.disabled || el.tabIndex < 0) return false;
      if (el.hidden || el.closest('.hidden')) return false;
      const cs = window.getComputedStyle(el);
      return cs.display !== 'none' && cs.visibility !== 'hidden' && el.getClientRects().length > 0;
    });
  }
  function mwRenderModal() {
    const modal = $('#modwebsModal');
    if (!modal) return;
    const body = $('#modwebsModalBody'), foot = $('#modwebsModalFoot');
    const kicker = $('#modwebsModalSource'), titleEl = $('#modwebsModalTitle');
    if (!body || !foot) return;
    mwClear(body); mwClear(foot);
    const item = mwState.detailItem || {};
    const d = mwState.detail;
    const srcName = (d && d.source_name) || item.source_name || mwSourceName((d && d.source) || item.source || mwState.source);
    if (kicker) kicker.textContent = srcName || 'Mod';
    if (titleEl) titleEl.textContent = String((d && d.name) || item.name || 'Ficha del mod');
    if (mwState.detailLoading) {
      const load = mwMake('div', 'mw-loading');
      load.appendChild(mwSpinner());
      load.appendChild(mwMake('span', '', 'Cargando ficha...'));
      body.appendChild(load);
      mwEnsureFocusInside();
      return;
    }
    if (mwState.detailError && !d) {
      body.appendChild(mwMake('p', 'mw-note warn', mwState.detailError));
      const retry = mwMake('button', 'btn btn-ghost btn-mini', 'Reintentar');
      retry.type = 'button';
      retry.id = 'mwDetailRetry';
      retry.addEventListener('click', () => mwFetchDetail());
      body.appendChild(retry);
      mwEnsureFocusInside();
      return;
    }
    if (!d) {
      const load = mwMake('div', 'mw-loading');
      load.appendChild(mwSpinner());
      load.appendChild(mwMake('span', '', 'Cargando ficha...'));
      body.appendChild(load);
      mwEnsureFocusInside();
      return;
    }
    if (mwState.preview) { mwRenderPreviewInto(body, foot); mwEnsureFocusInside(); return; }
    mwRenderDetailInto(body, foot, d);
    mwEnsureFocusInside();
  }
  function mwRenderDetailInto(body, foot, d) {
    const meta = mwMake('div', 'mw-detail-meta');
    if (d.works_vodka === true) meta.appendChild(mwMake('span', 'mw-badge-vodka', 'Compatible con VODKA'));
    else meta.appendChild(mwMake('span', 'mw-chip cat', 'No confirmado'));
    if (d.source_name) meta.appendChild(mwMake('span', 'mw-meta-item', 'Fuente: ' + String(d.source_name)));
    if (d.author) meta.appendChild(mwMake('span', 'mw-meta-item', 'Autor: ' + String(d.author)));
    if (d.version) meta.appendChild(mwMake('span', 'mw-meta-item', 'Versión: ' + String(d.version)));
    const cat = d.category_label || d.category || '';
    if (cat) meta.appendChild(mwMake('span', 'mw-meta-item', 'Categoría: ' + String(cat)));
    if (d.licence) meta.appendChild(mwMake('span', 'mw-meta-item', 'Licencia: ' + String(d.licence)));
    // bloque de confianza / seguridad / valoracion
    const trust = mwMake('div', 'mw-detail-trust');
    const ver = d.verified === true ? 'verified' : (d.verification && d.verification.status) || 'unknown';
    const safe = (d.safety && d.safety.status) || 'unknown';
    const r = (d.rating && d.rating.value !== null && d.rating.value !== undefined) ? d.rating : null;
    const v = ver === 'verified' ? 'Verificado' : (ver === 'reviewed' ? 'Revisado por la fuente' : (ver === 'community' ? 'Comunidad' : (ver === 'unverified' ? 'No verificado' : 'Sin verificar')));
    const sLab = safe === 'scanned' ? 'Escaneado por la fuente' : (safe === 'safe' ? 'Sin indicios (analisis basico)' : (safe === 'caution' ? 'Revisar antes de instalar' : (safe === 'danger' ? 'Riesgo detectado' : 'Sin analizar')));
    trust.appendChild(mwMake('span', 'mw-trust-item', 'Verificacion: ' + v));
    trust.appendChild(mwMake('span', 'mw-trust-item', 'Seguridad: ' + sLab));
    if (r) {
      const rc = Number(r.value) || 0;
      const rcStr = rc.toFixed(1);
      const cnt = (r.count && Number(r.count) > 0) ? ' (' + fmtInt(Number(r.count)) + ' votos)' : '';
      trust.appendChild(mwMake('span', 'mw-trust-item', 'Valoracion: ' + rcStr + '/5' + cnt));
    } else {
      trust.appendChild(mwMake('span', 'mw-trust-item mw-trust-none', 'Valoracion: Sin valoraciones'));
    }
    body.appendChild(trust);
    body.appendChild(mwMake('p', 'mw-detail-desc', String(d.description || d.summary || 'Sin descripcion.')));
    const links = mwMake('div', 'mw-detail-links');
    const pageHref = mwKnownUrl(d.page_url);
    if (pageHref) links.appendChild(mwExternalAnchor(pageHref, 'Ver ficha original'));
    const files = Array.isArray(d.files) ? d.files.filter(f => f && typeof f === 'object') : [];
    if (!files.length) {
      const extHref = mwKnownUrl(d.external_url);
      if (extHref) links.appendChild(mwExternalAnchor(extHref, 'Abrir enlace'));
    }
    if (links.childNodes.length) body.appendChild(links);
    body.appendChild(mwMake('h4', 'mw-section-title', 'Archivos'));
    if (!files.length) {
      body.appendChild(mwMake('p', 'mw-note', 'Este mod no tiene archivos instalables desde Bease.'));
    } else {
      const autoFiles = files.filter(f => f.auto_install === true);
      const extFiles = files.filter(f => f.auto_install !== true);
      if (!autoFiles.length) body.appendChild(mwMake('p', 'mw-note', 'Sin descarga directa: solo enlace externo.'));
      for (const f of autoFiles) {
        const row = mwMake('div', 'mw-file');
        const pick = mwMake('label', 'mw-file-pick');
        const radio = document.createElement('input');
        radio.type = 'radio';
        radio.name = 'mwFilePick';
        radio.value = String(f.file_id || '');
        radio.checked = mwState.selectedFileId === String(f.file_id || '');
        radio.setAttribute('aria-label', 'Elegir ' + String(f.label || f.filename || 'archivo'));
        radio.addEventListener('change', () => {
          if (!radio.checked) return;
          mwState.selectedFileId = String(f.file_id || '');
          mwSyncInstallButton();
        });
        pick.appendChild(radio);
        pick.appendChild(document.createTextNode(' Elegir'));
        row.appendChild(pick);
        const main = mwMake('div', 'mw-file-main');
        main.appendChild(mwMake('span', 'mw-file-label', String(f.label || f.filename || 'Archivo')));
        const subParts = [];
        if (f.filename) subParts.push(String(f.filename));
        if (f.fmt) subParts.push(String(f.fmt));
        const st = f.size_text || mwSizeText(f.size);
        if (st) subParts.push(st);
        if (subParts.length) main.appendChild(mwMake('span', 'mw-file-sub', subParts.join(' · ')));
        row.appendChild(main);
        body.appendChild(row);
      }
      for (const f of extFiles) {
        const row = mwMake('div', 'mw-file mw-file-ext');
        const main = mwMake('div', 'mw-file-main');
        main.appendChild(mwMake('span', 'mw-file-label', String(f.label || f.filename || 'Enlace externo')));
        const subParts = [];
        if (f.filename) subParts.push(String(f.filename));
        if (f.fmt) subParts.push(String(f.fmt));
        const st = f.size_text || mwSizeText(f.size);
        if (st) subParts.push(st);
        if (subParts.length) main.appendChild(mwMake('span', 'mw-file-sub', subParts.join(' · ')));
        row.appendChild(main);
        const note = mwMake('span', 'mw-file-note', 'Solo enlace externo: ' + String(f.reason || 'disponible solo en la web original'));
        row.appendChild(note);
        const href = mwKnownUrl(f.external_url);
        if (href) row.appendChild(mwExternalAnchor(href, 'Abrir enlace'));
        body.appendChild(row);
      }
    }
    const status = mwMake('span', 'online-status mw-status' + (mwState.prepareError ? ' bad' : ''), mwState.preparing ? 'Descargando y analizando el ZIP...' : (mwState.prepareError || ''));
    status.id = 'modwebsModalStatus';
    status.setAttribute('aria-live', 'polite');
    foot.appendChild(status);
    const install = mwMake('button', 'btn btn-primary btn-mini');
    install.type = 'button';
    install.setAttribute('data-mw-install', '');
    install.dataset.sfx = 'none';
    if (mwState.preparing) { install.appendChild(mwSpinner()); install.appendChild(document.createTextNode(' Descargando y analizando el ZIP...')); }
    else install.textContent = 'Instalar en mods';
    install.disabled = !!mwState.preparing || !mwState.selectedFileId;
    foot.appendChild(install);
  }
  function mwRenderPreviewInto(body, foot) {
    const p = mwState.preview || {};
    const archive = (p.archive && typeof p.archive === 'object') ? p.archive : {};
    const files = Array.isArray(p.files) ? p.files.filter(f => f && typeof f === 'object') : [];
    const totalFiles = (typeof p.total_files === 'number' && !Number.isNaN(p.total_files)) ? p.total_files : files.length;
    body.appendChild(mwMake('h4', 'mw-section-title', 'Vista previa de la instalación'));
    const grid = mwMake('div', 'mw-preview-summary');
    const addBox = (label, value) => {
      const box = mwMake('div', 'mw-preview-box');
      box.appendChild(mwMake('small', '', label));
      box.appendChild(mwMake('strong', '', value));
      grid.appendChild(box);
    };
    addBox('Archivo', String(archive.filename || '—'));
    addBox('Tamaño', mwSizeText(archive.size) || '—');
    const sha = String(archive.sha256 || '');
    addBox('SHA-256', sha ? (sha.length > 14 ? sha.slice(0, 14) + '…' : sha) : '—');
    addBox('Contenido', String(totalFiles) + (totalFiles === 1 ? ' archivo' : ' archivos') + (p.total_bytes !== undefined && p.total_bytes !== null ? ' · ' + fmtSize(p.total_bytes) : ''));
    body.appendChild(grid);
    // panel de seguridad (analisis estatico basico)
    const safety = (p.safety && typeof p.safety === 'object') ? p.safety : {};
    if (safety && safety.level) {
      const sl = safety.level;
      const box = mwMake('div', 'mw-preview-safety mw-safety-' + sl);
      box.appendChild(mwMake('strong', '', 'Analisis de seguridad (basico):'));
      const lab = sl === 'safe' ? 'Sin indicios' : (sl === 'caution' ? 'Requiere revision' : (sl === 'danger' ? 'Riesgo detectado' : 'Sin analizar'));
      box.appendChild(mwMake('span', '', lab));
      if (Array.isArray(safety.flags) && safety.flags.length) {
        for (const fl of safety.flags.slice(0, 6)) {
          if (!fl) continue;
          box.appendChild(mwMake('span', 'mw-safety-flag', String((LANG === 'en' && fl.label_en) || fl.label_es || fl.code || '')));
        }
      }
      box.appendChild(mwMake('small', 'mw-safety-disclaimer', 'Analisis estatico basico; no sustituye a un antivirus.'));
      body.appendChild(box);
      if (sl === 'danger') {
        const warn = mwMake('div', 'mw-preview-danger');
        warn.appendChild(mwMake('strong', '', 'Atencion: riesgo detectado.'));
        warn.appendChild(mwMake('span', '', 'Para continuar marca que aceptas el riesgo.'));
        const chk = mwMake('label', 'mw-danger-check');
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.id = 'mwDangerAccept';
        cb.setAttribute('aria-label', 'Acepto el riesgo y quiero instalar este mod');
        chk.appendChild(cb);
        chk.appendChild(document.createTextNode(' Acepto el riesgo y quiero instalar este mod'));
        warn.appendChild(chk);
        body.appendChild(warn);
        const btnConfirm = $('#mwConfirmInstall');
        if (btnConfirm) btnConfirm.disabled = true;
        cb.addEventListener('change', () => {
          const b = $('#mwConfirmInstall');
          if (b) b.disabled = !cb.checked;
        });
      }
    }
    if (Array.isArray(p.warnings)) {
      for (const w of p.warnings) if (w) body.appendChild(mwMake('p', 'mw-note warn', String(w)));
    }
    const hasConflicts = (Array.isArray(p.conflicts) && p.conflicts.length > 0) || files.some(f => f.conflict === true);
    if (hasConflicts) body.appendChild(mwMake('p', 'mw-note', 'Se guardara copia de los archivos reemplazados en mods-backups'));
    const running = !!(state && state.game_running) || !!(modsState && modsState.game_running);
    if (running) body.appendChild(mwMake('p', 'mw-note', 'Cierra VODKA para poder instalar.'));
    body.appendChild(mwMake('h4', 'mw-section-title', 'Archivos que se instalarán'));
    const plan = mwMake('div', 'mw-preview-list');
    const shown = files.slice(0, MW_PLAN_CAP);
    for (const f of shown) {
      const row = mwMake('div', 'mw-plan-row');
      row.appendChild(mwMake('span', 'mw-plan-path', String(f.path || '')));
      row.appendChild(mwMake('span', 'mw-plan-size', mwSizeText(f.size) || ''));
      if (f.conflict === true) row.appendChild(mwMake('span', 'mw-plan-tag', 'Reemplaza'));
      plan.appendChild(row);
    }
    const remaining = Math.max(0, totalFiles - shown.length);
    const hiddenRest = Math.max(remaining, files.length - shown.length);
    if (hiddenRest > 0 || p.files_truncated) {
      const label = hiddenRest > 0 ? '+' + hiddenRest + ' archivos mas' : '+ archivos mas';
      plan.appendChild(mwMake('div', 'mw-plan-row', label));
    }
    if (!shown.length) plan.appendChild(mwMake('div', 'mw-plan-row', 'Sin archivos listados.'));
    body.appendChild(plan);
    body.appendChild(mwMake('p', 'mw-note warn', 'Mods de terceros: instala solo en modo historia offline y bajo tu responsabilidad.'));
    const status = mwMake('span', 'online-status mw-status' + (mwState.commitError ? ' bad' : ''), mwState.commitError || (mwState.committing ? 'Instalando...' : ''));
    status.id = 'modwebsModalStatus';
    status.setAttribute('aria-live', 'polite');
    foot.appendChild(status);
    const cancel = mwMake('button', 'btn btn-ghost btn-mini', 'Cancelar');
    cancel.type = 'button';
    cancel.id = 'mwCancelInstall';
    cancel.disabled = !!mwState.committing;
    cancel.addEventListener('click', () => mwCancelStaging());
    foot.appendChild(cancel);
    const confirm = mwMake('button', 'btn btn-primary btn-mini');
    confirm.type = 'button';
    confirm.id = 'mwConfirmInstall';
    confirm.disabled = !!mwState.committing;
    if (mwState.committing) { confirm.appendChild(mwSpinner()); confirm.appendChild(document.createTextNode(' Instalando...')); }
    else confirm.textContent = 'Confirmar e instalar';
    confirm.addEventListener('click', () => mwConfirmInstall());
    foot.appendChild(confirm);
  }
  function mwSyncInstallButton() {
    const b = $('#modwebsModal [data-mw-install]');
    if (b) b.disabled = !!mwState.preparing || !mwState.selectedFileId;
  }
  async function mwFetchDetail() {
    const item = mwState.detailItem;
    if (!item) return;
    const seq = ++mwState.detailSeq;
    mwState.detailLoading = true; mwState.detailError = ''; mwState.detail = null;
    mwRenderModal();
    const params = new URLSearchParams();
    params.set('source', String(item.source || mwState.source));
    params.set('id', String(item.id || ''));
    const r = await api('/api/modwebs/detail?' + params.toString());
    if (seq !== mwState.detailSeq || !mwState.modalOpen) return;
    mwState.detailLoading = false;
    if (r && r.ok) {
      mwState.detail = r;
      const auto = (Array.isArray(r.files) ? r.files : []).filter(f => f && f.auto_install === true);
      mwState.selectedFileId = auto.length ? String(auto[0].file_id || '') : '';
    } else {
      mwState.detailError = (r && (r.message || r.error)) || 'No se pudo cargar la ficha del mod.';
    }
    mwRenderModal();
  }
  function mwOpenDetail(item, opener) {
    if (!item || typeof item !== 'object') return;
    if (mwState.token) { const old = mwState.token; mwState.token = ''; void api('/api/modwebs/cancel', 'POST', { token: old }); }
    const modal = $('#modwebsModal');
    if (!modal) return;
    mwState.opener = (opener && typeof opener.focus === 'function') ? opener : (document.activeElement instanceof HTMLElement ? document.activeElement : null);
    mwState.detailItem = { source: item.source || mwState.source, id: item.id || '', name: item.name || '', source_name: item.source_name || mwSourceName(item.source || mwState.source) };
    mwState.detail = null; mwState.detailLoading = true; mwState.detailError = '';
    mwState.selectedFileId = ''; mwState.preparing = false; mwState.prepareError = '';
    mwState.token = ''; mwState.preview = null; mwState.committing = false; mwState.commitError = '';
    mwState.modalOpen = true;
    modal.classList.add('show');
    modal.setAttribute('aria-hidden', 'false');
    const body = $('#modwebsModalBody'); if (body) body.scrollTop = 0;
    mwRenderModal();
    mwFetchDetail();
  }
  async function mwPrepareInstall() {
    if (mwState.preparing || mwState.committing) return;
    const d = mwState.detail, item = mwState.detailItem;
    if (!d || !item) return;
    const fileId = mwState.selectedFileId;
    if (!fileId) return;
    const seq = mwState.detailSeq;
    mwState.preparing = true; mwState.prepareError = ''; mwState.commitError = '';
    mwRenderModal();
    const r = await api('/api/modwebs/prepare', 'POST', {
      source: String(item.source || d.source || mwState.source),
      id: String(item.id || d.id || ''),
      file_id: String(fileId),
    });
    if (seq !== mwState.detailSeq) { if (r && r.ok && r.token) void api('/api/modwebs/cancel', 'POST', { token: r.token }); return; }
    mwState.preparing = false;
    if (!mwState.modalOpen) { if (r && r.ok && r.token) void api('/api/modwebs/cancel', 'POST', { token: r.token }); return; }
    if (r && r.ok && r.token) {
      mwState.token = String(r.token);
      mwState.preview = r;
      mwState.prepareError = '';
      mwRenderModal();
      const c = $('#mwConfirmInstall');
      if (c) { try { c.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
    } else {
      mwState.prepareError = (r && (r.message || r.error)) || 'No se pudo preparar la instalación.';
      mwRenderModal();
      sfx('error');
    }
  }
  async function mwCancelStaging() {
    const token = mwState.token;
    mwState.token = ''; mwState.preview = null; mwState.prepareError = '';
    mwState.commitError = ''; mwState.committing = false;
    if (token) void api('/api/modwebs/cancel', 'POST', { token });
    if (mwState.modalOpen) mwRenderModal();
  }
  async function mwConfirmInstall() {
    if (mwState.committing || !mwState.token) return;
    const preview = mwState.preview || {};
    const safety = (preview.safety && typeof preview.safety === 'object') ? preview.safety : {};
    if (safety.level === 'danger') {
      const cb = $('#mwDangerAccept');
      if (!cb || !cb.checked) {
        mwState.commitError = 'Debes aceptar el riesgo para continuar.';
        mwRenderModal();
        return;
      }
    }
    const token = mwState.token;
    mwState.committing = true; mwState.commitError = '';
    mwRenderModal();
    const accept = (safety.level === 'danger');
    const r = await api('/api/modwebs/commit', 'POST', { token, accept_risk: accept });
    mwState.committing = false;
    if (!mwState.modalOpen) return;
    if (r && r.ok) {
      mwState.token = ''; mwState.preview = null; mwState.prepareError = ''; mwState.commitError = '';
      toast(r.message || 'Mod instalado.', 'good');
      sfx('save');
      if (r.mods) { modsState = r.mods; syncMenyooFromModsInfo(r.mods); }
      renderMods();
      renderOnline();
      renderFriends();
      mwCloseModal(true);
      return;
    }
    const msg = (r && (r.message || r.error)) || 'No se pudo instalar el mod.';
    mwState.commitError = msg;
    mwRenderModal();
    toast(msg, 'bad');
    sfx('error');
  }
  function mwCloseModal(skipCancel) {
    const modal = $('#modwebsModal');
    if (!mwState.modalOpen && !(modal && modal.classList.contains('show'))) return;
    const pending = mwState.token;
    mwState.modalOpen = false;
    mwState.detailSeq++;
    if (pending && !skipCancel) void api('/api/modwebs/cancel', 'POST', { token: pending });
    mwState.token = ''; mwState.preview = null; mwState.detail = null; mwState.detailItem = null;
    mwState.detailLoading = false; mwState.detailError = '';
    mwState.preparing = false; mwState.prepareError = '';
    mwState.committing = false; mwState.commitError = '';
    if (modal) { modal.classList.remove('show'); modal.setAttribute('aria-hidden', 'true'); }
    const opener = mwState.opener;
    mwState.opener = null;
    if (opener && opener.isConnected && typeof opener.focus === 'function') {
      try { opener.focus({ preventScroll: true }); } catch (_) { /* noop */ }
    } else if (modal && document.activeElement && modal.contains(document.activeElement)) {
      try { document.activeElement.blur(); } catch (_) { /* noop */ }
    }
  }
  function initModwebsEvents() {
    const segLocal = $('#modsSegLocal'), segExplore = $('#modsSegExplore');
    const panel = $('#modwebsPanel'), localView = $('#modsLocalView');
    const showWeb = (show) => {
      if (panel) { panel.classList.toggle('hidden', !show); panel.hidden = !show; }
      if (localView) localView.classList.toggle('hidden', show);
      if (segLocal) { segLocal.classList.toggle('active', !show); segLocal.setAttribute('aria-pressed', show ? 'false' : 'true'); }
      if (segExplore) { segExplore.classList.toggle('active', show); segExplore.setAttribute('aria-pressed', show ? 'true' : 'false'); }
    };
    if (segLocal) segLocal.addEventListener('click', () => { showWeb(false); if (activeTab === 'mods') recordView(); });
    if (segExplore) segExplore.addEventListener('click', () => { showWeb(true); mwLoadCatalog({ append: false }); if (activeTab === 'mods') recordView(); });
    const srcWrap = $('#modwebsSources');
    if (srcWrap) srcWrap.addEventListener('click', (ev) => {
      const btn = ev.target instanceof Element ? ev.target.closest('[data-mw-source]') : null;
      if (!btn) return;
      const src = btn.dataset.mwSource || '';
      mwState.source = src;
      delete mwState.cache[src];
      mwState.q = ''; mwState.cat = ''; mwState.sort = 'relevance';
      mwState.page = 0; mwState.items = []; mwState.hasMore = false;
      mwState.stale = false; mwState.offline = false; mwState.error = ''; mwState.retryAppend = false;
      const search = $('#modwebsSearch'); if (search) search.value = '';
      mwApplyCatalogOptions({});
      mwRenderSourceButtons();
      mwRenderFilterChips();
      mwLoadCatalog({ append: false });
    });
    const doSearch = () => {
      const inp = $('#modwebsSearch');
      mwState.q = inp ? String(inp.value || '').trim().slice(0, 80) : '';
      mwLoadCatalog({ append: false });
    };
    const searchBtn = $('#modwebsSearchBtn'); if (searchBtn) searchBtn.addEventListener('click', doSearch);
    const searchInp = $('#modwebsSearch'); if (searchInp) searchInp.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); doSearch(); } });
    // combobox categoria
    const comboCat = $('#mwComboCat');
    if (comboCat) {
      comboCat.addEventListener('click', (ev) => {
        if (ev.target instanceof Element && ev.target.closest('.mw-combo-option')) return;
        mwOpenCombo('#mwComboCat');
      });
      comboCat.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); mwOpenCombo('#mwComboCat'); }
        if (ev.key === 'Escape') { mwCloseCombo('#mwComboCat'); }
      });
    }
    // combobox orden
    const comboSort = $('#mwComboSort');
    if (comboSort) {
      comboSort.addEventListener('click', (ev) => {
        if (ev.target instanceof Element && ev.target.closest('.mw-combo-option')) return;
        mwOpenCombo('#mwComboSort');
      });
      comboSort.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); mwOpenCombo('#mwComboSort'); }
        if (ev.key === 'Escape') { mwCloseCombo('#mwComboSort'); }
      });
    }
    // cerrar combobox al hacer clic fuera
    document.addEventListener('click', (ev) => {
      const el = ev.target instanceof Element ? ev.target : null;
      if (!el) return;
      const inCat = el.closest('#mwComboCat');
      const inSort = el.closest('#mwComboSort');
      if (!inCat) mwCloseCombo('#mwComboCat');
      if (!inSort) mwCloseCombo('#mwComboSort');
    });
    const more = $('#modwebsMore'); if (more) more.addEventListener('click', () => { if (!mwState.loading && mwState.hasMore) mwLoadCatalog({ append: true }); });
    const retry = $('#modwebsRetry'); if (retry) retry.addEventListener('click', () => mwLoadCatalog({ append: mwState.retryAppend && mwState.items.length > 0 }));
    const modal = $('#modwebsModal');
    const mclose = $('#modwebsModalClose'); if (mclose) mclose.addEventListener('click', () => mwCloseModal());
    if (modal) {
      modal.addEventListener('pointerdown', (ev) => { if (ev.target === modal) mwCloseModal(); });
      modal.addEventListener('click', (ev) => { if (ev.target === modal) mwCloseModal(); });
    }
    document.addEventListener('click', (ev) => {
      const el = ev.target instanceof Element ? ev.target.closest('[data-mw-install]') : null;
      if (!el || el.disabled) return;
      ev.preventDefault();
      mwPrepareInstall();
    });
    document.addEventListener('keydown', (ev) => {
      if (!mwState.modalOpen) return;
      if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); mwCloseModal(); return; }
      if (ev.key !== 'Tab') return;
      const dlg = $('#modwebsDialog');
      if (!dlg) return;
      const list = mwModalFocusables();
      if (!list.length) { ev.preventDefault(); return; }
      const first = list[0], last = list[list.length - 1];
      const active = document.activeElement;
      if (ev.shiftKey) {
        if (active === first || !dlg.contains(active)) { ev.preventDefault(); last.focus(); }
      } else if (active === last || !dlg.contains(active)) {
        ev.preventDefault(); first.focus();
      }
    }, true);
    mwUpdateSourceButtons();
    mwUpdateMore();
    mwUpdateRetry();
    window.__mwApi = { mwLoadCatalog, mwOpenDetail, mwPrepareInstall, mwConfirmInstall, mwCancelStaging, mwCloseModal };
  }

  // ------------------------------------------------------------------ partidas guardadas (exportar / importar)
  async function loadSaves() {
    const r = await api('/api/saves');
    if (!r || !r.ok) { savesState = null; renderSaves((r && r.error) || ''); return null; }
    savesState = r; savesLoaded = true;
    renderSaves();
    return r;
  }

  function renderSaves(err) {
    const dirEl = $('#savesDirText'), stats = $('#savesStats'), bks = $('#savesBackups');
    const exp = $('#btnSavesExport'), imp = $('#btnSavesImport'), open = $('#btnSavesOpen');
    if (!savesState) {
      if (dirEl) dirEl.textContent = err ? ('No se pudieron leer las partidas: ' + err) : 'Comprobando…';
      return;
    }
    const running = !!(savesState.game_running || (state && state.game_running));
    if (dirEl) dirEl.textContent = savesState.dir || '—';
    if (stats) {
      stats.innerHTML = '';
      const add = (t) => { const s = document.createElement('span'); s.className = 'stat-chip'; s.textContent = t; stats.appendChild(s); };
      add(savesState.exists ? (savesState.files || 0) + ' archivos' : 'Carpeta aún no creada');
      if (savesState.exists) add(fmtSize(savesState.size || 0));
      if (savesState.newest) add('Última: ' + savesState.newest);
      add(running ? 'VODKA abierto (bloqueado)' : 'Listo para exportar / importar');
    }
    if (exp) exp.disabled = running || !savesState.exists || !savesState.files;
    if (imp) imp.disabled = running;
    if (open) open.disabled = !savesState.exists;
    if (bks) {
      bks.innerHTML = '';
      const list = Array.isArray(savesState.backups) ? savesState.backups : [];
      if (list.length) {
        const t = document.createElement('div');
        t.textContent = 'Copias automáticas antes de importar:';
        bks.appendChild(t);
        list.slice(0, 4).forEach(b => {
          const d = document.createElement('div');
          d.textContent = '· ' + b.name + ' (' + fmtSize(b.size || 0) + ' · ' + (b.when || '') + ')';
          bks.appendChild(d);
        });
      }
    }
    renderWizSaves();
  }

  async function exportSaves() {
    const btn = $('#btnSavesExport');
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spin"></span> Exportando…'; }
    const r = await api('/api/saves/export', 'POST', {});
    if (btn) { btn.disabled = false; btn.textContent = 'Exportar partidas (.zip)'; }
    if (!r || !r.ok) { toast((r && r.error) || 'No se pudieron exportar las partidas.', 'bad'); sfx('error'); return; }
    toast((r.message || 'Partidas exportadas.') + (r.path ? ' Guardado en: ' + r.path : (r.name ? ' ' + r.name : '')), 'good');
    sfx('save');
    await loadSaves();
  }

  function importSavesFromInput() {
    const inp = $('#savesImportPath');
    const path = inp ? inp.value.trim() : '';
    if (!path) { toast('Escribe o elige un ZIP o una carpeta de partidas.', 'bad'); sfx('error'); if (inp) inp.focus(); return; }
    if (state && state.game_running) { toast('Cierra VODKA antes de importar partidas.', 'bad'); sfx('error'); return; }
    confirmImportSaves(path, $('#btnSavesImport'), () => { inp.value = ''; });
  }

  function confirmImportSaves(source, btn, done) {
    const list = [].concat(source);
    const shown = list.length > 1 ? list.length + ' archivos, empezando por ' + list[0] : list[0];
    openModal({
      title: '¿Importar partidas?',
      text: 'Se copiarán sobre tu carpeta de partidas los archivos de:\n' + shown + '\n\nAntes se guarda un ZIP de copia de tus partidas actuales en la carpeta de datos de Bease.',
      confirm: 'Importar partidas', cancel: 'Cancelar',
      onConfirm: async () => {
        const label = btn ? btn.textContent : '';
        if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spin"></span> Importando…'; }
        const r = await api('/api/saves/import', 'POST', { paths: list });
        if (btn) { btn.disabled = false; btn.textContent = label; }
        if (!r || !r.ok) { toast((r && r.error) || 'No se pudieron importar las partidas.', 'bad'); sfx('error'); await loadSaves(); return; }
        toast(r.message || 'Partidas importadas.', 'good'); sfx('save');
        if (done) done();
        await loadSaves();
      },
    });
  }

  function initSavesEvents() {
    const open = $('#btnSavesOpen'); if (open) open.addEventListener('click', async () => {
      const r = await api('/api/saves/open', 'POST', {});
      if (!r || !r.ok) { toast((r && r.message) || 'La carpeta de partidas aún no existe.', 'bad'); sfx('error'); }
    });
    const exp = $('#btnSavesExport'); if (exp) exp.addEventListener('click', exportSaves);
    const pk = $('#btnSavesPick'); if (pk) pk.addEventListener('click', async () => {
      if (!hasNativePicker()) { toast('Escribe la ruta en el cuadro de texto.', ''); return; }
      const got = await pickNative('file', savesState && savesState.dir, 'zip'), el = $('#savesImportPath');
      if (got && el) el.value = got;
    });
    const pkd = $('#btnSavesPickDir'); if (pkd) pkd.addEventListener('click', () => browseFolder('#savesImportPath', savesState && savesState.dir, 'Escribe la ruta en el cuadro de texto.'));
    const imp = $('#btnSavesImport'); if (imp) imp.addEventListener('click', importSavesFromInput);
    const inp = $('#savesImportPath'); if (inp) inp.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); importSavesFromInput(); } });
  }

  // ------------------------------------------------------------------ VODKA incluido (instalar todo de una)
  async function refreshConfig() {
    const r = await api('/api/config');
    if (r && r.ok) { cfgInfo = r; applyConfigInfo(r); }
    return cfgInfo;
  }

  async function loadVodkaStatus() {
    const r = await api('/api/vodka/status');
    if (!r || !r.ok) { vodkaStatus = null; return null; }
    vodkaStatus = r;
    renderUpdBoxes(lastCheck);
    renderHomeNotices();
    return r;
  }

  function vodkaRuntimeList(p) {
    const r = p && p.runtimes;
    if (Array.isArray(r)) return r.filter(Boolean);
    if (r && typeof r === 'object') return Object.keys(r).filter(k => r[k]);
    return [];
  }

  let launcherBusy = '';
  function launcherRow(x) {
    const tags = (x.active ? '<span class="otag good">' + escapeHtml(t('En uso')) + '</span> ' : '') +
      (x.recommended ? '<span class="otag good">' + escapeHtml(t('Recomendado para tu GPU')) + '</span> ' : '') +
      (x.gpus || []).map(g => '<span class="otag">' + escapeHtml(g) + '</span>').join(' ') +
      (x.compatible ? '' : ' <span class="otag bad">' + escapeHtml(t('No compatible con tu GPU')) + '</span>') +
      (x.gone ? ' <span class="otag warn">' + escapeHtml(t('Retirada por copyright (DMCA)')) + '</span>' : '');
    const btn = (act, label, cls, off) => '<button class="btn ' + cls + ' btn-mini" type="button" data-sfx="click" data-lact="' + act +
      '" data-launcher="' + escapeHtml(x.id) + '"' + (launcherBusy || off ? ' disabled' : '') + '>' + escapeHtml(t(label)) + '</button>';
    let actions = '';
    if (launcherBusy === x.id) actions = btn('install', 'Descargando…', 'btn-primary', true);
    else if (!x.installed) {
      actions = btn('install', x.gone ? 'No disponible' : 'Descargar', 'btn-primary', !x.compatible || x.gone);
    }
    else {
      if (!x.active) actions += btn('select', 'Usar', 'btn-primary', !x.compatible);
      if (x.updatable) actions += btn('install', x.outdated ? 'Actualizar' : 'Reinstalar', x.outdated ? 'btn-primary' : 'btn-ghost', !x.compatible);
      if (x.removable) actions += btn('remove', 'Eliminar', 'btn-ghost', false);
    }
    return '<div class="wiz-launcher"><div><strong>' + escapeHtml(x.name) + '</strong> ' + tags +
      '<small>' + escapeHtml(t(x.note)) + (x.site ? ' · ' + escapeHtml(x.site) : '') + '</small></div>' +
      '<div class="wiz-launcher-actions">' + actions + '</div></div>';
  }
  async function loadLaunchers() {
    const hosts = [$('#wizLaunchersList'), $('#newsLaunchersList')].filter(Boolean);
    const r = await api('/api/launchers');
    if (!r || !r.ok) { hosts.forEach(h => { h.textContent = t('No se pudo cargar la lista de launchers.'); }); return; }
    const sum = $('#wizLaunchersSummary');
    if (sum && r.gpu_vendor) sum.textContent = t('Tu GPU') + ': ' + r.gpu_vendor;
    const html = (r.items || []).map(launcherRow).join('');
    hosts.forEach(h => { h.innerHTML = html; });
  }
  async function launcherAction(act, id) {
    if (launcherBusy) return;
    launcherBusy = id;
    if (act === 'install') await loadLaunchers();
    const r = await api('/api/launchers/' + act, 'POST', { id });
    launcherBusy = '';
    const msg = (r && (r.message || r.error)) || t('No se pudo completar la acción.');
    toast(msg, r && r.ok ? 'good' : 'bad'); sfx(r && r.ok ? 'sparkle' : 'error');
    await loadLaunchers();
    await loadVodkaStatus();
    await refreshConfig();
    await refreshState(true);
    if (wizard.open) fillWizardFromCfg();
  }
  function onLauncherClick(e) {
    const b = e.target.closest('[data-lact]');
    if (!b || b.disabled) return;
    const act = b.dataset.lact, id = b.dataset.launcher;
    if (act !== 'remove') { launcherAction(act, id); return; }
    openModal({
      title: t('Eliminar launcher'),
      text: t('Se borrará la carpeta de este launcher que instaló Bease. Antes se guarda una copia de sus mods y configuración.'),
      confirm: t('Eliminar'), cancel: t('Cancelar'),
      onConfirm: () => launcherAction('remove', id),
    });
  }

  function initVodkaEvents() {
    const box = $('#wizLaunchersBox');
    if (box) box.addEventListener('toggle', () => { if (box.open) loadLaunchers(); });
    ['#wizLaunchersList', '#newsLaunchersList'].forEach(sel => {
      const list = $(sel);
      if (list) list.addEventListener('click', onLauncherClick);
    });
  }

  // ------------------------------------------------------------------ asistente de primera apertura
  function fillWizardFromCfg() {
    const c = cfgInfo || {};
    const l = normalizeLauncher(c);
    const gtaInp = $('#wizGtaDir'), vodInp = $('#wizVodkaDir'), savInp = $('#wizSavesDir');
    const ldir = l.dir || c.launcher_dir || c.vodka_dir || '';
    if (gtaInp && document.activeElement !== gtaInp) gtaInp.value = c.gta_dir || '';
    if (vodInp && document.activeElement !== vodInp) vodInp.value = ldir;
    wizard.origGta = c.gta_dir || '';
    wizard.origVodka = ldir;
    if (!wizard.packsTouched) {
      wizard.packUltimate = c.pack_ultimate === true;
      wizard.packVice = c.pack_vice === true;
    }
    syncWizPacks();
    if (savInp && !wizard.savesTouched) savInp.value = '';
    const gh = $('#wizGtaHint'), vh = $('#wizVodkaHint');
    if (gh) {
      gh.className = 'wiz-hint ' + (c.gta_found ? 'ok' : 'bad');
      gh.textContent = c.gta_found ? 'Detectada: ' + c.gta_dir : 'No se ve game_scarlett_master.exe en esa carpeta; cámbiala aquí o déjala y revísala luego.';
    }
    if (vh) {
      vh.className = 'wiz-hint ' + (l.found ? 'ok' : 'bad');
      vh.textContent = l.found
        ? 'Detectada: ' + ldir + ' (' + launcherLabelFrom(l) + ')'
        : 'No se ve ningún launcher (vodka.exe, tequila.exe…) en esa carpeta. Instala un launcher desde abajo o indica otra carpeta.';
    }
    renderWizSettings();
    renderWizSaves();
  }

  function renderWizSettings() {
    const c = cfgInfo || {};
    const hint = $('#wizSettingsHint'), where = $('#wizSettingsPath');
    if (where) where.textContent = c.settings_path || '—';
    if (!hint || typeof c.settings_exists !== 'boolean') return;
    hint.className = 'wiz-hint ' + (c.settings_exists ? 'ok' : 'warn');
    hint.textContent = c.settings_exists
      ? 'Ya tienes un settings.ini. Si cargas otro, se guarda antes una copia del actual.'
      : 'No se ha encontrado ningún settings.ini. Carga el tuyo aquí o sigue: Bease creará uno con el perfil que elijas.';
  }

  function renderWizSaves() {
    const hint = $('#wizSavesHint'), sum = $('#wizSavesSummary'), inp = $('#wizSavesDir');
    if (!hint && !sum) return;
    const s = savesState;
    const c = cfgInfo || {};
    const dir = (s && s.dir) || c.saves_dir || '—';
    if (hint) {
      hint.className = 'wiz-hint' + (s && s.exists ? ' ok' : '');
      hint.textContent = (s && s.exists) ? (s.files || 0) + ' archivos en ' + dir : 'Se usará ' + dir + ' (se crea al guardar o importar partidas).';
    }
    if (inp) inp.placeholder = 'Automática: ' + dir;
    const where = $('#wizSavesPath'); if (where) where.textContent = dir;
    if (sum) {
      const add = (label, val) => '<div class="sum"><span>' + escapeHtml(label) + '</span><strong>' + escapeHtml(val) + '</strong></div>';
      sum.innerHTML = s ? add('Archivos', String(s.files || 0)) + add('Tamaño', fmtSize(s.size || 0)) + add('Última partida', s.newest || '—') + add('Copias guardadas', String((s.backups || []).length)) : '';
    }
    const ex = $('#btnWizSavesExport');
    if (ex) ex.disabled = !(s && s.exists && s.files) || !!(s && s.game_running);
    $$('#btnWizSavesImport, #btnWizSavesImportZip').forEach(im => { im.disabled = !!(s && s.game_running); });
  }

  function syncDsUi() {
    const c = cfgInfo || {};
    const strength = ['weak', 'medium', 'strong'].includes(c.ds_trigger_strength) ? c.ds_trigger_strength : 'strong';
    $$('[data-ds-key]').forEach(el => {
      const on = c[el.dataset.dsKey] === true;
      if (el.tagName === 'INPUT') { el.checked = on; return; }
      el.classList.toggle('active', on);
      el.setAttribute('aria-checked', on ? 'true' : 'false');
      const badge = el.querySelector('[data-ds-badge]');
      if (badge) badge.textContent = on ? 'Activado' : 'Desactivado';
    });
    $$('[data-autocenter]').forEach(b => {
      const on = b.dataset.autocenter === (c.vehicle_auto_center || 'auto');
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    $$('[data-ds-strength]').forEach(b => {
      const on = b.dataset.dsStrength === strength;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.disabled = c.ds_triggers !== true;
    });
  }

  async function saveAutoCenter(value) {
    const r = await api('/api/bindings/autocenter', 'POST', { value });
    if (!r || !r.ok) { toast((r && (r.message || r.error)) || 'No se pudo guardar bindings.ini.', 'bad'); sfx('error'); return; }
    if (cfgInfo) cfgInfo.vehicle_auto_center = r.value;
    syncDsUi(); sfx('save');
  }

  async function saveDs(body) {
    const prev = cfgInfo ? { ...cfgInfo } : null;
    if (cfgInfo) { Object.assign(cfgInfo, body); syncDsUi(); }
    const r = await api('/api/config', 'POST', body);
    if (!r || !r.ok) {
      if (prev) { cfgInfo = prev; syncDsUi(); }
      toast((r && (r.message || r.error)) || 'No se pudieron guardar los ajustes del mando.', 'bad'); sfx('error');
      return;
    }
    cfgInfo = r; applyConfigInfo(r);
    if (wizard.open) renderWizSummary();
    sfx('save');
  }

  function bindDsControls() {
    $$('[data-autocenter]').forEach(b => b.addEventListener('click', () => saveAutoCenter(b.dataset.autocenter)));
    $$('[data-ds-key]').forEach(el => el.addEventListener(el.tagName === 'INPUT' ? 'change' : 'click', () => {
      const key = el.dataset.dsKey;
      const next = el.tagName === 'INPUT' ? el.checked : !(cfgInfo && cfgInfo[key] === true);
      const body = {}; body[key] = next;
      saveDs(body);
    }));
    $$('[data-ds-strength]').forEach(b => b.addEventListener('click', () => {
      if (b.disabled) return;
      saveDs({ ds_trigger_strength: b.dataset.dsStrength });
    }));
  }

  function syncWizPacks() {
    $$('#wizPackGrid [data-wiz-pack]').forEach(b => {
      const on = b.dataset.wizPack === 'vice' ? !!wizard.packVice : !!wizard.packUltimate;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      const badge = b.querySelector('[data-pack-badge]');
      if (badge) badge.textContent = on ? 'Activado' : 'Desactivado';
    });
  }

  function syncWizStyle() {
    $$('#wizThemeGrid [data-wiz-theme]').forEach(b => {
      const on = b.dataset.wizTheme === wizard.theme;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#wizFontGrid [data-wiz-font]').forEach(b => {
      const on = b.dataset.wizFont === wizard.font;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    $$('#wizSoundGrid [data-wiz-sound]').forEach(b => {
      const on = b.dataset.wizSound === wizard.sound;
      b.classList.toggle('active', on);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  }

  function renderWizHardware() {
    const grid = $('#wizHwGrid'), wrap = $('#wizPerfWrap'), note = $('#wizPerfNote'), amdHost = $('#wizAmdNote');
    if (!grid || !wrap) return;
    if (!hwReport) {
      grid.innerHTML = '<div class="mini-note" style="grid-column:1/-1">' + (hwLoading ? 'Detectando componentes del PC…' : SOLID ? 'Pulsa «Volver a detectar» en Rendimiento o espera un momento.' : 'Pulsa «Volver a detectar» en Inicio o espera un momento.') + '</div>';
      wrap.innerHTML = '';
      if (note) note.textContent = '';
      if (amdHost) amdHost.innerHTML = '';
      return;
    }
    const hw = hwReport.hardware || {};
    grid.innerHTML = renderHwChips(hw);
    if (amdHost) amdHost.innerHTML = amdHomeHtml();
    wrap.innerHTML = perfTableHtml(hwReport.estimates);
    if (note) note.textContent = hwReport.note || '';
  }

  function renderWizPresets() {
    const host = $('#wizPresetGrid');
    if (!host) return;
    if (!wizard.preset || !presetsList.some(p => p.id === wizard.preset)) {
      const match = presetsList.find(p => p.matches && presetAmdBlocked(p) !== true);
      wizard.preset = match ? match.id : (presetsList.some(p => p.id === 'x' && !presetAmdBlocked(p)) ? 'x' : ((presetsList.find(p => !presetAmdBlocked(p)) || presetsList[0] || {}).id || 'x'));
    }
    host.innerHTML = presetsHtml(wizard.preset);
    bindPresetButtons(host);
    renderWizSummary();
  }

  function chooseWizPreset(pid) {
    const p = presetsList.find(x => x.id === pid);
    if (!p) return;
    if (presetAmdBlocked(p)) {
      toast(presetAmdReason(p) || 'Perfil no disponible en AMD.', 'bad');
      sfx('error');
      return;
    }
    wizard.preset = pid;
    $$('#wizPresetGrid .preset-card').forEach(c => c.classList.toggle('active', c.dataset.presetCard === wizard.preset));
    renderWizSummary();
    sfx('select');
  }

  function renderWizSummary() {
    const host = $('#wizFinalSummary');
    if (!host) return;
    const c = cfgInfo || {};
    const gtaInp = $('#wizGtaDir'), vodInp = $('#wizVodkaDir'), savInp = $('#wizSavesDir');
    const gta = (gtaInp && gtaInp.value.trim()) || c.gta_dir || '—';
    const vod = (vodInp && vodInp.value.trim()) || c.launcher_dir || c.vodka_dir || '—';
    const sav = (savInp && savInp.value.trim()) || (savesState && savesState.dir) || c.saves_dir || '—';
    const p = presetsList.find(x => x.id === wizard.preset);
    const items = [
      ['Carpeta del juego', gta],
      ['Carpeta del launcher', vod],
      ['Partidas', sav],
      ['Tema', t(THEME_LABELS[normalizeTheme(wizard.theme)])],
      ['Fuentes', FONT_LABELS[wizard.font] || wizard.font],
      ['Sonido', SOUND_LABELS[wizard.sound] || wizard.sound],
      ['Pack Ultimate', wizard.packUltimate ? 'Activado' : 'Desactivado'],
      ['Pack Vice', wizard.packVice ? 'Activado' : 'Desactivado'],
      ['Gatillos adaptativos', cfgInfo && cfgInfo.ds_triggers === true ? 'Activado' : 'Desactivado'],
      ['Perfil a aplicar', p ? p.name : (wizard.preset || 'Sin perfil')],
    ];
    host.innerHTML = items.map(it => '<div class="sum"><span>' + escapeHtml(it[0]) + '</span><strong>' + escapeHtml(it[1]) + '</strong></div>').join('');
  }

  function openWizard(first) {
    const w = $('#wizard');
    if (!w) return;
    initWizardEvents();
    wizard.open = true;
    wizard.step = 0;
    wizard.first = !!first;
    wizard.theme = normalizeTheme(prefs.theme);
    wizard.font = prefs.font_pack || DEFAULT_PREFS.font_pack;
    wizard.sound = prefs.sound_pack || DEFAULT_PREFS.sound_pack;
    wizard.preset = null;
    wizard.savesTouched = false;
    wizard.packsTouched = false;
    const sub = $('#wizard .wiz-title span');
    if (sub) sub.textContent = first ? 'Primera apertura · todo se puede cambiar después' : 'Asistente de configuración · todo se puede cambiar después';
    const sk = $('#wizSkip'); if (sk) sk.textContent = first ? 'Saltar por ahora' : 'Cerrar';
    w.classList.add('show'); w.setAttribute('aria-hidden', 'false');
    syncLangSelectors();
    syncOverlayUI();
    fillWizardFromCfg();
    syncWizStyle();
    wizGoto(0);
    refreshConfig().then(() => { fillWizardFromCfg(); renderWizSummary(); });
    loadSaves();
    loadHardware(false);
    loadVodkaStatus();
    if (!presetsLoaded) loadPresets().then(renderWizPresets); else renderWizPresets();
    sfx('open');
  }

  async function closeWizard(markDone) {
    const w = $('#wizard');
    if (!w) return;
    wizard.open = false;
    w.classList.remove('show'); w.setAttribute('aria-hidden', 'true');
    if (markDone) {
      const r = await api('/api/setup', 'POST', { setup_done: true });
      if (r && r.ok) { cfgInfo = r; applyConfigInfo(r); if (state) state.setup_done = true; }
      else { toast((r && (r.message || r.error)) || 'No se pudo guardar la configuración.', 'bad'); sfx('error'); return; }
      if (wizard.first) toast('Puedes volver a abrir el asistente desde Ajustes.', '');
    } else if (wizard.first) {
      toast('Asistente omitido. Volverá a abrirse en el próximo inicio; puedes abrirlo desde Ajustes.', '');
    }
  }

  function wizGoto(step) {
    const total = 5;
    wizard.step = Math.max(0, Math.min(total - 1, step));
    $$('#wizard .wiz-pane').forEach(p => p.classList.toggle('active', Number(p.dataset.pane) === wizard.step));
    $$('#wizSteps .wiz-step').forEach(s => {
      const i = Number(s.dataset.step);
      s.classList.toggle('active', i === wizard.step);
      s.classList.toggle('done', i < wizard.step);
    });
    const fill = $('#wizProgressFill'); if (fill) fill.style.width = ((wizard.step + 1) / total * 100) + '%';
    const cnt = $('#wizCount'); if (cnt) cnt.textContent = 'Paso ' + (wizard.step + 1) + ' de ' + total;
    const back = $('#wizBack'); if (back) back.disabled = wizard.step === 0;
    const next = $('#wizNext'); if (next) { next.disabled = false; next.textContent = wizard.step === total - 1 ? 'Terminar y guardar' : 'Siguiente'; }
    if (wizard.step === 2) loadSaves();
    if (wizard.step === 3) { if (!hwReport) loadHardware(false); else renderWizHardware(); }
    if (wizard.step === 4) { if (!presetsLoaded) loadPresets().then(renderWizPresets); else renderWizPresets(); renderWizSummary(); }
    const pane = $('#wizard .wiz-pane.active'); if (pane) pane.scrollTop = 0;
  }

  async function wizNext() {
    const step = wizard.step;
    const nextBtn = $('#wizNext');
    if (nextBtn) nextBtn.disabled = true;
    try {
      if (step === 0) {
        const changes = {};
        if (normalizeTheme(prefs.theme) !== wizard.theme) changes.theme = wizard.theme;
        if ((prefs.font_pack || DEFAULT_PREFS.font_pack) !== wizard.font) changes.font_pack = wizard.font;
        if ((prefs.sound_pack || DEFAULT_PREFS.sound_pack) !== wizard.sound) changes.sound_pack = wizard.sound;
        if (Object.keys(changes).length) {
          const ok = await persistPrefs(changes);
          if (!ok) return;
        }
        wizGoto(1);
        return;
      }
      if (step === 1) {
        const gta = ($('#wizGtaDir') && $('#wizGtaDir').value.trim()) || '';
        const vod = ($('#wizVodkaDir') && $('#wizVodkaDir').value.trim()) || '';
        const c = cfgInfo || {};
        const curDir = c.launcher_dir || c.vodka_dir || '';
        const changes = {};
        if (gta && gta !== c.gta_dir) changes.gta_dir = gta;
        // solo si lo has editado: en AMD el launcher puede cambiar solo mientras el asistente esta abierto
        if (vod && vod !== curDir && vod !== wizard.origVodka) changes.launcher_dir = vod;
        if (Object.keys(changes).length) {
          const r = await api('/api/setup', 'POST', changes);
          if (!r || !r.ok) {
            toast((r && r.message) || 'Revisa las carpetas.', 'bad'); sfx('error');
            if (changes.gta_dir) { const gh = $('#wizGtaHint'); if (gh) { gh.className = 'wiz-hint bad'; gh.textContent = (r && r.message) || 'Carpeta de GTA no válida.'; } }
            if (changes.launcher_dir) { const vh = $('#wizVodkaHint'); if (vh) { vh.className = 'wiz-hint bad'; vh.textContent = (r && r.message) || 'Carpeta del launcher no válida.'; } }
            return;
          }
          cfgInfo = r; applyConfigInfo(r); fillWizardFromCfg();
          await refreshState(true);
        }
        if (cfgInfo && cfgInfo.settings_exists === false) toast('No hay settings.ini: se creará con el perfil que elijas.', '');
        wizGoto(2);
        return;
      }
      if (step === 2) {
        if (!(await applyWizSavesDir())) return;
        wizGoto(3);
        if (!hwReport) await loadHardware(false); else renderWizHardware();
        return;
      }
      if (step === 3) { wizGoto(4); return; }
      if (step === 4) {
        if (wizard.preset) {
          const p = presetsList.find(x => x.id === wizard.preset);
          if (p && presetAmdBlocked(p)) {
            toast(presetAmdReason(p) || 'Perfil no disponible en AMD.', 'bad');
            sfx('error');
            return;
          }
          if (p && !p.matches) {
            const pr = await api('/api/preset/apply', 'POST', { preset: wizard.preset });
            if (!pr || !pr.ok) {
              toast((pr && (pr.message || pr.error)) || 'No se pudo aplicar el perfil (cierra VODKA si está abierto).', 'bad');
              sfx('error');
              return;
            }
            let okMsg = pr.message || 'Modo aplicado.';
            if (pr.adapted_for_amd && !/amd/i.test(okMsg)) okMsg += ' Adaptado para AMD.';
            toast(okMsg, 'good');
            if (Array.isArray(pr.presets)) { presetsList = pr.presets; presetsLoaded = true; }
            await refreshState(true);
            renderPresetGrids();
          }
        }
        const r = await api('/api/setup', 'POST', { setup_done: true, pack_ultimate: !!wizard.packUltimate, pack_vice: !!wizard.packVice });
        if (!r || !r.ok) {
          toast((r && (r.message || r.error)) || 'No se pudo guardar la configuración.', 'bad');
          sfx('error');
          return;
        }
        cfgInfo = r; applyConfigInfo(r);
        if (state) state.setup_done = true;
        wizard.open = false;
        const w = $('#wizard'); if (w) { w.classList.remove('show'); w.setAttribute('aria-hidden', 'true'); }
        sfx('sparkle');
        toast('Configuración guardada. ¡Listo para jugar!', 'good');
        return;
      }
    } finally {
      if (nextBtn) nextBtn.disabled = false;
    }
  }

  async function applyWizSavesDir() {
    const sav = ($('#wizSavesDir') && $('#wizSavesDir').value.trim()) || '';
    const c = cfgInfo || {};
    if (wizard.savesTouched && sav && sav !== (c.saves_dir || '')) {
      const r = await api('/api/setup', 'POST', { saves_dir: sav });
      if (!r || !r.ok) { toast((r && r.message) || 'Carpeta de partidas no válida.', 'bad'); sfx('error'); return false; }
      cfgInfo = r; applyConfigInfo(r);
      wizard.savesTouched = false;
      const si = $('#wizSavesDir'); if (si) si.value = '';
      await loadSaves();
    } else if (wizard.savesTouched && !sav) {
      const r = await api('/api/setup', 'POST', { saves_dir: '' });
      if (!r || !r.ok) {
        toast((r && (r.message || r.error)) || 'No se pudo restablecer la carpeta de partidas.', 'bad');
        sfx('error');
        return false;
      }
      cfgInfo = r; applyConfigInfo(r); await loadSaves();
      wizard.savesTouched = false;
    }
    return true;
  }

  async function importSavesFromWizard(folder) {
    if (!hasNativePicker()) { toast('El selector de archivos solo está disponible en la app de Bease.', 'bad'); sfx('error'); return; }
    if (state && state.game_running) { toast('Cierra VODKA antes de importar partidas.', 'bad'); sfx('error'); return; }
    if (!(await applyWizSavesDir())) return;
    const got = await pickNative(folder ? 'folder' : 'file', savesState && savesState.dir, 'zip');
    if (got) confirmImportSaves(got, $(folder ? '#btnWizSavesImport' : '#btnWizSavesImportZip'));
  }

  let iniFindTimer = null;
  function iniFindStop(call) {
    if (iniFindTimer) { clearTimeout(iniFindTimer); iniFindTimer = null; }
    if (call) api('/api/settings/find/stop', 'POST', {});
  }
  function renderIniFind(r) {
    const box = $('#wizSettingsFound'), st = $('#iniFindStatus'), list = $('#iniFindList'), stop = $('#btnIniFindStop'), btn = $('#btnWizSettingsFind');
    if (!box || !st || !list) return;
    box.classList.toggle('hidden', false);
    const found = (r && r.found) || [];
    if (stop) stop.classList.toggle('hidden', !(r && r.running));
    if (btn) btn.disabled = !!(r && r.running);
    const en = LANG === 'en';
    if (r && r.running) st.textContent = en ? ('Searching the whole PC… ' + r.scanned + ' folders checked · ' + found.length + ' found')
      : ('Buscando en todo el PC… ' + r.scanned + ' carpetas revisadas · ' + found.length + ' encontrados');
    else if (found.length) st.textContent = en ? ('Found ' + found.length + ' VODKA settings.ini file(s). Choose which one to load.' + (r.truncated ? ' (The search stopped at the time limit.)' : ''))
      : ('Encontrados ' + found.length + ' settings.ini de VODKA. Elige cuál cargar.' + (r.truncated ? ' (La búsqueda se cortó por tiempo.)' : ''));
    else st.textContent = en ? ('No VODKA settings.ini found on this PC.' + (r && r.truncated ? ' (The search stopped at the time limit.)' : '') + ' If you have one, press Load settings.ini and pick it by hand.')
      : ('No he encontrado ningún settings.ini de VODKA en este PC.' + (r && r.truncated ? ' (La búsqueda se cortó por tiempo.)' : '') + ' Si lo tienes, pulsa Cargar settings.ini y elígelo a mano.');
    list.innerHTML = found.map((f, i) => {
      const when = f.mtime ? new Date(f.mtime * 1000).toLocaleString() : '';
      const detail = [f.upscaler, f.frame_generator].filter(Boolean).join(' · ');
      return '<div class="ini-find-row"><div class="ini-find-info"><code title="' + escapeHtml(f.path) + '">' + escapeHtml(f.path) + '</code><small>' +
        escapeHtml(when + (detail ? ' · ' + detail : '') + ' · ' + f.known + (LANG === 'en' ? ' VODKA settings' : ' ajustes de VODKA')) + '</small></div>' +
        (f.current ? '<span class="otag">Ya en uso</span>' : '<button class="btn btn-primary btn-mini" type="button" data-ini-use="' + i + '" data-sfx="click">Usar este</button>') + '</div>';
    }).join('');
    $$('#iniFindList [data-ini-use]').forEach(b => b.addEventListener('click', () => {
      const f = found[Number(b.dataset.iniUse)]; const inp = $('#wizSettingsFile');
      if (!f || !inp) return;
      iniFindStop(true);
      inp.value = f.path; delete inp.dataset.done;
      loadSettingsFromWizard(true);
    }));
  }
  async function iniFindPoll() {
    const r = await api('/api/settings/find');
    if (!r || !r.ok) { iniFindTimer = null; return; }
    renderIniFind(r);
    iniFindTimer = r.running ? setTimeout(iniFindPoll, 700) : null;
  }
  async function iniFindStart() {
    iniFindStop(false);
    const r = await api('/api/settings/find/start', 'POST', {});
    if (!r || !r.ok) { toast('No se pudo iniciar la búsqueda.', 'bad'); sfx('error'); return; }
    renderIniFind(r);
    iniFindTimer = r.running ? setTimeout(iniFindPoll, 700) : null;
  }

  async function loadSettingsFromWizard(typed) {
    const inp = $('#wizSettingsFile'), hint = $('#wizSettingsHint'), btn = $('#btnWizSettings');
    if (!inp || !btn || btn.disabled) return;
    let path = inp.value.trim();
    if (typed && !path) { renderWizSettings(); return; }
    if (typed && path === inp.dataset.done) return;
    if (!typed && hasNativePicker()) {
      path = await pickNative('file', path, 'ini');
      if (!path) return;
      inp.value = path;
    } else if (!path) {
      inp.focus();
      toast('Escribe la ruta del settings.ini en el cuadro de texto.', '');
      return;
    }
    btn.disabled = true;
    inp.dataset.done = path;
    const r = await api('/api/settings/import', 'POST', { path });
    btn.disabled = false;
    const ok = !!(r && r.ok);
    const msg = (ok ? r.message : (r && r.error)) || 'No se pudo cargar settings.ini.';
    if (hint) { hint.className = 'wiz-hint ' + (ok ? 'ok' : 'bad'); hint.textContent = msg; }
    toast(msg, ok ? 'good' : 'bad');
    if (ok) { if (cfgInfo) cfgInfo.settings_exists = true; await refreshState(true); }
  }

  function initWizardEvents() {
    if (wizInited) return;
    wizInited = true;
    const w = $('#wizard');
    if (!w) return;
    const next = $('#wizNext'); if (next) next.addEventListener('click', wizNext);
    const wfind = $('#btnWizSettingsFind'); if (wfind) wfind.addEventListener('click', iniFindStart);
    const wfstop = $('#btnIniFindStop'); if (wfstop) wfstop.addEventListener('click', () => { iniFindStop(true); setTimeout(iniFindPoll, 300); });
    const wini = $('#btnWizSettings'); if (wini) {
      // sin esto, el primer clic tras escribir lo pierde el 'change' del campo, que desactiva el boton
      wini.addEventListener('mousedown', e => e.preventDefault());
      wini.addEventListener('click', () => loadSettingsFromWizard(false));
    }
    const inip = $('#wizSettingsFile'); if (inip) {
      inip.addEventListener('input', () => { delete inip.dataset.done; });
      inip.addEventListener('change', () => loadSettingsFromWizard(true));
    }
    const wimp = $('#btnWizSavesImport'); if (wimp) wimp.addEventListener('click', () => importSavesFromWizard(true));
    const wimpz = $('#btnWizSavesImportZip'); if (wimpz) wimpz.addEventListener('click', () => importSavesFromWizard(false));
    const back = $('#wizBack'); if (back) back.addEventListener('click', () => { if (wizard.step > 0) wizGoto(wizard.step - 1); });
    const skip = $('#wizSkip'); if (skip) skip.addEventListener('click', () => closeWizard(false));
    const ow = $('#btnOpenWizard'); if (ow) ow.addEventListener('click', () => openWizard(false));
    bindDsControls();
    const da = $('#btnDetectAgain');
    if (da) da.addEventListener('click', () => loadHardware(true));
    $$('#wizSteps .wiz-step').forEach(s => s.addEventListener('click', () => { const i = Number(s.dataset.step); if (i < wizard.step) wizGoto(i); }));
    $$('#wizard [data-browse]').forEach(b => b.addEventListener('click', () => {
      const k = b.dataset.browse;
      if (k === 'gta') browseFolder('#wizGtaDir', ($('#wizGtaDir') || {}).value || '', 'Escribe la carpeta del juego en el cuadro de texto.');
      else if (k === 'vodka') browseFolder('#wizVodkaDir', ($('#wizVodkaDir') || {}).value || '', 'Escribe la carpeta del launcher en el cuadro de texto.');
    }));
    ['#wizGtaDir', '#wizVodkaDir'].forEach(sel => {
      const el = $(sel);
      if (el) el.addEventListener('input', () => {
        const gh = $('#wizGtaHint'), vh = $('#wizVodkaHint');
        if (sel === '#wizGtaDir' && gh) { gh.className = 'wiz-hint'; gh.textContent = 'Se comprobará al pulsar Siguiente.'; }
        if (sel === '#wizVodkaDir' && vh) { vh.className = 'wiz-hint'; vh.textContent = 'Se comprobará al pulsar Siguiente.'; }
      });
    });
    const sv = $('#wizSavesDir');
    if (sv) sv.addEventListener('input', () => { wizard.savesTouched = true; });
    const auto = $('#btnWizSavesAuto');
    if (auto) auto.addEventListener('click', () => { if (sv) sv.value = ''; wizard.savesTouched = true; loadSaves(); });
    $$('#wizThemeGrid [data-wiz-theme]').forEach(b => b.addEventListener('click', async () => {
      wizard.theme = normalizeTheme(b.dataset.wizTheme);
      syncWizStyle();
      const ok = await persistPrefs({ theme: wizard.theme });
      if (!ok) { wizard.theme = normalizeTheme(prefs.theme); syncWizStyle(); }
      else syncWizStyle();
    }));
    $$('#wizFontGrid [data-wiz-font]').forEach(b => b.addEventListener('click', async () => {
      wizard.font = b.dataset.wizFont || DEFAULT_PREFS.font_pack;
      syncWizStyle();
      const ok = await persistPrefs({ font_pack: wizard.font });
      if (!ok) { wizard.font = prefs.font_pack || DEFAULT_PREFS.font_pack; syncWizStyle(); }
    }));
    $$('#wizSoundGrid [data-wiz-sound]').forEach(b => b.addEventListener('click', async () => {
      wizard.sound = b.dataset.wizSound || DEFAULT_PREFS.sound_pack;
      syncWizStyle();
      const ok = await persistPrefs({ sound_pack: wizard.sound });
      if (!ok) { wizard.sound = prefs.sound_pack || DEFAULT_PREFS.sound_pack; syncWizStyle(); }
      unlockAudio();
      if (ok && prefs.sounds) sfx('sparkle');
    }));
    const test = $('#btnWizTestSound');
    if (test) test.addEventListener('click', () => {
      if (!prefs.sounds) { toast(SOLID ? 'Los sonidos están desactivados (actívalos en Ajustes).' : 'Los sonidos están desactivados (actívalos en Ambiente).', 'bad'); return; }
      unlockAudio();
      sfx('sparkle');
      setTimeout(() => sfx('save'), 240);
    });
    const so = $('#btnWizSavesOpen');
    if (so) so.addEventListener('click', async () => {
      const r = await api('/api/saves/open', 'POST', {});
      if (!r || !r.ok) { toast((r && r.message) || 'La carpeta de partidas aún no existe.', 'bad'); }
    });
    const se = $('#btnWizSavesExport');
    if (se) se.addEventListener('click', async () => {
      const r = await api('/api/saves/export', 'POST', {});
      if (!r || !r.ok) { toast((r && r.error) || 'No se pudieron exportar las partidas.', 'bad'); sfx('error'); return; }
      toast((r.message || 'Partidas exportadas.') + ' ' + (r.name || ''), 'good'); sfx('save');
      await loadSaves();
      if (r.path) api('/api/open_exports', 'POST', { path: r.path });
    });
    $$('#wizPackGrid [data-wiz-pack]').forEach(b => b.addEventListener('click', async () => {
      if (b.dataset.busy === '1') return;
      const key = b.dataset.wizPack === 'vice' ? 'pack_vice' : 'pack_ultimate';
      const next = !(key === 'pack_vice' ? wizard.packVice : wizard.packUltimate);
      const apply = (on) => {
        if (key === 'pack_vice') wizard.packVice = on; else wizard.packUltimate = on;
        wizard.packsTouched = true;
        syncWizPacks();
        renderWizSummary();
      };
      apply(next);
      b.dataset.busy = '1';
      const body = {}; body[key] = next;
      try {
        const r = await api('/api/setup', 'POST', body);
        if (!r || !r.ok) {
          apply(!next);
          toast((r && (r.message || r.error)) || 'No se pudo guardar el contenido extra.', 'bad'); sfx('error');
          return;
        }
        cfgInfo = r; applyConfigInfo(r);
      } finally {
        delete b.dataset.busy;
      }
    }));
    const wp = $('#wizPresetGrid');
    if (wp) wp.addEventListener('click', (ev) => {
      const card = ev.target instanceof Element ? ev.target.closest('[data-preset-card]') : null;
      if (card) chooseWizPreset(card.dataset.presetCard);
    });
  }

  // ------------------------------------------------------------------ online (Menyoo) y amigos (Discord)
  const ONLINE_POLL_MS = 4500;
  const DISCORD_ICON_SVG = '<svg viewBox="0 0 24 24"><path d="M8.5 6.8C6.9 7.2 5.4 7.9 4.3 8.9 2.8 11.7 2.3 14.6 2.5 17.5c1.6 1.2 3.2 1.9 4.9 2.3.4-.5.7-1.1 1-1.7-.6-.2-1.2-.5-1.8-.9l.4-.3c2.9 1.4 6.1 1.4 9 0l.4.3c-.6.4-1.2.7-1.8.9.3.6.6 1.2 1 1.7 1.7-.4 3.3-1.1 4.9-2.3.2-3.4-.6-6.3-2-9.1-1.1-1-2.6-1.7-4.2-2.1l-.6 1.2c-.9-.2-1.8-.2-2.7 0z"/><circle cx="8.7" cy="13.2" r="1.4" fill="#fff" stroke="none"/><circle cx="15.3" cy="13.2" r="1.4" fill="#fff" stroke="none"/></svg>';
  const LINK_ICON_SVG = '<svg viewBox="0 0 24 24"><path d="M12 3v12M7.5 10.5 12 15l4.5-4.5"/><path d="M5 19h14"/></svg>';
  const GLOBE_ICON_SVG = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.2"/><path d="M3.8 12h16.4M12 3.8c2.6 2.3 3.9 5 3.9 8.2s-1.3 5.9-3.9 8.2c-2.6-2.3-3.9-5-3.9-8.2s1.3-5.9 3.9-8.2Z"/></svg>';
  const SERVER_ICON_SVG = '<svg viewBox="0 0 24 24"><rect x="4" y="4.5" width="16" height="6.2" rx="2"/><rect x="4" y="13.3" width="16" height="6.2" rx="2"/><path d="M7.5 7.6h.01M7.5 16.4h.01M11 7.6h5M11 16.4h5"/></svg>';
  const FRIEND_ICON_SVG = '<svg viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c.6-3 2.8-4.6 5.5-4.6s4.9 1.6 5.5 4.6"/><path d="M16 5.2a3 3 0 0 1 0 5.6M17.5 14.7c1.8.5 3 1.9 3.4 4.3"/></svg>';

  let onlineState = null;
  let onlineBusy = false;
  let onlineQueued = false;
  let onlineTimer = 0;
  let onlineRefreshAt = 0;
  let onlineLocalPending = null;
  let pendingOnlineAction = null;
  let onlineJoinBusy = false;
  let onlineRoomBusy = false;
  let onlineLoginBusy = false;
  let onlineSearch = '';
  let onlineServerPass = {};
  let onlineClientIdDraft = '';
  let friendsAuthMsg = '';
  let friendsAuthKind = '';
  let joinCodeMsg = '';
  let joinCodeKind = '';
  let createRoomMsg = '';
  let createRoomKind = '';
  let beaseJoinBusy = {};
  let beaseFriendPass = {};
  let beaseFriendMsg = {};
  let discordInviteBusy = {};
  let beaseAddBusy = false;
  let beaseRotateBusy = false;
  let friendAddMsg = '';
  let friendAddKind = '';
  const FRIEND_ADD_ERR = {
    invalid_friend_card: 'Código de amigo no válido. Pega el código completo que empieza por bease1.',
    friend_is_self: 'Ese código es el tuyo.',
    too_many_friends: 'Límite de amigos alcanzado.',
  };
  const MENYOO_ICON_SVG = '<svg viewBox="0 0 24 24"><path d="M12 3.2 5.5 6v5.4c0 4 2.7 7.2 6.5 9.4 3.8-2.2 6.5-5.4 6.5-9.4V6L12 3.2Z"/><path d="M9.2 12.2l2 2 3.7-4.1"/></svg>';
  const MENYOO_ONLINE_MSG = 'Menyoo DX12 es obligatorio para jugar online. Instálalo en mods desde Bease.';
  let menyooInstalling = false;
  let menyooUpdating = false;
  let menyooMsg = '';
  let menyooMsgKind = '';

  function menyooState() {
    return (onlineState && onlineState.menyoo) || (state && state.menyoo) || null;
  }
  function menyooAppState() {
    return (state && state.menyoo) || (onlineState && onlineState.menyoo) || (modsState && modsState.menyoo) || null;
  }
  function menyooReady(forApp) {
    const m = forApp ? menyooAppState() : menyooState();
    return !m || m.installed !== false;
  }
  function setMenyooObject(m) {
    if (!m || typeof m !== 'object') return;
    if (state) state.menyoo = m;
    if (onlineState) onlineState.menyoo = m;
    if (modsState) modsState.menyoo = m;
  }
  function menyooInstallButtonHtml(m, mode) {
    const busy = menyooInstalling;
    const payloadMissing = !!(m && m.payload_present === false);
    const gameRunning = !!(m && m.game_running);
    const disabled = busy || payloadMissing || gameRunning;
    let label;
    if (busy) label = '<span class="spin" aria-hidden="true"></span> Instalando Menyoo…';
    else if (payloadMissing) label = 'Paquete de Menyoo no encontrado';
    else if (gameRunning) label = 'Cierra VODKA para instalar';
    else label = mode === 'mods' ? (m && m.installed ? 'Reinstalar Menyoo' : 'Instalar Menyoo en mods') : 'Instalar Menyoo DX12';
    const title = budgetTitle(m, busy, payloadMissing, gameRunning);
    const upd = mode === 'mods'
      ? ' <button class="btn btn-primary btn-mini" type="button" data-menyoo-update data-sfx="click" title="Descarga la última revisión de Menyoo y la deja instalada"' +
        ((disabled || menyooUpdating) ? ' disabled' : '') + '>' +
        (menyooUpdating ? '<span class="spin" aria-hidden="true"></span> Actualizando Menyoo…' : 'Actualizar Menyoo') + '</button>'
      : '';
    return '<button class="btn btn-primary btn-mini" type="button" data-menyoo-install data-sfx="click" title="' + escapeHtml(title) + '"' + (disabled ? ' disabled' : '') + '>' + label + '</button>' + upd;
  }
  function budgetTitle(m, busy, payloadMissing, gameRunning) {
    if (busy) return 'Instalando Menyoo DX12…';
    if (payloadMissing) return 'Paquete de Menyoo no encontrado';
    if (gameRunning) return 'Cierra VODKA para instalar Menyoo DX12';
    return 'Instalar Menyoo DX12 ' + String((m && m.version) || '4.3.2') + ' en la carpeta mods de VODKA';
  }
  function menyooStatusHtml(id, m, extraCls) {
    let msg = menyooMsg;
    let kind = menyooMsgKind;
    if (msg && kind === 'good' && m && m.installed === false) { msg = ''; kind = ''; }
    if (!(msg && kind === 'bad')) {
      if (m && m.payload_present === false) { msg = 'Paquete de Menyoo no encontrado.'; kind = 'bad'; }
      else if (m && m.game_running) { msg = 'Cierra VODKA para instalar Menyoo DX12.'; kind = 'warn'; }
    }
    return '<span class="online-status' + (extraCls ? ' ' + extraCls : '') + (kind ? ' ' + kind : '') + (msg ? '' : ' hidden') + '" id="' + id + '">' + escapeHtml(msg) + '</span>';
  }
  function setMenyooMsg(msg, kind) {
    menyooMsg = msg || '';
    menyooMsgKind = kind || '';
    renderMenyooOnlineGate();
    renderMenyooFriendsGate();
    renderMenyooModsCard();
  }
  function renderMenyooOnlineGate() {
    const host = $('#onlineMenyooGate');
    if (!host) return;
    const m = menyooState();
    if (!m || m.installed !== false) { host.classList.add('hidden'); host.__html = ''; return; }
    host.classList.remove('hidden');
    const sub = m.disabled
      ? 'Está desactivado en mods. Actívalo en Mods o reinstálalo aquí.'
      : 'Instálalo en la carpeta mods de VODKA con un clic. Bease ya incluye Menyoo DX12; no necesitas descargar nada.';
    const html = '<span class="menyoo-gate-ico" aria-hidden="true">' + MENYOO_ICON_SVG + '</span>' +
      '<div class="menyoo-gate-text"><strong>Menyoo DX12 es obligatorio para jugar online</strong><span>' + escapeHtml(sub) + '</span></div>' +
      '<div class="menyoo-gate-actions">' + menyooInstallButtonHtml(m, 'gate') + menyooStatusHtml('onlineMenyooStatus', m, 'menyoo-gate-status') + '</div>';
    setHTMLIfChanged(host, html);
  }
  function renderMenyooFriendsGate() {
    const host = $('#friendsMenyooGate');
    if (!host) return;
    const m = menyooState();
    if (!m || m.installed !== false) { host.classList.add('hidden'); host.__html = ''; return; }
    host.classList.remove('hidden');
    const sub = m.disabled
      ? 'Está desactivado en mods. Actívalo en Mods o reinstálalo aquí.'
      : 'Instálalo en la carpeta mods de VODKA para unirte a salas de amigos. Bease ya incluye Menyoo DX12; no necesitas descargar nada.';
    const html = '<span class="menyoo-gate-ico" aria-hidden="true">' + MENYOO_ICON_SVG + '</span>' +
      '<div class="menyoo-gate-text"><strong>Menyoo DX12 es obligatorio para jugar online</strong><span>' + escapeHtml(sub) + '</span></div>' +
      '<div class="menyoo-gate-actions">' + menyooInstallButtonHtml(m, 'gate') + menyooStatusHtml('friendsMenyooStatus', m, 'menyoo-gate-status') + '</div>';
    setHTMLIfChanged(host, html);
  }
  function renderMenyooModsCard() {
    const host = $('#menyooModsCard');
    if (!host) return;
    const m = menyooAppState();
    if (!m || typeof m !== 'object') { host.classList.add('hidden'); host.__html = ''; return; }
    host.classList.remove('hidden');
    const installed = !!m.installed;
    const disabled = !!m.disabled;
    let stateCls, stateTxt, sub;
    if (installed && !disabled) {
      stateCls = 'good'; stateTxt = 'Instalado y activo';
      sub = 'Menyoo DX12 está en mods y se cargará al abrir VODKA. Es obligatorio para jugar online.';
    } else if (installed && disabled) {
      stateCls = 'warn'; stateTxt = 'Instalado pero desactivado en mods';
      sub = 'El plugin está en mods pero desactivado; actívalo en la lista de abajo o reinstálalo aquí.';
    } else if (disabled) {
      stateCls = 'warn'; stateTxt = 'Desactivado en mods';
      sub = 'Queda un MenyooDX12.dll.disabled en mods. Reinstálalo para volver a tener Menyoo activo.';
    } else {
      stateCls = 'bad'; stateTxt = 'No instalado';
      sub = 'Aún no está en mods. Instálalo con un clic; Bease ya incluye el paquete Menyoo DX12.';
    }
    // version.txt ya trae la "v" delante y la etiqueta añade "v."
    const verFile = String(m.version_file || '').trim().replace(/^v\.?\s*/i, '');
    const verHtml = verFile ? ' <span class="menyoo-note">v. <code class="menyoo-path">' + escapeHtml(verFile) + '</code></span>' : '';
    const modsDir = (modsState && modsState.dir) || m.mods_dir || (m.dll_path ? String(m.dll_path).replace(/\\[^\\]+$/, '') : '') || '—';
    const dllPath = m.dll_path || '—';
    const stuffDir = m.stuff_dir || '—';
    const version = String(m.version || '4.3.2');
    const html = '<div class="online-card-head menyoo-card-head">' +
      '<span class="menyoo-gate-ico" aria-hidden="true">' + MENYOO_ICON_SVG + '</span>' +
      '<div class="menyoo-card-main">' +
      '<div class="menyoo-card-title"><strong>Menyoo DX12 ' + escapeHtml(version) + '</strong><span class="otag violet menyoo-badge">Obligatorio para jugar online</span></div>' +
      '<div class="menyoo-state ' + stateCls + '"><i></i>' + escapeHtml(stateTxt) + verHtml + '</div>' +
      '<p class="menyoo-card-sub">' + escapeHtml(sub) + '</p>' +
      '<div class="menyoo-paths">' +
      '<span><b>Carpeta mods:</b> <code class="menyoo-path">' + escapeHtml(modsDir) + '</code></span>' +
      '<span><b>DLL:</b> <code class="menyoo-path">' + escapeHtml(dllPath) + '</code></span>' +
      '<span><b>Datos:</b> <code class="menyoo-path">' + escapeHtml(stuffDir) + '</code></span>' +
      '</div></div></div>' +
      '<div class="menyoo-card-foot">' + menyooInstallButtonHtml(m, 'mods') + menyooStatusHtml('menyooModsStatus', m, '') + '</div>';
    setHTMLIfChanged(host, html);
  }
  async function updateMenyoo() {
    if (menyooUpdating || menyooInstalling) return;
    menyooUpdating = true;
    menyooMsg = '';
    menyooMsgKind = '';
    renderMenyooModsCard();
    let r = null;
    try { r = await api('/api/mods/menyoo/update', 'POST', {}); } catch (_) { r = null; }
    menyooUpdating = false;
    const rm = (r && r.menyoo) || null;
    if (rm) setMenyooObject(rm);
    if (r && r.ok) {
      if (r.mods && typeof r.mods === 'object') {
        modsState = Object.assign({}, modsState || { ok: true }, r.mods);
        if (rm) modsState.menyoo = rm;
        modsLoaded = true;
      }
      const okMsg = r.message || 'Menyoo actualizado.';
      setMenyooMsg(okMsg, 'good');
      toast(okMsg, 'good');
      sfx('save');
      renderOnline(); renderFriends(); renderMods(); renderMenyooModsCard(); renderLaunchState();
      refreshState(false);
      return;
    }
    const errMsg = (r && (r.message || r.error)) || 'No se pudo actualizar Menyoo.';
    setMenyooMsg(errMsg, 'bad');
    toast(errMsg, 'bad');
    sfx('error');
    renderMenyooModsCard();
  }
  async function installMenyoo() {
    if (menyooInstalling) return;
    menyooInstalling = true;
    menyooMsg = '';
    menyooMsgKind = '';
    renderMenyooOnlineGate();
    renderMenyooFriendsGate();
    renderMenyooModsCard();
    let r = null;
    try { r = await api('/api/mods/menyoo/install', 'POST', {}); } catch (_) { r = null; }
    menyooInstalling = false;
    const rm = (r && r.menyoo) || (r && r.mods && r.mods.menyoo) || null;
    if (rm) setMenyooObject(rm);
    if (r && r.ok) {
      if (r.mods && typeof r.mods === 'object') {
        modsState = Object.assign({}, modsState || { ok: true }, r.mods);
        if (r.mods.menyoo) modsState.menyoo = r.mods.menyoo;
        else if (rm) modsState.menyoo = rm;
        modsLoaded = true;
      } else if (modsState && rm) {
        modsState.menyoo = rm;
      }
      const okMsg = r.message || 'Menyoo DX12 instalado en mods.';
      setMenyooMsg(okMsg, 'good');
      toast(okMsg, 'good');
      sfx('save');
      renderOnline(); renderFriends(); renderMods(); renderMenyooModsCard(); renderLaunchState();
      refreshState(false);
      loadOnline(true);
      return;
    }
    const errMsg = (r && (r.message || r.error)) || 'No se pudo instalar Menyoo.';
    setMenyooMsg(errMsg, 'bad');
    toast(errMsg, 'bad');
    sfx('error');
    renderOnline(); renderFriends(); renderMods(); renderMenyooModsCard();
  }
  function handleMenyooRequired(r) {
    if (!r || r.ok || r.error !== 'menyoo_required') return false;
    if (r.menyoo) setMenyooObject(r.menyoo);
    pendingOnlineAction = null;
    const msg = r.message || 'Menyoo DX12 es obligatorio para jugar online.';
    setMenyooMsg(msg, 'bad');
    if (onlineState) { renderOnline(); renderFriends(); }
    toast(msg, 'bad'); sfx('error');
    return true;
  }
  function blockMenyooForOnline() {
    toast(MENYOO_ONLINE_MSG, 'bad'); sfx('error');
    if (onlineState) renderOnline(); else renderMenyooOnlineGate();
    renderMenyooFriendsGate();
    const sel = activeTab === 'friends' ? '#friendsMenyooGate [data-menyoo-install]' : (activeTab === 'online' ? '#onlineMenyooGate [data-menyoo-install]' : '');
    if (sel) {
      const btn = $(sel);
      if (btn) { try { btn.scrollIntoView({ block: 'nearest' }); btn.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
    }
  }

  function numOrNull(v) {
    if (v === null || v === undefined || v === '') return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }
  function onlineDiscord() { return (onlineState && onlineState.discord) || null; }
  function onlineLoggedIn() { const d = onlineDiscord(); return !!(d && d.configured && d.logged_in); }
  function onlineActive() { return !!(onlineState && (onlineState.room || onlineState.pending_join || onlineLocalPending)); }
  function onlinePaused() { return document.hidden || document.documentElement.classList.contains('fx-paused'); }
  function onlineBase() { return 'http://127.0.0.1:47821/callback'; }

  function setBtnBusy(btn, busy) {
    if (!btn) return;
    btn.classList.toggle('refreshing', !!busy);
    btn.disabled = !!busy;
  }
  function setStatusText(sel, msg, kind) {
    const el = $(sel);
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'online-status' + (kind ? ' ' + kind : '') + (msg ? '' : ' hidden');
  }
  function setHTMLIfChanged(el, html, after) {
    if (!el) return false;
    if (el.__html === html) { if (after) after(el); return false; }
    el.__html = html;
    el.innerHTML = html;
    if (after) after(el);
    return true;
  }
  function wireAvatarFallbacks(root) {
    if (!root) return;
    const applyFallback = (img) => {
      const p = img.parentElement;
      if (!p || !p.dataset || p.dataset.initial === undefined) return;
      p.textContent = (p.dataset.initial || '?').slice(0, 1).toUpperCase();
      p.classList.add('fallback');
    };
    $$('img[data-avatar]', root).forEach(img => {
      if (!img.__wired) {
        img.__wired = true;
        img.addEventListener('error', () => applyFallback(img), { once: true });
      }
      try { if (img.complete && !img.naturalWidth) applyFallback(img); } catch (_) { /* noop */ }
    });
  }
  function avatarHtml(url, name, cls, extra) {
    const initial = String(name || '?').trim().slice(0, 1).toUpperCase() || '?';
    const img = url ? '<img data-avatar src="' + escapeHtml(url) + '" alt="" referrerpolicy="no-referrer" loading="lazy">' : '';
    return '<span class="' + (cls || 'online-row-ico') + '" data-initial="' + escapeHtml(initial) + '"' + (extra || '') + '>' + (img || escapeHtml(initial)) + '</span>';
  }
  function statusLabel(status) {
    const s = String(status || '').toLowerCase();
    if (s === 'online') return ['En línea', 'good'];
    if (s === 'idle') return ['Ausente', 'warn'];
    if (s === 'dnd') return ['No molestar', 'bad'];
    return ['Desconectado', ''];
  }
  function playersText(players, max) {
    const p = numOrNull(players), m = numOrNull(max);
    if (p === null && m === null) return 'Jugadores: —';
    if (m !== null && m > 0) return 'Jugadores: ' + (p === null ? 0 : p) + '/' + m;
    return 'Jugadores: ' + (p === null ? 0 : p);
  }
  function clampInt(v, lo, hi, dflt) {
    const n = Math.round(Number(v));
    if (!Number.isFinite(n)) return dflt;
    return Math.max(lo, Math.min(hi, n));
  }
  function pendingName(pj) {
    if (!pj) return 'Online';
    const t = pj.target || {};
    return String(pj.server_name || t.server_name || t.name || t.room_name || t.room_code || pj.name || t.address || pj.address || 'Online');
  }
  function bannerInfo() {
    const st = onlineState;
    if (!st) return null;
    const room = st.room || null;
    const pj = st.pending_join || onlineLocalPending || null;
    const lo = !room && !pj ? (st.last_online || null) : null;
    if (!room && !pj && !lo) return null;
    const src = room || pj || lo;
    const t = (src && src.target) || {};
    const name = room ? (room.name || 'Sala privada') : (pj || lo ? (src.server_name || t.server_name || t.name || t.room_name || src.name || t.address || src.room_code || 'Online') : 'Online');
    const players = room ? room.players : (src.players !== undefined ? src.players : (t.players !== undefined ? t.players : src.player_count));
    const max = room ? room.max_players : (src.max_players !== undefined ? src.max_players : (t.max_players !== undefined ? t.max_players : src.player_max));
    const code = room ? (room.address ? (room.invite_code || room.code || '') : (room.code || '')) : (src.invite_code || t.invite_code || t.room_code || src.room_code || '');
    const address = room ? (room.address || '') : (src.address || t.address || '');
    return {
      name: String(name),
      players: numOrNull(players),
      max: numOrNull(max),
      code: String(code || ''),
      address: String(address || ''),
      isRoom: !!room,
      isPending: !room && !!pj,
      isLast: !room && !pj,
      publicRoom: !!(room && room.public),
    };
  }
  function renderOnlineBanner() {
    const el = $('#onlineBanner');
    if (!el) return;
    const info = bannerInfo();
    if (!info) { el.classList.add('hidden'); return; }
    el.classList.remove('hidden');
    const title = $('#onlineBannerTitle'), sub = $('#onlineBannerSub'), chip = $('#onlineBannerChip'), pl = $('#onlineBannerPlayers');
    if (title) title.textContent = 'Online activo · ' + info.name;
    if (sub) {
      let s = '';
      if (info.isRoom) s = (info.publicRoom ? 'Sala pública' : 'Sala privada') + (info.code ? ' · Código ' + info.code : '') + (info.address ? ' · ' + info.address : '');
      else if (info.isPending) s = 'Te unirás al entrar al juego' + (info.code ? ' · Código ' + info.code : '') + (info.address ? ' · ' + info.address : '');
      else s = 'Última sesión online' + (info.code ? ' · Código ' + info.code : '');
      sub.textContent = s || 'Listo para jugar online';
    }
    if (chip) {
      chip.textContent = info.isRoom ? 'En sala' : (info.isPending ? 'Conectando al entrar…' : 'Online');
      chip.className = 'stat-chip ' + (info.isRoom ? 'good' : 'warn');
    }
    if (pl) pl.textContent = playersText(info.players, info.max);
  }
  function maybeAutoRefreshServers(st) {
    if (!st || st.servers_refreshing) return;
    const now = Date.now() / 1000;
    const upd = Number(st.servers_updated || 0);
    const fresh = upd > 0 && (now - upd) < 25;
    if (fresh) return;
    if (now - onlineRefreshAt < 8) return;
    onlineRefreshAt = now;
    refreshOnlineServers(true);
  }
  let onlineNoticeId = '';
  let onlineIncomingId = '';
  function askIncoming(inc) {
    if (!inc || inc.accepted || inc.id === onlineIncomingId) return;
    onlineIncomingId = inc.id;
    const friend = inc.kind === 'friend';
    openModal({
      title: friend ? '¿Agregar este amigo de Discord?' : (inc.kind === 'finvite' ? '¿Unirte a la sala de tu amigo?' : '¿Unirte a esta sala de Discord?'),
      text: inc.label,
      confirm: friend ? 'Agregar' : 'Unirme y jugar', cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/online/incoming', 'POST', { id: inc.id, accept: true });
        if (r && !r.ok) toast(r.message || 'La invitación ya no está disponible.', 'bad');
        loadOnline(true);
      }
    });
  }
  async function loadOnline(force) {
    if (onlineBusy) { onlineQueued = true; return onlineState; }
    onlineBusy = true;
    let fresh = null;
    try {
      const r = await api('/api/online/state');
      if (r && r.ok) {
        onlineState = r;
        fresh = r;
        if (r.menyoo && state) state.menyoo = r.menyoo;
        if (r.menyoo && modsState) modsState.menyoo = r.menyoo;
        if (!r.pending_join && r.room) onlineLocalPending = null;
        renderOnline();
        renderFriends();
        renderOnlineBanner();
        renderLaunchState();
        renderMenyooModsCard();
        if (state) renderHome();
        if (activeTab === 'online') maybeAutoRefreshServers(r);
        if (r.notice && r.notice.id !== onlineNoticeId) { onlineNoticeId = r.notice.id; toast(r.notice.text, r.notice.kind); }
        askIncoming(r.incoming_join);
      }
    } finally {
      onlineBusy = false;
    }
    if (fresh) await maybeRunPendingOnline();
    if (onlineQueued) { onlineQueued = false; return loadOnline(true); }
    return onlineState;
  }
  async function refreshOnlineServers(silent) {
    onlineRefreshAt = Date.now() / 1000;
    setBtnBusy($('#btnOnlineRefresh'), true);
    const r = await api('/api/online/servers/refresh', 'POST', {});
    setBtnBusy($('#btnOnlineRefresh'), false);
    if (!r || !r.ok) {
      if (!silent) toast((r && (r.error || r.message)) || 'No se pudieron actualizar los servidores.', 'bad');
      return r;
    }
    if (!silent) { toast('Actualizando servidores de Menyoo…', ''); sfx('click'); }
    if (onlineState) onlineState.servers_refreshing = true;
    renderOnlineHead();
    setTimeout(() => { if (!onlinePaused()) loadOnline(true); }, 700);
    setTimeout(() => { if (!onlinePaused() && (activeTab === 'online' || onlineActive())) loadOnline(false); }, 1800);
    return r;
  }

  // ---------- render Online ----------
  function renderOnlineHead() {
    const st = onlineState;
    const d = (st && st.discord) || null;
    renderMenyooOnlineGate();
    const locked = !menyooReady();
    const lockTitle = 'Menyoo DX12 es obligatorio para jugar online. Instálalo desde la tarjeta de arriba.';
    [['#btnCreateRoom', 'Crear sala'], ['#btnJoinCode', 'Unirse']].forEach(([sel]) => {
      const b = $(sel);
      if (!b) return;
      b.classList.toggle('menyoo-locked', locked);
      if (locked) {
        b.title = lockTitle;
        b.setAttribute('aria-disabled', 'true');
        b.dataset.menyooLock = '1';
      } else if (b.dataset.menyooLock === '1') {
        b.removeAttribute('title');
        b.removeAttribute('aria-disabled');
        b.dataset.menyooLock = '';
      }
    });
    const refreshing = !!(st && st.servers_refreshing);
    const btn = $('#btnOnlineRefresh'), label = $('#onlineRefreshLabel');
    if (btn) { btn.classList.toggle('refreshing', refreshing); btn.disabled = refreshing; }
    if (label) label.textContent = refreshing ? 'Actualizando…' : 'Actualizar';
    const relays = $('#onlineRelays');
    if (relays) {
      const list = (st && Array.isArray(st.relays)) ? st.relays : [];
      const html = list.map(rv => {
        const on = !!rv.online;
        const ping = numOrNull(rv.ping_ms);
        return '<span class="relay-chip' + (on ? ' on' : ' off') + '" title="' + escapeHtml(rv.endpoint || '') + '"><i></i>' + escapeHtml(rv.label || 'Relé') + (ping !== null ? ' <b>' + Math.round(ping) + ' ms</b>' : '') + '</span>';
      }).join('');
      setHTMLIfChanged(relays, html || '<span class="relay-chip off"><i></i>Sin relés</span>');
    }
    const gate = $('#onlineGate');
    if (gate) {
      if (!st || !d) { gate.classList.add('hidden'); }
      else if (d.logged_in) { gate.classList.add('hidden'); }
      else {
        gate.classList.remove('hidden');
        const configured = !!d.configured;
        const pending = !!d.login_pending;
        const btnG = $('#btnOnlineGateAction');
        const av = $('#onlineGateAvatar');
        const title = $('#onlineGateTitle'), sub = $('#onlineGateSub');
        if (av) av.innerHTML = configured ? DISCORD_ICON_SVG : escapeHtml((d.user && d.user.username || 'D').slice(0, 1).toUpperCase());
        if (av && configured) av.classList.add('discord');
        if (!configured) {
          if (title) title.textContent = 'Necesitas tu cuenta de Discord para jugar online';
          if (sub) sub.textContent = 'Falta el Client ID de tu app de Discord; se configura en la pestaña Amigos. Solo se usa tu nombre y foto de perfil.';
          if (btnG) { btnG.textContent = 'Ir a Amigos'; btnG.disabled = false; }
        } else if (pending) {
          if (title) title.textContent = 'Esperando autorización de Discord…';
          if (sub) sub.textContent = 'Autoriza a Bease en la ventana del navegador; la cuenta se conectará sola.';
          if (btnG) { btnG.textContent = 'Ver en Amigos'; btnG.disabled = false; }
        } else {
          if (title) title.textContent = 'Necesitas tu cuenta de Discord para jugar online';
          if (sub) sub.textContent = 'Solo se usa tu nombre y foto de perfil.';
          if (btnG) { btnG.textContent = 'Conectar Discord'; btnG.disabled = false; }
        }
      }
    }
    renderOnlineRoomCard();
    openRelayHelp();
    renderOnlineServers();
  }
  function roomCardHtml() {
    const st = onlineState;
    const room = st && st.room;
    if (room) {
      const code = room.address ? (room.invite_code || room.code || '') : (room.code || '');  // relay: el de 6
      const players = numOrNull(room.players), max = numOrNull(room.max_players);
      const pct = max && max > 0 ? Math.max(0, Math.min(100, Math.round(100 * (players || 0) / max))) : 0;
      return '<span class="online-room-ico">' + GLOBE_ICON_SVG + '</span>' +
        '<div class="online-room-main"><strong>' + escapeHtml(room.name || 'Sala privada') + '</strong>' +
        '<small>' + (room.public ? 'Sala pública' : 'Sala privada') + (room.is_host !== false ? ' · eres el host' : '') + (room.address ? ' · ' + escapeHtml(room.address) : '') + '</small>' +
        (room.reach && room.reach.warning ? '<small class="online-status bad">' + escapeHtml(room.reach.warning) + '</small>' : '') +
        '<div class="online-meta"><span>' + escapeHtml(playersText(players, max)) + '</span><div class="online-mini-bar' + (max && (players || 0) >= max ? ' full' : '') + '"><i style="width:' + pct + '%"></i></div></div></div>' +
        '<div class="online-room-actions">' +
        (code ? '<span class="online-room-code"><code>' + escapeHtml(code) + '</code><button class="btn btn-ghost btn-mini" type="button" data-online-action="copy-code" data-code="' + escapeHtml(code) + '" data-sfx="click">Copiar código</button></span>' : '') +
        '<button class="btn btn-primary btn-mini" type="button" data-online-action="copy-invite" data-sfx="click">Copiar invitación</button>' +
        '<button class="btn btn-ghost btn-mini" type="button" data-online-action="leave-room" data-sfx="click">Salir de la sala</button></div>';
    }
    const pj = st && (st.pending_join || onlineLocalPending);
    if (pj) {
      const t = pj.target || {};
      const code = pj.invite_code || t.invite_code || t.room_code || pj.room_code || '';
      const players = pj.players !== undefined ? pj.players : t.players;
      const max = pj.max_players !== undefined ? pj.max_players : t.max_players;
      return '<span class="online-room-ico">' + GLOBE_ICON_SVG + '</span>' +
        '<div class="online-room-main"><strong>' + escapeHtml(pendingName(pj)) + '</strong>' +
        '<small>Conectando al entrar al juego' + (t.address || pj.address ? ' · ' + escapeHtml(t.address || pj.address) : '') + '</small>' +
        '<div class="online-meta"><span>' + escapeHtml(playersText(players, max)) + '</span></div></div>' +
        '<div class="online-room-actions">' +
        (code ? '<span class="online-room-code"><code>' + escapeHtml(code) + '</code><button class="btn btn-ghost btn-mini" type="button" data-online-action="copy-code" data-code="' + escapeHtml(code) + '" data-sfx="click">Copiar código</button></span>' : '') +
        '<button class="btn btn-primary btn-mini" type="button" data-online-action="copy-invite" data-sfx="click">Copiar invitación</button>' +
        '<button class="btn btn-ghost btn-mini" type="button" data-online-action="leave-room" data-sfx="click">Salir</button></div>';
    }
    return '';
  }
  function openRelayHelp() {
    const box = $('#relayHost');
    const room = onlineState && onlineState.room;
    const id = room && room.reach && room.reach.relay_hint ? String(room.id) : '';
    // se abre una sola vez por sala, para no pelear con el usuario si la cierra
    if (box && id && box.dataset.room !== id) { box.dataset.room = id; box.open = true; }
  }
  function renderOnlineRoomCard() {
    const el = $('#onlineRoomCard');
    if (!el) return;
    const html = roomCardHtml();
    if (!html) { el.classList.add('hidden'); el.__html = ''; return; }
    el.classList.remove('hidden');
    setHTMLIfChanged(el, html);
  }
  function serverMatches(s, q) {
    if (!q) return true;
    const hay = [s.name, s.description, s.host_name, s.region, s.address, s.version, s.source_relay].concat(Array.isArray(s.tags) ? s.tags : []).join(' ').toLowerCase();
    return q.split(/\s+/).every(part => hay.includes(part));
  }
  function serverRowHtml(s) {
    const id = String(s.id == null ? '' : s.id);
    const players = numOrNull(s.players), max = numOrNull(s.max_players);
    const pct = max && max > 0 ? Math.max(0, Math.min(100, Math.round(100 * (players || 0) / max))) : 0;
    const full = !!(max && max > 0 && (players || 0) >= max);
    const tags = [];
    if (s.is_dedicated) tags.push('<span class="otag gold">Dedicado</span>');
    if (s.is_public) tags.push('<span class="otag good">Público</span>');
    else tags.push('<span class="otag">Privado</span>');
    if (s.password_required) tags.push('<span class="otag warn">Con contraseña</span>');
    if (s.has_lua) tags.push('<span class="otag violet">Lua</span>');
    (Array.isArray(s.tags) ? s.tags : []).slice(0, 4).forEach(t => { if (t) tags.push('<span class="otag">' + escapeHtml(t) + '</span>'); });
    if (full) tags.push('<span class="otag bad">Lleno</span>');
    const meta = [];
    const ping = numOrNull(s.ping_ms);
    if (ping !== null) meta.push('Ping <b>' + Math.round(ping) + ' ms</b>');
    if (s.region) meta.push('Región <b>' + escapeHtml(s.region) + '</b>');
    if (s.version) meta.push('Versión <b>' + escapeHtml(s.version) + '</b>');
    if (s.host_name) meta.push('Host <b>' + escapeHtml(s.host_name) + '</b>');
    if (s.is_dedicated && s.address) meta.push('Dirección <b>' + escapeHtml(s.address) + '</b>');
    if (s.room_code) meta.push('Sala <b>' + escapeHtml(s.room_code) + '</b>');
    const passVal = onlineServerPass[id] || '';
    const locked = !menyooReady();
    const joinCtrl = s.password_required
      ? '<div class="online-pass-row"><input type="text" data-server-pass="' + escapeHtml(id) + '" maxlength="64" spellcheck="false" autocomplete="off" placeholder="Contraseña" value="' + escapeHtml(passVal) + '"><button class="btn btn-primary btn-mini' + (locked ? ' menyoo-locked' : '') + '" type="button" data-join-server="' + escapeHtml(id) + '" data-sfx="click"' + (full ? ' disabled' : '') + (locked ? ' aria-disabled="true" title="Menyoo DX12 es obligatorio para jugar online. Instálalo desde la tarjeta de arriba."' : '') + '>' + (full ? 'Llena' : 'Unirse') + '</button></div>'
      : '<button class="btn btn-primary btn-mini' + (locked ? ' menyoo-locked' : '') + '" type="button" data-join-server="' + escapeHtml(id) + '" data-sfx="click"' + (full ? ' disabled' : '') + (locked ? ' aria-disabled="true" title="Menyoo DX12 es obligatorio para jugar online. Instálalo desde la tarjeta de arriba."' : '') + '>' + (full ? 'Llena' : 'Unirse') + '</button>';
    return '<div class="online-row" data-server-row="' + escapeHtml(id) + '">' +
      '<span class="online-row-ico server">' + SERVER_ICON_SVG + '</span>' +
      '<div class="online-row-main"><div class="online-row-title"><strong>' + escapeHtml(s.name || 'Servidor Menyoo') + '</strong></div>' +
      (s.description ? '<div class="online-row-sub">' + escapeHtml(s.description) + '</div>' : '') +
      '<div class="online-tags">' + tags.join('') + '</div>' +
      (meta.length ? '<div class="online-meta">' + meta.map(m => '<span>' + m + '</span>').join('') + '</div>' : '') +
      '</div>' +
      '<div class="online-row-side"><span class="online-players">' + escapeHtml(playersText(players, max)) + '</span>' +
      '<div class="online-mini-bar' + (full ? ' full' : '') + '"><i style="width:' + pct + '%"></i></div>' + joinCtrl + '</div></div>';
  }
  function renderOnlineServers() {
    const host = $('#onlineServersList');
    if (!host) return;
    const st = onlineState;
    const meta = $('#onlineServersMeta');
    const errEl = $('#onlineServersError');
    if (!st) {
      if (meta) meta.textContent = 'Cargando…';
      if (errEl) errEl.classList.add('hidden');
      setHTMLIfChanged(host, '<div class="online-empty">Cargando servidores…</div>');
      return;
    }
    const servers = Array.isArray(st.servers) ? st.servers : [];
    const err = st.servers_error;
    if (meta) {
      const upd = numOrNull(st.servers_updated);
      const when = upd ? new Date(upd * 1000).toLocaleTimeString(LANG === 'en' ? 'en-GB' : 'es-ES', { hour: '2-digit', minute: '2-digit' }) : '—';
      meta.textContent = st.servers_refreshing ? 'Actualizando lista de servidores…' : (servers.length + (servers.length === 1 ? ' servidor disponible' : ' servidores disponibles') + ' · actualizado ' + when);
    }
    if (errEl) {
      if (err) {
        errEl.classList.remove('hidden');
        errEl.className = 'online-status bad';
        errEl.innerHTML = escapeHtml(String(err)) + ' <button class="btn btn-ghost btn-mini" type="button" data-retry-servers data-sfx="click">Reintentar</button>';
      } else { errEl.classList.add('hidden'); errEl.__html = ''; }
    }
    const q = onlineSearch.trim().toLowerCase();
    const filtered = servers.filter(s => serverMatches(s || {}, q));
    let html;
    if (st.servers_refreshing && !servers.length && !err) {
      html = '<div class="online-empty">Actualizando servidores de Menyoo…</div>';
    } else if (!servers.length) {
      html = '<div class="online-empty">' + (err ? 'No se pudo cargar la lista de servidores. Pulsa «Reintentar».' : 'No hay servidores disponibles ahora mismo; crea una sala privada o prueba a actualizar.') + '</div>';
    } else if (!filtered.length) {
      html = '<div class="online-empty">Ningún servidor coincide con «' + escapeHtml(onlineSearch.trim()) + '».</div>';
    } else {
      html = filtered.map(serverRowHtml).join('');
    }
    const active = document.activeElement;
    const activePass = active && active.dataset ? active.dataset.serverPass : null;
    setHTMLIfChanged(host, html, () => {
      if (activePass) {
        const el = $$('[data-server-pass]', host).find(x => x.dataset.serverPass === activePass);
        if (el) { try { el.focus({ preventScroll: true }); const n = el.value.length; el.setSelectionRange(n, n); } catch (_) { /* noop */ } }
      }
    });
  }
  function renderOnline() {
    renderOnlineHead();
  }

  // ---------- SixM (Online > SixM) ----------
  let sixmState = null;
  let sixmBusy = false;
  let sixmQueued = false;
  let sixmRefreshBusy = false;
  let sixmAccountBusy = false;
  let sixmSearch = '';
  let sixmFavOnly = false;
  let sixmFilterMode = '';
  let sixmFilterRegion = '';
  let sixmFilterLang = '';
  let sixmConnectMsg = '';
  let sixmConnectKind = '';
  let sixmPollTimer = 0;
  let sixmJoinDismissed = '';
  let sixmConnecting = false;
  let onlineSubMode = 'menyoo';

  function sixmJoin() {
    return (sixmState && sixmState.join && typeof sixmState.join === 'object') ? sixmState.join : null;
  }
  function sixmJoinActive() {
    const j = sixmJoin();
    return !!(j && j.active);
  }
  function sixmSchedulePoll(ms) {
    clearTimeout(sixmPollTimer);
    sixmPollTimer = setTimeout(() => {
      if (activeTab === 'online' && onlineSubMode === 'sixm') loadSixm(false);
    }, ms || 1100);
  }
  function sixmJoinStep(j) {
    const phase = String((j && j.phase) || '');
    if (phase === 'connected') return 6;
    if (['connecting', 'authenticating', 'preparing_character', 'synchronising_world', 'spawning'].indexOf(phase) >= 0) return 5;
    if (phase === 'admission_required') return 4;
    if (phase === 'waiting_for_runtime') return 3;
    if (phase === 'starting_game') return 2;
    if (phase === 'starting' || phase === 'validating_installation') return 1;
    return 0;
  }

  function sixmOfficial(s) {
    return !!(s && (s.official === true || s.id === 'sixm-official-online'));
  }
  function sixmIsFav(id) {
    const list = (sixmState && Array.isArray(sixmState.favourites)) ? sixmState.favourites : [];
    return list.indexOf(String(id)) >= 0;
  }
  function sixmLauncherFav(id) {
    const list = (sixmState && Array.isArray(sixmState.launcher_favourites)) ? sixmState.launcher_favourites : [];
    return list.indexOf(String(id)) >= 0;
  }
  function sixmFindServer(id) {
    const list = (sixmState && Array.isArray(sixmState.servers)) ? sixmState.servers : [];
    for (let i = 0; i < list.length; i++) {
      if (list[i] && String(list[i].id) === String(id)) return list[i];
    }
    return null;
  }
  function sixmUnique(servers, key) {
    const seen = {};
    const out = [];
    (servers || []).forEach(s => {
      const v = s && typeof s[key] === 'string' ? s[key].trim() : '';
      if (v && !Object.prototype.hasOwnProperty.call(seen, v)) { seen[v] = 1; out.push(v); }
    });
    out.sort((a, b) => a.localeCompare(b, LANG === 'en' ? 'en' : 'es', { sensitivity: 'base' }));
    return out;
  }
  function sixmFillSelect(sel, values) {
    const el = $(sel);
    if (!el) return;
    const cur = el.value;
    const sig = values.join('\u0001');
    if (el.__sixmSig !== sig) {
      el.__sixmSig = sig;
      const first = el.options[0];
      const firstLabel = first ? first.textContent : '';
      el.innerHTML = '<option value="">' + escapeHtml(firstLabel) + '</option>' +
        values.map(v => '<option value="' + escapeHtml(v) + '">' + escapeHtml(v) + '</option>').join('');
    }
    const keep = (cur && values.indexOf(cur) >= 0) ? cur : (values.indexOf(el.value) >= 0 ? el.value : '');
    if (keep !== el.value) el.value = keep;
  }
  function sixmClock(epoch) {
    const n = numOrNull(epoch);
    if (!n) return '';
    try {
      return new Date(n * 1000).toLocaleTimeString(LANG === 'en' ? 'en-GB' : 'es-ES', { hour: '2-digit', minute: '2-digit' });
    } catch (_) { return ''; }
  }
  function sixmApply(r) {
    if (r && r.state && r.state.ok) {
      sixmState = r.state;
      renderSixm();
      const j = r.state.join || {};
      if (j.active || sixmConnecting) sixmSchedulePoll(1100);
      return true;
    }
    return false;
  }
  async function loadSixm(force) {
    if (sixmBusy) { sixmQueued = true; return sixmState; }
    sixmBusy = true;
    try {
      const r = await api('/api/sixm/state');
      if (r && r.ok) {
        sixmState = r;
        renderSixm();
        const j = r.join || {};
        if (r.refreshing || (r.login && r.login.pending) || j.active || sixmConnecting) {
          sixmSchedulePoll(1100);
        }
      } else if (!sixmState) {
        sixmState = {
          ok: true, installed: false, install: {}, servers: [], favourites: [], launcher_favourites: [],
          last_server: '', account: { signed_in: false }, login: { pending: false, result: '', error: '' },
          join: { id: '', active: false, phase: '', message: '', error: '', server_id: '', server_name: '', host: '', port: 0, game_pid: 0 },
          servers_updated: 0, refreshing: false,
          servers_error: t((r && (r.message || r.error)) || 'No se pudo cargar SixM.'),
        };
        renderSixm();
      }
    } finally {
      sixmBusy = false;
    }
    if (sixmQueued) { sixmQueued = false; return loadSixm(false); }
    return sixmState;
  }
  async function sixmRefresh(silent) {
    if (sixmRefreshBusy) return;
    sixmRefreshBusy = true;
    if (sixmState) { sixmState.refreshing = true; renderSixm(); }
    const r = await api('/api/sixm/refresh', 'POST', {});
    sixmRefreshBusy = false;
    const applied = sixmApply(r);
    if (!applied) {
      if (sixmState) { sixmState.refreshing = false; renderSixm(); }
      if (!silent) toast(t((r && (r.message || r.error)) || 'No se pudo actualizar el directorio de SixM.'), 'bad');
      return;
    }
    if (r.ok) {
      if (!silent) { sfx('click'); toast(t('Directorio de SixM actualizado.'), 'good'); }
    } else if (!silent) {
      toast(t((r && (r.message || r.error)) || 'No se pudo actualizar el directorio de SixM.'), 'bad');
    }
  }
  async function sixmToggleFav(id, next) {
    if (!id) return;
    const r = await api('/api/sixm/favourite', 'POST', { id: String(id), favourite: !!next });
    if (sixmApply(r)) sfx(next ? 'click' : 'toggleOff');
    else toast(t((r && (r.message || r.error)) || 'No se pudo guardar el favorito.'), 'bad');
  }
  async function sixmAccountAction(action) {
    if (sixmAccountBusy) return;
    sixmAccountBusy = true;
    try {
      let r = null;
      if (action === 'login') {
        r = await api('/api/sixm/login/start', 'POST', {});
        if (r && r.ok) {
          sixmApply(r);
          toast(t('Se abrió el navegador para iniciar sesión en SixM.'), '');
          sfx('click');
        } else {
          const msg = t((r && (r.message || r.error)) || 'No se pudo iniciar sesión en SixM.');
          toast(msg, 'bad');
          sixmApply(r);
        }
      } else if (action === 'cancel') {
        r = await api('/api/sixm/login/cancel', 'POST', {});
        sixmApply(r);
        toast(t('Inicio de sesión cancelado.'), '');
      } else if (action === 'clear') {
        r = await api('/api/sixm/login/clear', 'POST', {});
        sixmApply(r);
      } else if (action === 'logout') {
        r = await api('/api/sixm/logout', 'POST', {});
        if (sixmApply(r)) { toast(t('Sesión de SixM cerrada.'), 'good'); sfx('toggleOff'); }
        else toast(t((r && (r.message || r.error)) || 'No se pudo cerrar la sesión de SixM.'), 'bad');
      }
    } finally {
      sixmAccountBusy = false;
    }
  }
  async function sixmConnect(id) {
    if (sixmConnecting) return;
    const s = sixmFindServer(id);
    if (!s) { toast(t('Ese servidor ya no está en la lista. Actualiza.'), 'bad'); return; }
    if (!sixmState || !sixmState.installed) {
      sixmConnectMsg = t('Instala SixM Launcher desde sixm.win para conectarte.');
      sixmConnectKind = 'bad';
      renderSixm();
      toast(sixmConnectMsg, 'bad');
      return;
    }
    if (!s.direct_ready) {
      sixmConnectMsg = t('Este servidor aún no tiene dirección, puerto y clave TLS para conectarse.');
      sixmConnectKind = 'bad';
      renderSixm();
      toast(sixmConnectMsg, 'bad');
      return;
    }
    if (sixmJoinActive()) {
      const msg = t('Ya hay una conexión de SixM en curso. Espera o cancela la actual.');
      toast(msg, 'bad');
      return;
    }
    sixmConnecting = true;
    sixmConnectMsg = '';
    sixmConnectKind = '';
    renderSixm();
    try {
      const r = await api('/api/sixm/connect', 'POST', { id: String(id) });
      if (r && r.state) sixmState = r.state;
      if (r && r.ok) {
        sixmJoinDismissed = '';
        sixmConnectMsg = t((r && r.message) || 'Iniciando conexión directa con SixM…');
        sixmConnectKind = 'good';
        toast(sixmConnectMsg, 'good');
        sfx('click');
      } else {
        sixmConnectMsg = t((r && (r.message || r.error)) || 'No se pudo conectar con SixM.');
        sixmConnectKind = 'bad';
        toast(sixmConnectMsg, 'bad');
      }
    } finally {
      sixmConnecting = false;
      renderSixm();
      if (sixmJoinActive()) sixmSchedulePoll(900);
    }
  }
  async function sixmConnectDirect() {
    if (sixmConnecting) return;
    const d = sixmManualData();
    if (d.error) { setStatusText('#sixmDirectStatus', t(d.error), 'bad'); return; }
    if (!sixmState || !sixmState.installed) {
      const msg = t('Instala SixM Launcher desde sixm.win para conectarte.');
      setStatusText('#sixmDirectStatus', msg, 'bad');
      toast(msg, 'bad');
      return;
    }
    if (sixmJoinActive()) {
      const msg = t('Ya hay una conexión de SixM en curso. Espera o cancela la actual.');
      setStatusText('#sixmDirectStatus', msg, 'bad');
      toast(msg, 'bad');
      return;
    }
    sixmConnecting = true;
    sixmConnectMsg = '';
    sixmConnectKind = '';
    setStatusText('#sixmDirectStatus', t('Iniciando conexión directa con SixM…'), '');
    renderSixm();
    try {
      const r = await api('/api/sixm/connect', 'POST', { host: d.host, port: d.port, tls_pin: d.pin, name: d.host + ':' + d.port });
      if (r && r.state) sixmState = r.state;
      if (r && r.ok) {
        sixmJoinDismissed = '';
        sixmConnectMsg = t((r && r.message) || 'Iniciando conexión directa con SixM…');
        sixmConnectKind = 'good';
        setStatusText('#sixmDirectStatus', sixmConnectMsg, 'good');
        toast(sixmConnectMsg, 'good');
        sfx('click');
      } else {
        const msg = t((r && (r.message || r.error)) || 'No se pudo conectar con SixM.');
        sixmConnectMsg = msg;
        sixmConnectKind = 'bad';
        setStatusText('#sixmDirectStatus', msg, 'bad');
        toast(msg, 'bad');
      }
    } finally {
      sixmConnecting = false;
      renderSixm();
      if (sixmJoinActive()) sixmSchedulePoll(900);
    }
  }
  async function sixmJoinCancel() {
    const r = await api('/api/sixm/join/cancel', 'POST', {});
    if (r && r.state) sixmState = r.state;
    if (r && r.ok) {
      sixmConnectMsg = t((r && r.message) || 'Cancelando conexión con SixM…');
      sixmConnectKind = '';
      toast(sixmConnectMsg, '');
      sfx('toggleOff');
    } else {
      const msg = t((r && (r.message || r.error)) || 'No se pudo cancelar la conexión de SixM.');
      sixmConnectMsg = msg;
      sixmConnectKind = 'bad';
      toast(msg, 'bad');
    }
    renderSixm();
    sixmSchedulePoll(700);
  }
  function sixmJoinDismiss() {
    const j = sixmJoin();
    if (j && j.active) return;
    sixmJoinDismissed = String((j && j.id) || 'dismissed');
    renderSixmJoin();
  }
  function sixmJoinRetry() {
    const j = sixmJoin();
    if (!j || j.active) return;
    if (j.server_id && j.server_id !== 'manual') { sixmConnect(j.server_id); return; }
    if (j.server_id === 'manual') sixmConnectDirect();
  }
  function sixmFillDirect(s, quiet) {
    if (!s) return;
    const h = $('#sixmDirectHost'), p = $('#sixmDirectPort'), pin = $('#sixmDirectPin');
    if (h) h.value = s.host || '';
    if (p) p.value = s.port ? String(s.port) : '';
    if (pin) pin.value = s.tls_pin || '';
    const card = $('.sixm-direct');
    if (card && !quiet && card.scrollIntoView) { try { card.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (_) { /* noop */ } }
    if (!quiet) setStatusText('#sixmDirectStatus', t('Datos del servidor cargados. Revísalos y pulsa «Conectar directo».'), '');
  }
  async function sixmCopyRaw(text, okMsg) {
    if (!text) return;
    const ok = await copyText(text, true);
    if (ok) { toast(okMsg || t('Copiado.'), 'good'); sfx('click'); }
    else toast(t('No se pudo copiar. Selecciona el texto y cópialo a mano.'), 'bad');
  }
  async function sixmCopyRow(s) {
    if (!s) return;
    if (!s.direct_ready) { toast(t('Este servidor no tiene dirección, puerto y clave TLS publicados.'), 'bad'); return; }
    sixmFillDirect(s, true);
    await sixmCopyRaw(String(s.host || '') + ':' + String(s.port || '') + '\n' + String(s.tls_pin || ''),
      t('Copiado: dirección, puerto y clave TLS.'));
    setStatusText('#sixmDirectStatus', t('Datos copiados al portapapeles.'), 'good');
  }
  function sixmManualData() {
    const hostEl = $('#sixmDirectHost'), portEl = $('#sixmDirectPort'), pinEl = $('#sixmDirectPin');
    const host = String((hostEl && hostEl.value) || '').trim();
    const portTxt = String((portEl && portEl.value) || '').trim();
    const port = /^\d{1,5}$/.test(portTxt) ? parseInt(portTxt, 10) : 0;
    const pin = String((pinEl && pinEl.value) || '').trim();
    if (!host || !/^[A-Za-z0-9.\-:\[\]]{1,253}$/.test(host)) return { error: 'Escribe una dirección válida (sin espacios).' };
    if (!(port >= 1 && port <= 65535)) return { error: 'Escribe un puerto entre 1 y 65535.' };
    if (!/^sha256\/[A-Za-z0-9+\/=]{40,64}$/.test(pin)) return { error: 'La clave TLS debe empezar por «sha256/».' };
    return { host: host, port: port, pin: pin, text: host + ':' + port + (pin ? '\n' + pin : '') };
  }
  async function sixmCopyManual() {
    const d = sixmManualData();
    if (d.error) { setStatusText('#sixmDirectStatus', t(d.error), 'bad'); return; }
    await sixmCopyRaw(d.text, t('Copiado: dirección, puerto y clave TLS.'));
    setStatusText('#sixmDirectStatus', t('Datos copiados al portapapeles.'), 'good');
  }
  async function sixmOpenLauncher() {
    const r = await api('/api/sixm/open_launcher', 'POST', {});
    if (r && r.state) sixmState = r.state;
    if (r && r.ok) {
      setStatusText('#sixmDirectStatus', t('Se abrió el launcher de SixM.'), 'good');
      toast(t('Se abrió el launcher de SixM.'), 'good');
      sfx('click');
    } else {
      const msg = t((r && (r.message || r.error)) || 'No se pudo abrir el launcher de SixM.');
      setStatusText('#sixmDirectStatus', msg, 'bad');
      toast(msg, 'bad');
    }
    renderSixm();
  }
  function renderSixmInstall() {
    const box = $('#sixmInstallBadges');
    const note = $('#sixmInstallNote');
    const st = sixmState;
    if (!st) return;
    const inst = st.install || {};
    const badges = [];
    if (st.installed) {
      badges.push('<span class="sixm-badge good"><i></i><span>' + escapeHtml(t('Launcher SixM')) + '</span>' + (inst.version ? ' <b>' + escapeHtml(String(inst.version)) + '</b>' : '') + '</span>');
      badges.push('<span class="sixm-badge ' + (inst.protocol ? 'good' : 'warn') + '"><i></i>' + escapeHtml(inst.protocol ? t('Enlace directo sixm:// listo') : t('Enlace sixm:// no registrado')) + '</span>');
    } else {
      badges.push('<span class="sixm-badge warn"><i></i>' + escapeHtml(t('SixM Launcher no detectado')) + '</span>');
    }
    const count = Array.isArray(st.servers) ? st.servers.length : 0;
    badges.push('<span class="sixm-badge"><i></i>' + escapeHtml(t('Servidores')) + ': ' + count + '</span>');
    setHTMLIfChanged(box, badges.join(''));
    if (note) {
      if (st.installed) {
        note.classList.add('hidden');
        note.innerHTML = '';
        note.__html = '';
      } else {
        note.classList.remove('hidden');
        setHTMLIfChanged(note, escapeHtml(t('No se detectó SixM Launcher en este PC. Instálalo desde')) +
          ' <a href="https://sixm.win/" target="_blank" rel="noopener noreferrer">sixm.win</a> ' +
          escapeHtml(t('para conectarte; el directorio se puede ver igualmente.')));
      }
    }
    const statusEl = $('#sixmStatus');
    if (statusEl) {
      if (sixmConnectMsg) {
        statusEl.textContent = sixmConnectMsg;
        statusEl.className = 'online-status ' + (sixmConnectKind || '');
      } else {
        statusEl.textContent = '';
        statusEl.className = 'online-status hidden';
      }
    }
  }
  function renderSixmAccount() {
    const host = $('#sixmAccountCard');
    if (!host || !sixmState) return;
    const st = sixmState;
    const acc = st.account || { signed_in: false };
    const login = st.login || {};
    let html = '';
    if (login.pending) {
      html = '<div class="sixm-waiting"><i></i><div><strong>' + escapeHtml(t('Esperando autorización en el navegador…')) + '</strong>' +
        '<p class="sixm-card-sub">' + escapeHtml(t('Inicia sesión en sixm.win y autoriza el acceso al launcher. Bease recibe la respuesta en tu PC.')) + '</p></div></div>' +
        '<div class="sixm-account-actions"><button class="btn btn-ghost btn-mini" type="button" data-sixm-account="cancel" data-sfx="click">' + escapeHtml(t('Cancelar')) + '</button></div>';
    } else if (acc.signed_in && acc.user) {
      const u = acc.user;
      const name = String(u.display_name || 'Cuenta SixM');
      const avatar = /^https?:\/\//i.test(String(u.avatar || '')) ? String(u.avatar) : '';
      html = '<div class="online-profile">' + avatarHtml(avatar, name, 'online-avatar') +
        '<div class="online-profile-main"><strong>' + escapeHtml(name) + '</strong>' +
        (u.player_id ? '<span>' + escapeHtml(t('ID de jugador')) + ': ' + escapeHtml(String(u.player_id)) + '</span>' : '<span>' + escapeHtml(t('Cuenta SixM')) + '</span>') +
        '</div><div class="online-chips"><span class="otag good">' + escapeHtml(t('Sesión iniciada')) + '</span></div>' +
        '<button class="btn btn-ghost btn-mini" type="button" data-sixm-account="logout" data-sfx="click">' + escapeHtml(t('Cerrar sesión')) + '</button></div>';
    } else {
      if (login.error) html += '<div class="sixm-login-error">' + escapeHtml(String(login.error)) + '</div>';
      html += '<div class="online-profile"><span class="sixm-mark" aria-hidden="true">VI</span>' +
        '<div class="online-profile-main"><strong>' + escapeHtml(t('Tu cuenta de SixM')) + '</strong>' +
        '<span>' + escapeHtml(t('Inicia sesión con el navegador para conectar tu perfil y entrar como tú en los servidores.')) + '</span></div>' +
        '<div class="sixm-account-actions"><button class="btn btn-primary btn-mini" type="button" data-sixm-account="login" data-sfx="click">' + escapeHtml(t('Iniciar sesión con SixM')) + '</button>' +
        (login.error ? '<button class="btn btn-ghost btn-mini" type="button" data-sixm-account="clear" data-sfx="click">' + escapeHtml(t('Cerrar aviso')) + '</button>' : '') +
        '</div></div>';
    }
    setHTMLIfChanged(host, html, () => wireAvatarFallbacks(host));
  }
  function renderSixmJoin() {
    const host = $('#sixmJoinCard');
    if (!host) return;
    const j = sixmJoin();
    const id = String((j && j.id) || '');
    if (!j || (!j.active && !j.phase) || (!j.active && id && id === sixmJoinDismissed)) {
      host.classList.add('hidden');
      host.innerHTML = '';
      host.__html = '';
      return;
    }
    host.classList.remove('hidden');
    const phase = String(j.phase || '');
    const active = !!j.active;
    const failed = phase === 'failed';
    const done = phase === 'connected';
    const ended = phase === 'disconnected' || phase === 'ended';
    const step = sixmJoinStep(j);
    const pct = (failed || ended) ? 100 : (step > 0 ? Math.min(100, Math.round(step * 100 / 6)) : 8);
    const spinnerCls = failed ? ' failed' : ((done || ended) ? ' done' : '');
    const progressCls = failed ? ' failed' : (done ? ' done' : '');
    const title = String(j.server_name || t('Servidor SixM'));
    const rawMsg = failed ? (j.error || j.message || '') : (j.message || (active ? 'Iniciando conexión directa con SixM…' : ''));
    const msg = t(String(rawMsg));
    const addr = (j.host ? String(j.host) : '') + (j.port ? ':' + String(j.port) : '');
    let actions = '';
    if (active) {
      const label = phase === 'connected' ? t('Desconectar') : t('Cancelar conexión');
      actions += '<button class="btn btn-ghost btn-mini" type="button" data-sixm-join-cancel data-sfx="click">' + escapeHtml(label) + '</button>';
      actions += '<span class="sixm-join-hint">' + escapeHtml(t('Puedes seguir usando Bease; la conexión continúa en segundo plano.')) + '</span>';
    } else {
      if (failed && (j.server_id || j.host)) actions += '<button class="btn btn-primary btn-mini" type="button" data-sixm-join-retry data-sfx="click">' + escapeHtml(t('Reintentar')) + '</button>';
      actions += '<button class="btn btn-ghost btn-mini" type="button" data-sixm-join-dismiss data-sfx="click">' + escapeHtml(t('Cerrar')) + '</button>';
    }
    const html = '<div class="sixm-join-head"><span class="sixm-join-spinner' + spinnerCls + '" aria-hidden="true"></span>' +
      '<div class="sixm-join-body"><strong>' + escapeHtml(t('Conexión directa') + ' · ' + title) + '</strong>' +
      '<p>' + escapeHtml(msg) + '</p>' +
      (addr ? '<span class="sixm-join-meta">' + escapeHtml(addr) + (j.game_pid ? ' · PID ' + escapeHtml(String(j.game_pid)) : '') + '</span>' : '') +
      '</div></div>' +
      '<div class="sixm-join-progress' + progressCls + '" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div>' +
      (actions ? '<div class="sixm-join-actions">' + actions + '</div>' : '');
    setHTMLIfChanged(host, html);
  }
  function renderSixmLast() {
    const host = $('#sixmLastCard');
    if (!host || !sixmState) return;
    const st = sixmState;
    const lastId = String(st.last_server || '');
    const last = lastId ? sixmFindServer(lastId) : null;
    const j = st.join || {};
    const busyJoin = !!(j.active || sixmConnecting);
    let html = '';
    if (last) {
      const isThis = !!(j.active && String(j.server_id || '') === String(last.id));
      const label = isThis ? t('Conectando…') : t('Reconectar');
      html = '<div class="sixm-last-head"><span class="sixm-card-title">' + escapeHtml(t('Último servidor')) + '</span>' +
        '<button class="btn btn-primary btn-mini" type="button" data-sixm-join="' + escapeHtml(String(last.id)) + '"' + (busyJoin ? ' disabled' : '') + ' data-sfx="click">' + escapeHtml(label) + '</button></div>' +
        '<strong>' + escapeHtml(String(last.name || 'Servidor SixM')) + '</strong>' +
        '<p class="sixm-card-sub">' + escapeHtml(sixmOfficial(last) ? t('Servidor oficial de SixM') : String(last.address || '')) + '</p>';
    } else {
      html = '<span class="sixm-card-title">' + escapeHtml(t('Último servidor')) + '</span>' +
        '<p class="sixm-card-sub">' + escapeHtml(lastId ? t('Ese servidor ya no aparece en el directorio de SixM.') : t('Todavía no has abierto ningún servidor desde Bease.')) + '</p>';
    }
    setHTMLIfChanged(host, html);
  }
  function sixmRowHtml(s) {
    const id = String(s.id || '');
    const official = sixmOfficial(s);
    const fav = sixmIsFav(id);
    const players = numOrNull(s.players) || 0;
    const cap = numOrNull(s.capacity) || 0;
    const pct = cap > 0 ? Math.max(0, Math.min(100, Math.round(100 * players / cap))) : 0;
    const full = !!(cap > 0 && players >= cap);
    const tags = [];
    if (official) tags.push('<span class="otag gold">' + escapeHtml(t('Oficial')) + '</span>');
    if (sixmLauncherFav(id)) tags.push('<span class="otag">' + escapeHtml(t('Favorito en SixM')) + '</span>');
    if (s.gamemode) tags.push('<span class="otag">' + escapeHtml(String(s.gamemode)) + '</span>');
    if (s.language) tags.push('<span class="otag">' + escapeHtml(String(s.language)) + '</span>');
    if (s.region) tags.push('<span class="otag">' + escapeHtml(String(s.region)) + '</span>');
    (Array.isArray(s.tags) ? s.tags : []).slice(0, 4).forEach(x => { if (x) tags.push('<span class="otag">' + escapeHtml(String(x)) + '</span>'); });
    if (full) tags.push('<span class="otag bad">' + escapeHtml(t('Lleno')) + '</span>');
    const meta = [];
    if (s.address) meta.push(escapeHtml(t('Dirección')) + ' <b>' + escapeHtml(String(s.address)) + '</b>');
    if (s.version) meta.push(escapeHtml(t('Versión')) + ' <b>' + escapeHtml(String(s.version)) + '</b>');
    const seen = sixmClock(s.last_seen);
    if (seen) meta.push(escapeHtml(t('Visto')) + ' <b>' + escapeHtml(seen) + '</b>');
    const j = (sixmState && sixmState.join) || {};
    const busyJoin = !!(j.active || sixmConnecting);
    const isThis = !!(j.active && String(j.server_id || '') === id);
    const primaryLabel = isThis ? t('Conectando…') : t('Conectar');
    const joinTitle = official ? t('Conecta y juega en el servidor oficial de SixM') : t('Conecta directamente a este servidor de SixM');
    let actions = '<button type="button" class="sixm-star' + (fav ? ' on' : '') + '" data-sixm-fav="' + escapeHtml(id) + '" aria-pressed="' + (fav ? 'true' : 'false') + '" title="' + escapeHtml(fav ? t('Quitar de favoritos') : t('Añadir a favoritos')) + '" data-sfx="click">' + (fav ? '★' : '☆') + '</button>';
    actions += '<button type="button" class="btn btn-primary btn-mini" data-sixm-join="' + escapeHtml(id) + '" title="' + escapeHtml(joinTitle) + '"' + (busyJoin ? ' disabled' : '') + ' data-sfx="click">' + escapeHtml(primaryLabel) + '</button>';
    if (s.direct_ready) actions += '<button type="button" class="btn btn-ghost btn-mini" data-sixm-copy="' + escapeHtml(id) + '" data-sfx="click">' + escapeHtml(t('Copiar')) + '</button>';
    actions += '<button type="button" class="btn btn-ghost btn-mini" data-sixm-fill="' + escapeHtml(id) + '" data-sfx="click">' + escapeHtml(t('Datos')) + '</button>';
    return '<div class="online-row sixm-row" data-sixm-row="' + escapeHtml(id) + '">' +
      avatarHtml(s.icon || '', s.name || 'SixM', 'online-row-ico server sixm-ico') +
      '<div class="online-row-main"><div class="online-row-title"><strong>' + escapeHtml(String(s.name || 'Servidor SixM')) + '</strong></div>' +
      (s.description ? '<div class="online-row-sub">' + escapeHtml(String(s.description)) + '</div>' : '') +
      '<div class="online-tags">' + tags.join('') + '</div>' +
      (meta.length ? '<div class="online-meta">' + meta.map(m => '<span>' + m + '</span>').join('') + '</div>' : '') +
      '</div>' +
      '<div class="online-row-side sixm-row-side">' +
      '<span class="online-players">' + escapeHtml(t('Jugadores') + ': ' + players + (cap > 0 ? '/' + cap : '')) + '</span>' +
      '<div class="online-mini-bar' + (full ? ' full' : '') + '"><i style="width:' + pct + '%"></i></div>' +
      '<div class="sixm-row-actions">' + actions + '</div>' +
      '</div></div>';
  }
  function sixmFilteredServers() {
    const st = sixmState;
    let list = (st && Array.isArray(st.servers)) ? st.servers.slice() : [];
    if (sixmFavOnly) list = list.filter(s => sixmIsFav(s.id));
    if (sixmFilterMode) list = list.filter(s => String(s.gamemode || '') === sixmFilterMode);
    if (sixmFilterRegion) list = list.filter(s => String(s.region || '') === sixmFilterRegion);
    if (sixmFilterLang) list = list.filter(s => String(s.language || '') === sixmFilterLang);
    const q = sixmSearch.trim().toLowerCase();
    if (q) {
      list = list.filter(s => {
        const hay = [s.name, s.description, s.region, s.language, s.gamemode, s.address, s.version, s.id].concat(Array.isArray(s.tags) ? s.tags : []).join(' ').toLowerCase();
        return q.split(/\s+/).every(part => hay.indexOf(part) >= 0);
      });
    }
    return list;
  }
  function renderSixmList() {
    const host = $('#sixmServersList');
    const meta = $('#sixmServersMeta');
    const errEl = $('#sixmServersError');
    const btn = $('#btnSixmRefresh');
    if (!host) return;
    const st = sixmState;
    if (!st) {
      if (meta) meta.textContent = t('Cargando…');
      if (errEl) { errEl.classList.add('hidden'); errEl.innerHTML = ''; errEl.__html = ''; }
      setHTMLIfChanged(host, '<div class="online-empty">' + escapeHtml(t('Cargando servidores de SixM…')) + '</div>');
      return;
    }
    const servers = Array.isArray(st.servers) ? st.servers : [];
    const busy = !!(st.refreshing || sixmRefreshBusy);
    if (btn) { btn.disabled = busy; btn.classList.toggle('refreshing', busy); }
    if (meta) {
      if (busy) meta.textContent = t('Actualizando directorio de SixM…');
      else {
        const upd = numOrNull(st.servers_updated);
        let when = '';
        if (upd) { try { when = new Date(upd * 1000).toLocaleTimeString(LANG === 'en' ? 'en-GB' : 'es-ES', { hour: '2-digit', minute: '2-digit' }); } catch (_) { when = ''; } }
        meta.textContent = String(servers.length) + ' ' + t(servers.length === 1 ? 'servidor' : 'servidores') + (when ? (' · ' + t('actualizado') + ' ' + when) : '');
      }
    }
    const err = st.servers_error || '';
    if (errEl) {
      if (err && !busy) {
        errEl.classList.remove('hidden');
        errEl.className = 'online-status bad';
        setHTMLIfChanged(errEl, escapeHtml(String(err)) + ' <button class="btn btn-ghost btn-mini" type="button" data-sixm-retry data-sfx="click">' + escapeHtml(t('Reintentar')) + '</button>');
      } else {
        errEl.classList.add('hidden');
        errEl.innerHTML = '';
        errEl.__html = '';
      }
    }
    const filtered = sixmFilteredServers();
    let html = '';
    if (busy && !servers.length && !err) html = '<div class="online-empty">' + escapeHtml(t('Actualizando directorio de SixM…')) + '</div>';
    else if (!servers.length) html = '<div class="online-empty">' + escapeHtml(err ? t('No se pudo cargar el directorio de SixM. Pulsa «Reintentar».') : t('No hay servidores de SixM disponibles ahora mismo. Actualiza la lista.')) + '</div>';
    else if (!filtered.length) {
      const anyFilter = sixmSearch.trim() || sixmFavOnly || sixmFilterMode || sixmFilterRegion || sixmFilterLang;
      html = '<div class="online-empty">' + escapeHtml(anyFilter ? t('Ningún servidor de SixM coincide con los filtros.') : t('No hay servidores de SixM disponibles ahora mismo.')) + '</div>';
    } else html = filtered.map(sixmRowHtml).join('');
    setHTMLIfChanged(host, html, () => wireAvatarFallbacks(host));
  }
  function renderSixm() {
    if (!sixmState) return;
    renderSixmInstall();
    renderSixmJoin();
    renderSixmAccount();
    renderSixmLast();
    const servers = Array.isArray(sixmState.servers) ? sixmState.servers : [];
    sixmFillSelect('#sixmFilterMode', sixmUnique(servers, 'gamemode'));
    sixmFillSelect('#sixmFilterRegion', sixmUnique(servers, 'region'));
    sixmFillSelect('#sixmFilterLang', sixmUnique(servers, 'language'));
    const elMode = $('#sixmFilterMode'), elRegion = $('#sixmFilterRegion'), elLang = $('#sixmFilterLang');
    sixmFilterMode = elMode ? elMode.value : '';
    sixmFilterRegion = elRegion ? elRegion.value : '';
    sixmFilterLang = elLang ? elLang.value : '';
    const favSwitch = $('#sixmFavOnly');
    if (favSwitch) favSwitch.checked = sixmFavOnly;
    renderSixmList();
  }
  function setOnlineSubMode(mode) {
    onlineSubMode = mode === 'sixm' || mode === 'americasm' ? mode : 'menyoo';
    const isSixm = onlineSubMode === 'sixm';
    const isAm = onlineSubMode === 'americasm';
    $('#onlineSubAmericasm')?.classList.toggle('hidden', !isAm);
    const subMenyoo = $('#onlineSubMenyoo'), subSixm = $('#onlineSubSixm');
    if (subMenyoo) subMenyoo.classList.toggle('hidden', isSixm || isAm);
    if (subSixm) subSixm.classList.toggle('hidden', !isSixm);
    $$('.online-subtab').forEach(b => {
      const on = (b.dataset.onlineMode === onlineSubMode);
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    const relays = $('#onlineRelays'), refresh = $('#btnOnlineRefresh');
    if (relays) relays.classList.toggle('hidden', isSixm || isAm);
    if (refresh) refresh.classList.toggle('hidden', isSixm || isAm);
    if (isSixm) {
      loadSixm(true).then(st => {
        if (!st) return;
        if (sixmJoinActive()) sixmSchedulePoll(1000);
        if (!(Array.isArray(st.servers) && st.servers.length) && !st.refreshing && !st.servers_error) sixmRefresh(true);
      });
    } else {
      clearTimeout(sixmPollTimer);
    }
    if (activeTab === 'online') recordView();
  }
  function initSixmEvents() {
    $$('.online-subtab').forEach(btn => btn.addEventListener('click', () => {
      setOnlineSubMode(btn.dataset.onlineMode || 'menyoo');
      sfx('click');
    }));
    const search = $('#sixmServerSearch');
    if (search) search.addEventListener('input', () => { sixmSearch = search.value || ''; renderSixmList(); });
    [['#sixmFilterMode', 'mode'], ['#sixmFilterRegion', 'region'], ['#sixmFilterLang', 'lang']].forEach(([sel, key]) => {
      const el = $(sel);
      if (el) el.addEventListener('change', () => {
        if (key === 'mode') sixmFilterMode = el.value || '';
        else if (key === 'region') sixmFilterRegion = el.value || '';
        else sixmFilterLang = el.value || '';
        renderSixmList();
      });
    });
    const favSwitch = $('#sixmFavOnly');
    if (favSwitch) favSwitch.addEventListener('change', () => { sixmFavOnly = !!favSwitch.checked; renderSixmList(); });
    const rbtn = $('#btnSixmRefresh');
    if (rbtn) rbtn.addEventListener('click', () => sixmRefresh(false));
    const root = $('#onlineSubSixm');
    if (root) {
      root.addEventListener('click', (ev) => {
        const el = ev.target instanceof Element ? ev.target : null;
        if (!el) return;
        const join = el.closest('[data-sixm-join]');
        if (join && !join.disabled) { sixmConnect(join.dataset.sixmJoin); return; }
        const fav = el.closest('[data-sixm-fav]');
        if (fav) { sixmToggleFav(fav.dataset.sixmFav, !sixmIsFav(fav.dataset.sixmFav)); return; }
        const fill = el.closest('[data-sixm-fill]');
        if (fill) { const s = sixmFindServer(fill.dataset.sixmFill); if (s) sixmFillDirect(s, false); return; }
        const copy = el.closest('[data-sixm-copy]');
        if (copy) { const s = sixmFindServer(copy.dataset.sixmCopy); if (s) sixmCopyRow(s); return; }
        const acc = el.closest('[data-sixm-account]');
        if (acc) { sixmAccountAction(acc.dataset.sixmAccount); return; }
        if (el.closest('[data-sixm-retry]')) { sixmRefresh(false); return; }
        if (el.closest('#btnSixmConnectDirect')) { sixmConnectDirect(); return; }
        if (el.closest('[data-sixm-join-cancel]')) { sixmJoinCancel(); return; }
        if (el.closest('[data-sixm-join-dismiss]')) { sixmJoinDismiss(); return; }
        if (el.closest('[data-sixm-join-retry]')) { sixmJoinRetry(); return; }
        if (el.closest('#btnSixmDirectCopy')) { sixmCopyManual(); return; }
        if (el.closest('#btnSixmOpenLauncher')) { sixmOpenLauncher(); return; }
      });
    }
    ['#sixmDirectHost', '#sixmDirectPort', '#sixmDirectPin'].forEach(sel => {
      const inp = $(sel);
      if (inp) inp.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); sixmConnectDirect(); } });
    });
    loadSixm(false);
  }

  // ---------- render Amigos ----------
  function avatarHtml2(url, name, cls) {
    return avatarHtml(url, name, cls || 'online-avatar');
  }
  const SOCIAL_SDK_URL = 'https://discord.com/developers/applications/select/social-sdk/getting-started';
  function isDiscordScopeError(err) {
    const code = String(err == null ? '' : err).trim();
    return code === 'relationships_scope_required' || code === 'oauth_invalid_scope';
  }
  function discordAuthErrorText(err) {
    const code = String(err == null ? '' : err).trim();
    if (code === 'oauth_invalid_scope' || code === 'invalid_scope') {
      return 'Discord rechazó el permiso de amigos; reintenta el login: se pedirá solo tu nombre y avatar.';
    }
    return code;
  }
  function friendsScopeNoticeHtml() {
    return 'Discord exige aprobación del Social SDK para leer tu lista de amigos. Mientras tanto, invita con el código de tu sala o comparte tu sala pública. ' +
      '<a class="online-link" href="' + SOCIAL_SDK_URL + '" target="_blank" rel="noopener noreferrer">Solicitar acceso al Social SDK</a>';
  }
  function friendsAuthHtml() {
    const d = onlineDiscord();
    if (!d) return '<div class="online-empty">Cargando Discord…</div>';
    const status = friendsAuthMsg ? '<span class="online-status ' + (friendsAuthKind || '') + '" id="friendsAuthStatus">' + escapeHtml(friendsAuthMsg) + '</span>' : '<span class="online-status hidden" id="friendsAuthStatus"></span>';
    if (d.logged_in && d.user) {
      const u = d.user;
      const name = u.display_name || u.username || 'Usuario de Discord';
      const modeTxt = d.mode === 'rpc' ? 'Discord RPC' : (d.mode === 'oauth' ? 'OAuth2' : 'Discord');
      return '<div class="online-profile">' +
        avatarHtml2(u.avatar_url, name, 'online-avatar') +
        '<div class="online-profile-main"><strong>' + escapeHtml(name) + '</strong><span>@' + escapeHtml(u.username || 'discord') + '</span></div>' +
        '<div class="online-chips"><span class="otag good">Conectado con Discord</span><span class="otag">' + escapeHtml(modeTxt) + '</span></div>' +
        '<button class="btn btn-ghost btn-mini" type="button" data-online-action="logout" data-sfx="click">Cerrar sesión</button></div>' +
        status;
    }
    if (d.login_pending) {
      return '<div class="online-card-head"><span class="online-card-ico discord">' + DISCORD_ICON_SVG + '</span>' +
        '<div><strong>Esperando autorización en el navegador…</strong><small>Se abrió la página de Discord. Autoriza a Bease y esta tarjeta se actualizará sola en unos segundos.</small></div></div>' +
        '<div class="online-card-foot"><span class="online-status"><span class="spin" aria-hidden="true"></span> Esperando autorización de Discord…</span>' +
        '<button class="btn btn-ghost btn-mini" type="button" data-online-action="cancel-login" data-sfx="click">Cancelar</button></div>' + status;
    }
    if (!d.configured) {
      const setup = d.setup_url || 'https://discord.com/developers/applications';
      const redir = d.redirect_uri || onlineBase();
      const draft = onlineClientIdDraft || '';
      return '<div class="online-card-head"><span class="online-card-ico discord">' + DISCORD_ICON_SVG + '</span>' +
        '<div><strong>Conecta Discord</strong><small>Se usa tu cuenta solo para tu nombre y avatar (scope identify). La lista de amigos de Discord requiere aprobación del Social SDK; sin ella verás el aviso en esta pestaña y podrás invitar por código. No se pide email ni contraseña.</small></div></div>' +
        '<ol class="online-steps">' +
        '<li class="online-step"><span class="online-step-n">1</span><span><strong>Crea una aplicación</strong> en el <a class="online-link" href="' + escapeHtml(setup) + '" target="_blank" rel="noopener">Discord Developer Portal</a> con el nombre <strong>Bease</strong> y el icono <code>assets/bease.png</code>. <a class="online-link" href="' + escapeHtml(setup) + '" target="_blank" rel="noopener">Abrir portal</a></span></li>' +
        '<li class="online-step"><span class="online-step-n">2</span><span>Añade la <strong>Redirect URI</strong> exacta: <code>' + escapeHtml(redir) + '</code></span></li>' +
        '<li class="online-step"><span class="online-step-n">3</span><span>Pega aquí el <strong>Client ID</strong> de la app (solo números, 17–20 dígitos).</span></li>' +
        '</ol>' +
        '<div class="online-card-foot"><input id="friendsClientId" class="online-client-input" type="text" inputmode="numeric" maxlength="24" spellcheck="false" autocomplete="off" placeholder="Client ID de Discord" value="' + escapeHtml(draft) + '">' +
        '<button class="btn btn-primary btn-mini" type="button" data-online-action="save-config" data-sfx="click">Guardar Client ID</button>' + status + '</div>';
    }
    const errTxt = d.error ? discordAuthErrorText(d.error) : '';
    const err = errTxt ? '<span class="online-status bad" id="friendsAuthStatus">' + escapeHtml(errTxt) + '</span>' : status;
    return '<div class="online-card-head"><span class="online-card-ico discord">' + DISCORD_ICON_SVG + '</span>' +
      '<div><strong>Inicia sesión con Discord</strong><small>Se usa tu cuenta solo para tu nombre y avatar (scope identify). La lista de amigos de Discord requiere aprobación del Social SDK; sin ella verás el aviso en esta pestaña y podrás invitar por código. No se pide email ni contraseña.</small></div></div>' +
      '<div class="online-card-foot"><button class="btn btn-primary btn-mini" type="button" data-online-action="start-login" data-sfx="click"' + (onlineLoginBusy ? ' disabled' : '') + '>Iniciar sesión con Discord</button>' + err + '</div>';
  }
  function renderFriendsAuth() {
    const host = $('#friendsAuthCard');
    if (!host) return;
    const d = onlineDiscord();
    const sig = d ? JSON.stringify({
      c: !!d.configured, l: !!d.logged_in, p: !!d.login_pending, m: d.mode || '',
      u: d.user ? [d.user.id || '', d.user.username || '', d.user.display_name || '', d.user.avatar_url || ''] : null,
      e: d.error || '', b: onlineLoginBusy,
    }) : 'none';
    if (host.__sig === sig) return;
    host.__sig = sig;
    host.innerHTML = friendsAuthHtml();
    wireAvatarFallbacks(host);
  }
  function friendsRoomHtml() {
    const st = onlineState;
    if (!st) return '';
    const room = st.room;
    if (room) {
      const code = room.address ? (room.invite_code || room.code || '') : (room.code || '');  // relay: el de 6
      const players = numOrNull(room.players), max = numOrNull(room.max_players);
      return '<div class="online-card-head"><span class="online-card-ico">' + GLOBE_ICON_SVG + '</span>' +
        '<div><strong>Tu sala: ' + escapeHtml(room.name || 'Sala privada') + '</strong><small>' + (room.public ? 'Sala pública' : 'Sala privada') + (room.is_host !== false ? ' · eres el host' : '') + '</small></div></div>' +
        '<div class="online-meta"><span>' + escapeHtml(playersText(players, max)) + '</span>' + (room.address ? '<span>Dirección <b>' + escapeHtml(room.address) + '</b></span>' : '') + '</div>' +
        '<div class="online-room-actions">' + (code ? '<code>' + escapeHtml(code) + '</code><button class="btn btn-ghost btn-mini" type="button" data-online-action="copy-code" data-code="' + escapeHtml(code) + '" data-sfx="click">Copiar código</button>' : '') +
        '<button class="btn btn-ghost btn-mini" type="button" data-online-action="leave-room" data-sfx="click">Salir de la sala</button></div>';
    }
    const pj = st.pending_join || onlineLocalPending;
    if (pj) {
      const t = pj.target || {};
      const code = pj.invite_code || t.invite_code || t.room_code || pj.room_code || '';
      const players = pj.players !== undefined ? pj.players : t.players;
      const max = pj.max_players !== undefined ? pj.max_players : t.max_players;
      return '<div class="online-card-head"><span class="online-card-ico">' + GLOBE_ICON_SVG + '</span>' +
        '<div><strong>Online: ' + escapeHtml(pendingName(pj)) + '</strong><small>' + (t.address || pj.address ? escapeHtml(t.address || pj.address) : 'Te unirás al entrar al juego') + '</small></div></div>' +
        '<div class="online-meta"><span>' + escapeHtml(playersText(players, max)) + '</span></div>' +
        '<div class="online-room-actions">' + (code ? '<code>' + escapeHtml(code) + '</code><button class="btn btn-ghost btn-mini" type="button" data-online-action="copy-code" data-code="' + escapeHtml(code) + '" data-sfx="click">Copiar código</button>' : '') +
        '<button class="btn btn-ghost btn-mini" type="button" data-online-action="leave-room" data-sfx="click">Salir</button></div>';
    }
    return '';
  }
  function friendRowHtml(f) {
    const id = String(f.id == null ? '' : f.id);
    const name = f.display_name || f.username || 'Amigo';
    const kind = f.kind || (f.playing ? 'room' : '');
    const inRoom = kind === 'room';
    const players = numOrNull(f.players), max = numOrNull(f.max_players);
    const full = !!(max && max > 0 && (players || 0) >= max);
    const stTxt = statusLabel(f.status);
    const pct = max && max > 0 ? Math.max(0, Math.min(100, Math.round(100 * (players || 0) / max))) : 0;
    const roomOwner = !!(onlineState && onlineState.room && onlineState.room.is_host !== false);
    const tags = [];
    if (inRoom) {
      tags.push('<span class="otag good">Jugando el juego con Bease</span>');
      if (f.room_name) tags.push('<span class="otag gold">' + escapeHtml(f.room_name) + '</span>');
      if (full) tags.push('<span class="otag bad">Lleno</span>');
    } else if (kind === 'solo') {
      tags.push('<span class="otag violet">Modo historia</span>');
    } else if (kind === 'launcher') {
      tags.push('<span class="otag">En el launcher</span>');
    } else {
      tags.push('<span class="otag ' + stTxt[1] + '">' + escapeHtml(stTxt[0]) + '</span>');
    }
    const side = [];
    if (inRoom) {
      side.push('<span class="online-players">' + escapeHtml(playersText(players, max)) + '</span>');
      side.push('<div class="online-mini-bar' + (full ? ' full' : '') + '"><i style="width:' + pct + '%"></i></div>');
      const canJoin = !!f.can_join && !full && !!(f.join_code || f.room_code || (f.room_name && f.id));
      const locked = !menyooReady();
      side.push('<button class="btn btn-primary btn-mini' + (locked ? ' menyoo-locked' : '') + '" type="button" data-join-friend="' + escapeHtml(id) + '" data-sfx="click"' + (canJoin ? '' : ' disabled') + (locked ? ' aria-disabled="true" title="Menyoo DX12 es obligatorio para jugar online. Instálalo en Amigos."' : '') + '>' + (full ? 'Llena' : (f.can_join ? 'Unirse' : 'No disponible')) + '</button>');
    }
    if (roomOwner) {
      const inviteBusy = !!discordInviteBusy[id];
      side.push('<button class="btn btn-ghost btn-mini" type="button" data-invite-friend="' + escapeHtml(id) + '" data-sfx="click"' + (inviteBusy ? ' disabled' : '') + '>' + (inviteBusy ? 'Invitando…' : 'Invitar') + '</button>');
    }
    const sub = '@' + escapeHtml(f.username || 'discord') + (inRoom && f.room_name ? ' · Sala: ' + escapeHtml(f.room_name) : '');
    return '<div class="online-row" data-friend-row="' + escapeHtml(id) + '">' +
      avatarHtml2(f.avatar_url, name, 'online-row-ico') +
      '<div class="online-row-main"><div class="online-row-title"><strong>' + escapeHtml(name) + '</strong></div>' +
      '<div class="online-row-sub">' + sub + '</div>' +
      '<div class="online-tags">' + tags.join('') + '</div></div>' +
      '<div class="online-row-side">' + side.join('') + '</div></div>';
  }
  function renderFriendsRoom() {
    const el = $('#friendsRoomCard');
    if (!el) return;
    const html = friendsRoomHtml();
    if (!html) { el.classList.add('hidden'); el.__html = ''; return; }
    el.classList.remove('hidden');
    setHTMLIfChanged(el, html);
  }
  function renderFriendsList() {
    const host = $('#friendsList');
    if (!host) return;
    const st = onlineState;
    const d = onlineDiscord();
    const card = $('#friendsDiscordCard');
    const meta = $('#friendsMeta');
    const notice = $('#friendsNotice');
    const live = $('#friendsLive');
    if (live) live.classList.toggle('paused', onlinePaused());
    if (!st || !d) {
      if (card) card.classList.add('hidden');
      if (meta) meta.textContent = '—';
      if (notice) notice.classList.add('hidden');
      setHTMLIfChanged(host, '<div class="online-empty">Cargando amigos…</div>');
      return;
    }
    if (!d.logged_in) {
      if (card) card.classList.add('hidden');
      if (meta) meta.textContent = 'Sin sesión de Discord';
      if (notice) notice.classList.add('hidden');
      setHTMLIfChanged(host, '<div class="online-empty">Conecta Discord para ver a tus amigos.</div>');
      return;
    }
    if (card) card.classList.remove('hidden');
    const friends = Array.isArray(st.friends) ? st.friends : [];
    const playing = friends.filter(f => f && f.playing).length;
    if (meta) meta.textContent = friends.length + (friends.length === 1 ? ' amigo' : ' amigos') + (d.friends_available === false ? ' · lista no disponible' : ' · ' + playing + ' jugando ahora');
    const noAvail = d.friends_available === false;
    if (notice) {
      if (noAvail) {
        let noticeHtml;
        if (isDiscordScopeError(d.error)) {
          noticeHtml = friendsScopeNoticeHtml();
        } else {
          const cleanErr = String(d.error == null ? '' : d.error).trim().slice(0, 120);
          noticeHtml = 'Discord no ha dado acceso a la lista de amigos' + (cleanErr ? ' (' + escapeHtml(cleanErr) + ')' : '') + '. Puedes invitar a tus amigos con el código de tu sala.';
        }
        notice.classList.remove('hidden');
        notice.className = 'online-status warn';
        setHTMLIfChanged(notice, noticeHtml);
      } else { notice.classList.add('hidden'); notice.__html = ''; notice.textContent = ''; }
    }
    let html;
    if (noAvail) html = '<div class="online-empty">Lista de amigos no disponible. Tu sala y tu código de invitación siguen funcionando arriba.</div>';
    else if (!friends.length) html = '<div class="online-empty">No hay amigos conectados ahora mismo. Invítalos con el código de tu sala o vuelve a actualizar.</div>';
    else html = friends.map(friendRowHtml).join('');
    const hadFocusJoin = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.joinFriend : null;
    setHTMLIfChanged(host, html, () => {
      wireAvatarFallbacks(host);
      if (hadFocusJoin) {
        const b = $$('[data-join-friend]', host).find(x => x.dataset.joinFriend === hadFocusJoin);
        if (b) { try { b.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
      }
    });
  }
  // ---------- Amigos Bease (código de amigo + salas P2P) ----------
  function beaseFriendsData() {
    const bf = onlineState && onlineState.bease_friends;
    const me = bf && bf.me && typeof bf.me === 'object' ? bf.me : null;
    const raw = bf && Array.isArray(bf.items) ? bf.items : [];
    const items = raw.filter(x => x && typeof x === 'object' && x.pub);
    return { me, items, count: items.length };
  }
  function beaseInitialColor(pub) {
    const s = String(pub || '');
    let h = 0;
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return 'c' + (h % 6);
  }
  function setFriendAddStatus(msg, kind) {
    friendAddMsg = msg || '';
    friendAddKind = kind || '';
    const el = $('#friendAddStatus');
    if (el) {
      el.textContent = friendAddMsg;
      el.className = 'online-status' + (friendAddKind ? ' ' + friendAddKind : '') + (friendAddMsg ? '' : ' hidden');
    }
  }
  function renderFriendsLoginBanner() {
    const el = $('#friendsLoginBanner');
    if (!el) return;
    const d = onlineDiscord();
    if (!onlineState || !d || d.logged_in) { el.classList.add('hidden'); return; }
    el.classList.remove('hidden');
    const title = $('#friendsLoginTitle'), sub = $('#friendsLoginSub'), btn = $('#btnFriendsLoginBanner');
    if (d.login_pending) {
      if (title) title.textContent = 'Esperando autorización de Discord…';
      if (sub) sub.textContent = 'Autoriza a Bease en la ventana de Discord; cuando termine podrás unirte a salas. Tus amigos Bease y tu código funcionan mientras tanto.';
      if (btn) btn.textContent = 'Ver estado';
    } else if (!d.configured) {
      if (title) title.textContent = 'Inicia sesión con Discord para jugar online';
      if (sub) sub.textContent = 'Configura tu Client ID de Discord abajo (solo se usa tu nombre y avatar). Tus amigos Bease y tu código no dependen de Discord.';
      if (btn) btn.textContent = 'Configurar Discord';
    } else {
      if (title) title.textContent = 'Inicia sesión con Discord para jugar online';
      if (sub) sub.textContent = 'Solo se usa tu nombre y avatar. Tus amigos Bease, tu código y tu sala funcionan igualmente sin iniciar sesión.';
      if (btn) btn.textContent = 'Iniciar sesión';
    }
  }
  function onFriendsBannerLogin() {
    const d = onlineDiscord();
    if (!d) return;
    const card = $('#friendsAuthCard');
    if (!d.configured || d.login_pending) {
      if (card) { try { card.scrollIntoView({ block: 'nearest' }); } catch (_) { /* noop */ } }
      const target = d.configured ? card : $('#friendsClientId');
      if (target) { try { target.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
      return;
    }
    startDiscordLogin(true);
  }
  function renderBeaseMe() {
    const host = $('#beaseMeCard');
    if (!host) return;
    if (!onlineState) {
      setHTMLIfChanged(host, '<div class="online-empty">Cargando tu código de amigo…</div>');
      return;
    }
    const me = beaseFriendsData().me;
    if (!me || !me.pub) {
      setHTMLIfChanged(host, '<div class="online-empty">Tu identidad de amigo Bease se creará al conectar con el backend. Pulsa «Actualizar».</div>');
      return;
    }
    const name = String(me.name || 'Jugador');
    const card = String(me.card || '');
    const html = '<div class="online-card-head"><span class="online-card-ico">' + FRIEND_ICON_SVG + '</span>' +
      '<div><strong>Tu código de amigo</strong><small>Identidad local de Bease · <b>@' + escapeHtml(String(me.pub)) + '</b> · ' + escapeHtml(name) + '</small></div></div>' +
      '<div class="bease-code-block"><code class="bease-card-code" id="beaseMeCode">' + escapeHtml(card) + '</code></div>' +
      '<div class="online-card-foot bease-me-foot">' +
      '<button class="btn btn-primary btn-mini" type="button" data-bease-action="copy-code" data-sfx="click">Copiar código</button>' +
      '<button class="btn btn-ghost btn-mini" type="button" data-bease-action="rotate-code" data-sfx="click">Regenerar código</button>' +
      '<button class="btn btn-ghost btn-mini" type="button" data-bease-action="offer-discord" data-sfx="click">Añadirme desde Discord</button>' +
      '</div>' +
      '<div class="bease-nick-row"><input type="text" class="bease-pass-input" id="beaseOwnNick" maxlength="20" spellcheck="false" autocomplete="off" placeholder="Tu apodo (se ve en el juego)" value="' + escapeHtml(String(me.nick || '')) + '" aria-label="Tu apodo">' +
      '<button class="btn btn-ghost btn-mini" type="button" data-bease-action="save-nick" data-sfx="click">Guardar apodo</button></div>' +
      '<div class="bease-help">Pásaselo a tus amigos para que te añadan. Quien tenga tu código puede entrar en tus salas privadas (la contraseña se deriva de él). Si lo regeneras, tendrás que dar el nuevo.</div>';
    setHTMLIfChanged(host, html);
  }
  async function saveOwnNick() {
    const inp = $('#beaseOwnNick');
    const r = await api('/api/online/profile/nick', 'POST', { nick: inp ? inp.value : '' });
    toast((r && r.message) || 'No se pudo guardar el apodo.', r && r.ok ? 'good' : 'bad');
    sfx(r && r.ok ? 'select' : 'error');
    if (r && r.ok) loadOnline(true);
  }
  async function saveFriendNick(pub, alias) {
    const r = await api('/api/online/friends/rename', 'POST', { pub, alias });
    if (!r || !r.ok) {
      toast((r && (r.message || r.error)) || 'No se pudo guardar el apodo.', 'bad'); sfx('error');
      return;
    }
    beaseNickEdit = null;
    sfx('select');
    loadOnline(true);
  }
  let beaseNickEdit = null;
  async function offerDiscordFriend() {
    if (!onlineLoggedIn()) { await gateOnline(null); return; }
    const r = await api('/api/online/friends/offer', 'POST', {});
    toast((r && r.message) || 'No se pudo preparar la invitación.', r && r.ok ? 'good' : 'bad');
    sfx(r && r.ok ? 'select' : 'error');
  }
  function beaseFriendRowHtml(f) {
    const pub = String(f.pub || '');
    const name = String(f.name || f.alias || f.card_name || 'Amigo');
    const playing = !!f.playing;
    const room = (playing && f.room && typeof f.room === 'object') ? f.room : null;
    const roomName = room && room.name ? String(room.name) : '';
    const players = room ? numOrNull(room.players) : null;
    const max = room ? numOrNull(room.max_players) : null;
    const full = !!(room && (room.full || (max && max > 0 && (players || 0) >= max)));
    const pct = max && max > 0 ? Math.max(0, Math.min(100, Math.round(100 * (players || 0) / max))) : 0;
    const mode = room ? String(room.password_mode || '') : '';
    const custom = mode === 'custom';
    const connected = !!room || f.status === 'launcher' || f.status === 'story' || f.status === 'online';
    const offline = !connected && f.status === 'offline';
    const state = '<span class="friend-state ' + (connected ? 'on' : (offline ? 'off' : '')) + '"><i></i>' +
      (connected ? 'Conectado' : (offline ? 'Desconectado' : 'Sin datos')) + '</span>';
    const tags = [];
    if (room) {
      tags.push('<span class="otag good">Jugando en ' + escapeHtml(roomName || 'una sala de Bease') + '</span>');
      tags.push('<span class="otag">' + (room.public ? 'Sala pública' : 'Sala privada') + '</span>');
      if (custom) tags.push('<span class="otag warn">Con contraseña</span>');
      if (full) tags.push('<span class="otag bad">Lleno</span>');
    } else if (f.status === 'story') {
      tags.push('<span class="otag violet">Modo historia</span>');
    } else if (f.status === 'online') {
      tags.push('<span class="otag good">Jugando online</span>');
      if (f.status_room) tags.push('<span class="otag gold">' + escapeHtml(String(f.status_room)) + '</span>');
      if (f.stats) {
        if (f.stats.players) tags.push('<span class="otag">' + escapeHtml(playersText(f.stats.players, f.stats.max)) + '</span>');
        tags.push('<span class="otag">' + (f.stats.public ? 'Sala pública' : 'Sala privada') + '</span>');
      }
    } else if (f.status === 'launcher') {
      tags.push('<span class="otag">En el launcher</span>');
    }
    if (connected && f.port) tags.push('<span class="otag">' + escapeHtml(String(f.port)) + '</span>');
    const side = [];
    let joinHtml = '';
    if (playing && room) {
      side.push('<span class="online-players">' + escapeHtml(playersText(players, max)) + '</span>');
      side.push('<div class="online-mini-bar' + (full ? ' full' : '') + '"><i style="width:' + pct + '%"></i></div>');
      const busy = !!beaseJoinBusy[pub];
      const canJoin = !full && !!f.can_join;
      let label = 'Unirse';
      if (full) label = 'Llena';
      else if (!canJoin) label = 'No disponible';
      let passHtml = '';
      if (custom) {
        const val = beaseFriendPass[pub] || '';
        passHtml = '<input type="text" class="bease-pass-input" data-bease-friend-pass="' + escapeHtml(pub) + '" maxlength="24" spellcheck="false" autocomplete="off" placeholder="Contraseña" value="' + escapeHtml(val) + '" aria-label="Contraseña de la sala de ' + escapeHtml(name) + '">';
      }
      const locked = !menyooReady();
      joinHtml = '<div class="bease-row-actions">' + passHtml +
        '<button class="btn btn-primary btn-mini' + (locked ? ' menyoo-locked' : '') + '" type="button" data-bease-friend-join="' + escapeHtml(pub) + '" data-sfx="click"' + ((full || !canJoin || busy) ? ' disabled' : '') + (locked ? ' aria-disabled="true" title="Menyoo DX12 es obligatorio para jugar online. Instálalo en Amigos."' : '') + '>' + escapeHtml(busy && canJoin && !full ? 'Uniendo…' : label) + '</button></div>';
    }
    const msg = beaseFriendMsg[pub] ? '<div class="online-status bad bease-row-msg" data-bease-friend-msg="' + escapeHtml(pub) + '">' + escapeHtml(beaseFriendMsg[pub]) + '</div>' : '';
    return '<div class="online-row bease-friend-row" data-bease-friend-row="' + escapeHtml(pub) + '">' +
      avatarHtml(f.avatar_url, name, 'online-row-ico bease-initial ' + beaseInitialColor(pub)) +
      '<div class="online-row-main"><div class="online-row-title"><strong>' + escapeHtml(name) + '</strong>' + state + '</div>' +
      '<div class="online-row-sub">@' + escapeHtml(pub) + (f.alias && f.card_name ? ' · ' + escapeHtml(String(f.card_name)) : '') + '</div>' +
      (beaseNickEdit === pub
        ? '<div class="bease-nick-row"><input type="text" class="bease-pass-input" data-bease-nick-input="' + escapeHtml(pub) + '" maxlength="32" spellcheck="false" autocomplete="off" placeholder="Apodo (vacío = su nombre)" aria-label="Apodo">' +
          '<button class="btn btn-primary btn-mini" type="button" data-bease-nick-save="' + escapeHtml(pub) + '" data-sfx="click">Guardar</button></div>'
        : '') +
      '<div class="online-tags">' + tags.join('') + '</div></div>' +
      '<div class="online-row-side bease-row-side">' + side.join('') + joinHtml + msg +
      '<button class="btn btn-primary btn-mini" type="button" data-bease-friend-invite="' + escapeHtml(pub) + '" data-sfx="click"' + (offline ? ' disabled title="Está desconectado"' : '') + '>Invitar</button>' +
      '<button class="btn btn-ghost btn-mini" type="button" data-bease-friend-nick="' + escapeHtml(pub) + '" data-sfx="click">Apodo</button>' +
      '<button class="btn btn-ghost btn-mini bease-remove-btn" type="button" data-bease-friend-remove="' + escapeHtml(pub) + '" data-sfx="click">Quitar</button></div></div>';
  }
  function renderBeaseFriendsList() {
    const host = $('#beaseFriendsList');
    if (!host) return;
    const meta = $('#beaseFriendsMeta');
    const live = $('#beaseFriendsLive');
    if (live) live.classList.toggle('paused', onlinePaused());
    if (!onlineState) {
      if (meta) meta.textContent = 'Cargando…';
      setHTMLIfChanged(host, '<div class="online-empty">Cargando amigos Bease…</div>');
      return;
    }
    const items = beaseFriendsData().items;
    const playing = items.filter(x => x && x.playing).length;
    const isOn = x => !!x && (x.playing || x.status === 'launcher' || x.status === 'story' || x.status === 'online');
    const connected = items.filter(isOn).length;
    if (meta) meta.textContent = items.length
      ? items.length + (items.length === 1 ? ' amigo' : ' amigos') + ' · ' + connected + (connected === 1 ? ' conectado · ' : ' conectados · ') + playing + ' jugando'
      : '0 amigos · pega un código para añadir a alguien';
    const active = document.activeElement;
    const activePass = active && active.dataset ? active.dataset.beaseFriendPass : null;
    const html = items.length
      ? items.slice().sort((a, b) => Number(isOn(b)) - Number(isOn(a))).map(beaseFriendRowHtml).join('')
      : '<div class="online-empty">Aún no tienes amigos Bease. Copia tu código de arriba y pásaselo a un amigo, o pega el suyo en «Añadir amigo» para empezar.</div>';
    const nickInp = $$('[data-bease-nick-input]', host)[0];
    const nickDraft = nickInp ? { pub: nickInp.dataset.beaseNickInput, value: nickInp.value, focus: active === nickInp } : null;
    setHTMLIfChanged(host, html, () => {
      const again = nickDraft && $$('[data-bease-nick-input]', host).find(x => x.dataset.beaseNickInput === nickDraft.pub);
      if (again) { again.value = nickDraft.value; if (nickDraft.focus) again.focus({ preventScroll: true }); }
      if (activePass) {
        const el = $$('[data-bease-friend-pass]', host).find(x => x.dataset.beaseFriendPass === activePass);
        if (el) {
          try {
            el.focus({ preventScroll: true });
            const n = el.value.length;
            el.setSelectionRange(n, n);
          } catch (_) { /* noop */ }
        }
      }
    });
  }
  function renderBeaseFriends() {
    renderBeaseMe();
    renderBeaseFriendsList();
  }
  function renderFriends() {
    renderFriendsLoginBanner();
    renderMenyooFriendsGate();
    renderBeaseFriends();
    renderFriendsAuth();
    renderFriendsRoom();
    renderFriendsList();
  }
  function setFriendsAuthStatus(msg, kind) {
    friendsAuthMsg = msg || '';
    friendsAuthKind = kind || '';
    const el = $('#friendsAuthStatus');
    if (el) {
      el.textContent = friendsAuthMsg;
      el.className = 'online-status' + (friendsAuthKind ? ' ' + friendsAuthKind : '') + (friendsAuthMsg ? '' : ' hidden');
    }
  }

  // ---------- acciones ----------
  async function copyText(text, silent) {
    const s = String(text || '');
    if (!s) return false;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(s);
        if (!silent) toast('Copiado: ' + s, 'good');
        return true;
      }
    } catch (_) { /* fallback */ }
    try {
      const ta = document.createElement('textarea');
      ta.value = s; ta.style.position = 'fixed'; ta.style.opacity = '0'; ta.style.left = '-9999px';
      document.body.appendChild(ta); ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      if (ok) { if (!silent) toast('Copiado: ' + s, 'good'); return true; }
    } catch (_) { /* noop */ }
    if (!silent) toast('No se pudo copiar. Código: ' + s, 'bad');
    return false;
  }
  async function gateOnline(action, reason) {
    if (action) pendingOnlineAction = action;
    const d = onlineDiscord();
    toast('Conecta Discord para jugar online.', '');
    if (!d || !d.configured) {
      switchTab('friends');
      renderFriends();
      setTimeout(() => { const inp = $('#friendsClientId'); if (inp) { try { inp.focus({ preventScroll: true }); } catch (_) { /* noop */ } } }, 120);
      return;
    }
    if (d.login_pending) {
      switchTab('friends');
      renderFriends();
      toast('Esperando autorización en el navegador…', '');
      return;
    }
    if (d.logged_in) return;
    switchTab('friends');
    await startDiscordLogin(true);
  }
  async function startDiscordLogin(fromGate) {
    const d = onlineDiscord();
    if (!d) return;
    if (!d.configured) { toast('Falta el Client ID de Discord: configúralo en Amigos.', 'bad'); if (activeTab !== 'friends') switchTab('friends'); return; }
    if (d.login_pending) { if (!fromGate) toast('Esperando autorización en el navegador…', ''); return; }
    if (onlineLoginBusy) return;
    onlineLoginBusy = true;
    setFriendsAuthStatus('');
    renderFriendsAuth();
    const r = await api('/api/online/discord/login', 'POST', {});
    onlineLoginBusy = false;
    if (r && r.ok) {
      if (r.auth_url) { try { window.open(r.auth_url, '_blank', 'noopener'); } catch (_) { /* noop */ } }
      if (onlineState && onlineState.discord) {
        onlineState.discord.login_pending = true;
        onlineState.discord.mode = r.mode || onlineState.discord.mode;
        if (r.auth_url) onlineState.discord.auth_url = r.auth_url;
      }
      toast(r.message || 'Esperando autorización en el navegador…', 'good');
      renderFriendsAuth();
      renderOnline();
      loadOnline(true);
    } else {
      const authErr = String((r && r.error) || '').trim();
      const msg = (authErr === 'oauth_invalid_scope' || authErr === 'invalid_scope')
        ? discordAuthErrorText(authErr)
        : ((r && (r.message || r.error)) || 'No se pudo iniciar sesión con Discord.');
      setFriendsAuthStatus(msg, 'bad');
      toast(msg, 'bad');
      sfx('error');
      renderFriendsAuth();
    }
  }
  async function saveDiscordConfig() {
    const inp = $('#friendsClientId');
    const val = String((inp && inp.value) || onlineClientIdDraft || '').trim();
    if (!/^\d{17,20}$/.test(val)) {
      setFriendsAuthStatus('El Client ID debe tener 17–20 dígitos numéricos.', 'bad');
      toast('Client ID no válido (17–20 dígitos).', 'bad');
      sfx('error');
      return;
    }
    const r = await api('/api/online/discord/config', 'POST', { client_id: val });
    if (!r || !r.ok) {
      const msg = (r && (r.message || r.error)) || 'No se pudo guardar el Client ID.';
      setFriendsAuthStatus(msg, 'bad');
      toast(msg, 'bad'); sfx('error');
      return;
    }
    if (r.discord && onlineState) onlineState.discord = Object.assign({}, onlineState.discord, r.discord);
    onlineClientIdDraft = '';
    setFriendsAuthStatus('');
    toast('Client ID guardado. Ya puedes iniciar sesión con Discord.', 'good');
    sfx('toggleOn');
    if (onlineState && onlineState.discord) onlineState.discord.configured = true;
    renderOnline(); renderFriends();
    loadOnline(true);
  }
  async function logoutDiscord() {
    const r = await api('/api/online/discord/logout', 'POST', {});
    if (r && r.ok) {
      if (onlineState && onlineState.discord) {
        onlineState.discord.logged_in = false;
        onlineState.discord.user = null;
        onlineState.discord.login_pending = false;
        onlineState.discord.friends_available = false;
        onlineState.discord.friends_source = 'none';
        onlineState.friends = [];
      }
      pendingOnlineAction = null;
      toast('Sesión de Discord cerrada.', 'good');
      renderOnline(); renderFriends(); renderOnlineBanner(); renderLaunchState();
      loadOnline(true);
    } else {
      toast((r && (r.message || r.error)) || 'No se pudo cerrar la sesión de Discord.', 'bad');
    }
  }
  async function leaveOnline(askConfirm) {
    const hasRoom = !!(onlineState && onlineState.room);
    const doLeave = async () => {
      const r = await api('/api/online/room/leave', 'POST', {});
      onlineLocalPending = null;
      pendingOnlineAction = null;
      if (onlineState) { onlineState.room = null; onlineState.pending_join = null; onlineState.last_online = null; }
      if (r && r.ok) toast('Has salido de la sala online.', 'good');
      else if (r && (r.error || r.message)) toast(r.error || r.message, 'bad');
      renderOnline(); renderFriends(); renderOnlineBanner(); renderLaunchState();
      loadOnline(true);
    };
    if (askConfirm !== false && hasRoom) {
      openModal({
        title: '¿Salir de la sala online?',
        text: 'Se cerrará tu sala online y se limpiará la conexión. El juego seguirá abierto si ya estaba en marcha.',
        confirm: 'Salir de la sala', cancel: 'Cancelar',
        onConfirm: doLeave,
      });
    } else {
      doLeave();
    }
  }
  function optimisticPending(r, fallbackName) {
    const t = (r && r.target) || {};
    const name = t.server_name || t.name || t.room_name || t.address || fallbackName || 'Online';
    return {
      target: Object.assign({}, t, { name, server_name: name }),
      server_name: name,
      started_at: Math.floor(Date.now() / 1000),
      launching: !!(r && r.launching),
      already_running: !!(r && r.already_running),
      players: (r && r.room && r.room.players) !== undefined ? r.room.players : t.players,
      max_players: (r && r.room && r.room.max_players) !== undefined ? r.room.max_players : t.max_players,
    };
  }
  function joinSuccess(r, fallbackName) {
    const pj = optimisticPending(r, fallbackName);
    onlineLocalPending = pj;
    if (onlineState) {
      onlineState.pending_join = r.pending_join || pj;
      onlineState.last_error = null;
    }
    toast((r && r.message) || 'Te unirás al entrar al juego.', 'good');
    sfx('toggleOn');
    switchTab('home');
    renderOnlineBanner();
    renderLaunchState();
    loadOnline(true);
  }
  function handleDiscordRequired(r, action) {
    if (r && !r.ok && r.error === 'discord_required') {
      if (onlineState && onlineState.discord) {
        onlineState.discord.logged_in = false;
        onlineState.discord.login_pending = false;
        onlineState.discord.user = null;
      }
      gateOnline(action, 'join_blocked');
      return true;
    }
    return false;
  }
  async function doJoinServer(id, password) {
    const action = { type: 'join_server', id: String(id), password: password || '' };
    if (!onlineLoggedIn()) { await gateOnline(action); return; }
    if (!menyooReady()) { blockMenyooForOnline(); return; }
    const body = { kind: 'server', id: String(id), cheats: homeCheatsOn };
    if (password) body.password = password;
    const r = await api('/api/online/join', 'POST', body);
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, action)) return;
      if (handleMenyooRequired(r)) return;
      const msg = (r && (r.message || r.error)) || 'No se pudo unir al servidor.';
      toast(msg, 'bad'); sfx('error');
      return;
    }
    const s = onlineState && (onlineState.servers || []).find(x => String(x.id) === String(id));
    joinSuccess(r, s && s.name);
  }
  async function doJoinFriend(userId) {
    const action = { type: 'join_friend', user_id: String(userId) };
    if (!onlineLoggedIn()) { await gateOnline(action); return; }
    if (!menyooReady()) { blockMenyooForOnline(); return; }
    const r = await api('/api/online/join', 'POST', { kind: 'friend', user_id: String(userId), cheats: homeCheatsOn });
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, action)) return;
      if (handleMenyooRequired(r)) return;
      const msg = (r && (r.message || r.error)) || 'No se pudo unir a la sala del amigo.';
      toast(msg, 'bad'); sfx('error');
      return;
    }
    const f = onlineState && (onlineState.friends || []).find(x => String(x.id) === String(userId));
    joinSuccess(r, f && (f.room_name || ('Sala de ' + (f.display_name || f.username || 'amigo'))));
  }
  async function doAddBeaseFriend() {
    if (beaseAddBusy) return;
    const inp = $('#friendCardInput');
    const val = String((inp && inp.value) || '').trim();
    if (!val) {
      const emptyMsg = 'Pega el código de amigo que te ha pasado tu amigo.';
      setFriendAddStatus(emptyMsg, 'bad');
      toast(emptyMsg, 'bad'); sfx('error');
      if (inp) { try { inp.focus({ preventScroll: true }); } catch (_) { /* noop */ } }
      return;
    }
    beaseAddBusy = true;
    const btn = $('#btnAddBeaseFriend');
    if (btn) btn.disabled = true;
    setFriendAddStatus('Añadiendo amigo…', '');
    const r = await api('/api/online/friends/add', 'POST', { card: val });
    beaseAddBusy = false;
    if (btn) btn.disabled = false;
    if (!r || !r.ok) {
      const code = String((r && r.error) || '');
      let msg = String(FRIEND_ADD_ERR[code] || (r && (r.message || r.error)) || 'No se pudo añadir al amigo.');
      if (val && msg.indexOf(val) >= 0) msg = 'No se pudo añadir al amigo.';
      setFriendAddStatus(msg, 'bad');
      toast(msg, 'bad'); sfx('error');
      return;
    }
    const fr = (r.friend && typeof r.friend === 'object') ? r.friend : null;
    if (r.bease_friends && typeof r.bease_friends === 'object' && onlineState) onlineState.bease_friends = r.bease_friends;
    if (inp) inp.value = '';
    const fname = fr ? String(fr.name || fr.alias || fr.card_name || '') : '';
    const okMsg = 'Amigo añadido' + (fname ? ': ' + fname : '');
    setFriendAddStatus(okMsg, 'good');
    toast(okMsg, 'good'); sfx('toggleOn');
    renderBeaseFriends();
    loadOnline(true);
  }
  async function copyBeaseCode() {
    const me = beaseFriendsData().me;
    const card = me && me.card ? String(me.card) : '';
    if (!card) { toast('Aún no hay código de amigo para copiar.', 'bad'); return; }
    const ok = await copyText(card, true);
    if (ok) { toast('Código de amigo copiado.', 'good'); sfx('select'); }
    else toast('No se pudo copiar el código. Selecciónalo y cópialo a mano.', 'bad');
  }
  function rotateBeaseCode() {
    if (beaseRotateBusy) return;
    openModal({
      title: '¿Regenerar tu código de amigo?',
      text: 'Tu código actual dejará de funcionar: quien lo tenga tendrá que usar el nuevo. Las salas que ya hayas creado mantienen el código anterior hasta que crees otra.',
      confirm: 'Regenerar código', cancel: 'Cancelar',
      onConfirm: async () => {
        if (beaseRotateBusy) return;
        beaseRotateBusy = true;
        const r = await api('/api/online/friends/rotate', 'POST', {});
        beaseRotateBusy = false;
        if (!r || !r.ok) {
          toast((r && (r.message || r.error)) || 'No se pudo regenerar el código de amigo.', 'bad'); sfx('error');
          return;
        }
        if (onlineState) {
          const bf = (onlineState.bease_friends && typeof onlineState.bease_friends === 'object')
            ? onlineState.bease_friends : { me: null, items: [], count: 0 };
          bf.me = (r.me && typeof r.me === 'object') ? r.me : bf.me;
          onlineState.bease_friends = bf;
        }
        toast('Código de amigo regenerado.', 'good'); sfx('toggleOn');
        renderBeaseFriends();
        loadOnline(true);
      },
    });
  }
  function askRemoveBeaseFriend(pub) {
    const p = String(pub || '');
    if (!p) return;
    const item = beaseFriendsData().items.find(x => String(x.pub) === p);
    const nm = item ? String(item.name || item.alias || item.card_name || p) : p;
    openModal({
      title: '¿Quitar a ' + nm + '?',
      text: 'Dejará de aparecer en tus amigos Bease. Podrás volver a añadirlo con su código.',
      confirm: 'Quitar', cancel: 'Cancelar',
      onConfirm: async () => {
        const r = await api('/api/online/friends/remove', 'POST', { pub: p });
        if (!r || !r.ok) {
          toast((r && (r.message || r.error)) || 'No se pudo quitar al amigo.', 'bad'); sfx('error');
          return;
        }
        delete beaseFriendPass[p];
        delete beaseFriendMsg[p];
        if (onlineState && onlineState.bease_friends && Array.isArray(onlineState.bease_friends.items)) {
          onlineState.bease_friends.items = onlineState.bease_friends.items.filter(x => x && String(x.pub) !== p);
          onlineState.bease_friends.count = onlineState.bease_friends.items.length;
        }
        toast(r.removed === false ? 'Ese amigo ya no estaba en tu lista.' : 'Amigo quitado.', 'good'); sfx('toggleOn');
        renderBeaseFriends();
        loadOnline(true);
      },
    });
  }
  async function doJoinBeaseFriend(pub, password) {
    const p = String(pub || '').trim();
    if (!p) return;
    const pw = String(password == null ? '' : password);
    const action = { type: 'join_bease_friend', pub: p, password: pw };
    if (!onlineLoggedIn()) { await gateOnline(action); return; }
    if (!menyooReady()) { blockMenyooForOnline(); return; }
    if (beaseJoinBusy[p]) return;
    beaseJoinBusy[p] = true;
    delete beaseFriendMsg[p];
    renderBeaseFriendsList();
    const body = { pub: p };
    if (pw) body.password = pw;
    const r = await api('/api/online/friends/join', 'POST', body);
    delete beaseJoinBusy[p];
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, action)) { renderBeaseFriendsList(); return; }
      if (handleMenyooRequired(r)) { renderBeaseFriendsList(); return; }
      const code = String((r && r.error) || '');
      const msg = (r && (r.message || r.error)) || 'No se pudo unir a la sala del amigo.';
      beaseFriendMsg[p] = msg;
      renderBeaseFriendsList();
      if (code === 'friend_room_password_required') {
        const input = $$('[data-bease-friend-pass]', $('#beaseFriendsList') || document).find(x => x.dataset.beaseFriendPass === p);
        if (input) { try { input.focus({ preventScroll: true }); input.select(); } catch (_) { /* noop */ } }
      }
      toast(msg, 'bad'); sfx('error');
      if (code === 'friend_not_playing' || code === 'friend_room_full' || code === 'friend_not_found') loadOnline(true);
      return;
    }
    delete beaseFriendPass[p];
    delete beaseFriendMsg[p];
    const item = beaseFriendsData().items.find(x => String(x.pub) === p);
    const roomName = (item && item.room && item.room.name) ||
      (r && r.target && (r.target.server_name || r.target.name)) ||
      ('Sala de ' + (item ? item.name : 'tu amigo'));
    joinSuccess(r, roomName);
  }
  async function doJoinCode(code, password) {
    code = String(code || '').trim();
    if (!code) {
      joinCodeMsg = 'Escribe un código de invitación o una dirección ip:puerto.'; joinCodeKind = 'bad';
      setStatusText('#joinCodeStatus', joinCodeMsg, joinCodeKind);
      toast(joinCodeMsg, 'bad'); sfx('error');
      return false;
    }
    const action = { type: 'join_code', code, password: password || '' };
    if (!onlineLoggedIn()) { await gateOnline(action); return false; }
    if (!menyooReady()) { blockMenyooForOnline(); return false; }
    if (onlineJoinBusy) return false;
    onlineJoinBusy = true;
    joinCodeMsg = 'Conectando…'; joinCodeKind = '';
    setStatusText('#joinCodeStatus', joinCodeMsg, joinCodeKind);
    const body = { kind: 'code', code, cheats: homeCheatsOn };  // solo cuenta si la sala no anuncia los suyos
    if (password) body.password = String(password);
    const r = await api('/api/online/join', 'POST', body);
    onlineJoinBusy = false;
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, action)) { joinCodeMsg = ''; setStatusText('#joinCodeStatus', '', ''); return false; }
      if (handleMenyooRequired(r)) { joinCodeMsg = ''; setStatusText('#joinCodeStatus', '', ''); return false; }
      const msg = (r && (r.message || r.error)) || 'Código no válido.';
      joinCodeMsg = msg; joinCodeKind = 'bad';
      setStatusText('#joinCodeStatus', msg, 'bad');
      toast(msg, 'bad'); sfx('error');
      return false;
    }
    joinCodeMsg = 'Te unirás al entrar al juego.'; joinCodeKind = 'good';
    setStatusText('#joinCodeStatus', joinCodeMsg, joinCodeKind);
    const t = r.target || {};
    joinSuccess(r, t.name || t.server_name || code);
    return true;
  }
  async function doCreateRoom(payload) {
    const action = { type: 'create_room', payload };
    if (!onlineLoggedIn()) { await gateOnline(action); return false; }
    if (!menyooReady()) { blockMenyooForOnline(); return false; }
    if (onlineRoomBusy) return false;
    onlineRoomBusy = true;
    createRoomMsg = 'Creando sala y entrando…'; createRoomKind = '';
    setStatusText('#createRoomStatus', createRoomMsg, createRoomKind);
    const btn = $('#btnCreateRoom'); if (btn) btn.disabled = true;
    const r = await api('/api/online/room/create', 'POST', payload);
    onlineRoomBusy = false;
    if (btn) btn.disabled = false;
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, action)) { createRoomMsg = ''; setStatusText('#createRoomStatus', '', ''); return false; }
      if (handleMenyooRequired(r)) { createRoomMsg = ''; setStatusText('#createRoomStatus', '', ''); return false; }
      const msg = (r && (r.message || r.error)) || 'No se pudo crear la sala privada.';
      createRoomMsg = msg; createRoomKind = 'bad';
      setStatusText('#createRoomStatus', msg, 'bad');
      toast(msg, 'bad'); sfx('error');
      return false;
    }
    if (r.room && onlineState) {
      onlineState.room = r.room;
      onlineState.pending_join = onlineState.pending_join || null;
    }
    createRoomMsg = (r.room && (r.room.invite_code || r.room.code)) ? 'Sala creada · código listo para invitar.' : 'Sala creada y unida.';
    createRoomKind = 'good';
    setStatusText('#createRoomStatus', createRoomMsg, createRoomKind);
    toast(r.message || 'Sala privada creada y unida.', 'good');
    if (r.room && r.room.reach && r.room.reach.warning) toast(r.room.reach.warning, 'bad');
    sfx('toggleOn');
    const pj = optimisticPending(r, r.room && r.room.name);
    if (!r.room) onlineLocalPending = pj;
    if (onlineState) { onlineState.pending_join = r.pending_join || pj; }
    switchTab('home');
    renderOnlineBanner();
    renderLaunchState();
    renderOnline(); renderFriends();
    loadOnline(true);
    return true;
  }
  async function doRegisterCode() {
    const input = $('#relayCode');
    const code = String((input && input.value) || '').trim();
    if (!code) { setStatusText('#relayStatus', 'Escribe el código de la sala.', 'bad'); sfx('error'); return; }
    if (!onlineLoggedIn()) { await gateOnline(null); return; }
    if (!menyooReady()) { blockMenyooForOnline(); return; }
    if (onlineRoomBusy) return;
    onlineRoomBusy = true;
    const r = await api('/api/online/room/register', 'POST', { code });
    onlineRoomBusy = false;
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, null) || handleMenyooRequired(r)) return;
      const msg = (r && (r.message || r.error)) || 'No se pudo registrar el código.';
      setStatusText('#relayStatus', msg, 'bad'); toast(msg, 'bad'); sfx('error');
      return;
    }
    if (r.room && onlineState) { onlineState.room = r.room; onlineState.pending_join = null; }
    onlineLocalPending = null;
    setStatusText('#relayStatus', r.message || 'Código registrado.', 'good');
    toast(r.message || 'Código registrado.', 'good');
    sfx('toggleOn');
    renderOnline(); renderFriends();
    loadOnline(true);
  }
  function inviteText(code) {
    return (LANG === 'en'
      ? 'Join my Bease room: open Bease > Online > Join by code and paste this code: '
      : 'Entra en mi sala de Bease: abre Bease > Online > Unirse por código y pega este código: ') + code;
  }
  async function copyInvite(code) {
    if (!code) { toast('Todavía no hay ningún código que copiar.', 'bad'); sfx('error'); return; }
    const ok = await copyText(inviteText(code), true);
    toast(ok ? 'Invitación copiada. Pégasela a tu amigo en un mensaje.' : 'No se pudo copiar. Usa «Copiar código».', ok ? 'good' : 'bad');
    sfx('select');
  }
  async function inviteFriend(userId) {
    const uid = String(userId || '').trim();
    if (!uid) return;
    if (!onlineLoggedIn()) { await gateOnline(null); return; }
    if (discordInviteBusy[uid]) return;
    discordInviteBusy[uid] = true;
    renderFriendsList();
    const r = await api('/api/online/room/invite', 'POST', { user_id: uid });
    delete discordInviteBusy[uid];
    renderFriendsList();
    if (!r || !r.ok) {
      if (handleDiscordRequired(r, null)) return;
      toast((r && (r.message || r.error)) || 'No se pudo enviar la invitación.', 'bad');
      sfx('error');
      return;
    }
    const code = r.invite_code || (onlineState && onlineState.room && (onlineState.room.invite_code || onlineState.room.code)) || '';
    if (r.sent_via_discord) toast('Invitación enviada por Discord.', 'good');
    else { await copyInvite(code); return; }
    sfx('select');
  }
  async function maybeRunPendingOnline() {
    if (!pendingOnlineAction) return;
    const d = onlineDiscord();
    if (!d || !d.configured || !d.logged_in) return;
    const action = pendingOnlineAction;
    pendingOnlineAction = null;
    toast('Discord conectado. Reanudando la acción online…', 'good');
    if (action.type === 'join_code') await doJoinCode(action.code, action.password);
    else if (action.type === 'join_server') await doJoinServer(action.id, action.password);
    else if (action.type === 'join_friend') await doJoinFriend(action.user_id);
    else if (action.type === 'join_bease_friend') await doJoinBeaseFriend(action.pub, action.password);
    else if (action.type === 'create_room') await doCreateRoom(action.payload);
  }
  function onOnlineGateAction() {
    const d = onlineDiscord();
    if (!d || !d.configured || d.login_pending || d.logged_in) { switchTab('friends'); return; }
    switchTab('friends');
    startDiscordLogin(true);
  }
  function startOnlinePoll() {
    if (onlineTimer) return;
    onlineTimer = setInterval(() => {
      if (document.hidden || (onlinePaused() && Date.now() - lastOnlineTick < 30000)) return;
      lastOnlineTick = Date.now();
      if (!onlineState) { loadOnline(false); return; }
      if (activeTab === 'online' || activeTab === 'friends' || activeTab === 'home' || onlineActive()) loadOnline(false);
      else if (onlineState.discord && (onlineState.discord.login_pending || onlineState.discord.logged_in)) loadOnline(false);
      if (activeTab === 'online' && onlineSubMode === 'sixm') loadSixm(false);
    }, ONLINE_POLL_MS);
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) return;
      if (onlineState && (activeTab === 'online' || activeTab === 'friends' || onlineActive() || (onlineState.discord && onlineState.discord.login_pending))) loadOnline(true);
      if (activeTab === 'online' && onlineSubMode === 'sixm') loadSixm(true);
      renderFriendsList();
    });
    window.addEventListener('focus', () => {
      renderFriendsList();
      if (activeTab === 'online' || activeTab === 'friends') loadOnline(true);
      if (activeTab === 'online' && onlineSubMode === 'sixm') loadSixm(true);
    });
  }
  function initOnlineEvents() {
    const refresh = $('#btnOnlineRefresh');
    if (refresh) refresh.addEventListener('click', () => { refreshOnlineServers(false); });
    const regBtn = $('#btnRegisterCode');
    if (regBtn) regBtn.addEventListener('click', doRegisterCode);
    const relayBtn = $('#btnCreateRelay');
    if (relayBtn) relayBtn.addEventListener('click', createRelayRoom);
    const createBtn = $('#btnCreateRoom');
    if (createBtn) createBtn.addEventListener('click', () => {
      const name = String(($('#roomName') || {}).value || '').trim();
      const max = clampInt(($('#roomMax') || {}).value, 2, 16, 8);
      const pass = String(($('#roomPass') || {}).value || '');
      const pub = !!($('#roomPublic') || {}).checked;
      const cheats = !!($('#roomCheats') || {}).checked;
      doCreateRoom({ name, max_players: max, public: pub, password: pass, cheats });
    });
    const joinBtn = $('#btnJoinCode');
    const joinGo = () => {
      const code = String(($('#joinCode') || {}).value || '').trim();
      const pass = String(($('#joinCodePass') || {}).value || '');
      doJoinCode(code, pass);
    };
    if (joinBtn) joinBtn.addEventListener('click', joinGo);
    ['#joinCode', '#joinCodePass'].forEach(sel => {
      const inp = $(sel);
      if (inp) inp.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); joinGo(); } });
    });
    const search = $('#onlineServerSearch');
    if (search) search.addEventListener('input', () => { onlineSearch = search.value || ''; renderOnlineServers(); });
    const list = $('#onlineServersList');
    if (list) {
      list.addEventListener('click', (ev) => {
        const btn = ev.target instanceof Element ? ev.target.closest('[data-join-server]') : null;
        if (!btn || btn.disabled) return;
        const id = btn.dataset.joinServer;
        doJoinServer(id, onlineServerPass[id] || '');
      });
      list.addEventListener('input', (ev) => {
        const t = ev.target;
        if (t && t.dataset && t.dataset.serverPass !== undefined) onlineServerPass[t.dataset.serverPass] = t.value;
      });
      list.addEventListener('keydown', (ev) => {
        const t = ev.target;
        if (ev.key === 'Enter' && t && t.dataset && t.dataset.serverPass !== undefined) {
          ev.preventDefault();
          doJoinServer(t.dataset.serverPass, onlineServerPass[t.dataset.serverPass] || t.value || '');
        }
      });
    }
    const errEl = $('#onlineServersError');
    if (errEl) errEl.addEventListener('click', (ev) => {
      if (ev.target instanceof Element && ev.target.closest('[data-retry-servers]')) refreshOnlineServers(false);
    });
    const gateBtn = $('#btnOnlineGateAction');
    if (gateBtn) gateBtn.addEventListener('click', onOnlineGateAction);
    const bannerLeave = $('#btnOnlineBannerLeave');
    if (bannerLeave) bannerLeave.addEventListener('click', () => leaveOnline(true));
    const roomActions = (ev) => {
      const btn = ev.target instanceof Element ? ev.target.closest('[data-online-action]') : null;
      if (!btn) return;
      const act = btn.dataset.onlineAction;
      if (act === 'copy-code') { copyText(btn.dataset.code || '', false); sfx('click'); }
      else if (act === 'copy-invite') {
        const room = onlineState && (onlineState.room || onlineState.pending_join);
        const tgt = (room && room.target) || {};
        copyInvite((room && (room.invite_code || room.code || room.room_code)) || tgt.invite_code || tgt.room_code || '');
      }
      else if (act === 'leave-room') leaveOnline(true);
      else if (act === 'logout') logoutDiscord();
      else if (act === 'start-login') startDiscordLogin(false);
      else if (act === 'save-config') saveDiscordConfig();
      else if (act === 'cancel-login') {
        api('/api/online/discord/logout', 'POST', {}).then(() => { if (onlineState && onlineState.discord) onlineState.discord.login_pending = false; friendsAuthMsg = ''; renderFriends(); loadOnline(true); });
      }
    };
    ['#onlineRoomCard', '#friendsRoomCard', '#friendsAuthCard'].forEach(sel => {
      const el = $(sel);
      if (el) el.addEventListener('click', roomActions);
    });
    const auth = $('#friendsAuthCard');
    if (auth) auth.addEventListener('input', (ev) => {
      const t = ev.target;
      if (t && t.id === 'friendsClientId') onlineClientIdDraft = t.value;
    });
    const authKey = (ev) => { if (ev.key === 'Enter' && ev.target && ev.target.id === 'friendsClientId') { ev.preventDefault(); saveDiscordConfig(); } };
    if (auth) auth.addEventListener('keydown', authKey);
    const fRefresh = $('#btnFriendsRefresh');
    if (fRefresh) fRefresh.addEventListener('click', () => { loadOnline(true); });
    const flist = $('#friendsList');
    if (flist) flist.addEventListener('click', (ev) => {
      const t = ev.target instanceof Element ? ev.target : null;
      if (!t) return;
      const j = t.closest('[data-join-friend]');
      if (j && !j.disabled) { doJoinFriend(j.dataset.joinFriend); return; }
      const inv = t.closest('[data-invite-friend]');
      if (inv && !inv.disabled) inviteFriend(inv.dataset.inviteFriend);
    });
    const bme = $('#beaseMeCard');
    if (bme) bme.addEventListener('click', (ev) => {
      const btn = ev.target instanceof Element ? ev.target.closest('[data-bease-action]') : null;
      if (!btn || btn.disabled) return;
      const act = btn.dataset.beaseAction;
      if (act === 'copy-code') copyBeaseCode();
      else if (act === 'rotate-code') rotateBeaseCode();
      else if (act === 'offer-discord') offerDiscordFriend();
      else if (act === 'save-nick') saveOwnNick();
    });
    const bfl = $('#beaseFriendsList');
    if (bfl) {
      bfl.addEventListener('click', (ev) => {
        const t = ev.target instanceof Element ? ev.target : null;
        if (!t) return;
        const j = t.closest('[data-bease-friend-join]');
        if (j && !j.disabled) {
          const pub = j.dataset.beaseFriendJoin;
          const passInp = $$('[data-bease-friend-pass]', bfl).find(x => x.dataset.beaseFriendPass === pub);
          if (passInp) beaseFriendPass[pub] = passInp.value;
          doJoinBeaseFriend(pub, passInp ? passInp.value : (beaseFriendPass[pub] || ''));
          return;
        }
        const ed = t.closest('[data-bease-friend-nick]');
        if (ed) {
          const pub = ed.dataset.beaseFriendNick;
          beaseNickEdit = beaseNickEdit === pub ? null : pub;
          renderBeaseFriendsList();
          const inp = $$('[data-bease-nick-input]', bfl)[0];
          if (inp) {
            const item = beaseFriendsData().items.find(x => x && String(x.pub) === pub);
            inp.value = String((item && item.alias) || '');
            inp.focus();
          }
          return;
        }
        const sv = t.closest('[data-bease-nick-save]');
        if (sv) {
          const inp = $$('[data-bease-nick-input]', bfl)[0];
          saveFriendNick(sv.dataset.beaseNickSave, inp ? inp.value : '');
          return;
        }
        const rm = t.closest('[data-bease-friend-remove]');
        if (rm && !rm.disabled) askRemoveBeaseFriend(rm.dataset.beaseFriendRemove);
      });
      bfl.addEventListener('input', (ev) => {
        const t = ev.target;
        if (t && t.dataset && t.dataset.beaseFriendPass !== undefined) {
          const pub = t.dataset.beaseFriendPass;
          beaseFriendPass[pub] = t.value;
          if (beaseFriendMsg[pub]) {
            delete beaseFriendMsg[pub];
            const m = $$('[data-bease-friend-msg]', bfl).find(x => x.dataset.beaseFriendMsg === pub);
            if (m) m.remove();
          }
        }
      });
      bfl.addEventListener('keydown', (ev) => {
        const t = ev.target;
        if (ev.key === 'Enter' && t && t.dataset && t.dataset.beaseNickInput !== undefined) {
          ev.preventDefault();
          saveFriendNick(t.dataset.beaseNickInput, t.value);
          return;
        }
        if (ev.key === 'Enter' && t && t.dataset && t.dataset.beaseFriendPass !== undefined) {
          ev.preventDefault();
          const pub = t.dataset.beaseFriendPass;
          beaseFriendPass[pub] = t.value;
          doJoinBeaseFriend(pub, t.value || '');
        }
      });
    }
    const addBtn = $('#btnAddBeaseFriend');
    if (addBtn) addBtn.addEventListener('click', () => { doAddBeaseFriend(); });
    const cardInp = $('#friendCardInput');
    if (cardInp) cardInp.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); doAddBeaseFriend(); }
    });
    const bannerBtn = $('#btnFriendsLoginBanner');
    if (bannerBtn) bannerBtn.addEventListener('click', () => { onFriendsBannerLogin(); });
  }

  // ------------------------------------------------------------------ estado en vivo
  let pollTimer = 0;
  let pollBusy = false;
  let lastPoll = 0;
  let lastOnlineTick = 0;

  let uiBuilt = false;
  function buildFromState() {
    uiBuilt = true;
    buildSettings();
    buildF10();
    syncSettingsUI(true);
    renderAll();
    switchTab(activeTab, { silent: true });
    positionIndicator();
    loadHardware(false);
    loadPresets();
    loadCustomConfigs();
    loadVodkaStatus();
  }

  async function refreshState(force = false) {
    const r = await api('/api/state');
    if (!r || !r.ok) return false;
    const wasRunning = state ? !!state.game_running : null;
    adoptState(r);
    if (state.menyoo && modsState) modsState.menyoo = state.menyoo;
    if (force) {
      draft = { ...(state.settings || {}) };
      draftStream = state.stream_budget ?? 2600;
    }
    for (const s of catalog) {
      if (!(s.key in draft)) draft[s.key] = (state.settings && state.settings[s.key]) ?? '';
    }
    if (!uiBuilt) buildFromState();
    syncSettingsUI(force);
    renderAll();
    if (force && rawLoaded) {
      if (rawDirty) {
        if (!rawStale) {
          rawStale = true;
          updateRawNote();
          pushRawWarning('warn', 'Hay cambios sin guardar en el editor de texto libre; no se recargó settings.ini para no perderlos.');
        }
      } else {
        loadRaw();
      }
    }
    if (wasRunning === true && !state.game_running) {
      const lname = launcherName();
      toast(lname + ' se ha cerrado.', 'good');
      sfx('toggleOff');
      if (backupsLoaded) loadBackups();
      if (rawLoaded && !rawDirty) loadRaw();
      if (modsLoaded) loadMods();
      if (savesLoaded) loadSaves();
      if (vodkaStatus) loadVodkaStatus();
    } else if (wasRunning === false && state.game_running && !launching) {
      toast(launcherName() + ' está abierto.', 'good');
      if (modsLoaded) renderMods();
      if (savesLoaded) renderSaves();
    }
    return true;
  }

  async function pollState() {
    if (pollBusy || launching || document.hidden) return;
    if (document.documentElement.classList.contains('fx-paused') && Date.now() - lastPoll < 30000) return;
    lastPoll = Date.now();
    pollBusy = true;
    try { await refreshState(false); } finally { pollBusy = false; }
  }

  function renderAll() {
    if (!state) return;
    renderStatus();
    renderHome();
    renderMonitor(state.log);
    renderLaunchState();
    const fv = $('#footVersion'); if (fv && state.version) fv.textContent = 'v' + state.version;
    applyLauncherVersionUI();
    const av = $('#updBeaseVer'); if (av && state.version) av.textContent = 'v' + state.version;
    if (backupsLoaded && activeTab === 'backups') renderBackups();
    if (savesLoaded && activeTab === 'backups') renderSaves();
    if (modsLoaded && activeTab === 'mods') renderMods();
    if (state.custom_active) customActive = state.custom_active;
    if (customConfigsLoaded) renderCustomConfigs();
    renderOnlineBanner();
  }

  function tickClock() {
    if (document.hidden) return;
    const el = $('#clock');
    if (!el) return;
    const d = new Date();
    const loc = LANG === 'en' ? 'en-GB' : 'es-ES';
    const date = d.toLocaleDateString(loc, { day: '2-digit', month: '2-digit' });
    const time = d.toLocaleTimeString(loc, { hour: '2-digit', minute: '2-digit' });
    el.textContent = date + ' · ' + time;
  }

  // ------------------------------------------------------------------ teclado y sonidos
  function initKeys() {
    const menu = $('#ddMenu');
    if (menu) menu.addEventListener('pointerdown', (ev) => ev.stopPropagation());
    document.addEventListener('pointerdown', (ev) => {
      if (openDD) closeDropdown(true);
      const pop = $('#ambPop'), amb = $('#btnAmbience');
      if (pop && pop.classList.contains('show')) {
        const t = ev.target instanceof Element ? ev.target : null;
        if (t && !t.closest('#ambPop') && !(amb && amb.contains(t))) closePopover(true);
      }
    });
    document.addEventListener('keydown', (ev) => {
      if (openDD) {
        const k = ev.key;
        if (k === 'Escape') { ev.preventDefault(); closeDropdown(); return; }
        if (k === 'Tab') { closeDropdown(true); return; }
        if (k === 'ArrowDown') { ev.preventDefault(); setDDActive(openDD.active + 1, true); return; }
        if (k === 'ArrowUp') { ev.preventDefault(); setDDActive(openDD.active - 1, true); return; }
        if (k === 'Home') { ev.preventDefault(); setDDActive(0, true); return; }
        if (k === 'End') { ev.preventDefault(); setDDActive(openDD.items.length - 1, true); return; }
        if (k === 'Enter' || k === ' ') { ev.preventDefault(); ev.stopPropagation(); chooseDD(openDD.active); return; }
        if (k.length === 1) {
          const ch = k.toLowerCase();
          let idx = -1;
          for (let i = 0; i < openDD.items.length; i++) {
            const lab = (openDD.items[i].textContent || '').trim().toLowerCase();
            if (lab.startsWith(ch)) { idx = i; break; }
          }
          if (idx >= 0) { ev.preventDefault(); setDDActive(idx, true); }
          return;
        }
      }
      if (ev.key === 'Escape') {
        const modal = $('#modal');
        if (modal && modal.classList.contains('show')) { ev.preventDefault(); closeModal(); return; }
        const pop = $('#ambPop');
        if (pop && pop.classList.contains('show')) { ev.preventDefault(); closePopover(); }
      }
    });
  }

  function initDelegation() {
    document.addEventListener('click', (ev) => {
      const up = ev.target instanceof Element ? ev.target.closest('[data-menyoo-update]') : null;
      if (up && !up.disabled) { updateMenyoo(); return; }
      const el = ev.target instanceof Element ? ev.target.closest('[data-menyoo-install]') : null;
      if (!el || el.disabled) return;
      installMenyoo();
    });
    // Todo lo que se pulsa suena. Se mira en captura (antes de que el boton se deshabilite o pare el
    // evento) y se decide despues: si su manejador ya sono algo, no se repite.
    const CLICKABLE = '[data-sfx], button, a[href], summary, select, label.switch, input[type="checkbox"], input[type="radio"], [role="button"], .mw-combo-option';
    document.addEventListener('click', (ev) => {
      const el = ev.target instanceof Element ? ev.target.closest(CLICKABLE) : null;
      if (!el || el.disabled || el.classList.contains('disabled') || el.closest('.dropdown')) return;   // los desplegables suenan solos
      const before = sfxCount, kind = el.dataset.sfx;
      setTimeout(() => { if (sfxCount === before) sfx(!kind || kind === 'none' ? 'click' : (kind === 'toggle' ? 'select' : kind)); }, 0);
    }, true);
    if (!SOLID) { // Solid no suena al pasar el ratón
      let lastHover = null;
      document.addEventListener('pointerover', (ev) => {
        const el = ev.target instanceof Element
          ? ev.target.closest('button, .tab, .dropdown, .f10-link, .seg-btn, .backup-row, .switch, .range, .chip-btn')
          : null;
        if (!el || el === lastHover) return;
        lastHover = el;
        if (el.disabled || el.classList.contains('disabled')) return;
        sfx('hover');
      });
      document.addEventListener('pointerout', (ev) => { if (!ev.relatedTarget) lastHover = null; }, true);
    }
    document.addEventListener('pointerdown', unlockAudio, true);
    document.addEventListener('keydown', unlockAudio, true);
  }

  // ------------------------------------------------------------------ arranque
  async function init() {
    const q = new URLSearchParams(location.search);
    if (q.get('host') === '1' || window.pywebview) document.body.classList.add('host');
    if (q.get('nomotion') === '1') document.documentElement.classList.add('no-motion');
    if (window.BeaseFX && typeof window.BeaseFX.initInteractions === 'function') {
      try { window.BeaseFX.initInteractions(); } catch (_) { /* noop */ }
    }

    initWindowFx();
    initDelegation();
    initKeys();
    initModal();
    initCustomConfigsEvents();
    $('#btnOptScan')?.addEventListener('click', scanOptimize);
    initWindowControls();
    initTabs();
    initHistoryNav();
    initSettingsEvents();
    initF10Events();
    initRawEvents();
    initAmbienceEvents();
    initLangEvents();
    initDesignEvents();
    initOverlayEvents();
    initUpdatesEvents();
    initConfigEvents();
    initFeedbackEvents();
    initExportEvents();
    initLaunchEvents();
    initModsEvents();
    initModwebsEvents();
    initSavesEvents();
    initVodkaEvents();
    initWizardEvents();
    initOnlineEvents();
    initSixmEvents();
    initHomeCheats();

    // Arranque rapido: sin inyeccion del servidor, aplicar la cache local antes de esperar a /api/prefs.
    const cachedPrefs = readBootPrefs();
    if (cachedPrefs && !window.__BEASE_SERVER_BOOT__) {
      prefs = cachedPrefs;
      applyPrefs();
    }
    // La apariencia propia llega pintada por el servidor: se copia a prefs para no borrarla antes de leer /api/prefs.
    // (localStorage no sirve: el puerto, y con él la copia, cambia en cada arranque.)
    try {
      if (document.body.dataset.bootLook) { Object.assign(prefs, JSON.parse(document.body.dataset.bootLook)); applyLook(); }
    } catch (_) { /* sin inyección */ }

    initIntroSkip();

    // solid.html vuelve a Snow si el script no llega hasta aquí.
    window.__BEASE_UI_STARTED__ = true;
    try {
      if (!SOLID && sessionStorage.getItem('bease.solidFailed')) {
        sessionStorage.removeItem('bease.solidFailed');
        setTimeout(() => toast('La Solid Edition no pudo arrancar: se ha vuelto a Snow Edition.', 'bad'), 2600);
      }
    } catch (_) { /* sin sessionStorage no se avisa */ }
    const [st, cat, pr, up, cfg] = await Promise.all([
      api('/api/state'),
      api('/api/catalog'),
      api('/api/prefs'),
      api('/api/updates'),
      api('/api/config'),
    ]);
    if (cfg && cfg.ok) applyConfigInfo(cfg);

    if (pr && pr.ok) prefs = normalizeLoadedPrefs(pr.prefs);
    applyPrefs();

    if (cat && cat.ok) {
      catalog = Array.isArray(cat.settings) ? cat.settings : [];
      catalogAllowed = cat.allowed || {};
    }
    if (st && st.ok) {
      state = st;
      draft = { ...(state.settings || {}) };
      draftStream = state.stream_budget ?? 2600;
      for (const s of catalog) if (!(s.key in draft)) draft[s.key] = state.settings[s.key] ?? '';
    }
    applyUpdatesData(up);

    if (state) buildFromState();
    tickClock();
    initLookEvents();
    initBackgroundPause();
    setInterval(tickClock, 20000);
    pollTimer = setInterval(pollState, 5000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) { tickClock(); pollState(); } });
    startOnlinePoll();
    loadOnline(false);
    if (prefs.christmas) buildGarland();
    runIntro();
    checkFeedback();
    checkUpdateOnStart();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { syncHeroWidth(); syncNoticesHeight(); });
    window.addEventListener('resize', () => { syncHeroWidth(); syncNoticesHeight(); });
  }

  init();
})();
