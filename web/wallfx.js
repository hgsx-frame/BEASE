/* Fondos animados de Solid Edition: un lienzo 2D o WebGL detrás de la interfaz (html[data-wall]) y otro
   encima, transparente, para los efectos al hacer clic. Las opciones llegan de app.js en window.__beaseWall
   (colores, ratón, clic, velocidad y cantidad). Se para sin foco y, sin animaciones, deja un fotograma fijo. */
(() => {
  'use strict';

  const root = document.documentElement;
  const host = document.getElementById('wallpaper');
  if (!host) return;

  const TAU = Math.PI * 2, PULSE = 1.1, FRAME_MS = 1000 / 50;
  const rnd = (a, b) => a + Math.random() * (b - a);
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const rgba = (c, a) => 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + a + ')';

  const glCanvas = document.createElement('canvas');
  const canvas = document.createElement('canvas');
  const clicks = document.createElement('canvas');
  glCanvas.hidden = canvas.hidden = clicks.hidden = true;
  clicks.id = 'wall-clicks';
  clicks.setAttribute('aria-hidden', 'true');
  host.append(glCanvas, canvas);
  root.appendChild(clicks);
  const ctx = canvas.getContext('2d'), fx = clicks.getContext('2d');

  const env = {
    w: 0, h: 0, t: 7, colors: [[0, 217, 204], [107, 84, 255], [255, 66, 158]], bg: [13, 14, 18], light: false,
    mode: 'attract', click: 'ripple', speed: 1, amount: 1, mouse: { x: -999, y: -999, on: false }, pulses: [], wipe: true,
  };
  let scene = null, sceneId = '', state = null, raf = 0, last = 0;

  // ------------------------------------------------------------------ utilidades de dibujo
  const col = i => env.colors[i % 3];
  const bg = (alpha) => {
    ctx.fillStyle = rgba(env.bg, env.wipe ? 1 : alpha);
    ctx.fillRect(0, 0, env.w, env.h);
  };
  const count = base => Math.max(4, Math.round(base * env.amount * clamp(env.w * env.h / 1024000, 0.6, 2)));
  const list = (n, make) => Array.from({ length: n }, (_, i) =>
    Object.assign({ i, x: rnd(0, env.w), y: rnd(0, env.h), ux: 0, uy: 0 }, make ? make(i) : null));
  const glowBlend = () => { ctx.globalCompositeOperation = env.light ? 'source-over' : 'lighter'; };
  const normalBlend = () => { ctx.globalCompositeOperation = 'source-over'; };

  const sprites = new Map();
  function sprite(c, core) {
    const key = c.join() + '|' + core;
    let s = sprites.get(key);
    if (s) return s;
    s = document.createElement('canvas');
    s.width = s.height = 96;
    const g = s.getContext('2d');
    const grad = g.createRadialGradient(48, 48, 0, 48, 48, 48);
    grad.addColorStop(0, rgba(c, 1));
    if (core) grad.addColorStop(core, rgba(c, 0.85));
    grad.addColorStop(1, rgba(c, 0));
    g.fillStyle = grad;
    g.fillRect(0, 0, 96, 96);
    sprites.set(key, s);
    return s;
  }
  const dot = (x, y, r, c, a, core) => {
    ctx.globalAlpha = a;
    ctx.drawImage(sprite(c, core || 0), x - r, y - r, r * 2, r * 2);
    ctx.globalAlpha = 1;
  };

  // ratón y ondas de clic: dan a la partícula una velocidad extra que se va apagando
  function push(p, dt) {
    const m = env.mouse;
    if (m.on && env.mode !== 'none') {
      const dx = m.x - p.x, dy = m.y - p.y, d = Math.hypot(dx, dy) || 1;
      const keep = 50 + ((p.i || 0) * 47) % 230;
      let f = 0, swirl = 0;
      if (env.mode === 'follow') { f = d > keep ? 520 / (1 + d / 320) : -420 * (1 - d / keep); swirl = 90 / (1 + d / 220); }
      else if (env.mode === 'attract' && d < 280) { f = d > keep ? (1 - d / 280) * 560 : -380 * (1 - d / keep); swirl = 55 * (1 - d / 280); }
      else if (env.mode === 'repel' && d < 220) f = -(1 - d / 220) * 1900;
      p.ux += (dx / d * f - dy / d * swirl) * dt;
      p.uy += (dy / d * f + dx / d * swirl) * dt;
    }
    for (const s of env.pulses) {
      const dx = p.x - s.x, dy = p.y - s.y, d = Math.hypot(dx, dy) || 1;
      if (Math.abs(d - s.age * 640) < 55) {
        const f = (1 - s.age / PULSE) * 3200;
        p.ux += dx / d * f * dt;
        p.uy += dy / d * f * dt;
      }
    }
    const damp = Math.exp(-dt * 1.7);
    p.ux *= damp; p.uy *= damp;
    p.x += p.ux * dt; p.y += p.uy * dt;
  }
  function wrap(p, margin) {
    if (p.x < -margin) p.x = env.w + margin; else if (p.x > env.w + margin) p.x = -margin;
    if (p.y < -margin) p.y = env.h + margin; else if (p.y > env.h + margin) p.y = -margin;
  }
  // ------------------------------------------------------------------ escenas 2D
  const WHITE = [255, 255, 255];
  const SCENES = {};

  SCENES.aurora = {
    bg: [6, 9, 18],
    make: () => ({}),
    draw() {
      bg(1);
      glowBlend();
      const m = env.mouse, pull = m.on && env.mode !== 'none' ? (env.mode === 'repel' ? -1 : env.mode === 'follow' ? 1.4 : 0.8) : 0;
      const bands = env.amount < 1 ? 2 : env.amount > 1 ? 5 : 3;
      for (let band = 0; band < bands; band++) {
        const c = col(band), step = 14;
        for (let x = -step; x <= env.w + step; x += step) {
          let y = env.h * (0.2 + 0.4 * band / (bands - 1))
            + Math.sin(x * 0.0042 + env.t * (0.35 + band * 0.11) + band * 2) * env.h * 0.09
            + Math.sin(x * 0.011 - env.t * 0.22) * env.h * 0.035;
          let tall = env.h * (0.24 + 0.08 * Math.sin(x * 0.017 + env.t * 0.9 + band));
          if (pull) {
            const near = Math.exp(-((x - m.x) ** 2) / 36000);
            y += (m.y - y) * near * 0.35 * pull;
            tall *= 1 + near * 0.5;
          }
          for (const p of env.pulses) {
            if (Math.abs(Math.abs(x - p.x) - p.age * 640) < 70) y -= 40 * (1 - p.age / PULSE);
          }
          const grad = ctx.createLinearGradient(0, y - tall * 0.35, 0, y + tall);
          grad.addColorStop(0, rgba(c, 0));
          grad.addColorStop(0.25, rgba(c, env.light ? 0.28 : 0.2));
          grad.addColorStop(1, rgba(c, 0));
          ctx.fillStyle = grad;
          ctx.fillRect(x, y - tall * 0.35, step + 1, tall * 1.35);
        }
      }
      normalBlend();
    },
  };

  SCENES.stars = {
    bg: [7, 9, 22],
    colors: a => [WHITE, [159, 182, 255], a],
    make: () => list(count(240), () => ({ z: rnd(0.25, 1), ph: rnd(0, TAU) })),
    draw(stars, dt) {
      bg(1);
      const m = env.mouse, on = m.on && env.mode !== 'none', sign = env.mode === 'repel' ? -1 : 1;
      const ox = on ? (m.x - env.w / 2) * 0.07 * sign : 0, oy = on ? (m.y - env.h / 2) * 0.07 * sign : 0;
      for (const s of stars) {
        s.x += 8 * s.z * dt * env.speed; s.y += 3 * s.z * dt * env.speed;
        push(s, dt * s.z);
        wrap(s, 6);
        const tw = 0.62 + 0.38 * Math.sin(env.t * 2.2 * s.z + s.ph);
        dot(s.x + ox * s.z, s.y + oy * s.z, 1.2 + 3 * s.z * s.z, col(s.i), tw, 0.4);
      }
    },
  };

  SCENES.constellation = {
    make: () => list(count(100), () => ({ vx: rnd(-26, 26), vy: rnd(-26, 26) })),
    draw(pts, dt) {
      bg(1);
      for (const p of pts) {
        p.x += p.vx * dt * env.speed; p.y += p.vy * dt * env.speed;
        push(p, dt);
        wrap(p, 10);
      }
      const reach = 135;
      ctx.lineWidth = 1;
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i];
        for (let j = i + 1; j < pts.length; j++) {
          const b = pts[j], dx = a.x - b.x, dy = a.y - b.y;
          if (dx > reach || dx < -reach || dy > reach || dy < -reach) continue;
          const d = Math.hypot(dx, dy);
          if (d >= reach) continue;
          ctx.strokeStyle = rgba(col(i), (1 - d / reach) * 0.55);
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        }
        const m = env.mouse, d = m.on && env.mode !== 'none' ? Math.hypot(a.x - m.x, a.y - m.y) : 999;
        if (d < 190) {
          ctx.strokeStyle = rgba(col(1), (1 - d / 190) * 0.8);
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(m.x, m.y); ctx.stroke();
        }
      }
      for (const p of pts) dot(p.x, p.y, 4, col(p.i), 0.95, 0.5);
    },
  };

  SCENES.fireflies = {
    bg: [8, 14, 12],
    colors: a => [[255, 214, 90], [170, 255, 130], a],
    make: () => list(count(80), () => ({ a: rnd(0, TAU), ph: rnd(0, TAU), z: rnd(0.4, 1) })),
    draw(flies, dt) {
      bg(1);
      glowBlend();
      for (const f of flies) {
        f.a += rnd(-3, 3) * dt;
        f.x += Math.cos(f.a) * 24 * f.z * dt * env.speed; f.y += Math.sin(f.a) * 24 * f.z * dt * env.speed;
        push(f, dt);
        wrap(f, 20);
        const blink = Math.max(0.12, Math.sin(env.t * (1.2 + f.z) + f.ph));
        dot(f.x, f.y, 8 + 14 * f.z, col(f.i), blink * 0.55);
        dot(f.x, f.y, 2.4 * f.z + 1, col(f.i), Math.min(1, blink + 0.2), 0.6);
      }
      normalBlend();
    },
  };

  SCENES.mesh = {
    make() {
      const gap = 42 / Math.sqrt(env.amount), cols = Math.ceil(env.w / gap) + 2, rows = Math.ceil(env.h / gap) + 2;
      const nodes = [];
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) nodes.push({ hx: (i - 0.5) * gap, hy: (j - 0.5) * gap, x: 0, y: 0, ox: 0, oy: 0 });
      return { cols, rows, nodes };
    },
    draw(s, dt) {
      bg(1);
      const m = env.mouse;
      for (const n of s.nodes) {
        let tx = Math.sin(env.t * 0.9 + n.hy * 0.018) * 5, ty = Math.cos(env.t * 0.8 + n.hx * 0.015) * 5;
        if (m.on && env.mode !== 'none') {
          const dx = m.x - n.hx, dy = m.y - n.hy, d = Math.hypot(dx, dy) || 1, range = env.mode === 'follow' ? 340 : 200;
          if (d < range) {
            const near = (1 - d / range) ** 2;
            const pull = env.mode === 'repel' ? -90 : Math.min(d, env.mode === 'follow' ? 150 : 80);
            tx += dx / d * pull * near; ty += dy / d * pull * near;
          }
        }
        for (const p of env.pulses) {
          const dx = n.hx - p.x, dy = n.hy - p.y, d = Math.hypot(dx, dy) || 1, ring = Math.abs(d - p.age * 640);
          if (ring < 70) { const k = (1 - ring / 70) * (1 - p.age / PULSE) * 34; tx += dx / d * k; ty += dy / d * k; }
        }
        n.ox += (tx - n.ox) * Math.min(1, dt * 9); n.oy += (ty - n.oy) * Math.min(1, dt * 9);
        n.x = n.hx + n.ox; n.y = n.hy + n.oy;
      }
      ctx.lineWidth = 1;
      ctx.strokeStyle = rgba(col(0), 0.22);
      ctx.beginPath();
      for (let j = 0; j < s.rows; j++) {
        for (let i = 0; i < s.cols; i++) {
          const n = s.nodes[j * s.cols + i];
          if (i) ctx.lineTo(n.x, n.y); else ctx.moveTo(n.x, n.y);
        }
      }
      for (let i = 0; i < s.cols; i++) {
        for (let j = 0; j < s.rows; j++) {
          const n = s.nodes[j * s.cols + i];
          if (j) ctx.lineTo(n.x, n.y); else ctx.moveTo(n.x, n.y);
        }
      }
      ctx.stroke();
      for (const n of s.nodes) {
        const moved = Math.min(1, Math.hypot(n.ox, n.oy) / 40);
        ctx.fillStyle = rgba(moved > 0.3 ? col(1) : col(0), 0.45 + 0.55 * moved);
        const r = 1.3 + moved * 2.4;
        ctx.fillRect(n.x - r, n.y - r, r * 2, r * 2);
      }
    },
  };

  SCENES.matrix = {
    bg: [2, 8, 5],
    colors: () => [[60, 255, 130], [190, 255, 210], [20, 190, 100]],
    make() {
      const size = 17 / Math.sqrt(env.amount);
      return { size, drops: Array.from({ length: Math.ceil(env.w / size) }, () => ({ y: rnd(-env.h, env.h), v: rnd(130, 360), acc: 0 })) };
    },
    draw(s, dt) {
      bg(0.11);
      ctx.font = 'bold ' + Math.round(s.size * 0.95) + 'px Consolas, monospace';
      const m = env.mouse;
      s.drops.forEach((d, i) => {
        const x = i * s.size;
        let v = d.v, bright = false, hide = false;
        if (m.on && env.mode !== 'none') {
          if (env.mode === 'repel') hide = Math.hypot(x - m.x, d.y - m.y) < 120;
          else if (Math.abs(x - m.x) < 110) { v *= env.mode === 'follow' ? 2 : 1.5; bright = true; }
        }
        for (const p of env.pulses) if (Math.abs(Math.hypot(x - p.x, d.y - p.y) - p.age * 640) < 60) bright = true;
        d.y += v * dt * env.speed;
        d.acc += v * dt * env.speed;
        if (d.acc >= s.size && !hide) {
          d.acc = 0;
          ctx.fillStyle = rgba(bright ? col(1) : col(i % 7 === 0 ? 2 : 0), bright ? 1 : 0.85);
          ctx.fillText(String.fromCharCode(Math.random() < 0.75 ? 0xff66 + Math.floor(Math.random() * 55) : 48 + Math.floor(Math.random() * 10)), x, d.y);
        }
        if (d.y > env.h + 40) { d.y = rnd(-260, 0); d.v = rnd(130, 360); }
      });
    },
  };

  // ------------------------------------------------------------------ escenas WebGL
  const VERT = 'attribute vec2 p; void main() { gl_Position = vec4(p, 0.0, 1.0); }';
  const HEAD = `
    #ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
    #else
    precision mediump float;
    #endif
    uniform vec2 size;
    uniform float time;
    uniform vec3 tints[3];
    uniform vec3 base;
    uniform float light;
    uniform float density;
    uniform vec3 mouse;            // x, y (en alturas de pantalla), fuerza: + atrae, - empuja
    uniform vec3 pulses[3];        // x, y, edad (< 0 = no hay)
    vec2 bend(vec2 p) {
      vec2 d = p - mouse.xy;
      p -= d * mouse.z * exp(-dot(d, d) * 10.0) * 0.7;
      for (int i = 0; i < 3; i++) {
        if (pulses[i].z < 0.0) continue;
        vec2 e = p - pulses[i].xy;
        float ring = (length(e) - pulses[i].z * 0.8) * 13.0;
        p -= normalize(e + vec2(0.0001)) * exp(-ring * ring) * max(0.0, 1.0 - pulses[i].z / 1.1) * 0.07;
      }
      return p;
    }`;
  const BALLS = 10;
  const META = HEAD + `
    uniform vec3 balls[${BALLS}];
    void main() {
      vec2 p = bend(gl_FragCoord.xy / size.y);
      float field = 0.0, norm = 0.0;
      vec2 grad = vec2(0.0);
      vec3 tint = vec3(0.0);
      for (int i = 0; i < ${BALLS}; i++) {
        vec2 d = p - balls[i].xy;
        float q = dot(d, d) + 0.0004;
        float w = balls[i].z * balls[i].z / q;
        field += w;
        grad -= 2.0 * w * d / q;
        vec3 c = tints[0];
        if (i == 1 || i == 4 || i == 7) c = tints[1];
        if (i == 2 || i == 5 || i == 8) c = tints[2];
        tint += c * w * w;
        norm += w * w;
      }
      tint /= max(norm, 0.0001);
      float body = smoothstep(0.55, 1.45, field);
      float glow = smoothstep(0.12, 0.9, field) * (1.0 - body);
      float rim = body * (1.0 - smoothstep(1.2, 2.8, field));
      vec2 n = normalize(grad + vec2(0.0001));
      float shine = pow(max(dot(-n, normalize(vec2(-0.55, 0.83))), 0.0), 3.0) * rim;
      vec3 inside = tint * (light > 0.5 ? 1.05 : mix(0.92, 0.74, smoothstep(2.0, 9.0, field)));
      vec3 col = mix(base, tint, glow * (light > 0.5 ? 0.35 : 0.45));
      col = mix(col, inside, body * (light > 0.5 ? 0.75 : 0.84));
      col += (rim * 0.07 + shine * 0.22) * vec3(1.0);
      gl_FragColor = vec4(col, 1.0);
    }`;
  const PLASMA = HEAD + `
    void main() {
      vec2 p = bend(gl_FragCoord.xy / size.y) * density;
      float v = sin(p.x * 4.2 + time * 0.6) + sin(p.y * 5.1 - time * 0.47)
              + sin((p.x + p.y) * 3.3 + time * 0.38) + sin(length(p - vec2(0.8, 0.5)) * 7.5 - time * 0.82);
      vec3 col = mix(tints[0], tints[1], smoothstep(-1.6, 1.0, v));
      col = mix(col, tints[2], smoothstep(0.4, 2.6, v + sin(p.x * 2.0 - time * 0.3)));
      col = mix(base, col, (light > 0.5 ? 0.5 : 0.62) + 0.12 * sin(v * 2.4));
      gl_FragColor = vec4(col, 1.0);
    }`;
  // bolas: su sitio natural se mueve solo; el ratón y los clics las desplazan y luego vuelven
  function driftBalls(s, dt, place) {
    const m = env.mouse, aspect = env.w / env.h;
    const mx = m.x / env.h, my = 1 - m.y / env.h;
    s.balls.forEach((b, i) => {
      const [x, y, r] = place(env.t, i, aspect);
      let tx = 0, ty = 0;
      if (m.on && env.mode !== 'none') {
        const dx = mx - x, dy = my - y, d = Math.hypot(dx, dy) || 1;   // desde su sitio, para que no se acumule
        if (env.mode === 'follow') { tx = dx * 0.24; ty = dy * 0.24; }
        else if (env.mode === 'attract' && d < 0.6) { tx = dx * 0.55 * (1 - d / 0.6); ty = dy * 0.55 * (1 - d / 0.6); }
        else if (env.mode === 'repel' && d < 0.5) { tx = -dx / d * (0.5 - d); ty = -dy / d * (0.5 - d); }
      }
      for (const p of env.pulses) {
        const dx = x + b.ox - p.x / env.h, dy = y + b.oy - (1 - p.y / env.h), d = Math.hypot(dx, dy) || 1;
        if (Math.abs(d - p.age * 0.8) < 0.12) { tx += dx / d * 0.3; ty += dy / d * 0.3; }
      }
      b.ox += (tx - b.ox) * Math.min(1, dt * 2.6); b.oy += (ty - b.oy) * Math.min(1, dt * 2.6);
      s.data[i * 3] = x + b.ox; s.data[i * 3 + 1] = y + b.oy; s.data[i * 3 + 2] = r;
    });
    return s.data;
  }
  const ballState = () => ({ balls: Array.from({ length: BALLS }, () => ({ ox: 0, oy: 0 })), data: new Float32Array(BALLS * 3) });
  const sized = () => (env.amount < 1 ? 0.78 : env.amount > 1 ? 1.22 : 1);

  SCENES.fluid = {
    gl: META, scale: 0.3, soft: true,
    make: ballState,
    uniforms(g, loc, s, dt) {
      g.uniform3fv(loc.balls, driftBalls(s, dt, (t, i, aspect) => {
        const a = 0.11 + 0.023 * i, b = 0.083 + 0.031 * ((i * 5) % BALLS);
        return [aspect * (0.5 + 0.46 * Math.sin(t * a * 1.3 + i * 2.4) * Math.cos(t * b * 0.6 + i)),
          0.5 + 0.44 * Math.cos(t * b * 1.2 + i * 1.7),
          (0.082 + 0.082 * ((i * 7) % 5) / 4 + 0.012 * Math.sin(t * 0.35 + i * 3)) * sized()];
      }));
    },
  };
  SCENES.lava = {
    gl: META, scale: 0.3, soft: true, bg: [22, 8, 10],
    colors: () => [[255, 94, 40], [255, 42, 92], [255, 176, 40]],
    make: ballState,
    uniforms(g, loc, s, dt) {
      g.uniform3fv(loc.balls, driftBalls(s, dt, (t, i, aspect) => {
        if (i >= BALLS - 3) return [aspect * (0.18 + 0.32 * (i - BALLS + 3)), -0.05, 0.2 * sized()];   // charco de abajo
        const phase = t * (0.055 + 0.011 * (i % 4)) + i * 0.137;
        return [aspect * (0.08 + 0.84 * ((i * 0.618) % 1)) + 0.05 * Math.sin(t * 0.3 + i), 0.5 - 0.62 * Math.cos(phase * TAU),
          (0.075 + 0.055 * ((i * 3) % 4) / 3) * sized()];
      }));
    },
  };
  SCENES.plasma = { gl: PLASMA, scale: 0.34, make: () => ({}) };

  let gl = null, glBroken = false;
  const programs = new Map();
  function program(source) {
    let p = programs.get(source);
    if (p) return p;
    if (!gl) gl = glCanvas.getContext('webgl', { antialias: false, alpha: false, powerPreference: 'low-power' });
    if (!gl) throw new Error('sin WebGL');
    const made = gl.createProgram();
    [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, source]].forEach(([type, code]) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, code);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || 'shader');
      gl.attachShader(made, s);
    });
    gl.bindAttribLocation(made, 0, 'p');
    gl.linkProgram(made);
    if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(made) || 'link');
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = {};
    ['size', 'time', 'tints', 'base', 'light', 'density', 'mouse', 'pulses', 'balls'].forEach(n => { loc[n] = gl.getUniformLocation(made, n); });
    p = { made, buffer, loc };
    programs.set(source, p);
    return p;
  }

  function drawGl(dt) {
    if (gl && gl.isContextLost()) return;
    const p = program(scene.gl);
    const w = Math.max(2, Math.round(env.w * scene.scale)), h = Math.max(2, Math.round(env.h * scene.scale));
    if (glCanvas.width !== w || glCanvas.height !== h) { glCanvas.width = w; glCanvas.height = h; }
    gl.viewport(0, 0, w, h);
    gl.useProgram(p.made);
    gl.bindBuffer(gl.ARRAY_BUFFER, p.buffer);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const m = env.mouse;
    const force = !m.on || env.mode === 'none' ? 0 : env.mode === 'repel' ? -0.8 : env.mode === 'follow' ? 0.7 : 0.45;
    const waves = new Float32Array([0, 0, -1, 0, 0, -1, 0, 0, -1]);
    env.pulses.slice(-3).forEach((s, i) => waves.set([s.x / env.h, 1 - s.y / env.h, s.age], i * 3));
    gl.uniform2f(p.loc.size, w, h);
    gl.uniform1f(p.loc.time, env.t);
    gl.uniform3fv(p.loc.tints, new Float32Array(env.colors.flatMap(c => c.map(v => v / 255))));
    gl.uniform3fv(p.loc.base, new Float32Array(env.bg.map(v => v / 255)));
    gl.uniform1f(p.loc.light, env.light ? 1 : 0);
    gl.uniform1f(p.loc.density, env.amount < 1 ? 0.7 : env.amount > 1 ? 1.5 : 1);
    gl.uniform3f(p.loc.mouse, m.x / env.h, 1 - m.y / env.h, force);
    gl.uniform3fv(p.loc.pulses, waves);
    if (scene.uniforms) scene.uniforms(gl, p.loc, state, dt);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  // ------------------------------------------------------------------ efectos al hacer clic (lienzo de encima)
  function addPulse(x, y) {
    if (env.click === 'none') return;
    const pulse = { x, y, age: 0, sparks: [] };
    if (env.click !== 'ripple') {
      const fire = env.click === 'fireworks', n = fire ? 46 : 18;
      for (let k = 0; k < n; k++) {
        const a = TAU * k / n + rnd(-0.18, 0.18), v = fire ? rnd(120, 340) : rnd(90, 240);
        pulse.sparks.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, c: fire ? Math.floor(rnd(0, 3)) : k });
      }
    }
    env.pulses.push(pulse);
    if (env.pulses.length > 8) env.pulses.shift();
  }

  function drawClicks(dt) {
    if (!env.pulses.length) {
      if (!clicks.hidden) { fx.clearRect(0, 0, env.w, env.h); clicks.hidden = true; }
      return;
    }
    clicks.hidden = false;
    fx.clearRect(0, 0, env.w, env.h);
    for (const p of env.pulses) {
      const k = p.age / PULSE, out = 1 - (1 - k) ** 3;
      if (env.click === 'ripple') {
        for (let ring = 0; ring < 2; ring++) {
          fx.strokeStyle = rgba(col(ring), (1 - k) * (ring ? 0.5 : 0.85));
          fx.lineWidth = (1 - k) * 4 + 0.5;
          fx.beginPath(); fx.arc(p.x, p.y, 8 + out * (ring ? 90 : 140), 0, TAU); fx.stroke();
        }
      }
      fx.lineCap = 'round';
      for (const s of p.sparks) {
        s.vy += (env.click === 'fireworks' ? 240 : 60) * dt;
        s.x += s.vx * dt; s.y += s.vy * dt;
        s.vx *= Math.exp(-dt * 2.2); s.vy *= Math.exp(-dt * 2.2);
        fx.strokeStyle = rgba(col(s.c), 1 - k);
        fx.lineWidth = env.click === 'fireworks' ? 2.6 : 3.4;
        fx.beginPath(); fx.moveTo(s.x - s.vx * 0.04, s.y - s.vy * 0.04); fx.lineTo(s.x, s.y); fx.stroke();
      }
    }
  }

  function clearClicks() {
    env.pulses = [];
    fx.clearRect(0, 0, env.w, env.h);
    clicks.hidden = true;
  }

  // ------------------------------------------------------------------ opciones y bucle
  function parseColor(text) {
    const s = String(text || '').trim();
    const hex = /^#([0-9a-f]{6})$/i.exec(s);
    if (hex) return [0, 2, 4].map(i => parseInt(hex[1].slice(i, i + 2), 16));
    const m = s.match(/[\d.]+/g);
    return m && m.length >= 3 ? m.slice(0, 3).map(Number) : null;
  }

  function options() {
    const o = window.__beaseWall || {};
    const accent = parseColor(getComputedStyle(document.body).getPropertyValue('--accent-rgb')) || [0, 217, 204];
    env.light = /theme-light/.test(document.body.className);
    let defaults = scene && scene.colors ? scene.colors(accent) : [accent, [107, 84, 255], [255, 66, 158]];
    if (env.light) defaults = defaults.map(c => (c[0] + c[1] + c[2] > 600 ? accent : c));   // un blanco no se vería
    env.colors = [o.c1, o.c2, o.c3].map((c, i) => parseColor(c) || defaults[i]);
    env.bg = parseColor(o.bg) || (env.light ? [236, 240, 247] : (scene && scene.bg) || [13, 14, 18]);
    env.mode = o.mouse || 'attract';
    env.click = o.click || 'ripple';
    env.speed = o.speed === 'slow' ? 0.45 : o.speed === 'fast' ? 2 : 1;
    const amount = o.amount === 'few' ? 0.5 : o.amount === 'many' ? 1.8 : 1;
    if (amount !== env.amount) { env.amount = amount; state = null; }
    env.wipe = true;
    sprites.clear();
  }

  const still = () => root.classList.contains('anim-off') || root.classList.contains('no-motion')
    || !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const paused = () => still() || root.classList.contains('fx-paused') || !!document.hidden;

  function fitCanvases() {
    const w = Math.max(2, window.innerWidth), h = Math.max(2, window.innerHeight);
    if (env.w === w && env.h === h) return;
    env.w = canvas.width = clicks.width = w;
    env.h = canvas.height = clicks.height = h;
    state = null;
    env.wipe = true;
  }

  function step(dt) {
    env.t += dt * env.speed;
    env.pulses.forEach(p => { p.age += dt; });
    env.pulses = env.pulses.filter(p => p.age < PULSE);
    if (!state) { state = scene.make(); env.wipe = true; }
    if (scene.gl) drawGl(dt); else scene.draw(state, dt);
    env.wipe = false;
    drawClicks(dt);
  }

  function safeStep(dt) {
    try { step(dt); }
    catch (err) {
      console.warn('fondo animado:', err);
      if (gl && gl.isContextLost()) return;                                            // volverá solo
      if (scene && scene.gl && !glBroken) { glBroken = true; sceneId = ''; sync(); }   // sin WebGL: estrellas
      else off();
    }
  }

  function snapshot() {
    clearClicks();
    const steps = scene && !scene.gl && (env.wipe || !state) ? 150 : 1;
    for (let i = 0; i < steps && scene; i++) safeStep(0.033);
  }

  function frame(now) {
    raf = 0;
    if (!scene || paused()) return;
    if (now - last >= FRAME_MS - 2) {
      const dt = clamp((now - (last || now - 16)) / 1000, 0.001, 0.05);
      last = now;
      safeStep(dt);
    }
    if (scene && !raf) raf = requestAnimationFrame(frame);
  }

  function off() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    scene = null; sceneId = ''; state = null;
    env.pulses = [];
    host.classList.remove('fx');
    glCanvas.hidden = canvas.hidden = clicks.hidden = true;
  }

  function sync() {
    let id = root.getAttribute('data-wall') || '';
    if (glBroken && SCENES[id] && SCENES[id].gl) id = 'stars';
    const next = SCENES[id];
    if (!next) { if (scene) off(); return; }
    const changed = id !== sceneId;
    if (changed) {
      scene = next; sceneId = id; state = null;
      env.pulses = [];
      glCanvas.hidden = !next.gl;
      canvas.hidden = !!next.gl;
      glCanvas.classList.toggle('soft', !!next.soft);
      host.classList.add('fx');
    }
    fitCanvases();
    if (changed) options();
    if (paused()) {
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      if (changed || env.wipe) snapshot(); else clearClicks();   // en pausa, que no se vea vacío
    } else if (!raf) { last = 0; raf = requestAnimationFrame(frame); }
  }

  function restyle() {
    if (!scene) return;
    options();
    if (paused()) snapshot();
  }

  window.addEventListener('pointermove', ev => { env.mouse.x = ev.clientX; env.mouse.y = ev.clientY; env.mouse.on = true; }, { passive: true });
  document.addEventListener('pointerleave', () => { env.mouse.on = false; });
  window.addEventListener('blur', () => { env.mouse.on = false; });
  window.addEventListener('pointerdown', ev => { if (scene && ev.button === 0 && !still()) addPulse(ev.clientX, ev.clientY); }, { passive: true, capture: true });
  window.addEventListener('resize', () => { if (!scene) return; fitCanvases(); if (paused()) snapshot(); });
  window.addEventListener('bease-wall', () => { sync(); restyle(); });
  document.addEventListener('visibilitychange', sync);
  glCanvas.addEventListener('webglcontextlost', ev => { ev.preventDefault(); programs.clear(); });
  glCanvas.addEventListener('webglcontextrestored', () => { programs.clear(); restyle(); });
  new MutationObserver(sync).observe(root, { attributes: true, attributeFilter: ['data-wall', 'class'] });
  let look = '';
  new MutationObserver(() => {
    const now = (document.body.className.match(/theme-\S+/) || [''])[0] + '|' + document.body.style.cssText;
    if (now !== look) { look = now; restyle(); }
  }).observe(document.body, { attributes: true, attributeFilter: ['class', 'style'] });

  // para pruebas y miniaturas: dibuja n fotogramas ya, sin esperar al reloj, y devuelve el lienzo en uso
  window.BeaseWall = {
    scenes: Object.keys(SCENES),
    render(n) { for (let i = 0; i < n && scene; i++) safeStep(0.02); return scene ? (scene.gl ? glCanvas : canvas) : null; },
  };
  sync();
})();
