"use strict";
const $ = (id) => document.getElementById(id);
const hex = (v, n = 4) => "$" + (v >>> 0).toString(16).toUpperCase().padStart(n, "0");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const q = new URLSearchParams(location.search);
let image = null, sel = null, nextAddr = null, loading = false, selAddr = null;

async function api(path, body) {
  const r = await fetch(path, {method: body ? "POST" : "GET", headers: {"Content-Type": "application/json"},
                               body: body ? JSON.stringify(body) : undefined});
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
const msg = (t, bad) => { $("msg").textContent = t; $("msg").className = "status" + (bad ? " err" : ""); };
const selector = () => {
  const s = {project: $("project").value};
  if ($("segment").value !== "") s.segment = +$("segment").value;
  if ($("live").checked) { s.live = true; s.pid = +(q.get("pid") || 0) || undefined; }
  return s;
};

async function loadProjects() {
  const ps = await api("/api/projects");
  const want = q.get("project");
  $("project").innerHTML = ps.filter((p) => p.built.some((b) => b.endsWith(".xex"))).map((p) =>
    `<option ${p.name === want ? "selected" : ""}>${esc(p.name)}</option>`).join("");
}

async function open(start) {
  sel = selector();
  $("list").innerHTML = "";
  nextAddr = null;
  const r = await api("/api/disasm/range?" + new URLSearchParams({...flat(sel), start: start || "", limit: 200}));
  image = r.image;
  fillSegments(r.image);
  $("dbg").href = "/debug?project=" + encodeURIComponent($("project").value);
  $("summary").textContent = `${r.image.name}: ${hex(r.image.load)}-${hex(r.image.end - 1)} · ${r.classification} · ` +
    `${r.code_bytes} code / ${r.data_bytes} data bytes` + (r.warnings.length ? " · " + r.warnings.join("; ") : "");
  render(r);
}
const flat = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== ""));

function fillSegments(img) {
  const cur = $("segment").value;
  if ($("segment").options.length !== img.segments.length + 0) {
    $("segment").innerHTML = img.segments.map((s, i) =>
      `<option value="${i}">segment ${i}: ${hex(s.start)}-${hex(s.end)}</option>`).join("");
    $("segment").value = img.segment === null || img.segment === undefined ? cur : String(img.segment);
  }
}

function render(r) {
  const box = $("list");
  const rows = r.items.map((it) => {
    const out = [];
    for (const c of it.comment_before) out.push(`<div class="cm">; ${esc(c)}</div>`);
    if (it.label) out.push(`<div class="lab">${esc(it.label)}:</div>`);
    let text = esc(it.text);
    if (it.target !== undefined && it.target_label) text = text.replace(esc(it.target_label),
      `<a class="tgt" data-go="${it.target}">${esc(it.target_label)}</a>`);
    out.push(`<div class="it ${it.kind === "code" ? "code" : "data"}" data-a="${it.addr}"><span class="a">${it.addr.toString(16).toUpperCase().padStart(4, "0")}</span>` +
      `<span class="b">${it.bytes}</span><span class="t">${text}</span>` +
      (it.comment_inline ? `<span class="cm">; ${esc(it.comment_inline)}</span>` : "") +
      (it.xref_count ? `<span class="x" data-x="${it.addr}">${it.xref_count} xref</span>` : "") + "</div>");
    return out.join("");
  });
  box.insertAdjacentHTML("beforeend", rows.join(""));
  nextAddr = r.next;
  box.querySelectorAll(".a").forEach((e) => e.onclick = () => select(+e.parentElement.dataset.a));
  box.querySelectorAll("[data-x]").forEach((e) => e.onclick = () => showXrefs(+e.dataset.x));
  box.querySelectorAll("a.tgt").forEach((e) => e.onclick = () => open(hex(+e.dataset.go)));
}

function select(a) {
  selAddr = a;
  document.querySelectorAll("#list .it.cur").forEach((x) => x.classList.remove("cur"));
  const row = document.querySelector(`#list .it[data-a="${a}"]`);
  if (row) row.classList.add("cur");
  $("aaddr").textContent = hex(a);
  showXrefs(a);
}

async function showXrefs(a) {
  const r = await api("/api/disasm/xrefs?" + new URLSearchParams({...flat(sel), addr: a}));
  $("xaddr").textContent = `${hex(a)}${r.label ? " " + r.label : ""} · ${r.count}`;
  $("xrefs").innerHTML = r.xrefs.map((x) => `<tr><td>${esc(x.kind)}</td><td><a class="tgt" data-go="${x.from}">${x.from_hex}</a></td>` +
    `<td>${esc(x.from_label || "")}</td><td>${x.offset ? "+" + x.offset : ""}</td></tr>`).join("");
  $("xrefs").querySelectorAll("a.tgt").forEach((e) => e.onclick = () => open(hex(+e.dataset.go)));
}

$("list").onscroll = async () => {
  const b = $("list");
  if (loading || nextAddr === null || b.scrollTop + b.clientHeight < b.scrollHeight - 200) return;
  loading = true;
  try { render(await api("/api/disasm/range?" + new URLSearchParams({...flat(sel), start: nextAddr, limit: 200}))); }
  catch (e) { msg(e.message, true); }
  loading = false;
};

$("go").onclick = () => open($("start").value).catch((e) => msg(e.message, true));
$("start").onkeydown = (e) => { if (e.key === "Enter") $("go").click(); };
$("project").onchange = () => { $("segment").innerHTML = ""; open("").catch((e) => msg(e.message, true)); };
$("segment").onchange = () => open("").catch((e) => msg(e.message, true));
$("live").onchange = () => open("").catch((e) => msg(e.message, true));
$("a-save").onclick = async () => {
  if (selAddr === null) { msg("click an address first", true); return; }
  const b = {...sel, addr: selAddr};
  for (const [k, id] of [["label", "a-label"], ["inline", "a-inline"], ["comment", "a-before"]]) {
    if ($(id).value !== "") b[k] = $(id).value === "-" ? "" : $(id).value;
  }
  if ($("a-type").value) { b.type = $("a-type").value; b.length = +$("a-len").value || 1; }
  try { await api("/api/disasm/annotate", b); msg("saved"); await open(hex(selAddr)); } catch (e) { msg(e.message, true); }
};
$("exp").onclick = async () => {
  try {
    const r = await api("/api/disasm/export?" + new URLSearchParams(flat(sel)));
    $("export").textContent = r.source.split("\n").slice(0, 80).join("\n") + "\n...\n\n" + r.cfg + "\n" + r.assemble;
  } catch (e) { msg(e.message, true); }
};
$("cov").onclick = async () => {
  const pid = q.get("pid");
  if (!pid) { msg("open this page with ?pid=<session> to capture coverage", true); return; }
  try { const r = await api("/api/disasm/coverage", {pid: +pid, action: "capture", frames: 300, keep: true}); msg(`${r.count} addresses covered`); await open(""); }
  catch (e) { msg(e.message, true); }
};
loadProjects().then(() => open(q.get("addr") || "")).catch((e) => msg(e.message, true));
