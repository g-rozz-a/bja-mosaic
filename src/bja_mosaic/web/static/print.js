import { api, drawChart, el, param, showError } from "/static/common.js";

const id = param("id");
document.getElementById("to-edit").href = `/editor?id=${id}`;
document.getElementById("print").addEventListener("click", () => window.print());

function chartImage(rows, colours) {
  const canvas = document.createElement("canvas");
  const cell = Math.max(3, Math.min(12, Math.floor(700 / rows[0].length)));
  drawChart(canvas, rows, colours, { cell, numbers: true });
  return canvas.toDataURL("image/png");
}

async function start() {
  const project = await api(`/api/projects/${id}`);
  const pat = await api(`/api/projects/${id}/pattern`);
  const s = project.settings;
  document.title = `${project.name} · pattern`;
  document.getElementById("title").textContent = project.name;
  const width = pat.front[0].length;
  document.getElementById("summary").textContent =
    `${width} stitches (including ${s.edge_stitches} border stitch${s.edge_stitches > 1 ? "es" : ""} each side) × ` +
    `${pat.rows.length} rows. ${s.colour_names[0]} on odd rows, ${s.colour_names[1]} on even rows. ` +
    `${s.technique === "reversible" ? "Reversible" : "Standard"} overlay mosaic.`;
  if (!pat.ok) {
    const p = document.getElementById("problems");
    p.hidden = false;
    p.textContent = `Warning: ${pat.problems.length} square(s) can't be crocheted as drawn. Fix them in the editor before you start.`;
  }
  document.getElementById("notes").replaceChildren(...pat.notes.map((n) => el("li", { text: n })));
  document.getElementById("abbr").replaceChildren(...Object.entries(pat.abbreviations).map(([k, v]) =>
    el("li", {}, el("strong", { text: k }), `: ${v}`)));
  document.getElementById("guide").replaceChildren(...Object.entries(pat.stitch_guide).map(([k, v]) =>
    el("li", {}, el("strong", { text: k }), `: ${v}`)));
  document.getElementById("front").src = chartImage(pat.front, s.colour_hex);
  if (pat.back) {
    document.getElementById("back-wrap").hidden = false;
    document.getElementById("back").src = chartImage(pat.back, s.colour_hex);
  }
  document.getElementById("rows").replaceChildren(...pat.rows.map((r) =>
    el("li", {}, el("span", { class: "checkbox" }), el("strong", { text: `Row ${r.number} (${r.colour}): ` }), r.text)));
  document.getElementById("finishing").textContent = pat.finishing;
}
start().catch((e) => showError(document.getElementById("error"), e));
