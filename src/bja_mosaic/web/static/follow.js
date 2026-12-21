import { api, drawChart, el, param, runs, showError } from "/static/common.js";

const id = param("id");
const errBox = document.getElementById("error");
let project = null;
let pattern = null;
let row = 1;
let done = new Set();
let saveTimer = null;
let wakeLock = null;

document.getElementById("to-edit").href = `/editor?id=${id}`;

function show() {
  const total = pattern.rows.length;
  row = Math.min(Math.max(1, row), total);
  const r = pattern.rows[row - 1];
  const colourIndex = (row - 1) % 2;
  const sw = el("span", { class: "swatch" });
  sw.style.background = project.settings.colour_hex[colourIndex];
  document.getElementById("row-title").replaceChildren(sw, ` Row ${row} of ${total} · ${r.colour}`);
  const leftHanded = project.settings.left_handed;
  document.getElementById("row-dir").textContent =
    row === 1 ? "Foundation row" : `Right side facing · work ${leftHanded ? "left to right →" : "← right to left"}`;
  document.getElementById("row-text").textContent = r.text;
  document.getElementById("jump").value = String(row);

  const edges = project.settings.edge_stitches;
  const groups = row === 1
    ? [[project.settings.foundation === "fsc" ? `${r.stitch_count} fsc` : `ch ${r.stitch_count + 1}, then sc across`, 1]]
    : [["border sc", edges], ...runs(r.stitches), ["border sc", edges]];
  const chips = document.getElementById("chips");
  chips.replaceChildren(...groups.map(([name, n], i) => {
    const cls = ["chip", name === "mdc" ? "mdc" : "", name === "anch-dc" ? "anch" : "", done.has(i) ? "done" : ""].join(" ");
    const b = el("button", { type: "button", class: cls, text: n > 1 && row !== 1 ? `${name} × ${n}` : name });
    b.addEventListener("click", () => {
      if (done.has(i)) done.delete(i); else done.add(i);
      show();
    });
    return b;
  }));

  const box = document.querySelector(".follow-chart");
  const cell = Math.max(3, Math.min(14, Math.floor((box.clientWidth - 40) / pattern.front[0].length)));
  const g = drawChart(document.getElementById("chart"), pattern.front, project.settings.colour_hex,
    { cell, highlightRow: row, dimAbove: true, numbers: true });
  box.scrollTop = Math.max(0, (g.H - row) * g.ch - box.clientHeight / 2);

  document.getElementById("prev").disabled = row <= 1;
  document.getElementById("next").disabled = row >= total;
}

function go(n) {
  row = n;
  done = new Set();
  show();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    api(`/api/projects/${id}`, { method: "PUT", body: { current_row: row } }).catch((e) => showError(errBox, e));
  }, 400);
}

document.getElementById("prev").addEventListener("click", () => go(row - 1));
document.getElementById("next").addEventListener("click", () => go(row + 1));
document.getElementById("jump").addEventListener("change", (ev) => go(Number(ev.target.value) || 1));
document.addEventListener("keydown", (ev) => {
  if (ev.target.tagName === "INPUT") return;
  if (ev.key === "ArrowRight" || ev.key === "ArrowUp") go(row + 1);
  if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") go(row - 1);
});

const wakeBtn = document.getElementById("wake");
if ("wakeLock" in navigator) {
  wakeBtn.hidden = false;
  wakeBtn.addEventListener("click", async () => {
    try {
      if (wakeLock) { await wakeLock.release(); wakeLock = null; wakeBtn.textContent = "Keep screen on"; }
      else { wakeLock = await navigator.wakeLock.request("screen"); wakeBtn.textContent = "Screen stays on ✓"; }
    } catch (e) { showError(errBox, e); }
  });
}

async function start() {
  if (!id) { window.location.href = "/"; return; }
  project = await api(`/api/projects/${id}`);
  pattern = await api(`/api/projects/${id}/pattern`);
  document.getElementById("title").textContent = project.name;
  document.title = `${project.name} · Follow along`;
  if (!pattern.ok) {
    showError(errBox, new Error("This chart still has squares that can't be crocheted. Fix them in the editor first."));
  }
  row = project.current_row;
  show();
}
window.addEventListener("resize", () => pattern && show());
start().catch((e) => showError(errBox, e));
