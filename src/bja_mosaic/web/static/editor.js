import { api, contrastMessage, contrastRatio, drawChart, el, param, showError } from "/static/common.js";

const id = param("id");
const errBox = document.getElementById("error");
const canvas = document.getElementById("chart");
const statusEl = document.getElementById("status");
let project = null;
let grid = [];          // array of arrays of "." / "#", top row first
let problems = [];
let marks = [];
let tool = "A";
let undoStack = [];
let saveSeq = 0;
let geometry = null;
let beforeInfo = null;

document.getElementById("to-follow").href = `/follow?id=${id}`;
document.getElementById("to-print").href = `/print?id=${id}`;

function chartStrings() { return grid.map((r) => r.join("")); }
function colors() { return project.settings.color_hex; }

function render() {
  const showBefore = document.getElementById("show-before").checked && beforeInfo;
  const rows = showBefore ? beforeInfo.before : chartStrings();
  geometry = drawChart(canvas, rows, colors(), {
    cell: Number(document.getElementById("zoom").value),
    problems: showBefore ? [] : problems,
    marks: showBefore ? [] : marks,
    numbers: true,
  });
  document.getElementById("sw-a").style.background = colors()[0];
  document.getElementById("sw-b").style.background = colors()[1];
}

function setTool(t) {
  tool = t;
  for (const [k, b] of [["A", "tool-a"], ["B", "tool-b"], ["T", "tool-t"]]) {
    document.getElementById(b).setAttribute("aria-pressed", String(k === t));
  }
}

async function refreshPattern() {
  const pat = await api(`/api/projects/${id}/pattern`);
  problems = pat.problems;
  document.getElementById("ok").hidden = !pat.ok;
  document.getElementById("bad").hidden = pat.ok;
  document.getElementById("bad-count").textContent =
    `${pat.problems.length} square${pat.problems.length === 1 ? "" : "s"} can't be crocheted as drawn.`;
  const ul = document.getElementById("problems");
  ul.replaceChildren(...pat.problems.slice(0, 200).map((p) =>
    el("li", { text: `Row ${p.row}, stitch ${p.column} from the left: ${p.message}` })));
  drawChart(document.getElementById("front"), pat.front, colors(), { cell: 3 });
  document.getElementById("back-wrap").hidden = !pat.back;
  if (pat.back) drawChart(document.getElementById("back"), pat.back, colors(), { cell: 3 });
  lastRows = pat.rows;
  showRows();
  render();
}

// ----- written pattern: plain English or shorthand ---------------------------------
let lastRows = [];
let rowWords = localStorage.getItem("mosaic-row-words") === "short" ? "short" : "plain";
function showRows() {
  document.getElementById("w-plain").setAttribute("aria-pressed", String(rowWords === "plain"));
  document.getElementById("w-short").setAttribute("aria-pressed", String(rowWords === "short"));
  document.getElementById("rows").replaceChildren(...lastRows.slice().reverse().map((r) =>
    el("p", {}, el("strong", { text: `Row ${r.number}: ` }), rowWords === "plain" ? r.plain : r.text)));
}
for (const [btn, words] of [["w-plain", "plain"], ["w-short", "short"]]) {
  document.getElementById(btn).addEventListener("click", () => {
    rowWords = words;
    localStorage.setItem("mosaic-row-words", words);
    showRows();
  });
}

// ----- automatic fixing -------------------------------------------------------------
const autoBox = document.getElementById("auto-fix");
function autoFix() { return autoBox.checked; }
autoBox.checked = localStorage.getItem("mosaic-auto-fix") !== "off";
function showFixMode() { document.getElementById("fix").hidden = autoFix(); }
autoBox.addEventListener("change", async () => {
  localStorage.setItem("mosaic-auto-fix", autoFix() ? "on" : "off");
  showFixMode();
  if (autoFix()) await runFix([]);
});
showFixMode();

async function runFix(locked) {
  const res = await api(`/api/projects/${id}/fix`, { method: "POST", body: { locked } });
  project = res.project;
  grid = project.chart.map((r) => r.split(""));
  marks = res.changed;
  return res.changed.length;
}

async function save(update, lockedForFix = null) {
  const seq = ++saveSeq;
  statusEl.textContent = "Saving…";
  try {
    project = await api(`/api/projects/${id}`, { method: "PUT", body: update });
    let fixedCount = 0;
    if (lockedForFix) fixedCount = await runFix(lockedForFix);
    if (seq === saveSeq) {
      statusEl.textContent = fixedCount
        ? `Saved. ${fixedCount} nearby square${fixedCount === 1 ? " was" : "s were"} adjusted so it can be crocheted (pink dots). Undo puts everything back.`
        : "Saved.";
      await refreshPattern();
    }
  } catch (e) {
    showError(errBox, e);
    statusEl.textContent = "Not saved.";
  }
}

function pushUndo() {
  undoStack.push(chartStrings());
  if (undoStack.length > 50) undoStack.shift();
  document.getElementById("undo").disabled = false;
}

// ----- painting -----------------------------------------------------------------
let painting = false;
let strokeChanged = false;
let strokeCells = new Set();
let lastCell = null;

function cellAt(ev) {
  const rect = canvas.getBoundingClientRect();
  const x = (ev.clientX - rect.left) * (canvas.width / rect.width);
  const y = (ev.clientY - rect.top) * (canvas.height / rect.height);
  const c = Math.floor(x / geometry.cell);
  const i = Math.floor(y / geometry.ch);
  if (c < 0 || i < 0 || c >= geometry.W || i >= geometry.H) return null;
  return [i, c];
}

function paint(cell) {
  const [i, c] = cell;
  const key = `${i},${c}`;
  if (key === lastCell) return;
  lastCell = key;
  const cur = grid[i][c];
  const next = tool === "A" ? "." : tool === "B" ? "#" : (cur === "." ? "#" : ".");
  if (next !== cur) {
    grid[i][c] = next;
    strokeCells.add(key);
    strokeChanged = true;
    render();
  }
}

canvas.addEventListener("pointerdown", (ev) => {
  if (document.getElementById("show-before").checked) return;
  const cell = cellAt(ev);
  if (!cell) return;
  pushUndo();
  painting = true;
  strokeChanged = false;
  strokeCells = new Set();
  lastCell = null;
  canvas.setPointerCapture(ev.pointerId);
  paint(cell);
});
canvas.addEventListener("pointermove", (ev) => {
  const cell = geometry && cellAt(ev);
  if (cell) statusEl.textContent = `Row ${geometry.H - cell[0]}, stitch ${cell[1] + 1} from the left`;
  if (painting && cell && tool !== "T") paint(cell);
});
function endStroke() {
  if (!painting) return;
  painting = false;
  if (strokeChanged) {
    marks = [];
    const locked = [...strokeCells].map((k) => {
      const [i, c] = k.split(",").map(Number);
      return [geometry.H - i, c + 1];
    });
    save({ chart: chartStrings() }, autoFix() ? locked : null);
  } else {
    undoStack.pop();
    document.getElementById("undo").disabled = undoStack.length === 0;
  }
}
canvas.addEventListener("pointerup", endStroke);
canvas.addEventListener("pointercancel", endStroke);

// ----- toolbar ----------------------------------------------------------------------
document.getElementById("tool-a").addEventListener("click", () => setTool("A"));
document.getElementById("tool-b").addEventListener("click", () => setTool("B"));
document.getElementById("tool-t").addEventListener("click", () => setTool("T"));
document.getElementById("zoom").addEventListener("input", render);
document.getElementById("show-before").addEventListener("change", render);
document.getElementById("undo").addEventListener("click", () => {
  const prev = undoStack.pop();
  if (!prev) return;
  grid = prev.map((r) => r.split(""));
  marks = [];
  document.getElementById("undo").disabled = undoStack.length === 0;
  render();
  save({ chart: chartStrings() });
});
document.getElementById("fix").addEventListener("click", async () => {
  try {
    pushUndo();
    const n = await runFix([]);
    statusEl.textContent = n
      ? `Changed ${n} square${n === 1 ? "" : "s"} (pink dots). Undo puts them back.`
      : "Nothing needed fixing.";
    await refreshPattern();
  } catch (e) { showError(errBox, e); }
});
document.getElementById("name").addEventListener("change", (ev) => {
  const v = ev.target.value.trim();
  if (v) save({ name: v });
});

// ----- settings -----------------------------------------------------------------------
const form = document.getElementById("settings");
function fillSettings() {
  const s = project.settings;
  form.technique.value = s.technique;
  form.row_method.value = s.row_method;
  form.row_start.value = s.row_start;
  form.foundation.value = s.foundation;
  form.edge_stitches.value = String(s.edge_stitches);
  form.finishing.value = s.finishing;
  form.left_handed.checked = s.left_handed;
  form.name_a.value = s.color_names[0];
  form.name_b.value = s.color_names[1];
  form.hex_a.value = s.color_hex[0];
  form.hex_b.value = s.color_hex[1];
  showContrast();
}
function showContrast() {
  const ratio = contrastRatio(form.hex_a.value, form.hex_b.value);
  const p = document.getElementById("s-contrast");
  p.textContent = contrastMessage(ratio);
  p.className = ratio < 2 ? "warn" : "hint";
}
form.hex_a.addEventListener("input", showContrast);
form.hex_b.addEventListener("input", showContrast);
document.getElementById("s-swap").addEventListener("click", () => {
  [form.hex_a.value, form.hex_b.value] = [form.hex_b.value, form.hex_a.value];
  // Swap the names too, unless they are still the plain "Color A" / "Color B" labels.
  const defaults = form.name_a.value === "Color A" && form.name_b.value === "Color B";
  if (!defaults) [form.name_a.value, form.name_b.value] = [form.name_b.value, form.name_a.value];
  showContrast();
  form.dispatchEvent(new Event("change"));
});
form.addEventListener("change", () => {
  const settings = {
    technique: form.technique.value,
    row_method: form.row_method.value,
    row_start: form.row_start.value,
    foundation: form.foundation.value,
    edge_stitches: Number(form.edge_stitches.value),
    finishing: form.finishing.value,
    left_handed: form.left_handed.checked,
    color_names: [form.name_a.value.trim() || "Color A", form.name_b.value.trim() || "Color B"],
    color_hex: [form.hex_a.value, form.hex_b.value],
  };
  save({ settings });
});

// ----- start ------------------------------------------------------------------------------
async function start() {
  if (!id) { window.location.href = "/"; return; }
  project = await api(`/api/projects/${id}`);
  grid = project.chart.map((r) => r.split(""));
  document.getElementById("name").value = project.name;
  document.title = `${project.name} · Mosaic maker`;
  const stored = sessionStorage.getItem(`before-${id}`);
  if (stored) {
    beforeInfo = JSON.parse(stored);
    marks = beforeInfo.changed;
    document.getElementById("before-bar").hidden = false;
  }
  const fit = Math.floor((window.innerWidth > 1000 ? window.innerWidth - 460 : window.innerWidth - 60) / grid[0].length);
  document.getElementById("zoom").value = String(Math.max(2, Math.min(16, fit)));
  fillSettings();
  await refreshPattern();
}
start().catch((e) => showError(errBox, e));
