"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

async function api(method, path, body) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new Error((data && data.error) || `HTTP ${res.status}`);
  return data;
}

const hex = (c) => (c || "").replace(/^#/, "");
const toColorInput = (c) => "#" + (hex(c) || "ffffff").padStart(6, "0").slice(0, 6);
const TYPE_NAMES = { clock: "Clock", date: "Date", weather: "Weather", text: "Text", ha: "Home Assistant",
                     animation: "Animation" };
const HA_STATES = {
  connected: ["Home Assistant connected", "ok"],
  connecting: ["Home Assistant: connecting…", "warn"],
  disconnected: ["Home Assistant disconnected", "bad"],
  "token refused": ["Home Assistant: token refused", "bad"],
  "not configured": ["Home Assistant not configured", ""],
};

let icons = [];
let scenes = [];
let pages = [];
let lastShowing = null;
let previewStamp = 0;

// ---- live status -----------------------------------------------------------

function setChip(el, text, cls) {
  el.textContent = text;
  el.className = "chip " + (cls || "");
}

function refreshPreview(force) {
  const now = Date.now();
  if (!force && now - previewStamp < 15000) return;
  previewStamp = now;
  $("#live").src = "/api/preview?t=" + now;
}

async function pollStatus() {
  try {
    const s = await api("GET", "/api/status");
    const p = s.panel;
    if (s.paused_minutes > 0) setChip($("#chip-panel"), `Bluetooth released (${s.paused_minutes} min)`, "warn");
    else setChip($("#chip-panel"), p.connected ? `Panel connected${p.via && p.via !== "local Bluetooth" ? " (" + p.via + ")" : ""}`
                                               : "Panel disconnected", p.connected ? "ok" : "bad");
    const [label, cls] = HA_STATES[s.ha.state] || [s.ha.state, ""];
    setChip($("#chip-ha"), label, cls);
    $("#showing").textContent = s.showing ? `Showing: ${s.showing}` : "Nothing shown yet";
    const err = $("#panel-error");
    err.hidden = !s.last_error;
    err.textContent = s.last_error || "";
    $("#btn-screen").textContent = s.screen.on ? "Turn screen off" : "Turn screen on";
    $("#btn-screen").dataset.on = s.screen.on ? "1" : "0";
    if (document.activeElement !== $("#brightness")) {
      $("#brightness").value = s.screen.brightness;
      $("#brightness-value").textContent = s.screen.brightness + "%";
    }
    if (!s.screen.on) setChip($("#chip-panel"), s.screen.phase === "night" ? "Screen off (night)" : "Screen off", "warn");
    $("#btn-pause").hidden = s.paused_minutes > 0;
    $("#btn-resume").hidden = !(s.paused_minutes > 0);
    let haText = s.ha.configured ? `${label}${s.ha.version ? " (" + s.ha.version + ")" : ""} — ${s.ha.url}` : label;
    if (s.ha.error) haText += ` — ${s.ha.error}`;
    $("#ha-status").textContent = haText;
    $("#ha-yaml").textContent =
`- event: ${s.ha.event}
  event_data:
    text: "Washing machine done!"
    icon: bell          # optional: ${icons.join(", ")}
    color: "00ff80"     # optional
    seconds: 20         # optional
    effect: santa       # optional: ${scenes.map((s) => s.name).join(", ")}`;
    window.haValues = s.ha_values || {};
    window.haErrors = s.ha_errors || {};
    if (s.showing !== lastShowing) {
      lastShowing = s.showing;
      refreshPreview(true);
    } else {
      refreshPreview(false);
    }
  } catch (e) {
    setChip($("#chip-panel"), "Service unreachable", "bad");
  }
}

// ---- icons -----------------------------------------------------------------

function fillIconSelects() {
  for (const sel of $$(".icon-select")) {
    sel.innerHTML = '<option value="">none</option>' + icons.map((i) => `<option>${i}</option>`).join("");
  }
}

function fillScenes() {
  for (const sel of $$(".effect-select")) {
    const group = document.createElement("optgroup");
    group.label = "over an animation";
    group.append(...scenes.map((s) => new Option(s.name, s.name)));
    sel.append(group);
  }
  $("#scene-select").append(new Option("surprise (the films of the season)", "surprise"),
                            ...scenes.map((s) => new Option(s.name, s.name)));
  const groups = {};
  for (const s of scenes) {
    if (!groups[s.theme]) {
      const title = document.createElement("h3");
      title.textContent = ({ newyear: "New Year", seasons: "First day of each season", birthday: "Birthdays" }[s.theme] || s.theme[0].toUpperCase() + s.theme.slice(1))
        + (scenes.some((o) => o.theme === s.theme && o.in_season) ? " (today)" : "");
      groups[s.theme] = document.createElement("div");
      groups[s.theme].className = "scenes";
      $("#scenes").append(title, groups[s.theme]);
    }
  }
  scenes.forEach((s) => {
    const b = document.createElement("button");
    b.className = "scene";
    b.title = `Play ${s.name} on the panel`;
    b.innerHTML = `<img loading="lazy" alt=""><span></span>`;
    $("img", b).src = "/api/render?effect=" + encodeURIComponent(s.name);
    $("span", b).textContent = s.name;
    b.addEventListener("click", async () => {
      try {
        await api("POST", "/api/notify", { effect: s.name, seconds: s.seconds });
        $("span", b).textContent = "on its way…";
      } catch (e) {
        $("span", b).textContent = e.message;
      }
      setTimeout(() => { $("span", b).textContent = s.name; }, 2500);
    });
    groups[s.theme].append(b);
  });
}

function previewUrl(text, color, icon, effect) {
  const q = new URLSearchParams({ text: text || " ", color: hex(color), icon: icon || "", effect: effect || "" });
  return "/api/render?" + q.toString();
}

function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

// ---- notify ----------------------------------------------------------------

const notifyForm = $("#notify-form");
const updateNotifyPreview = debounce(() => {
  const f = notifyForm.elements;
  $("#notify-preview").src = previewUrl(f.text.value, f.color.value, f.icon.value, f.effect.value);
}, 250);
notifyForm.addEventListener("input", updateNotifyPreview);
notifyForm.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = notifyForm.elements;
  const body = { text: f.text.value, color: hex(f.color.value), icon: f.icon.value || null, effect: f.effect.value };
  if (f.seconds.value) body.seconds = Number(f.seconds.value);
  try {
    const r = await api("POST", "/api/notify", body);
    $("#notify-result").textContent = r.kind === "text" ? "Sent (the panel scrolls it)" : r.kind === "gif" ? "Sent (scrolling GIF, a few seconds to upload)" : "Sent";
    setTimeout(() => refreshPreview(true), 3000);
  } catch (e) {
    $("#notify-result").textContent = "Error: " + e.message;
  }
});

// ---- pages -----------------------------------------------------------------

function pageSummary(p) {
  if (p.type === "text") return p.text;
  if (p.type === "animation") return `${p.scene}, ${p.every ? `every ${p.every} min` : "every round"}`;
  if (p.type === "ha") {
    const v = (window.haValues || {})[p.id];
    const err = (window.haErrors || {})[p.id];
    return err ? "error: " + err : v ? "→ " + v : "(empty: page skipped) " + p.template;
  }
  return "";
}

function renderPages() {
  const ul = $("#pages");
  ul.innerHTML = "";
  pages.forEach((p, i) => {
    const li = document.createElement("li");
    li.className = p.enabled ? "" : "off";
    const title = p.name || TYPE_NAMES[p.type];
    li.innerHTML = `
      <input type="checkbox" ${p.enabled ? "checked" : ""} title="Enabled">
      <span class="badge">${TYPE_NAMES[p.type]}</span>
      <span class="label"><b></b><small></small></span>
      <button class="ghost icon" data-move="-1" ${i === 0 ? "disabled" : ""} title="Move up">↑</button>
      <button class="ghost icon" data-move="1" ${i === pages.length - 1 ? "disabled" : ""} title="Move down">↓</button>
      ${["text", "ha", "animation"].includes(p.type) ? '<button class="ghost icon" data-edit title="Edit">✎</button>' : ""}
      <button class="ghost icon" data-del title="Delete">✕</button>`;
    $("b", li).textContent = title;
    $("small", li).textContent = pageSummary(p);
    $("input", li).addEventListener("change", async (ev) => {
      await api("PUT", `/api/pages/${p.id}`, { enabled: ev.target.checked });
      await loadPages();
    });
    li.querySelectorAll("[data-move]").forEach((b) => b.addEventListener("click", async () => {
      const ids = pages.map((x) => x.id);
      const j = i + Number(b.dataset.move);
      [ids[i], ids[j]] = [ids[j], ids[i]];
      await api("POST", "/api/pages/order", { ids });
      await loadPages();
    }));
    const edit = $("[data-edit]", li);
    if (edit) edit.addEventListener("click", () => openPageDialog(p));
    $("[data-del]", li).addEventListener("click", async () => {
      if (!confirm(`Delete the page "${title}"?`)) return;
      await api("DELETE", `/api/pages/${p.id}`);
      await loadPages();
    });
    ul.appendChild(li);
  });
}

async function loadPages() {
  pages = await api("GET", "/api/pages");
  renderPages();
}

const dialog = $("#page-dialog");
const pageForm = $("#page-form");

function openPageDialog(page) {
  const f = pageForm.elements;
  pageForm.reset();
  f.id.value = page.id || "";
  f.type.value = page.type;
  f.name.value = page.name || "";
  f.text.value = page.text || "";
  f.template.value = page.template || "";
  f.color.value = toColorInput(page.color || "ffffff");
  f.icon.value = page.icon || "";
  f.effect.value = page.effect || "scroll";
  f.scene.value = page.scene || "surprise";
  f.seconds.value = page.seconds || 10;
  f.every.value = page.every ?? 10;
  $("#page-dialog-title").textContent = (page.id ? "Edit: " : "New page: ") + TYPE_NAMES[page.type];
  $$("[data-for]", pageForm).forEach((el) => { el.hidden = !el.dataset.for.split(" ").includes(page.type); });
  const v = (window.haValues || {})[page.id];
  $("#page-ha-value").textContent = page.id && page.type === "ha" ? `Current value: ${v || "(empty)"}` : "";
  $("#page-error").hidden = true;
  updatePagePreview();
  dialog.showModal();
}

const updatePagePreview = debounce(() => {
  const f = pageForm.elements;
  if (f.type.value === "animation") {
    const name = f.scene.value === "surprise" ? scenes[Math.floor(Math.random() * scenes.length)].name : f.scene.value;
    $("#page-preview").src = previewUrl("", "", "", name);
  }
  if (f.type.value === "text") $("#page-preview").src = previewUrl(f.text.value, f.color.value, f.icon.value, f.effect.value);
}, 250);
pageForm.addEventListener("input", updatePagePreview);

pageForm.addEventListener("submit", async (ev) => {
  if (ev.submitter && ev.submitter.value !== "save") return;
  ev.preventDefault();
  const f = pageForm.elements;
  let body = { type: f.type.value, name: f.name.value, color: hex(f.color.value), icon: f.icon.value || null,
                 effect: f.effect.value };
  if (body.type === "animation") {
    body = { type: "animation", name: f.name.value, scene: f.scene.value, seconds: Number(f.seconds.value) || 10,
             every: f.every.value === "" ? 10 : Number(f.every.value) };
  }
  if (body.type === "text") body.text = f.text.value;
  if (body.type === "ha") body.template = f.template.value;
  try {
    if (f.id.value) await api("PUT", `/api/pages/${f.id.value}`, body);
    else await api("POST", "/api/pages", body);
    dialog.close();
    await loadPages();
  } catch (e) {
    $("#page-error").hidden = false;
    $("#page-error").textContent = e.message;
  }
});

$$("[data-add]").forEach((b) => b.addEventListener("click", async () => {
  const type = b.dataset.add;
  if (["text", "ha", "animation"].includes(type)) return openPageDialog({ type });
  await api("POST", "/api/pages", { type });
  await loadPages();
}));

// ---- settings --------------------------------------------------------------

const settingsForm = $("#settings-form");

async function loadSettings() {
  const s = await api("GET", "/api/settings");
  for (const el of settingsForm.elements) {
    if (!el.name || !(el.name in s)) continue;
    if (el.type === "checkbox") el.checked = !!s[el.name];
    else if (el.type === "color") el.value = toColorInput(s[el.name]);
    else el.value = s[el.name] ?? "";
  }
}

settingsForm.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const body = {};
  for (const el of settingsForm.elements) {
    if (!el.name) continue;
    if (el.type === "checkbox") body[el.name] = el.checked;
    else if (el.type === "color") body[el.name] = hex(el.value);
    else if (el.type === "number") body[el.name] = el.value === "" ? null : Number(el.value);
    else body[el.name] = el.value;
  }
  try {
    const r = await api("PUT", "/api/settings", body);
    $("#settings-result").textContent = r.changed.length ? "Saved" : "Nothing changed";
  } catch (e) {
    $("#settings-result").textContent = "Error: " + e.message;
  }
});

// ---- screen ----------------------------------------------------------------

$("#btn-screen").addEventListener("click", async (ev) => {
  const on = ev.target.dataset.on !== "1";
  try { await api("POST", "/api/power", { on }); } catch (e) { alert(e.message); }
  pollStatus();
});
$("#brightness").addEventListener("input", (ev) => { $("#brightness-value").textContent = ev.target.value + "%"; });
$("#brightness").addEventListener("change", async (ev) => {
  try { await api("POST", "/api/brightness", { level: Number(ev.target.value) }); } catch (e) { alert(e.message); }
  pollStatus();
});

// ---- pause -----------------------------------------------------------------

$("#btn-pause").addEventListener("click", async () => { await api("POST", "/api/pause", { minutes: 10 }); pollStatus(); });
$("#btn-resume").addEventListener("click", async () => { await api("POST", "/api/resume", {}); pollStatus(); });

// ---- start -----------------------------------------------------------------

(async () => {
  icons = await api("GET", "/api/icons");
  scenes = await api("GET", "/api/scenes");
  fillIconSelects();
  fillScenes();
  notifyForm.elements.icon.value = "bell";
  updateNotifyPreview();
  await Promise.all([loadSettings(), loadPages(), pollStatus()]);
  setInterval(pollStatus, 3000);
  setInterval(() => { if (pages.some((p) => p.type === "ha")) renderPages(); }, 10000);
})();
