"use strict";
const $ = (id) => document.getElementById(id);
const hex = (v, n = 4) => "$" + (v >>> 0).toString(16).toUpperCase().padStart(n, "0");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const q = new URLSearchParams(location.search);
let pid = null, project = q.get("project") || "", state = null, srcFile = null, srcCache = {}, cursorLine = null;
let running = false, busy = false, hwTab = "antic";

async function api(path, body, method) {
  const r = await fetch(path, {method: method || (body !== undefined ? "POST" : "GET"),
    headers: {"Content-Type": "application/json"}, body: body !== undefined ? JSON.stringify(body) : undefined});
  const t = r.headers.get("content-type") || "";
  const d = t.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error((d && d.error) || r.statusText);
  return d;
}
const cmd = (name, args) => api(`/api/sessions/${pid}/cmd/${name}`, args || {});
function msg(t, bad) { $("msg").textContent = t; $("msg").className = "status" + (bad ? " err" : ""); }

async function loadChoices() {
  const ps = await api("/api/projects");
  $("project").innerHTML = ps.map((p) => `<option ${p.name === project ? "selected" : ""}>${esc(p.name)}</option>`).join("");
  if (project) $("project").value = project;
  const ss = await api("/api/sessions");
  $("session").innerHTML = '<option value="">session…</option>' + ss.map((s) =>
    `<option value="${s.pid}">pid ${s.pid} · ${esc((s.program || "").split("/").pop())}</option>`).join("");
}

async function attach() {
  project = $("project").value;
  msg("starting…");
  const r = await api("/api/debug/attach", {project, debug: $("debugbuild").checked});
  pid = r.session.pid;
  msg(`attached to pid ${pid}` + (r.built ? " (debug build)" : ""));
  await refresh();
}

async function pickSession() {
  const v = $("session").value;
  if (!v) return;
  pid = +v;
  const st = await cmd("status");
  const m = /projects\/([^/]+)\/build\//.exec(st.session && st.session.program || "");
  if (m) project = m[1];
  await refresh();
}

function flags(p) {
  return "NV-BDIZC".split("").map((c, i) => `<span class="flag ${p & (0x80 >> i) ? "on" : ""}">${c}</span>`).join("");
}

function renderRegs() {
  const r = state.regs;
  $("regs").innerHTML = `<div id="r-line">A ${hex(r.A, 2)}  X ${hex(r.X, 2)}  Y ${hex(r.Y, 2)}  S ${hex(r.S, 2)}  PC ${hex(r.PC)}</div>
    <div>P ${hex(r.P, 2)} ${flags(r.P)}</div>
    <div class="status">${esc(state.function || "")} · frame ${state.frame}${state.position.midframe ? "" : " (boundary)"}</div>`;
  $("stat").textContent = state.last_stop ? `stop: ${state.last_stop.stop}` +
    (state.last_stop.line ? " @ " + state.last_stop.line : "") : "";
}

function renderStack() {
  const fr = state.callstack.frames;
  $("callstack").innerHTML = '<table class="t"><tr><th>#</th><th>function</th><th>source</th></tr>' + fr.map((f, i) =>
    `<tr class="frame"><td>${i}</td><td>${esc(f.symbol || "?")}</td><td>${esc(f.line || "")}</td></tr>`).join("") + "</table>";
  const cs = state.callstack.c_stack;
  $("cstack").textContent = !cs ? "" : `C stack ${hex(cs.sp)}` + (cs.locals.length ? " · locals: " +
    cs.locals.map((l) => `${l.name}=${l.word} (byte ${l.byte})`).join(", ") : "");
  $("stack").textContent = state.stack.map((b) => b.toString(16).padStart(2, "0")).join(" ");
}

function renderBps() {
  const b = state.breakpoints;
  const rows = [];
  for (const x of b.breakpoints) {
    rows.push(`<tr class="bprow"><td>${x.file ? esc(x.file) + ":" + x.line : "break"}</td><td>${hex(x.addr)}</td>
      <td>${esc(x.condition || "")}</td><td>${x.hits || 0}</td><td><x-del data-id="${x.index}">x</x-del></td></tr>`);
  }
  for (const w of b.watchpoints) {
    rows.push(`<tr class="wprow"><td>watch ${esc(w.kind)}</td><td>${hex(w.addr)}${w.length > 1 ? "+" + w.length : ""}</td>
      <td>${w.value == null ? "" : "= " + hex(w.value, 2)}</td><td>${w.hits || 0}</td><td><x-del data-id="${w.index}">x</x-del></td></tr>`);
  }
  $("bps").innerHTML = '<tr><th>kind</th><th>addr</th><th>condition</th><th>hits</th><th></th></tr>' + rows.join("");
  document.querySelectorAll("#bps x-del").forEach((e) => e.onclick = () => act(() => cmd("delete", {index: +e.dataset.id})));
}

function renderWatches() {
  $("watches").innerHTML = state.exprs.map((e) => `<tr class="wexpr"><td>${esc(e.expr)}</td>
    <td class="val">${e.error ? `<span class="err">${esc(e.error)}</span>` : e.value + " (" + e.hex + ")"}</td>
    <td><x-del data-e="${esc(e.expr)}">x</x-del></td></tr>`).join("");
  document.querySelectorAll("#watches x-del").forEach((e) => e.onclick = () => act(() => cmd("watch_expr", {expr: e.dataset.e, remove: true})));
}

async function sourceFor(file) {
  if (!srcCache[file]) srcCache[file] = await api(`/api/debug/source?project=${encodeURIComponent(project)}&file=${encodeURIComponent(file)}`);
  return srcCache[file];
}

async function renderSource() {
  const loc = state.location;
  const files = state.source_files;
  const sel = $("files");
  if (sel.options.length !== files.length) sel.innerHTML = files.map((f) => `<option>${esc(f)}</option>`).join("");
  if (loc && loc.file) { srcFile = loc.file; }
  else if (!srcFile && files.length) srcFile = files[0];
  if (srcFile) sel.value = srcFile;
  const box = $("src");
  if (!srcFile || !state.has_dbg) {
    box.innerHTML = '<div class="status" style="padding:8px">No debug info for this program: use the disassembly.</div>';
    $("srcnote").textContent = state.dbg_error || "";
    return;
  }
  let s;
  try { s = await sourceFor(srcFile); } catch (e) { box.textContent = e.message; return; }
  if (s.missing) {
    box.innerHTML = `<div class="status" style="padding:8px">${esc(s.file)} is not on disk: use the disassembly.</div>`;
    return;
  }
  const bpl = new Set(state.breakpoints.line_breakpoints.filter((b) => b.file === s.file).map((b) => b.line));
  const lines = s.text.split("\n");
  box.innerHTML = lines.map((t, i) => {
    const n = i + 1, code = s.lines[n] !== undefined;
    const cls = ["line", code ? "code" : "", bpl.has(n) ? "bp" : "",
      loc && loc.file === s.file && loc.line === n ? "cur" : "", cursorLine === n ? "cursor" : ""].join(" ");
    return `<div class="${cls}" data-line="${n}"><span class="gut" data-line="${n}"><i class="dot"></i></span><span class="no">${n}</span><span class="txt">${esc(t)}</span></div>`;
  }).join("");
  box.querySelectorAll(".gut").forEach((g) => g.onclick = (ev) => {
    ev.stopPropagation();
    const n = +g.dataset.line;
    if (s.lines[n] === undefined) { msg(`no code on line ${n}`, true); return; }
    act(() => cmd("break_line", {file: s.file, line: n, toggle: true}));
  });
  box.querySelectorAll(".line").forEach((l) => l.onclick = () => {
    cursorLine = +l.dataset.line;
    box.querySelectorAll(".line.cursor").forEach((x) => x.classList.remove("cursor"));
    l.classList.add("cursor");
  });
  const cur = box.querySelector(".line.cur");
  if (cur) cur.scrollIntoView({block: "center"});
  $("srcnote").textContent = loc && !loc.c ? "(assembler line)" : "";
}

async function refresh() {
  if (pid === null) return;
  state = await cmd("debug_state");
  renderRegs(); renderStack(); renderBps(); renderWatches();
  $("dis").textContent = state.disasm.join("\n");
  document.querySelectorAll("#toolbar button").forEach((b) => { if (b.id !== "btn-pause") b.disabled = running; });
  $("btn-pause").disabled = !running;
  $("btn-rev").disabled = $("btn-revframe").disabled = running || !state.rewind.enabled;
  $("screen").src = `/api/sessions/${pid}/screen.png?t=${Date.now()}`;
  const lg = await cmd("log", {all: true});
  $("log").textContent = lg.text.split("\n").slice(-60).join("\n");
  await renderSource();
  await renderHw();
  try { await showMem(); } catch (e) { $("mem-dump").textContent = e.message; }
  document.body.dataset.pc = state.pc;
  document.body.dataset.line = state.location ? state.location.line : "";
}

let chain = Promise.resolve();
// actions run one after the other (a click while another is in flight waits its turn)
function act(fn) {
  chain = chain.then(async () => {
    if (pid === null) return;
    busy = true;
    try { await fn(); await refresh(); } catch (e) { msg(e.message, true); }
    busy = false;
  });
  return chain;
}
function stopMsg(r) {
  if (!r) return;
  const w = r.stop === "watch" ? ` ${r.access} ${hex(r.addr)} = ${hex(r.value, 2)} (was ${hex(r.old, 2)}) by ${hex(r.insn_pc)}` : "";
  msg(`${r.stop}${w}${r.condition ? " [" + r.condition + "]" : ""}${r.error ? " " + r.error : ""}`);
}
const step = (name, args) => act(async () => { stopMsg(await cmd(name, args)); });

$("btn-into").onclick = () => step("stepi");
$("btn-over").onclick = () => step("step_over");
$("btn-out").onclick = () => step("step_out");
$("btn-lineinto").onclick = () => step("step_line", {mode: "into"});
$("btn-lineover").onclick = () => step("step_line", {mode: "over"});
$("btn-runto").onclick = () => {
  if (!cursorLine || !srcFile) { msg("click a source line first", true); return; }
  step("run_to_line", {file: srcFile, line: cursorLine, max_frames: 500});
};
$("btn-frames").onclick = () => act(async () => { stopMsg(await cmd("run", {frames: +$("frames").value || 1})); });
$("btn-rev").onclick = () => act(async () => { await cmd("rewind", {unit: "instruction", count: 1}); msg("rewound one instruction"); });
$("btn-revframe").onclick = () => act(async () => { await cmd("rewind", {unit: "frame", count: 1}); msg("rewound one frame"); });
$("btn-run").onclick = async () => {
  if (running || pid === null) return;
  running = true; msg("running…");
  await refresh().catch(() => {});
  try {
    for (let i = 0; i < 200 && running; i++) {
      const r = await cmd("continue", {max_frames: 25});
      if (r.stopped) { stopMsg(r); break; }
      if (i % 4 === 3) { $("screen").src = `/api/sessions/${pid}/screen.png?t=${Date.now()}`; }
    }
  } catch (e) { msg(e.message, true); }
  running = false;
  await refresh().catch((e) => msg(e.message, true));
};
$("btn-pause").onclick = () => { running = false; msg("pausing…"); };
$("files").onchange = () => { srcFile = $("files").value; act(async () => {}); };

$("bp-add").onclick = () => act(async () => {
  const a = $("bp-addr").value.trim(), c = $("bp-cond").value.trim();
  if (!a) throw new Error("address or symbol?");
  await cmd(c ? "break_if" : "break", c ? {addr: a, condition: c} : {addr: a});
});
$("wp-add").onclick = () => act(async () => {
  const a = $("wp-addr").value.trim();
  if (!a) throw new Error("watch address?");
  await cmd("watch_ex", {addr: a, length: +$("wp-len").value || 1, mode: $("wp-mode").value, value: $("wp-val").value.trim() || null});
});
$("bp-clear").onclick = () => act(() => cmd("delete"));
$("watch-add").onclick = () => act(async () => { const e = $("watch-expr").value.trim(); if (e) { await cmd("watch_expr", {expr: e}); $("watch-expr").value = ""; } });
$("watch-expr").onkeydown = (e) => { if (e.key === "Enter") $("watch-add").click(); };

async function showMem() {
  const a = $("mem-addr").value.trim();
  if (!a) return;
  const r = await cmd("read_mem", {addr: a, length: +$("mem-len").value || 64});
  $("mem-dump").textContent = r.dump;
  const s = await cmd("addr2sym", {addr: r.addr});
  $("mem-sym").textContent = `${hex(r.addr)}${s.symbol ? " = " + s.symbol : ""}`;
}
$("mem-go").onclick = () => act(async () => {});
$("mem-addr").onkeydown = (e) => { if (e.key === "Enter") $("mem-go").click(); };
$("mem-write").onclick = () => act(async () => {
  await cmd("write_mem", {addr: $("mem-addr").value.trim(), hex: $("mem-poke").value});
  msg("written (rewind history cleared)");
});

async function renderHw() {
  const h = await cmd("hw_inspect");
  const el = $("inspect");
  document.querySelectorAll("#hwtabs [data-hw]").forEach((b) => b.classList.toggle("on", b.dataset.hw === hwTab));
  if (hwTab === "antic") {
    const a = h.antic, d = a.display_list, m = a.dmactl_decoded;
    el.innerHTML = `<div class="mono">DMACTL ${hex(m.value, 2)}: playfield ${m.playfield}, ${m.display_list_dma ? "DL DMA" : "no DL DMA"},
      players ${m.player_dma ? "on" : "off"}, missiles ${m.missile_dma ? "on" : "off"}, ${m.pm_resolution}<br>
      DLIST ${hex(a.dlist)} · CHBASE ${hex(a.chbase_addr)} · PMBASE ${hex(a.pmbase_addr)} · NMIEN ${hex(a.nmien, 2)}
      (${a.dli_enabled ? "DLI" : "no DLI"}, ${a.vbi_enabled ? "VBI" : "no VBI"})</div>` +
      (d ? `<table class="t" id="dl"><tr><th>addr</th><th>scan</th><th>instruction</th><th>screen</th></tr>` + d.entries.map((e) =>
        `<tr class="dl-row ${e.dli ? "dli" : ""}"><td>${hex(e.addr)}</td><td>${e.scanline ?? ""}</td><td>${
          e.kind === "mode" ? `mode ${e.mode.toString(16).toUpperCase()}: ${esc(e.name)} × ${e.lines}` + (e.dli ? " DLI" : "") :
          e.kind === "blank" ? `${e.lines} blank lines` + (e.dli ? " DLI" : "") : `${e.kind.toUpperCase()} ${hex(e.target)}`}</td>
          <td>${e.lms !== undefined ? "LMS " + hex(e.lms) : ""}</td></tr>`).join("") + "</table>" +
        `<div class="status">${d.scanlines} scan lines, ${d.dli_count} DLI, ends: ${d.end}</div>` : "<div class='status'>display list DMA is off</div>");
  } else if (hwTab === "gtia") {
    const g = h.gtia;
    el.innerHTML = `<div class="mono">${esc(g.mode)} · priority ${g.priority}${g.fifth_player ? " · 5th player" : ""}${g.multicolour_players ? " · multicolour" : ""}</div>
      <table class="t"><tr><th>player</th><th>x</th><th>size</th><th>gfx</th><th>colour</th></tr>` + g.players.map((p) =>
      `<tr><td>${p.n}</td><td>${p.x}</td><td>${p.size}</td><td>${hex(p.graphics, 2)}</td><td>${hex(p.colour, 2)}</td></tr>`).join("") +
      `</table><div class="mono">playfield colours ${g.playfield_colours.map((c) => hex(c, 2)).join(" ")} · background ${hex(g.background, 2)}</div>`;
  } else if (hwTab === "pokey") {
    const p = h.pokey;
    el.innerHTML = `<div class="mono">AUDCTL ${hex(p.audctl, 2)} · base clock ${p.clock}${p.poly9 ? " · 9-bit poly" : ""}</div>
      <table class="t"><tr><th>ch</th><th>AUDF</th><th>AUDC</th><th>volume</th><th>dist</th><th>Hz</th></tr>` + p.channels.map((c) =>
      `<tr><td>${c.n}</td><td>${hex(c.audf, 2)}</td><td>${hex(c.audc, 2)}</td><td>${c.volume}${c.force_volume ? " (forced)" : ""}</td><td>${c.distortion}</td><td>${c.hz ?? (c.linked_with ? "(16-bit)" : "")}</td></tr>`).join("") + "</table>";
  } else {
    el.innerHTML = `<div class="mono">PORTB ${hex(h.pia.portb || 0, 2)} · ${esc(h.pia.text)}</div>`;
  }
}
document.querySelectorAll("#hwtabs [data-hw]").forEach((b) => b.onclick = () => { hwTab = b.dataset.hw; renderHw(); });
$("hw-refresh").onclick = () => renderHw();

$("attach").onclick = () => act2(attach);
$("session").onchange = () => act2(pickSession);
async function act2(fn) { try { await fn(); } catch (e) { msg(e.message, true); } }
window.addEventListener("error", (e) => msg(e.message, true));

(async () => {
  await loadChoices();
  const s = q.get("pid");
  if (s) { pid = +s; await refresh(); }
  else if (q.get("attach") === "1" && project) await act2(attach);
})().catch((e) => msg(e.message, true));
