"use strict";
// NBodyForge viewer: plain WebGL, no libraries, no build step.
// Receives binary frames from nbodyforge_server (see src/server/server.cpp for the format).

const $ = (id) => document.getElementById(id);
const HW = Math.max(1, navigator.hardwareConcurrency || 8);

// ------------------------------------------------------------------ state
const state = { ic: "plummer", paused: false, yaw: 0.6, pitch: 0.35, dist: 4.5, trails: false, tree: false, speedColor: true };
const panels = [0, 1].map((i) => ({ i, canvas: $("c" + i), gl: null, n: 0, buf: null, boxBuf: null, boxCount: 0, dirty: false,
  stats: null, frames: 0, fps: 0, lastFpsT: performance.now(), hist: [], lastHist: 0, speedMax: 1, hasData: false, energyExact: true }));
let ws = null, raceBars = [];
const DIST_FOR_IC = { plummer: 4.5, disk: 4.5, collision: 9, uniform: 4.5 };

// ------------------------------------------------------------------ WebGL
const VS = `attribute vec4 a; uniform mat4 uMVP; uniform float uSize; uniform float uSpeedScale; varying float vS;
void main(){ vec4 p = uMVP*vec4(a.xyz,1.0); gl_Position = p; gl_PointSize = clamp(uSize/ max(p.w,0.1), 2.0, 40.0); vS = a.w*uSpeedScale; }`;
const FS = `precision mediump float; varying float vS; uniform float uAlpha; uniform float uMono;
void main(){
  vec2 c = gl_PointCoord-0.5; float r2 = dot(c,c)*4.0; if(r2>1.0) discard;
  float halo = exp(-r2*5.0)*0.34;
  float body = exp(-r2*15.0)*0.72;
  float core = exp(-r2*52.0)*0.95;
  float light = halo + body + core;
  vec3 cold = vec3(0.48,0.67,1.0), mid = vec3(0.91,0.94,1.0), hot = vec3(1.0,0.72,0.43);
  float s = clamp(vS,0.0,1.0); vec3 col = s<0.5 ? mix(cold,mid,s*2.0) : mix(mid,hot,(s-0.5)*2.0);
  col = mix(col, vec3(1.0,0.82,0.62), uMono);
  vec3 radiance = col*(halo*0.82 + body*0.95 + core*1.25) + vec3(core*0.28);
  gl_FragColor = vec4(radiance*uAlpha, light*uAlpha);
}`;
const LVS = `attribute vec3 a; uniform mat4 uMVP; void main(){ gl_Position = uMVP*vec4(a,1.0); }`;
const LFS = `precision mediump float; void main(){ gl_FragColor = vec4(0.2,1.0,0.5,0.35); }`;
const QVS = `attribute vec2 a; void main(){ gl_Position = vec4(a,0.0,1.0); }`;
const QFS = `precision mediump float; uniform float uFade; void main(){ gl_FragColor = vec4(0.0,0.0,0.0,uFade); }`;

function program(gl, vs, fs) {
  const mk = (t, s) => { const sh = gl.createShader(t); gl.shaderSource(sh, s); gl.compileShader(sh); if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(sh)); return sh; };
  const p = gl.createProgram(); gl.attachShader(p, mk(gl.VERTEX_SHADER, vs)); gl.attachShader(p, mk(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) console.error(gl.getProgramInfoLog(p));
  return p;
}
panels.forEach((P) => {
  const gl = P.gl = P.canvas.getContext("webgl", { preserveDrawingBuffer: true, antialias: true, alpha: false });
  if (!gl) { alert("WebGL is not available in this browser."); return; }
  P.prog = program(gl, VS, FS); P.lprog = program(gl, LVS, LFS); P.qprog = program(gl, QVS, QFS);
  P.buf = gl.createBuffer(); P.boxBuf = gl.createBuffer(); P.quad = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, P.quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
});

function mat4Mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; } return o; }
function perspective(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2), m = new Float32Array(16); m[0] = t / asp; m[5] = t; m[10] = (f + n) / (n - f); m[11] = -1; m[14] = 2 * f * n / (n - f); return m; }
function lookAt(e, c, u) {
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); }, dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const z = norm(sub(e, c)), x = norm(cross(u, z)), y = cross(z, x);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1]);
}
function mvp(P) {
  const cp = Math.cos(state.pitch), eye = [state.dist * cp * Math.sin(state.yaw), state.dist * Math.sin(state.pitch), state.dist * cp * Math.cos(state.yaw)];
  return mat4Mul(perspective(0.9, P.canvas.width / P.canvas.height, 0.05, 200), lookAt(eye, [0, 0, 0], [0, 1, 0]));
}

function draw(P) {
  const gl = P.gl, c = P.canvas;
  const w = Math.floor(c.clientWidth * devicePixelRatio), h = Math.floor(c.clientHeight * devicePixelRatio);
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); }
  gl.viewport(0, 0, c.width, c.height); gl.enable(gl.BLEND);
  if (state.trails) {  // fade the previous image a little instead of clearing it
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.useProgram(P.qprog);
    gl.uniform1f(gl.getUniformLocation(P.qprog, "uFade"), 0.06);
    gl.bindBuffer(gl.ARRAY_BUFFER, P.quad); const q = gl.getAttribLocation(P.qprog, "a"); gl.enableVertexAttribArray(q); gl.vertexAttribPointer(q, 2, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.disableVertexAttribArray(q);
  } else { gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); }
  if (!P.n) return;
  const M = mvp(P);
  gl.blendFunc(gl.ONE, gl.ONE);  // additive: overlapping stars add up -> glow
  gl.useProgram(P.prog);
  gl.uniformMatrix4fv(gl.getUniformLocation(P.prog, "uMVP"), false, M);
  const n = P.n, alpha = Math.min(0.9, Math.max(0.1, 12.0 / Math.sqrt(n)));
  gl.uniform1f(gl.getUniformLocation(P.prog, "uSize"), 29.0 * devicePixelRatio * Math.min(1.35, Math.max(0.62, Math.sqrt(5000 / n))));
  gl.uniform1f(gl.getUniformLocation(P.prog, "uAlpha"), alpha);
  gl.uniform1f(gl.getUniformLocation(P.prog, "uSpeedScale"), 1 / P.speedMax);
  gl.uniform1f(gl.getUniformLocation(P.prog, "uMono"), state.speedColor ? 0 : 1);
  gl.bindBuffer(gl.ARRAY_BUFFER, P.buf);
  const a = gl.getAttribLocation(P.prog, "a"); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 4, gl.FLOAT, false, 16, 0);
  gl.drawArrays(gl.POINTS, 0, n); gl.disableVertexAttribArray(a);
  if (state.tree && P.i === 1 && P.boxCount > 0) {
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE); gl.useProgram(P.lprog);
    gl.uniformMatrix4fv(gl.getUniformLocation(P.lprog, "uMVP"), false, M);
    gl.bindBuffer(gl.ARRAY_BUFFER, P.boxBuf);
    const l = gl.getAttribLocation(P.lprog, "a"); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 3, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.LINES, 0, P.boxCount * 24); gl.disableVertexAttribArray(l);
  }
}

// ------------------------------------------------------------------ network
function connect() {
  ws = new WebSocket("ws://" + location.host + "/ws");
  ws.binaryType = "arraybuffer";
  ws.onopen = () => { $("conn").textContent = "connected"; $("conn").className = "pill good"; start(); };
  ws.onclose = () => { $("conn").textContent = "disconnected - reload"; $("conn").className = "pill bad"; setTimeout(connect, 2000); };
  ws.onmessage = (ev) => { if (typeof ev.data === "string") onText(JSON.parse(ev.data)); else onBinary(ev.data); };
}
function send(s) { if (ws && ws.readyState === 1) ws.send(s); }

function onBinary(buf) {
  const u = new Uint32Array(buf, 0, 3);
  if (u[0] === 0x3146424E) {            // 'NBF1' frame
    const P = panels[u[1]], n = u[2], f = new Float32Array(buf, 16, 5);
    P.n = n; P.stats = { step: new Uint32Array(buf, 12, 1)[0], ms: f[0], gflops: f[1], eff: f[2], speedup: f[3], drift: f[4] };
    const data = new Float32Array(buf, 36, n * 4);
    // normalise speed colours to the 95th percentile of a sample (stable, cheap)
    if (P.stats.step % 20 === 1 || !P.hasData) { const s = []; for (let k = 3; k < n * 4; k += 4 * Math.max(1, (n / 500) | 0)) s.push(data[k]); s.sort((x, y) => x - y); P.speedMax = Math.max(1e-6, s[Math.floor(s.length * 0.95)] || 1); }
    const gl = P.gl; gl.bindBuffer(gl.ARRAY_BUFFER, P.buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
    P.hasData = true; P.dirty = true; P.frames++;
    const now = performance.now();
    if (now - P.lastHist > 1000) { P.hist.push(P.stats.drift); if (P.hist.length > 120) P.hist.shift(); P.lastHist = now; }
  } else if (u[0] === 0x3154424E) {     // 'NBT1' octree boxes
    const P = panels[u[1]], count = u[2], b = new Float32Array(buf, 12, count * 4), v = new Float32Array(count * 24 * 3);
    const E = [[0, 1], [1, 3], [3, 2], [2, 0], [4, 5], [5, 7], [7, 6], [6, 4], [0, 4], [1, 5], [2, 6], [3, 7]];
    for (let k = 0; k < count; k++) {
      const cx = b[4 * k], cy = b[4 * k + 1], cz = b[4 * k + 2], h = b[4 * k + 3];
      const corner = (i) => [cx + (i & 1 ? h : -h), cy + (i & 2 ? h : -h), cz + (i & 4 ? h : -h)];
      E.forEach((e, j) => { const p = corner(e[0]), q = corner(e[1]); v.set(p, (k * 12 + j) * 6); v.set(q, (k * 12 + j) * 6 + 3); });
    }
    P.boxCount = count; P.gl.bindBuffer(P.gl.ARRAY_BUFFER, P.boxBuf); P.gl.bufferData(P.gl.ARRAY_BUFFER, v, P.gl.DYNAMIC_DRAW); P.dirty = true;
  }
}

function onText(m) {
  if (m.type === "info") $("status").textContent = m.msg;
  else if (m.type === "error") { $("status").textContent = "ERROR: " + m.msg; $("status").style.color = "#ff5d6c"; }
  else if (m.type === "energy") panels[m.panel].energyExact = m.exact;
  else if (m.type === "race") { raceBars.push(m); drawRace(); $("status").textContent = "race: " + m.threads + " thread(s) done"; }
  else if (m.type === "race_done") { $("status").textContent = "race finished - click Reset to resume the simulation"; }
}

// ------------------------------------------------------------------ controls
function nFromSlider(v) { const n = 1000 * Math.pow(200, v / 100); return n < 10000 ? Math.round(n / 100) * 100 : Math.round(n / 1000) * 1000; }
function cfg() {
  return { n: nFromSlider(+$("nSlider").value), engine: $("engine").value, threads: +$("thSlider").value, theta: (+$("thetaSlider").value / 100).toFixed(2),
    dt: (+$("dtSlider").value / 1000).toFixed(3), ic: state.ic };
}
function labels() {
  const c = cfg();
  $("nLabel").textContent = c.n.toLocaleString("en").replace(/,/g, " "); $("thLabel").textContent = c.threads; $("thetaLabel").textContent = c.theta; $("dtLabel").textContent = c.dt;
  $("nWarn").textContent = c.n > 100000 ? "Very high N: only tree/AVX2 engines are usable; the browser may lag." : c.n > 30000 ? "High N: the E0 baseline panel is disabled (too slow); speedup is estimated." : "";
  $("rtitle").innerHTML = $("engine").selectedOptions[0].textContent.replace(/ \(.*/, "") + " <span>chosen engine</span>";
}
let timer = null;
function start() {
  labels(); const c = cfg(); state.dist = DIST_FOR_IC[c.ic] || 4.5;
  panels.forEach((P) => { P.n = 0; P.hasData = false; P.hist = []; P.boxCount = 0; P.stats = null; });
  $("status").textContent = ""; $("status").style.color = ""; $("racePanel").hidden = true; state.paused = false; $("pause").textContent = "Pause";
  send(`start n=${c.n} ic=${c.ic} engine=${c.engine} threads=${c.threads} theta=${c.theta} dt=${c.dt} tree=${state.tree ? 1 : 0}`);
}
function deferred() { labels(); clearTimeout(timer); timer = setTimeout(start, 450); }

$("thSlider").max = Math.max(16, HW); $("thSlider").value = Math.min(HW, 8);
["nSlider", "thSlider", "thetaSlider", "dtSlider"].forEach((id) => $(id).addEventListener("input", deferred));
$("engine").addEventListener("change", start);
document.querySelectorAll("button.ic").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("button.ic").forEach((x) => x.classList.remove("active")); b.classList.add("active"); state.ic = b.dataset.ic; start();
}));
$("reset").onclick = start;
$("pause").onclick = () => { state.paused = !state.paused; send(state.paused ? "pause" : "resume"); $("pause").textContent = state.paused ? "Resume" : "Pause"; };
$("trails").onchange = (e) => { state.trails = e.target.checked; panels.forEach((P) => { P.gl.clearColor(0, 0, 0, 1); P.gl.clear(P.gl.COLOR_BUFFER_BIT); }); };
$("tree").onchange = (e) => { state.tree = e.target.checked; send("tree " + (state.tree ? 1 : 0)); };
$("speedColor").onchange = (e) => { state.speedColor = e.target.checked; };
$("race").onclick = () => {
  const c = cfg(), mpi = ["E7", "E8", "E9"].includes(c.engine), eng = mpi ? "E5" : c.engine, n = Math.min(c.n, 30000), ts = [1, 2, 4, 8, 16].filter((t) => t <= Math.max(1, HW));
  raceBars = []; $("racePanel").hidden = false; drawRace();
  panels.forEach((P) => { P.n = 0; P.hasData = false; });
  $("status").textContent = `scaling race: engine ${eng}${mpi ? " (OpenMP engine used because the selection is an MPI engine)" : ""}, N=${n}, threads ${ts.join(", ")} ...`;
  send(`race engine=${eng} n=${n} threads=${ts.join(",")}`);
};

// orbit + zoom (shared by both panels)
let drag = null;
panels.forEach((P) => {
  P.canvas.addEventListener("mousedown", (e) => { drag = [e.clientX, e.clientY]; });
  P.canvas.addEventListener("wheel", (e) => { e.preventDefault(); state.dist = Math.min(60, Math.max(0.8, state.dist * Math.exp(e.deltaY * 0.001))); panels.forEach((Q) => (Q.dirty = true)); }, { passive: false });
});
window.addEventListener("mouseup", () => { drag = null; });
window.addEventListener("mousemove", (e) => {
  if (!drag) return;
  state.yaw -= (e.clientX - drag[0]) * 0.006; state.pitch = Math.max(-1.5, Math.min(1.5, state.pitch + (e.clientY - drag[1]) * 0.006));
  drag = [e.clientX, e.clientY]; panels.forEach((Q) => { Q.dirty = true; if (state.trails) { Q.gl.clearColor(0, 0, 0, 1); Q.gl.clear(Q.gl.COLOR_BUFFER_BIT); } });
});

// ------------------------------------------------------------------ overlays + charts
function fmtG(x) { return x >= 100 ? x.toFixed(0) : x.toFixed(1); }
function updateOverlay() {
  const now = performance.now();
  panels.forEach((P) => {
    if (now - P.lastFpsT > 1000) { P.fps = P.frames * 1000 / (now - P.lastFpsT); P.frames = 0; P.lastFpsT = now; }
    const s = P.stats, o = $("o" + P.i);
    if (!s) { o.textContent = P.i === 0 && P.n === 0 ? "waiting for data..." : ""; return; }
    const bh = P.i === 1 && ($("engine").value === "E10" || $("engine").value === "E11");
    o.textContent = `steps/s  ${(1000 / s.ms).toFixed(1)}   (${s.ms.toFixed(1)} ms/step)\nGFLOP/s  ${fmtG(s.gflops)}${bh ? "   (N^2-equivalent: " + fmtG(s.eff) + ")" : ""}\nstream   ${P.fps.toFixed(0)} fps     step ${s.step}     N=${P.n}`;
    if (P.i === 1) $("speedup").innerHTML = `${s.speedup.toFixed(1)}&times;<small>vs E0 baseline${panels[0].stats ? " (live)" : " (estimated)"}</small>`;
    drawGraph(P);
  });
}
function drawGraph(P) {
  const g = $("g" + P.i).getContext("2d"), W = 260, H = 70; g.clearRect(0, 0, W, H);
  g.fillStyle = "#8b96c4"; g.font = "10px sans-serif"; g.fillText(P.energyExact ? "energy drift % (exact)" : "energy drift % (rough estimate)", 4, 11);
  const h = P.hist; if (h.length < 2) return;
  const m = Math.max(1e-4, ...h.map(Math.abs)); g.strokeStyle = "#3ddc97"; g.beginPath();
  h.forEach((v, k) => { const x = 4 + (W - 8) * k / (h.length - 1), y = H / 2 - (v / m) * (H / 2 - 14); k ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke();
  g.strokeStyle = "#1d2540"; g.beginPath(); g.moveTo(4, H / 2); g.lineTo(W - 4, H / 2); g.stroke();
  g.fillStyle = "#cfe0ff"; g.fillText(h[h.length - 1].toExponential(1) + " %", W - 70, 11);
}
function drawRace() {
  const c = $("raceCanvas"), g = c.getContext("2d"), W = c.width, H = c.height; g.clearRect(0, 0, W, H);
  if (!raceBars.length) return;
  const base = raceBars[0].stepsPerSec, max = Math.max(...raceBars.map((b) => Math.max(b.stepsPerSec, base * b.threads)));
  const bw = Math.min(110, (W - 80) / raceBars.length - 20);
  g.font = "15px sans-serif";
  raceBars.forEach((b, k) => {
    const x = 60 + k * (bw + 24), hh = (b.stepsPerSec / max) * (H - 70), ih = (base * b.threads / max) * (H - 70);
    g.fillStyle = "#ff9d2e"; g.fillRect(x, H - 36 - hh, bw, hh);
    g.strokeStyle = "#3ddc97"; g.setLineDash([5, 4]); g.beginPath(); g.moveTo(x - 4, H - 36 - ih); g.lineTo(x + bw + 4, H - 36 - ih); g.stroke(); g.setLineDash([]);
    g.fillStyle = "#dfe6ff"; g.textAlign = "center";
    g.fillText(`${b.threads} thr`, x + bw / 2, H - 14); g.fillText(`${b.stepsPerSec.toFixed(1)}/s  (${b.speedup.toFixed(1)}x)`, x + bw / 2, H - 42 - hh);
  });
  g.textAlign = "left"; g.fillStyle = "#8b96c4"; g.fillText("steps per second", 6, 16);
}

function loop() { panels.forEach((P) => { if (P.dirty) { draw(P); P.dirty = false; } }); updateOverlay(); requestAnimationFrame(loop); }
labels(); connect(); loop();
