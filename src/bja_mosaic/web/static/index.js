import { api, contrastRatio, contrastMessage, drawChart, el, showError } from "/static/common.js";

// In the Mac app there is no access code, so there is nothing to sign out of.
api("/api/app-info").then((info) => { if (info.desktop) document.getElementById("signout").hidden = true; }).catch(() => {});

const list = document.getElementById("projects");
const empty = document.getElementById("empty");

async function load() {
  const projects = await api("/api/projects");
  list.replaceChildren();
  empty.hidden = projects.length > 0;
  for (const p of projects) {
    const del = el("button", { class: "danger", type: "button", text: "Delete" });
    del.addEventListener("click", async () => {
      if (!window.confirm(`Delete "${p.name}"? This can't be undone.`)) return;
      await api(`/api/projects/${p.id}`, { method: "DELETE" });
      load();
    });
    const kind = p.technique === "reversible" ? "reversible" : "standard";
    const canvas = el("canvas", { "aria-hidden": "true" });
    const dots = el("div", { class: "yarn-dots" }, ...p.color_hex.map((hex, i) => {
      const d = el("span", { class: "swatch", title: p.color_names[i] });
      d.style.background = hex;
      return d;
    }), el("span", { class: "meta", text: p.color_names.join(" + ") }));
    list.append(el("article", { class: "card project" },
      el("a", { class: "thumb", href: `/editor?id=${p.id}`, "aria-label": `Edit ${p.name}` }, canvas),
      el("div", { class: "body" },
        el("h3", { text: p.name }),
        el("div", { class: "meta", text: `${p.width} × ${p.rows} · ${kind} · on row ${p.current_row} of ${p.rows}` }),
        dots,
        el("div", { class: "actions" },
          el("a", { class: "button", href: `/follow?id=${p.id}`, text: "Follow along" }),
          el("a", { class: "button secondary", href: `/editor?id=${p.id}`, text: "Edit" }),
          el("a", { class: "button secondary", href: `/print?id=${p.id}`, text: "Print" }),
          del))));
    api(`/api/projects/${p.id}`).then((full) => {
      const cell = Math.max(1, Math.min(240 / full.chart[0].length, 190 / full.chart.length));
      drawChart(canvas, full.chart, full.settings.color_hex, { cell: Math.max(1, Math.floor(cell)) });
    }).catch(() => {});
  }
}

// ----- yarn colors ---------------------------------------------------------------
const pickA = document.getElementById("p-ca");
const pickB = document.getElementById("p-cb");
const contrastEl = document.getElementById("contrast");
let colorsChosen = false;   // only send colors once a photo was analyzed or the user picked

function showContrast() {
  contrastEl.textContent = contrastMessage(contrastRatio(pickA.value, pickB.value));
}

// ----- live preview of the chart while choosing options ----------------------------------
const form = document.getElementById("photo-form");
const styleSel = document.getElementById("p-style");
const detailIn = document.getElementById("p-detail");
const DETAIL_NAMES = ["Bold shapes", "Fewer lines", "Balanced", "More lines", "Finest detail"];
let userPicked = false;     // once the user picks a yarn color, previews stop changing it
let previewSeq = 0;
let previewTimer = null;
let lastPreview = null;

function showStyleOptions() {
  const detailed = styleSel.value === "detailed";
  document.getElementById("detail-wrap").hidden = !detailed;
  document.getElementById("plain-wrap").hidden = !detailed;
  document.getElementById("detail-name").textContent = DETAIL_NAMES[Number(detailIn.value) - 1];
}

function drawPreview() {
  if (!lastPreview) return;
  const canvas = document.getElementById("preview");
  const W = lastPreview.chart[0].length;
  const room = document.getElementById("preview-wrap").clientWidth || 360;
  drawChart(canvas, lastPreview.chart, [pickA.value, pickB.value], { cell: Math.max(1, Math.min(4, Math.floor(room / W))) });
}

async function preview() {
  const file = document.getElementById("photo").files[0];
  const width = document.getElementById("p-width").value.trim();
  if (!file || !width) return;
  const data = new FormData();
  for (const [k, v] of new FormData(form).entries()) {
    if (k === "name" || k === "color_a" || k === "color_b") continue;
    if (v instanceof File || String(v).trim() !== "") data.append(k, v);
  }
  const seq = ++previewSeq;
  const hint = document.getElementById("preview-hint");
  document.getElementById("preview-wrap").hidden = false;
  hint.textContent = "Working out the chart…";
  if (!userPicked) document.getElementById("yarn-hint").textContent = "Finding the main colors in your photo…";
  try {
    const res = await api("/api/photo/preview", { method: "POST", body: data });
    if (seq !== previewSeq) return;  // a newer preview is on its way
    lastPreview = res;
    if (!userPicked) {
      pickA.value = res.color_a;
      pickB.value = res.color_b;
      colorsChosen = true;
      document.getElementById("yarn-hint").textContent =
        "Picked from your photo. Tap a color to choose any other shade.";
    }
    showContrast();
    drawPreview();
    hint.textContent = `Preview: ${res.chart[0].length} stitches × ${res.chart.length} rows, ready to crochet. ` +
      "Change the options above and it updates.";
  } catch (e) {
    if (seq !== previewSeq) return;
    hint.textContent = `Couldn't make a preview: ${e.message || e}`;
  }
}

function previewSoon() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(preview, 350);
}

for (const id of ["photo", "p-style", "p-detail", "p-plain", "p-width", "p-rows", "p-light", "p-thr",
  "p-technique", "p-gs", "p-gr", "p-text", "p-tpl", "p-th", "p-tp", "p-tc", "p-tb"]) {
  const node = document.getElementById(id);
  node.addEventListener("change", previewSoon);
}
detailIn.addEventListener("input", showStyleOptions);
styleSel.addEventListener("change", showStyleOptions);
showStyleOptions();

for (const p of [pickA, pickB]) {
  p.addEventListener("input", () => { colorsChosen = true; userPicked = true; showContrast(); drawPreview(); });
}
document.getElementById("p-swap").addEventListener("click", () => {
  [pickA.value, pickB.value] = [pickB.value, pickA.value];
  colorsChosen = true;
  userPicked = true;
  showContrast();
  drawPreview();
});
showContrast();

document.getElementById("photo-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const err = document.getElementById("photo-error");
  const go = document.getElementById("photo-go");
  showError(err, null);
  const data = new FormData();
  for (const [k, v] of new FormData(form).entries()) {
    if ((k === "color_a" || k === "color_b") && !colorsChosen) continue;  // let the server pick
    if (v instanceof File || String(v).trim() !== "") data.append(k, v);
  }
  go.disabled = true;
  go.textContent = "Working…";
  try {
    const res = await api("/api/projects/from-photo", { method: "POST", body: data });
    sessionStorage.setItem(`before-${res.project.id}`, JSON.stringify({ before: res.before, changed: res.changed }));
    window.location.href = `/editor?id=${res.project.id}`;
  } catch (e) {
    showError(err, e);
  } finally {
    go.disabled = false;
    go.textContent = "Make the chart";
  }
});

document.getElementById("blank-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  const err = document.getElementById("blank-error");
  showError(err, null);
  try {
    const p = await api("/api/projects/blank", {
      method: "POST",
      body: { name: f.get("name"), width: Number(f.get("width")), rows: Number(f.get("rows")) },
    });
    window.location.href = `/editor?id=${p.id}`;
  } catch (e) {
    showError(err, e);
  }
});

load().catch((e) => showError(document.getElementById("photo-error"), e));
