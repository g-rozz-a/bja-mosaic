import { api, el, param, showError } from "/static/common.js";

const id = param("id");
document.getElementById("to-edit").href = `/editor?id=${id}`;
document.getElementById("to-follow").href = `/follow?id=${id}`;
document.getElementById("print").addEventListener("click", () => window.print());

// Printable area of a US Letter page with the print margins, in CSS pixels (96 per inch).
const PAGE_W = 7.55 * 96;
const PAGE_H = 10.05 * 96;
const CELL = { large: 22, medium: 16, small: 12 };

// Largest section that fits on one page at this square size, spread evenly so the last
// section isn't a thin sliver.
function sizeFor(name, W, H) {
  const cell = CELL[name];
  const m = Math.max(26, cell + 10);
  const maxCols = Math.floor((PAGE_W - 2 * m) / cell);
  const maxRows = Math.floor((PAGE_H - 44 - 2 * m) / cell);
  const across = Math.ceil(W / maxCols);
  const down = Math.ceil(H / maxRows);
  return { cell, cols: Math.ceil(W / across), rows: Math.ceil(H / down), pages: across * down };
}

let project = null;
let pat = null;

// Text color that reads on a given swatch.
function inkOn(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return (r * 299 + g * 587 + b * 114) / 1000 > 140 ? "#111" : "#fff";
}

function swatch(hex, size) {
  const s = el("span", { class: "swatch" });
  s.style.background = hex;
  if (size) { s.style.width = size; s.style.height = size; }
  return s;
}

// Draw part of the chart (front view incl. border stitches) with numbers on all four sides.
// rFrom..rTo are 1-based row numbers from the bottom; cFrom..cTo are stitch numbers in
// working order (stitch 1 = first stitch worked).
function drawSection(front, colors, cell, rFrom, rTo, cFrom, cTo, leftHanded) {
  const H = front.length;
  const W = front[0].length;
  const nRows = rTo - rFrom + 1;
  const nCols = cTo - cFrom + 1;
  const m = Math.max(26, cell + 10); // margin for numbers
  const canvas = document.createElement("canvas");
  const scale = 2; // crisp when printed
  canvas.width = (nCols * cell + 2 * m) * scale;
  canvas.height = (nRows * cell + 2 * m) * scale;
  const g = canvas.getContext("2d");
  g.scale(scale, scale);
  g.fillStyle = "#fff";
  g.fillRect(0, 0, canvas.width, canvas.height);
  // stitch number -> chart column (0-based from the left)
  const colOf = (st) => (leftHanded ? st - 1 : W - st);
  for (let i = 0; i < nRows; i++) {
    const rowNo = rTo - i;
    const line = front[H - rowNo];
    for (let j = 0; j < nCols; j++) {
      const st = leftHanded ? cFrom + j : cTo - j;
      g.fillStyle = line[colOf(st)] === "#" ? colors[1] : colors[0];
      g.fillRect(m + j * cell, m + i * cell, cell, cell);
    }
  }
  // grid
  for (let j = 0; j <= nCols; j++) {
    const st = leftHanded ? cFrom + j - 1 : cTo - j + 1;
    const major = (st % 10 === 0 && !leftHanded) || ((st) % 10 === 0 && leftHanded);
    g.strokeStyle = major ? "rgba(0,0,0,.75)" : "rgba(0,0,0,.25)";
    g.lineWidth = major ? 1.2 : .6;
    g.beginPath(); g.moveTo(m + j * cell, m); g.lineTo(m + j * cell, m + nRows * cell); g.stroke();
  }
  for (let i = 0; i <= nRows; i++) {
    const rowNo = rTo - i;
    const major = rowNo % 10 === 0;
    g.strokeStyle = major ? "rgba(0,0,0,.75)" : "rgba(0,0,0,.25)";
    g.lineWidth = major ? 1.2 : .6;
    g.beginPath(); g.moveTo(m, m + i * cell); g.lineTo(m + nCols * cell, m + i * cell); g.stroke();
  }
  g.strokeStyle = "#000"; g.lineWidth = 1.5;
  g.strokeRect(m, m, nCols * cell, nRows * cell);
  // numbers
  const fs = Math.max(8, Math.min(12, cell - 4));
  g.fillStyle = "#222";
  g.font = `${fs}px system-ui, sans-serif`;
  g.textBaseline = "middle";
  for (let i = 0; i < nRows; i++) {
    const rowNo = rTo - i;
    if (rowNo % 5 !== 0 && rowNo !== rFrom && rowNo !== rTo && cell < 14) continue;
    g.font = `${rowNo % 10 === 0 ? "bold " : ""}${fs}px system-ui, sans-serif`;
    const y = m + i * cell + cell / 2;
    g.textAlign = "right"; g.fillText(String(rowNo), m - 4, y);
    g.textAlign = "left"; g.fillText(String(rowNo), m + nCols * cell + 4, y);
  }
  for (let j = 0; j < nCols; j++) {
    const st = leftHanded ? cFrom + j : cTo - j;
    if (st % 5 !== 0 && st !== cFrom && st !== cTo) continue;
    g.font = `${st % 10 === 0 ? "bold " : ""}${fs}px system-ui, sans-serif`;
    const x = m + j * cell + cell / 2;
    g.textAlign = "center";
    g.fillText(String(st), x, m - fs / 2 - 3);
    g.fillText(String(st), x, m + nRows * cell + fs / 2 + 4);
  }
  return { src: canvas.toDataURL("image/png"), width: nCols * cell + 2 * m };
}

// Whole chart, small, with the section grid drawn on top.
function drawOverview(front, colors, sections, leftHanded, maxW = 620, maxH = 720) {
  const H = front.length;
  const W = front[0].length;
  const cell = Math.max(1, Math.min(maxW / W, maxH / H));
  const canvas = document.createElement("canvas");
  const scale = 2;
  canvas.width = Math.ceil(W * cell * scale);
  canvas.height = Math.ceil(H * cell * scale);
  const g = canvas.getContext("2d");
  g.scale(scale, scale);
  for (let i = 0; i < H; i++) {
    for (let c = 0; c < W; c++) {
      g.fillStyle = front[i][c] === "#" ? colors[1] : colors[0];
      g.fillRect(c * cell, i * cell, cell + .5, cell + .5);
    }
  }
  if (sections) {
    for (const s of sections) {
      const x0 = leftHanded ? (s.cFrom - 1) * cell : (W - s.cTo) * cell;
      const y0 = (H - s.rTo) * cell;
      const w = (s.cTo - s.cFrom + 1) * cell;
      const h = (s.rTo - s.rFrom + 1) * cell;
      g.strokeStyle = "#fff"; g.lineWidth = 3; g.strokeRect(x0, y0, w, h);
      g.strokeStyle = "#d81b78"; g.lineWidth = 1.5; g.strokeRect(x0, y0, w, h);
      const label = String(s.n);
      g.font = "bold 14px system-ui, sans-serif";
      g.textAlign = "center"; g.textBaseline = "middle";
      const tw = g.measureText(label).width + 10;
      g.fillStyle = "rgba(255,255,255,.9)";
      g.fillRect(x0 + w / 2 - tw / 2, y0 + h / 2 - 10, tw, 20);
      g.fillStyle = "#111";
      g.fillText(label, x0 + w / 2, y0 + h / 2 + 1);
    }
  }
  return canvas.toDataURL("image/png");
}

function sectionsFor(H, W, size) {
  const out = [];
  let n = 1;
  for (let r = 1; r <= H; r += size.rows) {
    for (let c = 1; c <= W; c += size.cols) {
      out.push({ n: n++, rFrom: r, rTo: Math.min(H, r + size.rows - 1), cFrom: c, cTo: Math.min(W, c + size.cols - 1) });
    }
  }
  return out;
}

function render() {
  const s = project.settings;
  const colors = s.color_hex;
  const names = s.color_names;
  const front = pat.front;
  const H = front.length;
  const W = front[0].length;
  const size = sizeFor(document.getElementById("o-size").value, W, H);
  for (const opt of document.getElementById("o-size").options) {
    const p = sizeFor(opt.value, W, H).pages;
    opt.textContent = `${{ large: "Large", medium: "Medium", small: "Compact" }[opt.value]} squares: ${p} chart page${p > 1 ? "s" : ""}`;
  }
  const plainWords = document.getElementById("o-words").value === "plain";
  const sections = sectionsFor(H, W, size);
  const lefty = s.left_handed;
  const tech = s.technique === "reversible" ? "Reversible overlay mosaic" : "Overlay mosaic";
  const doc = document.getElementById("doc");
  const sheets = [];

  // ----- cover -----
  const yarnCard = (i) => {
    const chipEl = el("div", { class: "chip-color" });
    chipEl.style.background = colors[i];
    const rowsCount = pat.rows.filter((r, k) => k % 2 === i).length;
    return el("div", { class: "yarn-card" }, chipEl,
      el("div", { class: "label" },
        el("strong", { text: names[i] }),
        `${i === 0 ? "Background" : "Design"} · ${i === 0 ? "odd" : "even"} rows (${rowsCount}) · ${colors[i]}`));
  };
  const facts = [
    ["Technique", tech + (s.technique === "reversible" ? " (the back shows the design too)" : "")],
    ["Size", `${W} stitches × ${H} rows (${s.edge_stitches} border stitch${s.edge_stitches > 1 ? "es" : ""} each side)`],
    ["Row 1", s.foundation === "fsc" ? "Foundation single crochet" : "Starting chain, then single crochet"],
    ["Each row", s.row_method === "continuous" ? "Right side facing, yarn carried back (no cutting)" : "Right side facing, cut the yarn at the end"],
    ["Direction", lefty ? "Left to right (left-handed)" : "Right to left"],
    ["Tails", { fringe: "Left as fringe", border: "Hidden in a border", weave: "Woven in" }[s.finishing]],
    ["Terms", "US crochet terms"],
  ];
  const problems = pat.ok ? null : el("p", { class: "error",
    text: `Note: ${pat.problems.length} square(s) can't be crocheted as drawn. Fix them in the editor before you start.` });
  sheets.push(el("section", { class: "sheet cover" },
    el("p", { class: "brand-line" }, el("img", { src: "/static/logo.png", alt: "" }), "Tidy Mosaics"),
    el("p", { class: "subtitle", text: tech + " · crochet pattern" }),
    el("h1", { text: project.name }),
    problems,
    el("div", { class: "cover-grid" },
      el("div", { class: "cover-chart" }, el("img", { src: drawOverview(front, colors, null, lefty, 520, 640), alt: "The finished design" })),
      el("div", {},
        el("h2", { text: "Yarn" }),
        el("div", { class: "yarn-cards" }, yarnCard(0), yarnCard(1)),
        el("h2", { text: "At a glance" }),
        el("table", { class: "facts" }, el("tbody", {}, ...facts.map(([k, v]) => el("tr", {}, el("th", { text: k }), el("td", { text: v }))))),
        el("h2", { text: "You'll also need" }),
        el("ul", {},
          el("li", { text: "A crochet hook in the size your yarn label recommends" }),
          el("li", { text: "A yarn needle and scissors" }),
          el("li", { text: "Stitch markers (optional), to mark every 10th stitch" })))),
  ));

  // ----- before you start -----
  if (document.getElementById("o-guide").checked) {
    sheets.push(el("section", { class: "sheet guide-sheet" },
      el("h2", { text: "Before you start" }),
      el("ul", {}, ...pat.notes.map((n) => el("li", { text: n }))),
      el("h2", { text: "Abbreviations (US terms)" }),
      el("dl", { class: "abbr" }, ...Object.entries(pat.abbreviations).flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])),
      el("h2", { text: "Stitch guide" }),
      el("dl", { class: "guide" }, ...Object.entries(pat.stitch_guide).flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])),
    ));
  }

  // ----- chart -----
  const legend = el("div", { class: "legend" },
    el("span", {}, swatch(colors[0], ".2in"), ` ${names[0]}`),
    el("span", {}, swatch(colors[1], ".2in"), ` ${names[1]}`),
    el("span", { text: "Each square is one stitch. Row 1 is at the bottom." }),
    el("span", { text: `Stitch 1 is the first stitch of every row (on the ${lefty ? "left" : "right"}).` }));
  const chartSheet = el("section", { class: "sheet chart-overview" },
    el("h2", { text: "Chart" }), legend,
    el("img", { class: "chart overview", src: drawOverview(front, colors, document.getElementById("o-sections").checked ? sections : null, lefty), alt: "Whole chart" }));
  if (document.getElementById("o-sections").checked) {
    chartSheet.append(el("p", { class: "note", text:
      `The numbered boxes show the ${sections.length} chart section${sections.length > 1 ? "s" : ""} on the following pages, in the order you'll reach them.` }));
  }
  if (pat.back) {
    chartSheet.append(el("h2", { text: "Back (as seen from behind)" }),
      el("img", { class: "chart back", src: drawOverview(pat.back, colors, null, !lefty, 520, 360), alt: "Back of the work" }));
  }
  sheets.push(chartSheet);

  if (document.getElementById("o-sections").checked) {
    for (const sec of sections) {
      const img = drawSection(front, colors, size.cell, sec.rFrom, sec.rTo, sec.cFrom, sec.cTo, lefty);
      sheets.push(el("section", { class: "sheet section" },
        el("div", { class: "section-head" },
          el("h2", { text: `Chart section ${sec.n} of ${sections.length}` }),
          el("span", { class: "where", text: `Rows ${sec.rFrom}–${sec.rTo} · stitches ${sec.cFrom}–${sec.cTo}` })),
        el("img", { class: "chart", src: img.src, width: String(Math.round(img.width)), alt: `Chart section ${sec.n}` })));
    }
  }

  // ----- written rows -----
  if (document.getElementById("o-rows").checked) {
    // Say the row ending once instead of on every row, and drop the "(N sts)" the table shows anyway.
    const strip = (t) => t.replace(/\s*\(\d+ sts\)$/, "");
    const endOf = (t) => { const m = strip(t).match(/(?:Do not fasten off|Fasten off)[^]*$/); return m ? m[0] : ""; };
    const ends = pat.rows.slice(2, -2).map((r) => endOf(r.text));
    const common = ends.length && ends.every((e) => e && e === ends[0]) ? ends[0] : "";
    const rowText = (t) => {
      let out = strip(t);
      if (common && out.endsWith(common)) out = out.slice(0, -common.length).trim();
      return out;
    };
    // Plain English: the start and the finish are the same on nearly every row, so say them
    // once above the table and print only the middle of each row.
    const PLAIN = /^(?:.*?\((?:background|design) yarn\)\. )?(.*?)\. Then work (.*)\. Finish with (.*?)\. (.*?)\. You should have \d+ stitches\.$/;
    // Compare rows with the yarn name taken out, since odd and even rows name different yarns.
    const parts = pat.rows.map((r) => {
      const m = r.plain.match(PLAIN);
      return m && m.map((x) => x.split(r.color).join("the row's yarn"));
    });
    const mids = parts.slice(1);
    const same = (i) => mids.length && mids.every((m) => m && m[i] === mids[0][i]) ? mids[0][i] : null;
    const pStart = same(1), pFinish = same(3), pEnd = same(4);
    const plainText = (r, k) => {
      const m = parts[k];
      if (!m || k === 0) return r.plain;
      let out = "";
      if (m[1] !== pStart) out += m[1] + ". Then ";
      out += m[2].charAt(0).toUpperCase() + m[2].slice(1) + ".";
      if (m[3] !== pFinish) out += ` Finish with ${m[3]}.`;
      if (m[4] !== pEnd) out += ` ${m[4]}.`;
      return out;
    };
    const plainNote = [
      pStart && `Start every row from row 2 on the same way: ${pStart.charAt(0).toLowerCase() + pStart.slice(1)}.`,
      "The table then lists the stitches in between, in the order you work them.",
      pFinish && `Finish every row with ${pFinish}.`,
      pEnd && `${pEnd}.`,
    ].filter(Boolean).join(" ");
    // Each row: a heading line, the steps as small "buttons" in working order (as on the
    // follow-along page), then the row in words underneath.
    const chipClass = (st) => ["pchip", st.kind === "mdc" ? "mdc" : "", st.kind === "anch-dc" ? "anch" : "",
      st.kind === "end" ? "end" : ""].join(" ").trim();
    const rowBlocks = pat.rows.map((r, k) =>
      el("div", { class: `prow ${k % 2 ? "even" : "odd"}` },
        el("div", { class: "prow-head" },
          el("span", { class: "tick" }),
          el("strong", { class: "num", text: `Row ${r.number}` }),
          el("span", { class: "yarn" }, swatch(colors[k % 2]), r.color),
          el("span", { class: "sts", text: `${r.stitch_count} sts` })),
        el("div", { class: "pchips" }, ...r.steps.map((st) => el("span", { class: chipClass(st), text: st.label }))),
        el("p", { class: "ptext", text: plainWords ? plainText(r, k) : rowText(r.text) })));
    sheets.push(el("section", { class: "sheet rows-sheet" },
      el("h2", { text: "Row by row" }),
      el("p", { class: "note", text: "Check off each row as you finish it. Stitch counts include the border stitches. " +
        "The rounded boxes are the steps in the order you work them: pink = mosaic double crochet" +
        (s.technique === "reversible" ? ", dashed = anchored double crochet" : "") + "." +
        (common && !plainWords ? ` At the end of every row: ${common}` : "") }),
      plainWords ? el("p", { class: "note how-rows", text: plainNote }) : null,
      el("div", { class: "prows" }, ...rowBlocks),
      el("h2", { text: "Finishing" }),
      el("p", { text: pat.finishing }),
      el("p", { class: "footer-note", text: `Tidy Mosaics · ${project.name} · ${W} × ${H}` })));
  }
  doc.replaceChildren(...sheets);
}

async function start() {
  project = await api(`/api/projects/${id}`);
  pat = await api(`/api/projects/${id}/pattern`);
  document.title = `${project.name} · pattern`;
  for (const id_ of ["o-size", "o-words", "o-sections", "o-rows", "o-guide"]) {
    document.getElementById(id_).addEventListener("change", render);
  }
  render();
}
start().catch((e) => showError(document.getElementById("error"), e));
