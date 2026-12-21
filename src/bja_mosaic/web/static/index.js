import { api, el, showError } from "/static/common.js";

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
    list.append(el("article", { class: "card project" },
      el("h3", { text: p.name }),
      el("div", { class: "meta", text: `${p.width} stitches × ${p.rows} rows · ${kind} · on row ${p.current_row}` }),
      el("div", { class: "actions" },
        el("a", { class: "button", href: `/editor?id=${p.id}`, text: "Edit" }),
        el("a", { class: "button secondary", href: `/follow?id=${p.id}`, text: "Follow along" }),
        el("a", { class: "button secondary", href: `/print?id=${p.id}`, text: "Print" }),
        del)));
  }
}

document.getElementById("photo-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = ev.target;
  const err = document.getElementById("photo-error");
  const go = document.getElementById("photo-go");
  showError(err, null);
  const data = new FormData();
  for (const [k, v] of new FormData(form).entries()) {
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
