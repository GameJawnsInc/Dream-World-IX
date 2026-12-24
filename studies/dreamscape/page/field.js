// Counterpane in a browser: the field's own layers, moved and lit by the numbers that go into the game (field.json, written by
// ../make/page.py), and a small cloth figure to walk through them. One tick is the game's, 30 a second.
//
// Nothing here is the game: it is a model of how the game lays pictures over each other. ../make/pagetest.py holds it against
// the study's own player, picture by picture.
"use strict";
{
  const $ = s => document.querySelector(s);
  const TICKS = 30, SPEED = 34, STRIDE = 330, LAG = 0.85;             // ticks a second; world units a tick, a round of steps; the view's
  const NEAR = { mage: 200, cook: 176, dreamer: 152 };                // how close one gets to somebody
  const LOOKS_UP = { hand: 1, eye: 1, sheep: 1, needle: 1 };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = t => 0.5 - 0.5 * Math.cos(Math.PI * clamp(t, 0, 1));
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  let F, gl, prog, loc, sheets = [], uv, canvas, ready = false;

  // ------------------------------------------------------------------ the field's numbers
  const height = (x, z) => {
    const L = F.land, u = clamp((x - L.x0) / L.step, 0, L.up.length - 1.001), i = Math.floor(u);
    const [px, pz, pup, reach] = L.pinch;
    let y = mix(L.up[i], L.up[i + 1], u - i) + pup * Math.exp(-((Math.hypot((x - px) * 0.8, z - pz) / reach) ** 1.05));
    for (const [bx, bz, r] of L.buttons) y += 24 * clamp((r * 1.1 - Math.hypot(x - bx, z - bz)) / (r * 0.16), 0, 1);
    return y;
  };
  const project = (x, y, z) => {                                       // world -> canvas column, row, the engine's depth
    const [a, b, c] = F.cam.m.map(m => m[0] * x - m[1] * y + m[2] * z + m[3]);
    return [a * F.cam.proj / c + F.cam.canvas[0] / 2, F.cam.canvas[1] / 2 + b * F.cam.proj / c, c / 4 + F.cam.depth];
  };
  const viewOf = (x, z) => {                                           // the window's left column and top row for somebody who stands there
    const [c, r] = project(x, height(x, z) + F.cam.aim, z), [W, H] = F.cam.canvas, [w, h] = F.cam.window;
    return [clamp(c - w / 2, 0, W - w), clamp(r - h / 2, 0, H - h)];
  };
  const table = (t, tick) => {                                         // a tint or a way at a tick that may lie between two
    const n = t.length, i = Math.floor(tick) % n, f = tick - Math.floor(tick), a = t[i];
    return f ? a.map((v, k) => mix(v, t[(i + 1) % n][k], f)) : a;
  };

  // ------------------------------------------------------------------ drawing
  const VERTEX = `#version 300 es
    in vec2 a; uniform vec4 R, U, X; uniform mat3 M; out vec2 v, p;
    void main() {
      p = R.xy + a * R.zw; v = U.xy + a * U.zw;
      vec3 q = M * vec3(p.x - 199., 112. - p.y, X.z);
      gl_Position = vec4(q.xy * X.xy, 0., 1. - q.z * X.w);
    }`;
  const FRAGMENT = `#version 300 es
    precision highp float;
    in vec2 v, p; uniform sampler2D T; uniform vec4 K; uniform float B; out vec4 o;
    void main() {
      vec4 c = texture(T, v, B);
      vec2 d = min(p, vec2(398., 224.) - p) / fwidth(p);
      o = vec4(min(c.rgb * K.rgb, 1.), c.a * K.a) * clamp(min(d.x, d.y) + .5, 0., 1.);
    }`;

  function begin(cv) {
    canvas = cv;
    gl = cv.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
    if (!gl) return false;
    const shader = (type, text) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, text);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FRAGMENT));
    gl.bindAttribLocation(prog, 0, "a");
    gl.linkProgram(prog);
    gl.useProgram(prog);
    loc = Object.fromEntries(["R", "U", "X", "M", "K", "B"].map(n => [n, gl.getUniformLocation(prog, n)]));
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);                      // an added light has no alpha: then this adds
    return true;
  }

  async function load(name, tell) {                                    // the sheets of pictures, with every byte counted
    const files = F.sets[name].files, all = files.reduce((n, f) => n + f[3], 0);
    let have = 0;
    const blobs = await Promise.all(files.map(async ([src]) => {
      const r = await fetch(src);
      if (!r.ok) throw new Error(`${src}: ${r.status}`);
      const parts = [], rd = r.body.getReader();
      for (let q; !(q = await rd.read()).done;) { parts.push(q.value); have += q.value.length; tell(have, all); }
      return new Blob(parts, { type: "image/webp" });
    }));
    for (const b of blobs) {
      const im = new Image(), url = URL.createObjectURL(b);
      im.src = url;
      await im.decode();
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      sheets.push([t, im.naturalWidth, im.naturalHeight]);
      URL.revokeObjectURL(url);
      await new Promise(r => setTimeout(r));                           // let the page breathe between two big uploads
    }
    uv = F.sets[name].uv;
  }

  // how far apart the pictures stand when they are pulled apart: engine depth -> place in the stack. A light stays with what it lights.
  const PLATES = [[4000, -4.6], [3996, -4.6], [3990, -3.5], [3984, -3.5], [3980, -2.9], [3978, -2.6], [3920, -1.6], [3919, -1.6], [3915, -1], [3912, -1],
                  [3910, -0.6], [3905, 0], [3886, 0], [1434, 0.5], [1392, 0.5], [1373, 1.1], [1289, 1.1], [1281, 1.8], [1245, 1.8], [1243, 2.5], [1136, 2.5],
                  [1132, 3.2], [1071, 3.2], [480, 4.4], [450, 4.6]], PIVOT = 0.9;
  const plate = z => {
    let i = 1;
    while (i < PLATES.length - 1 && z < PLATES[i][0]) i++;
    const [a, p] = PLATES[i - 1], [b, q] = PLATES[i];
    return mix(p, q, clamp((a - z) / (a - b), 0, 1));
  };

  let bound = -1;
  function quad(pic, x, y, sx, sy, z, apart, tint, add) {
    const [n, u, v, w, h] = uv[pic], [bx, by, bw, bh] = F.boxes[pic], [t, W, H] = sheets[n];
    const X = x + bx * sx, Y = y + by * sy, BW = bw * sx, BH = bh * sy;
    if (X > 398 || Y > 224 || X + BW < 0 || Y + BH < 0) return;
    if (bound !== n) { gl.bindTexture(gl.TEXTURE_2D, t); bound = n; }
    gl.uniform4f(loc.R, X, Y, BW, BH);
    gl.uniform4f(loc.U, u / W, v / H, w / W, h / H);
    gl.uniform4f(loc.X, apart.kx, apart.ky, apart.e ? (plate(z) + PIVOT) * apart.gap : 0, apart.f);
    gl.uniform4f(loc.K, tint[0], tint[1], tint[2], add ? 0 : 1);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  function spread(e, small = 0.66) {                                   // 0 one picture, 1 all of them apart
    const s = ease(e), k = mix(1, small, s), a = -0.6 * s, b = 0.2 * s, [ca, sa, cb, sb] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b)];
    gl.uniformMatrix3fv(loc.M, false, [ca, sb * sa, -cb * sa, 0, cb, sb, sa, -sb * ca, cb * ca]);
    return { e: s, kx: k / 199, ky: k / 112, gap: 62 * s, f: s / 1500 };
  }

  const WHITE = [1, 1, 1];
  let tall0;
  function figure(p) {                                                 // somebody who stands there: [z, draw]
    const y = height(p.x, p.z), [c, r, d] = project(p.x, y, p.z), k = (r - project(p.x, y + 350, p.z)[1]) / tall0;
    const all = F.dolls[p.doll], kind = p.kind || "s";
    let best = 0, off = 999;
    for (const q in all) {
      if (q[0] !== kind) continue;
      const f = parseInt(q.slice(1), 10), o = Math.abs((f - p.face + 384) % 256 - 128);
      if (o < off) { off = o; best = f; }
    }
    const key = `${kind}${best}` + (kind === "w" ? `_${p.step}` : "");
    return { z: d, c, r, k, pic: all[key], w: (p.doll === "cook" ? 23 : 17) * k };
  }

  // one picture of the window. s: { tick, left, top, asleep, shut, people, apart, white, dark }
  function draw(s) {
    gl.viewport(0, 0, canvas.width, canvas.height);
    const g = s.apart ? s.ground || [0.105, 0.062, 0.235] : [0, 0, 0], e = ease(s.apart || 0);
    gl.clearColor(g[0] * e, g[1] * e, g[2] * e, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform1f(loc.B, s.bias ?? -0.6);
    const apart = spread(s.apart || 0, s.small), whole = Math.floor(s.tick), folk = s.people.map(figure).sort((a, b) => b.z - a.z);
    const [mx, my] = F.middle;
    bound = -1;
    let i = 0;
    const until = z => {
      for (; i < folk.length && folk[i].z >= z; i++) {
        const q = folk[i];
        quad(F.shadow, q.c - s.left, q.r - s.top + 0.5, q.w, q.w, q.z + 1, apart, WHITE, 0);
        quad(q.pic, q.c - s.left, q.r - s.top, q.k, q.k, q.z, apart, WHITE, 0);
      }
    };
    for (const l of F.layers) {
      if (i < folk.length && folk[i].z > l.z) until(l.z + 1e-6);
      if (l.asleep && !s.asleep) continue;
      const pic = l.shutter ? l.pics[l.shutter[s.shut]] : l.film ? l.pics[l.film[(l.start + Math.floor(whole * l.rate / 256)) % l.film.length]] : l.pics[0];
      if (pic < 0) continue;
      let [x, y] = l.at;
      if (l.drift) {
        const n = l.drift.length, a = l.drift[whole % n], b = l.drift[(whole + 1) % n], f = s.tick - whole;
        const jump = l.runs && Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1]) > 40;
        x += jump ? a[0] : mix(a[0], b[0], f);
        y += jump ? a[1] : mix(a[1], b[1], f);
      }
      if (l.par) { x += l.par[0] * (s.left - mx); y += l.par[1] * (s.top - my); }
      quad(pic, x - s.left, y - s.top, 1, 1, l.z, apart, l.tint === undefined ? WHITE : table(F.tints[l.tint], s.tick).map(v => v / 128), l.add);
    }
    until(-1e9);
  }

  // ------------------------------------------------------------------ the ground
  let free, clear, spots;                                              // where one can stand; how far from the edge (cells); every cell's place on the canvas
  function survey() {
    const G = F.ground, raw = atob(G.bits), n = G.nx * G.nz;
    free = new Uint8Array(n);
    for (let i = 0; i < n; i++) free[i] = raw.charCodeAt(i >> 3) >> (i & 7) & 1;
    clear = new Float32Array(n);
    for (let i = 0; i < n; i++) clear[i] = free[i] ? 99 : 0;
    const at = (x, z) => x < 0 || z < 0 || x >= G.nx || z >= G.nz ? 0 : clear[z * G.nx + x];
    for (let z = 0; z < G.nz; z++) for (let x = 0; x < G.nx; x++) { const i = z * G.nx + x; if (clear[i]) clear[i] = Math.min(clear[i], at(x - 1, z) + 1, at(x, z - 1) + 1, at(x - 1, z - 1) + 1.4, at(x + 1, z - 1) + 1.4); }
    for (let z = G.nz - 1; z >= 0; z--) for (let x = G.nx - 1; x >= 0; x--) { const i = z * G.nx + x; if (clear[i]) clear[i] = Math.min(clear[i], at(x + 1, z) + 1, at(x, z + 1) + 1, at(x + 1, z + 1) + 1.4, at(x - 1, z + 1) + 1.4); }
    spots = [];
    for (let i = 0; i < n; i++) if (free[i]) {
      const x = G.x0 + (i % G.nx) * G.step, z = G.z0 + Math.floor(i / G.nx) * G.step, [c, r] = project(x, height(x, z), z);
      spots.push([c, r, x, z]);
    }
  }
  const cell = (x, z) => {
    const G = F.ground, i = Math.round((x - G.x0) / G.step), j = Math.round((z - G.z0) / G.step);
    return i < 0 || j < 0 || i >= G.nx || j >= G.nz ? -1 : j * G.nx + i;
  };
  const folkNow = () => F.people.filter(p => p.night === null || p.night === +me.asleep);
  const taken = (x, z) => folkNow().some(p => Math.hypot(p.x - x, p.z - z) < NEAR[p.doll])
    || (me.asleep && Math.hypot(F.story.hat.stand[0] - x, F.story.hat.stand[1] - z) < 198);
  const open = (x, z) => { const i = cell(x, z); return i >= 0 && free[i] && !taken(x, z); };
  const sees = (a, b) => {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 14);
    for (let i = 1; i < n; i++) if (!open(mix(a[0], b[0], i / n), mix(a[1], b[1], i / n))) return false;
    return true;
  };

  function nearestOpen(x, z) {
    let best = null, d = 1e9;
    for (const q of spots) { const e = Math.hypot(q[2] - x, q[3] - z); if (e < d && !taken(q[2], q[3])) { d = e; best = [q[2], q[3]]; } }
    return best;
  }

  const X = i => F.ground.x0 + (i % F.ground.nx) * F.ground.step, Z = i => F.ground.z0 + Math.floor(i / F.ground.nx) * F.ground.step;
  function flood(from, b = -1) {                                       // the cheapest way over the cells to one of them (A*), or to them all
    const G = F.ground, N = G.nx * G.nz, a = cell(...nearestOpen(...from));
    const cost = new Float32Array(N).fill(1e9), back = new Int32Array(N).fill(-1), heap = [[0, a]];
    const blocked = new Uint8Array(N);
    for (let i = 0; i < N; i++) blocked[i] = !free[i] || taken(X(i), Z(i)) ? 1 : 0;
    const push = v => { let i = heap.push(v) - 1; for (let p; i && heap[p = i - 1 >> 1][0] > v[0]; i = p) heap[i] = heap[p]; heap[i] = v; };
    const pop = () => {
      const top = heap[0], v = heap.pop();
      if (heap.length) { let i = 0; for (let c; (c = 2 * i + 1) < heap.length; i = c) { if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++; if (heap[c][0] >= v[0]) break; heap[i] = heap[c]; } heap[i] = v; }
      return top;
    };
    cost[a] = 0;
    while (heap.length) {
      const [, i] = pop();
      if (i === b) break;
      const x = i % G.nx, z = Math.floor(i / G.nx);
      for (let dz = -1; dz < 2; dz++) for (let dx = -1; dx < 2; dx++) {
        const u = x + dx, w = z + dz, j = w * G.nx + u;
        if ((!dx && !dz) || u < 0 || w < 0 || u >= G.nx || w >= G.nz || blocked[j] || (dx && dz && (blocked[z * G.nx + u] || blocked[w * G.nx + x]))) continue;
        const c = cost[i] + Math.hypot(dx, dz) * (1 + 2 * Math.exp(-clear[j] / 2));
        if (c < cost[j] - 1e-6) { cost[j] = c; back[j] = i; push([b < 0 ? c : c + Math.hypot(u - b % G.nx, w - Math.floor(b / G.nx)), j]); }
      }
    }
    return { a, cost, back };
  }
  function trace({ a, back }, b, from) {                               // ... and that way as corners, straight wherever one sees that far
    const cells = [];
    for (let i = b; i >= 0; i = back[i]) cells.push([X(i), Z(i)]);
    if (cells.length < 2 && a !== b) return [];
    cells.reverse();
    const out = [];
    for (let i = 0, p = from; i < cells.length;) {
      let j = Math.min(cells.length - 1, i + 60);
      while (j > i && !sees(p, cells[j])) j--;
      out.push(p = cells[j]);
      i = j + 1;
    }
    return out;
  }
  const way = (from, to) => { const b = cell(...nearestOpen(...to)); return trace(flood(from, b), b, from); };

  // ------------------------------------------------------------------ whoever dreams it
  const me = { x: 0, z: 0, face: 0, far: 0, kind: "s", path: [], then: null, round: null, wait: 0, asleep: false, woke: false, shown: true, shut: 0 };
  const eye = { x: 0, y: 0 };                                          // the window's left column and top row
  const last = { x: 0, z: 0, ex: 0, ey: 0 };
  let tick = 0, script = null, white = 0, held = false, keys = new Set(), pointer = null, apartWant = 0, apart = 0;
  const facing = (dx, dz) => ((Math.round(Math.atan2(-dx, -dz) / (2 * Math.PI) * 256) % 256) + 256) % 256;

  function put(x, z, face) {
    Object.assign(me, { x, z, face, path: [], then: null, round: null, kind: "s" });
    Object.assign(last, { x, z });
  }
  function lookThere() { [eye.x, eye.y] = viewOf(me.x, me.z); last.ex = eye.x; last.ey = eye.y; }

  function along(go) {                                                 // on, along the way that was found
    while (go > 0 && me.path.length) {
      const [x, z] = me.path[0], d = Math.hypot(x - me.x, z - me.z);
      if (d > 24) me.face = facing(x - me.x, z - me.z);
      if (d <= go) { me.x = x; me.z = z; me.path.shift(); go -= d; } else { me.x += (x - me.x) / d * go; me.z += (z - me.z) / d * go; go = 0; }
    }
    me.far += SPEED;
    me.kind = "w";
  }
  function beyond(dx) {                                                // what stands in the road ahead: a way round it, to free ground behind it
    let s = 30;
    while (s <= 600 && open(me.x + dx * s, me.z)) s += 30;
    if (s > 600) return [];
    const from = [me.x, me.z], f = flood(from), end = s + 1700;
    let best = -1, least = 4000;
    for (; s < end; s += 30) {
      const i = cell(me.x + dx * s, me.z), more = i < 0 ? 1e9 : f.cost[i] * F.ground.step - 0.7 * s;
      if (more < least && clear[i] >= 2) { least = more; best = i; }
    }
    return best < 0 ? [] : trace(f, best, from);
  }

  function step() {                                                    // one of the game's ticks
    Object.assign(last, { x: me.x, z: me.z, ex: eye.x, ey: eye.y });
    if (!held) tick++;
    if (script) { if (script.next().done) script = null; return; }
    if (saying || asking) { me.kind = me.lift ? "u" : "s"; follow(); return; }
    let dx = 0, dz = 0, go = SPEED;
    if (keys.has("left")) dx--;
    if (keys.has("right")) dx++;
    if (keys.has("up")) dz++;
    if (keys.has("down")) dz--;
    const want = dx || dz ? 3 * dx + dz : null;
    if (me.want !== want) { me.want = want; me.wait = 0; if (me.round !== null) { me.path = []; me.round = null; } }
    if (want !== null && !dz && me.round === null && me.wait-- <= 0) { // along the road he sees what stands there, and goes round it
      me.path = beyond(dx);
      me.then = null;
      if (me.path.length) me.round = want; else me.wait = 12;
    }
    if (want !== null && me.round === null) {
      me.path = []; me.then = null;
      const a = Math.atan2(dz, dx);
      me.face = facing(dx, dz);
      me.kind = "s";
      for (const t of [0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05]) {      // and glides along what he meets at a slant
        const u = a + t * (me.side || 1), k = go * Math.max(0.5, Math.cos(t)), x = me.x + Math.cos(u) * k, z = me.z + Math.sin(u) * k;
        if (open(x, z)) { me.x = x; me.z = z; me.far += k; me.kind = "w"; if (t < 0) me.side = -(me.side || 1); break; }
      }
    }
    if (me.path.length) {
      along(go);
      if (!me.path.length) { me.kind = me.round === null ? "s" : "w"; me.round = null; const t = me.then; me.then = null; if (t) t(); }
    } else if (want === null) me.kind = "s";
    follow();
  }
  function follow() {
    const [x, y] = viewOf(me.x, me.z);
    eye.x = eye.x * LAG + x * (1 - LAG);
    eye.y = eye.y * LAG + y * (1 - LAG);
  }

  // ------------------------------------------------------------------ what there is to look at
  const inside = (zone, x, z) => {
    let odd = false;
    for (let i = 0, j = zone.length - 1; i < zone.length; j = i++) {
      const [ax, az] = zone[i], [bx, bz] = zone[j];
      if ((az > z) !== (bz > z) && x < (bx - ax) * (z - az) / (bz - az) + ax) odd = !odd;
    }
    return odd;
  };
  const names = { mage: "Black Mage", cook: "Quina", dreamer: "" };
  function here(x = me.x, z = me.z) {
    const S = F.story;
    if (inside(S.bed.zone, x, z)) return { bed: true, face: 164 };
    if (me.asleep && inside(S.hat.zone, x, z)) return { say: S.hat.say, to: S.hat.stand, long: 2200 };
    for (const p of folkNow()) if (Math.hypot(p.x - x, p.z - z) < NEAR[p.doll] + 130)
      return { say: me.woke && p.later ? p.later : p.say, by: p, who: names[p.doll], to: [p.x, p.z] };
    for (const l of F.looks) if (inside(l.zone, x, z)) return thing(l);
    return null;
  }

  let saying = null, asking = false, after = null;
  const elSay = $("#say"), elAsk = $("#ask"), elBed = $("#bed"), elWhite = $("#white");
  function say(rows, who, by, then) {
    saying = { by }; after = then || null;
    elSay.replaceChildren();
    if (who) { const b = document.createElement("b"); b.textContent = who; elSay.append(b); }
    for (const t of rows) { const p = document.createElement("span"); p.textContent = t; elSay.append(p); }
    elSay.hidden = false;
  }
  function hush() { saying = null; me.lift = false; elSay.hidden = true; const t = after; after = null; if (t) t(); }
  const thing = l => ({ say: l.say, face: l.face, to: l.foot, up: LOOKS_UP[l.name] });
  function look(h = here()) {
    if (script) return;
    if (saying) return hush();
    if (asking || !h) return;
    if (h.to) me.face = facing(h.to[0] - me.x, h.to[1] - me.z); else if (h.face !== undefined) me.face = h.face;
    me.path = []; me.round = null;
    if (h.bed) { asking = true; elBed.hidden = false; elBed.querySelector("button").focus({ preventScroll: true }); return; }
    me.lift = !!h.up;
    say(h.say, h.who, h.by);
  }

  // ------------------------------------------------------------------ the night turns over
  const pause = function* (n) { for (let i = 0; i < n; i++) yield; };
  function* panTo(mark, frames) {
    const a = [eye.x, eye.y], b = viewOf(...F.story.marks[mark]);
    for (let k = 1; k <= frames; k++) { const t = ease(k / frames); eye.x = mix(a[0], b[0], t); eye.y = mix(a[1], b[1], t); yield; }
  }
  function* lieDown() {
    const S = F.story, down = !me.asleep;
    me.kind = "s"; me.face = 164;
    for (let k = 1; k <= 3; k++) { me.shut = down ? k : 3 - k; yield* pause(8); }
    yield* pause(14);
    for (let k = 1; k <= 24; k++) { white = k / 24; yield; }
    turn(down);
    if (!down) me.woke = true;
    tick = 0; tune.again();
    const [x, z, f] = S.beside;
    put(x, z, f); lookThere();
    me.shown = !down;                                                  // the one who stays behind stands there now
    const [first] = S.way;
    for (let k = 1; k <= first[1]; k++) { white = Math.max(0, 1 - k / 26); yield; }
    let n = 0;
    for (const [what, frames] of S.way.slice(1)) {
      if (what === "player") continue;
      if (calm.matches) { put(...S.spawn); me.shown = true; for (let k = 1; k <= 12; k++) { white = k / 12; yield; } lookThere(); for (let k = 1; k <= 12; k++) { white = 1 - k / 12; yield; } break; }
      if (what === "wait") yield* pause(frames); else yield* panTo(what, frames);
      if (!n++) { put(...S.spawn); me.shown = true; }
    }
    yield* pause(12);
    say(down ? S.slept : S.woke, "", null);
  }
  function turn(asleep) {
    me.asleep = asleep; me.shut = asleep ? 3 : 0;
    document.documentElement.classList.toggle("asleep", asleep);
    for (const b of document.querySelectorAll("[data-night]")) b.setAttribute("aria-pressed", String(+b.dataset.night === +asleep));
  }

  // ------------------------------------------------------------------ the tune
  const tune = {
    on: false, ctx: null, buffer: null, node: null, gain: null, t0: 0, FROM: 14.2, LONG: 54,           // seconds: any 54 after the opening join
    async toggle() {
      this.on = !this.on;
      const A = window.AudioContext || window.webkitAudioContext;
      if (this.on && !this.ctx) {
        this.ctx = new A();
        this.gain = this.ctx.createGain();
        this.gain.connect(this.ctx.destination);
      }
      if (this.on) {
        this.ctx.resume();
        if (!this.buffer) {
          const data = await (await fetch("tune.mp3")).arrayBuffer();
          this.buffer = await new Promise((ok, no) => this.ctx.decodeAudioData(data, ok, no));
        }
        if (this.on && !this.node) this.again();
      }
      if (this.gain) this.gain.gain.setTargetAtTime(this.on ? 0.9 : 0, this.ctx.currentTime, 0.12);
      return this.on;
    },
    again() {                                                          // it begins with the room
      if (!this.buffer) return;
      if (this.node) try { this.node.stop(this.ctx.currentTime + 0.4); } catch { /* it had not begun */ }
      const n = this.ctx.createBufferSource();
      n.buffer = this.buffer; n.loop = true; n.loopStart = this.FROM; n.loopEnd = this.FROM + this.LONG;
      n.connect(this.gain); n.start();
      this.node = n; this.t0 = this.ctx.currentTime;
    },
    round() {                                                          // how far round its circle it is, 0..1, or null
      if (!this.on || !this.node) return null;
      const t = this.ctx.currentTime - this.t0, BAR = 2.25, intro = 2 * BAR;
      return t < intro ? 0 : (t - intro) % this.LONG / this.LONG;
    },
  };

  // ------------------------------------------------------------------ the stage
  const stage = $("#stage"), listeners = [];
  let foot = [0, 0], scale = 3, size = [0, 0], before = 0, owed = 0, visible = true, stopped = false;

  function fit() {
    const r = stage.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 3), w = Math.min(Math.round(r.width * d), 2048);
    size = [r.width, r.height];
    scale = r.width / F.cam.window[0];
    canvas.width = w;
    canvas.height = Math.round(w * F.cam.window[1] / F.cam.window[0]);
  }
  function frame(now) {
    if (stopped) return;
    requestAnimationFrame(frame);
    if (!visible) { before = now; return; }
    owed += clamp((now - before) / 1000, 0, 0.2) * TICKS;                                       // the first frame's time may lie before the start
    before = now;
    while (owed >= 1) { owed--; step(); }
    apart += (apartWant - apart) * (calm.matches ? 1 : 0.14);
    if (Math.abs(apart - apartWant) < 0.002) apart = apartWant;
    const f = owed, x = mix(last.x, me.x, f), z = mix(last.z, me.z, f), left = mix(last.ex, eye.x, f), top = mix(last.ey, eye.y, f);
    const people = folkNow().map(p => ({ doll: p.doll, x: p.x, z: p.z, face: saying && saying.by === p ? facing(x - p.x, z - p.z) : p.face }));
    if (me.shown) people.push({ doll: "dreamer", x, z, face: me.face, kind: me.kind, step: Math.floor(me.far / STRIDE * 8) % 8 });
    draw({ tick: held ? tick : tick + f, left, top, asleep: me.asleep, shut: me.shut, people, apart });
    hud(x, z, left, top);
    foot = project(x, height(x, z), z);
    for (const fn of listeners) fn({ left, top, foot });
  }

  function hud(x, z, left, top) {                                      // the labels stand where the people stand
    elWhite.style.opacity = white;
    const h = !saying && !asking && !script && !apart && me.shown ? here() : null;
    elAsk.hidden = !h || (h.to && me.path.length > 0);
    const at = (px, pz, up) => { const [c, r] = project(px, height(px, pz) + up, pz); return [(c - left) * scale, (r - top) * scale]; };
    if (!elAsk.hidden) { const [a, b] = at(x, z, 400); elAsk.style.transform = `translate(${a}px, ${b}px) translate(-50%, -100%)`; }
    if (saying) {
      const by = saying.by, [a, b] = by ? at(by.x, by.z, by.tall + 20) : at(x, z, 400), w = elSay.offsetWidth, g = elSay.offsetHeight;
      const u = clamp(a - w / 2, 8, Math.max(8, size[0] - w - 8)), v = clamp(b - g - 4, 8, Math.max(8, size[1] - g - 8));
      elSay.style.transform = `translate(${u}px, ${v}px)`;
    }
  }

  function walkTo(c, r) {                                              // a place on the canvas -> somebody, something, or the ground nearest to it
    const p = folkNow().find(q => { const y = height(q.x, q.z), [a, b] = project(q.x, y, q.z), t = project(q.x, y + q.tall, q.z)[1]; return Math.abs(c - a) < 16 && r > t - 6 && r < b + 6; });
    const meant = !p && [F.story.bed, ...F.looks].find(l => {
      const [x, y] = l.par ? [c - l.par * (eye.x - F.middle[0]), r - l.par * (eye.y - F.middle[1])] : [c, r];
      return inside(l.poly, x, y);
    });
    let to = null, d = 1e9;
    const nearest = cost => { for (const q of spots) { const e = cost(q); if (e < d && !taken(q[2], q[3])) { d = e; to = [q[2], q[3]]; } } };
    if (p) {
      const a = Math.atan2(me.z - p.z, me.x - p.x), n = NEAR[p.doll] + 40;
      to = nearestOpen(p.x + Math.cos(a) * n, p.z + Math.sin(a) * n);
    } else if (meant) nearest(q => inside(meant.zone, q[2], q[3]) ? Math.hypot(q[2] - me.x, q[3] - me.z) + (clear[cell(q[2], q[3])] < 2 ? 80 : 0) : 1e9);
    else nearest(q => (q[0] - c) ** 2 + ((q[1] - r) * 1.6) ** 2);
    if (!to) return;
    me.round = null;
    me.path = way([me.x, me.z], to);
    me.then = p ? () => look() : meant ? () => look(meant === F.story.bed ? { bed: true, face: 164 } : thing(meant)) : null;
    if (!me.path.length && me.then) { const t = me.then; me.then = null; t(); }      // he is there already
  }
  const place = e => { const r = stage.getBoundingClientRect(); return [eye.x + (e.clientX - r.left) / scale, eye.y + (e.clientY - r.top) / scale]; };

  const KEYS = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down", KeyA: "left", KeyD: "right", KeyW: "up", KeyS: "down" };
  function controls() {
    addEventListener("keydown", e => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const on = document.activeElement, mine = on === stage, idle = on === document.body || on === null || mine;
      const k = KEYS[e.code];
      if (k && idle && (mine || e.code.startsWith("Key") || k === "left" || k === "right") && visible) {
        keys.add(k); e.preventDefault();
        if (saying) hush();
      } else if ((e.code === "Space" || e.code === "Enter") && mine && !e.repeat) { e.preventDefault(); look(); }
      else if (e.code === "Escape" && asking) answer(false);
    });
    addEventListener("keyup", e => { if (KEYS[e.code]) keys.delete(KEYS[e.code]); });
    addEventListener("blur", () => keys.clear());
    stage.addEventListener("pointerdown", e => {
      if (e.target.closest("button") || script || asking || e.button) return;
      stage.focus({ preventScroll: true });
      if (saying) { hush(); if (e.target.closest("#say")) return; }
      pointer = { id: e.pointerId, at: performance.now(), e, tap: e.pointerType === "touch" };
      if (!pointer.tap) walkTo(...place(e));
    });
    addEventListener("pointermove", e => { if (pointer && e.pointerId === pointer.id) pointer.e = e; });
    addEventListener("pointerup", e => {
      if (!pointer || e.pointerId !== pointer.id) return;
      if (pointer.tap && performance.now() - pointer.at < 260) walkTo(...place(e));
      pointer = null;
    });
    addEventListener("pointercancel", e => { if (pointer && e.pointerId === pointer.id) pointer = null; });
    setInterval(() => { if (pointer && performance.now() - pointer.at > 260 && !script && !saying && !asking) walkTo(...place(pointer.e)); }, 160);     // held down: he keeps coming
    elAsk.addEventListener("click", () => { look(); if (!asking) stage.focus({ preventScroll: true }); });
    elSay.addEventListener("click", hush);
    const [yes, no] = elBed.querySelectorAll("button");
    yes.addEventListener("click", () => answer(true));
    no.addEventListener("click", () => answer(false));
  }
  function answer(yes) {
    asking = false; elBed.hidden = true;
    stage.focus({ preventScroll: true });
    if (yes) script = lieDown();
  }

  // ------------------------------------------------------------------ from outside
  window.counterpane = {
    async start(tell) {
      F = await (await fetch("field.json")).json();
      const cv = $("#stage canvas");
      if (!begin(cv)) return false;
      const [mx, mz] = [0, F.story.marks.the_crest[1]], y = height(mx, mz);
      tall0 = project(mx, y, mz)[1] - project(mx, y + 350, mz)[1];
      fit();
      const phone = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 900;
      await load(phone ? "small" : "full", tell);
      survey();
      put(...F.story.spawn); lookThere(); turn(false);
      held = calm.matches;
      elBed.querySelector("p").replaceChildren(...F.story.bed.say.map(t => { const s = document.createElement("span"); s.textContent = t; return s; }));
      elBed.querySelectorAll("button").forEach((b, i) => { b.textContent = F.story.bed.options[i]; });
      new ResizeObserver(fit).observe(stage);
      const seen = new IntersectionObserver(([e]) => { visible = e.isIntersecting; });
      seen.observe(stage);
      cv.addEventListener("webglcontextlost", () => { stopped = true; dispatchEvent(new Event("counterpane-lost")); });
      controls();
      before = performance.now();
      requestAnimationFrame(frame);
      ready = true;
      say(F.story.first, "", null);
      return true;
    },
    get ready() { return ready; },
    get foot() { return foot; },
    get data() { return F; },
    get state() { return { me, eye, tick, script: !!script, saying: !!saying, asking }; },
    onFrame: fn => listeners.push(fn),
    look,
    goTo(col) {                                                        // put down on the road under a column of the canvas
      if (script || asking) return;
      if (saying) hush();
      const [, x, z] = F.stands.reduce((a, b) => Math.abs(b[0] - col) < Math.abs(a[0] - col) ? b : a);
      put(x, z, me.face); lookThere();
    },
    night(asleep) { if (!script && !asking) { if (saying) hush(); turn(asleep); if (!open(me.x, me.z)) { const [x, z] = nearestOpen(me.x, me.z); put(x, z, me.face); } } },
    hold(still) { held = still; },
    get held() { return held; },
    pull(e) { apartWant = clamp(e, 0, 1); if (e && saying) hush(); },
    tune,
    still(s) {                                                         // one picture, for the test and the page's own pictures
      stopped = true;
      if (s.size) [canvas.width, canvas.height] = s.size;
      draw({ tick: 0, asleep: false, shut: 0, people: [], apart: 0, ...s });
    },
  };
}
