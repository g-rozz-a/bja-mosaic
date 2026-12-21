// Shared helpers. No external libraries; everything is served from this computer.

export async function api(path, options = {}) {
  const opts = { credentials: "same-origin", ...options };
  opts.headers = { "X-Mosaic": "1", ...(options.headers || {}) };
  if (opts.body && !(opts.body instanceof FormData)) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(path, opts);
  if (res.status === 401) {
    window.location.href = "/login";
    throw new Error("Please sign in.");
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let msg = data.detail || `Something went wrong (${res.status}).`;
    if (Array.isArray(msg)) msg = msg.map((d) => d.msg || String(d)).join("; ");
    throw new Error(msg);
  }
  return data;
}

export function param(name) {
  return new URLSearchParams(window.location.search).get(name);
}

export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children) if (c !== null && c !== undefined) node.append(c);
  return node;
}

export function showError(target, err) {
  target.textContent = err ? (err.message || String(err)) : "";
  target.hidden = !err;
}

// Draw a chart. rows: strings, top row first, "." = colour A, "#" = colour B.
// opts: cell, rowH (row height as a fraction of stitch width), highlightRow (1-based from bottom),
// problems [{row, column}], marks [[row, col]], numbers (draw row/stitch numbers), dimAbove.
export function drawChart(canvas, rows, colours, opts = {}) {
  const cell = opts.cell || 8;
  const ch = Math.max(1, Math.round(cell * (opts.rowH || 1)));
  const H = rows.length;
  const W = rows[0].length;
  const pad = opts.numbers ? 28 : 0;
  canvas.width = W * cell + pad;
  canvas.height = H * ch + (opts.numbers ? 18 : 0);
  const g = canvas.getContext("2d");
  g.fillStyle = "#ffffff";
  g.fillRect(0, 0, canvas.width, canvas.height);
  for (let i = 0; i < H; i++) {
    const line = rows[i];
    for (let c = 0; c < W; c++) {
      g.fillStyle = line[c] === "#" ? colours[1] : colours[0];
      g.fillRect(c * cell, i * ch, cell, ch);
    }
  }
  if (cell >= 5) {
    g.lineWidth = 1;
    for (let c = 0; c <= W; c++) {
      g.strokeStyle = c % 10 === 0 ? "rgba(255,255,255,0.55)" : "rgba(128,128,128,0.35)";
      g.beginPath(); g.moveTo(c * cell + 0.5, 0); g.lineTo(c * cell + 0.5, H * ch); g.stroke();
    }
    for (let r = 0; r <= H; r++) {
      const rowNo = H - r;
      g.strokeStyle = rowNo % 10 === 0 ? "rgba(255,255,255,0.55)" : "rgba(128,128,128,0.35)";
      g.beginPath(); g.moveTo(0, r * ch + 0.5); g.lineTo(W * cell, r * ch + 0.5); g.stroke();
    }
  }
  if (opts.highlightRow) {
    const y = (H - opts.highlightRow) * ch;
    if (opts.dimAbove) {
      g.fillStyle = "rgba(255,255,255,0.55)";
      g.fillRect(0, 0, W * cell, y);
    }
    g.strokeStyle = "#e0218a";
    g.lineWidth = Math.max(2, Math.round(ch / 4));
    g.strokeRect(1, y + 1, W * cell - 2, ch - 2);
  }
  for (const p of opts.problems || []) {
    g.strokeStyle = "#ff1744";
    g.lineWidth = 2;
    g.strokeRect((p.column - 1) * cell + 1, (H - p.row) * ch + 1, cell - 2, ch - 2);
  }
  if (opts.marks && opts.marks.length) {
    g.fillStyle = "#e0218a";
    const rad = Math.max(1, Math.min(cell, ch) / 4);
    for (const [r, c] of opts.marks) {
      g.beginPath();
      g.arc((c - 1) * cell + cell / 2, (H - r) * ch + ch / 2, rad, 0, Math.PI * 2);
      g.fill();
    }
  }
  if (opts.numbers) {
    g.fillStyle = "#333";
    g.font = "11px system-ui, sans-serif";
    g.textBaseline = "middle";
    for (let rowNo = 10; rowNo <= H; rowNo += 10) {
      g.fillText(String(rowNo), W * cell + 4, (H - rowNo) * ch + ch / 2);
    }
    g.fillText("1", W * cell + 4, (H - 1) * ch + ch / 2);
    g.textBaseline = "top";
    for (let col = 10; col <= W; col += 10) {
      g.fillText(String(col), (col - 1) * cell, H * ch + 4);
    }
  }
  return { cell, ch, W, H };
}

// Group a row's stitches into runs: [["sc blo", 4], ["mdc", 1], ...]
export function runs(stitches) {
  const out = [];
  for (const s of stitches) {
    if (out.length && out[out.length - 1][0] === s) out[out.length - 1][1]++;
    else out.push([s, 1]);
  }
  return out;
}

// WCAG contrast ratio between two #rrggbb colours: 1 (same) to 21 (black on white).
export function contrastRatio(a, b) {
  const lum = (hex) => {
    const v = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  };
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

export function contrastMessage(ratio) {
  const r = ratio.toFixed(1);
  if (ratio < 2) return `Contrast ${r}:1. These two are very close, so the design will be hard to see.`;
  if (ratio < 3.5) return `Contrast ${r}:1. Readable up close, but a stronger difference shows the design better.`;
  return `Contrast ${r}:1. Good, the design will stand out.`;
}
