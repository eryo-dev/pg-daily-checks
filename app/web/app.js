"use strict";

const params = new URLSearchParams(location.search);
if (params.get("t")) {
  sessionStorage.setItem("token", params.get("t"));
  history.replaceState(null, "", "/");
}
const TOKEN = sessionStorage.getItem("token") || "";

const ICON = { OK: "✅", WARN: "⚠️", FAIL: "❌", ERROR: "⛔" };
const state = {
  checks: [], servers: [], run: null, selected: new Set(), tags: new Set(), editing: null, polling: null,
  detailServerId: null, settings: { language: "tr", show_suggestions: true }, jobsInfo: null,
};

const $ = (id) => document.getElementById(id);
const builtinChecks = () => state.checks.filter((c) => c.kind === "builtin");
const jobChecks = () => state.checks.filter((c) => c.kind === "job");

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v === true) node.setAttribute(k, "");
    else if (v !== false && v != null) node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c != null) node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: { "X-Token": TOKEN, ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 403) throw new Error(T("unauthorized"));
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
function showTab(name) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  for (const t of ["panel", "servers", "jobs", "history"]) $(`tab-${t}`).hidden = t !== name;
  if (name === "history") renderHistory();
  if (name === "jobs") loadJobs();
}

function visibleServers() {
  if (!state.tags.size) return state.servers;
  return state.servers.filter((s) => s.tags.some((t) => state.tags.has(t)));
}

function panelChecks() {
  const cols = state.checks.filter((c) => c.kind === "builtin" || state.servers.some((s) => s.checks[c.id]?.enabled));
  const known = new Set(state.checks.map((c) => c.id));
  const missing = new Set(state.servers.flatMap((s) => Object.keys(s.checks)
    .filter((id) => s.checks[id].enabled && id.startsWith("job:") && !known.has(id))));
  return cols.concat([...missing].map((id) => ({ id, kind: "job", title: T("missing_job", { id }), params_schema: {} })));
}

function resultFor(serverId, checkId) {
  return state.run?.results.find((r) => r.server_id === serverId && r.check_id === checkId);
}

function renderTags() {
  const all = [...new Set(state.servers.flatMap((s) => s.tags))].sort();
  $("tag-filter").replaceChildren(
    ...all.map((t) => el("span", {
      class: "tag" + (state.tags.has(t) ? " on" : ""),
      onclick: () => { state.tags.has(t) ? state.tags.delete(t) : state.tags.add(t); renderTags(); renderGrid(); },
    }, t)),
  );
}

function renderGrid() {
  const running = state.polling !== null;
  const cols = panelChecks();
  const head = el("tr", {}, el("th", {}, T("col_server")), cols.map((c) => el("th", {}, c.title)));
  const rows = visibleServers().map((s) => {
    const enabled = state.checks.filter((c) => s.checks[c.id]?.enabled);
    const allSel = enabled.length && enabled.every((c) => state.selected.has(`${s.id}:${c.id}`));
    const box = el("input", {
      type: "checkbox", checked: !!allSel, disabled: !enabled.length,
      onchange: (e) => {
        enabled.forEach((c) => e.target.checked ? state.selected.add(`${s.id}:${c.id}`) : state.selected.delete(`${s.id}:${c.id}`));
        renderGrid();
      },
    });
    const name = el("th", {
      class: "srv" + (state.detailServerId === s.id ? " active" : ""),
      title: T("server_hint"),
      onclick: (e) => { if (e.target !== box) showServerDetail(s); },
    }, box, " ", s.name, el("div", { class: "muted" }, s.tags.join(", ")));
    const cells = cols.map((c) => {
      const key = `${s.id}:${c.id}`;
      if (!s.checks[c.id]?.enabled) return el("td", { class: "cell muted", title: T("cell_off") }, "·");
      const r = resultFor(s.id, c.id);
      const pending = running && !r && state.run?.targets?.has(key);
      return el("td", {
        class: `cell ${r ? r.status : ""} ${state.selected.has(key) ? "selected" : ""}`,
        title: `${r ? r.summary + "\n" : ""}${T("cell_hint")}`,
        onclick: (e) => {
          if (e.ctrlKey || e.metaKey) {
            state.selected.has(key) ? state.selected.delete(key) : state.selected.add(key);
            renderGrid();
          } else showServerDetail(s, c.id);
        },
      },
      el("span", { class: "icon" }, pending ? "⏳" : r ? ICON[r.status] : "—"));
    });
    return el("tr", {}, name, cells);
  });
  $("grid").replaceChildren(el("thead", {}, head), el("tbody", {}, rows.length ? rows : el("tr", {},
    el("td", { colspan: cols.length + 1, class: "muted" }, T("no_servers")))));
  $("run-selected").disabled = running || !state.selected.size;
  $("run-all").disabled = running;
  const r = state.run;
  const jobsErr = state.jobsInfo?.error;
  $("jobs-banner").hidden = !jobsErr;
  $("jobs-banner").textContent = jobsErr ? T("jobs_banner", { e: jobsErr }) : "";
  $("run-info").textContent = running ? T("running") : r ? T("last_run", { t: fmtTime(r.started_at) }) : "";
  renderDetail();
}

function showServerDetail(server, focusCheckId) {
  state.detailServerId = server.id;
  renderGrid();
  if (focusCheckId) document.getElementById(`sec-${focusCheckId}`)?.scrollIntoView({ block: "start" });
}

function resultTable(t) {
  return el("div", {},
    el("h4", {}, t.title),
    el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, t.columns.map((c) => el("th", {}, c)))),
      el("tbody", {}, t.rows.length ? t.rows.map((row) => el("tr", {}, row.map((v) => el("td", {}, v))))
        : el("tr", {}, el("td", { colspan: t.columns.length, class: "muted" }, T("no_rows")))))));
}

function renderDetail() {
  const server = state.servers.find((s) => s.id === state.detailServerId);
  $("detail").hidden = !server;
  $("tab-panel").classList.toggle("has-detail", !!server);
  if (!server) return;
  const checks = panelChecks().filter((c) => server.checks[c.id]?.enabled);
  const results = checks.map((c) => resultFor(server.id, c.id)).filter(Boolean);
  const counts = Object.keys(ICON).map((st) => [st, results.filter((r) => r.status === st).length]).filter(([, n]) => n);
  $("detail-title").textContent = `${server.name}  ${counts.map(([st, n]) => `${ICON[st]} ${n}`).join("  ")}`;
  $("detail-sub").textContent = `${server.ssh_user}@${server.host}:${server.port}` +
    (state.run ? ` · ${fmtTime(state.run.started_at)}` : "");
  $("detail-body").replaceChildren(...(checks.length ? checks.map((c) => {
    const r = resultFor(server.id, c.id);
    const pending = state.polling !== null && state.run?.targets?.has(`${server.id}:${c.id}`);
    return el("section", { id: `sec-${c.id}`, class: `result ${r ? r.status : ""}` },
      el("h3", {}, `${r ? ICON[r.status] : pending ? "⏳" : "—"} ${c.title}`),
      el("p", { class: "summary" }, r ? r.summary : pending ? T("running") : T("no_result")),
      r ? r.tables.map(resultTable) : null,
      r ? el("details", { open: r.status === "ERROR" && !!r.details && !r.tables.length },
        el("summary", {}, T("raw_output")), el("pre", {}, r.details || T("empty"))) : null);
  }) : [el("p", { class: "muted" }, T("no_checks_on"))]));
}
$("detail-close").addEventListener("click", () => { state.detailServerId = null; renderGrid(); });

async function startRun(targets) {
  try {
    const { run_id } = await api("POST", "/api/runs", { targets });
    const keys = new Set();
    const expanded = targets.length ? targets : visibleServers().map((s) => ({
      server_id: s.id, check_ids: state.checks.filter((c) => s.checks[c.id]?.enabled).map((c) => c.id),
    }));
    expanded.forEach((t) => t.check_ids.forEach((c) => keys.add(`${t.server_id}:${c}`)));
    state.run = { id: run_id, started_at: new Date().toISOString(), results: [], targets: keys };
    state.polling = setInterval(() => pollRun(run_id), 1000);
    renderGrid();
  } catch (e) { alert(e.message); }
}

async function pollRun(runId) {
  try {
    const run = await api("GET", `/api/runs/${runId}`);
    run.targets = state.run?.targets;
    state.run = run;
    if (run.finished_at) { clearInterval(state.polling); state.polling = null; }
  } catch (e) { clearInterval(state.polling); state.polling = null; alert(e.message); }
  renderGrid();
}

$("run-all").addEventListener("click", () => {
  if (state.tags.size) {
    const targets = visibleServers().map((s) => ({
      server_id: s.id, check_ids: state.checks.filter((c) => s.checks[c.id]?.enabled).map((c) => c.id),
    })).filter((t) => t.check_ids.length);
    if (targets.length) startRun(targets);
  } else startRun([]);
});
$("run-selected").addEventListener("click", () => {
  const by = new Map();
  for (const key of state.selected) {
    const i = key.indexOf(":");
    const sid = key.slice(0, i), cid = key.slice(i + 1);
    if (!by.has(sid)) by.set(sid, []);
    by.get(sid).push(cid);
  }
  startRun([...by].map(([sid, cids]) => ({ server_id: Number(sid), check_ids: cids })));
});

function renderServerList() {
  const rows = state.servers.map((s) => el("tr", { class: "clickable", onclick: () => openForm(s) },
    el("td", {}, s.name), el("td", {}, `${s.ssh_user}@${s.host}:${s.port}`), el("td", {}, s.tags.join(", ")),
    el("td", {}, state.checks.filter((c) => s.checks[c.id]?.enabled).map((c) => c.title).join(", "))));
  $("server-list").replaceChildren(
    el("thead", {}, el("tr", {}, ["col_name", "col_conn", "col_tags", "col_enabled"].map((h) => el("th", {}, T(h))))),
    el("tbody", {}, rows));
}

function paramInput(name, spec, value) {
  if (spec.choices) {
    return el("select", { name }, spec.choices.map((c) => el("option", { value: c, selected: c === value }, c)));
  }
  if (spec.type === "int") return el("input", { name, type: "number", value, min: spec.min, max: spec.max });
  if (spec.type === "list") return el("input", { name, value: (value || []).join(", ") });
  return el("input", { name, value: value ?? "" });
}

function checkFieldset(c, cfg) {
  return el("fieldset", { "data-check": c.id },
    el("legend", {}, el("label", {}, el("input", { type: "checkbox", name: "enabled", checked: cfg.enabled }), " ", c.title)),
    Object.entries(c.params_schema).map(([name, spec]) =>
      el("label", {}, spec.label, paramInput(name, spec, cfg.params[name] ?? spec.default))));
}

function jobRow(c, cfg) {
  const job = state.jobsInfo?.jobs.find((j) => `job:${j.id}` === c.id);
  return el("fieldset", { "data-check": c.id, class: "job" },
    el("label", {}, el("input", { type: "checkbox", name: "enabled", checked: cfg.enabled }), " ", c.title),
    job ? el("code", { class: "cmd" }, job.command) : null);
}

function renderFormSuggestions() {
  const wrap = $("form-suggestions-wrap");
  const pending = (state.jobsInfo?.templates || []).filter((tpl) => !tpl.added);
  wrap.hidden = !state.settings.show_suggestions || !pending.length;
  if (wrap.hidden) return;
  $("form-suggestions").replaceChildren(...pending.map((tpl) => el("div", { class: "sugg" },
    el("div", {}, el("strong", {}, tpl.name), el("div", { class: "muted" }, tpl.description)),
    el("button", { type: "button", onclick: () => addTemplate(tpl.id, true) }, T("add_and_enable")))));
}

function openForm(server) {
  state.editing = server;
  const f = $("server-form");
  f.hidden = false;
  $("form-title").textContent = server ? server.name : T("new_server");
  for (const k of ["name", "host", "port", "ssh_user", "key_path"]) {
    f.elements[k].value = server ? (server[k] ?? "") : { port: 22, ssh_user: "postgres" }[k] ?? "";
  }
  f.elements.tags.value = server ? server.tags.join(", ") : "";
  const cfgOf = (c) => server?.checks[c.id] || { enabled: false, params: {} };
  $("form-checks").replaceChildren(...builtinChecks().map((c) => checkFieldset(c, cfgOf(c))));
  const jobs = jobChecks();
  $("form-jobs").replaceChildren(...(jobs.length ? jobs.map((c) => jobRow(c, cfgOf(c)))
    : [el("p", { class: "muted" }, T("no_jobs_hint"))]));
  renderFormSuggestions();
  $("server-test").disabled = !server;
  $("server-delete").disabled = !server;
  setMsg("");
  $("hostkey").hidden = true;
  $("pw-allow").hidden = true;
}

function setMsg(text, isErr = false, hint = "") {
  $("form-msg").textContent = text;
  $("form-msg").className = isErr ? "err" : "";
  $("form-hint").textContent = hint;
  $("form-hint").hidden = !hint;
}

function readChecks() {
  return [...$("server-form").querySelectorAll("fieldset[data-check]")].map((fs) => {
    const check = state.checks.find((c) => c.id === fs.dataset.check);
    const params = {};
    for (const [name, spec] of Object.entries(check.params_schema)) {
      const v = fs.querySelector(`[name="${name}"]`).value;
      params[name] = spec.type === "int" ? Number(v) : spec.type === "list"
        ? v.split(",").map((x) => x.trim()).filter(Boolean) : v;
    }
    return { id: check.id, enabled: fs.querySelector('[name="enabled"]').checked, params };
  });
}

$("server-new").addEventListener("click", () => openForm(null));
$("server-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target.elements;
  const data = {
    name: f.name.value, host: f.host.value, port: Number(f.port.value), ssh_user: f.ssh_user.value,
    key_path: f.key_path.value || null, tags: f.tags.value.split(",").map((t) => t.trim()).filter(Boolean),
  };
  try {
    let id = state.editing?.id;
    if (id) await api("PUT", `/api/servers/${id}`, data);
    else id = (await api("POST", "/api/servers", data)).id;
    for (const c of readChecks()) {
      try { await api("PUT", `/api/servers/${id}/checks/${encodeURIComponent(c.id)}`, { enabled: c.enabled, params: c.params }); }
      catch (err) { throw new Error(`${c.id}: ${err.message}`); }
    }
    await loadServers();
    openForm(state.servers.find((s) => s.id === id));
    setMsg(T("saved"));
  } catch (err) { setMsg(err.message, true); }
});

$("server-delete").addEventListener("click", async () => {
  if (!state.editing || !confirm(T("delete_confirm", { name: state.editing.name }))) return;
  try {
    await api("DELETE", `/api/servers/${state.editing.id}`);
    $("server-form").hidden = true;
    await loadServers();
  } catch (err) { setMsg(err.message, true); }
});

$("server-test").addEventListener("click", async () => {
  setMsg(T("connecting"));
  $("hostkey").hidden = true;
  $("pw-allow").hidden = true;
  try {
    const r = await api("POST", `/api/servers/${state.editing.id}/test`);
    if (r.ok) setMsg(T("conn_ok"));
    else if (r.unknown_host_key) {
      setMsg(T("unknown_key"), true);
      $("hostkey-fp").textContent = r.fingerprint;
      $("hostkey").hidden = false;
    } else if (r.password_not_allowed) {
      setMsg(r.error, true, r.hint);
      $("pw-allow-input").value = "";
      $("pw-allow").hidden = false;
    } else setMsg(r.error, true, r.hint);
  } catch (err) { setMsg(err.message, true); }
});

$("pw-allow-btn").addEventListener("click", async () => {
  const input = $("pw-allow-input");
  try {
    await api("POST", `/api/servers/${state.editing.id}/allow-password`, { password: input.value });
    input.value = "";
    $("pw-allow").hidden = true;
    setMsg(T("pw_allowed"));
  } catch (err) { setMsg(err.message, true); }
});

$("hostkey-trust").addEventListener("click", async () => {
  try {
    await api("POST", `/api/servers/${state.editing.id}/trust`, { fingerprint: $("hostkey-fp").textContent });
    $("hostkey").hidden = true;
    setMsg(T("trusted"));
  } catch (err) { setMsg(err.message, true); }
});

$("config-export").addEventListener("click", async () => {
  try {
    const data = await api("GET", "/api/config/export");
    const a = el("a", {
      href: URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" })),
      download: `dbchecks-config-${new Date().toISOString().slice(0, 10)}.json`,
    });
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (err) { alert(err.message); }
});

$("config-import").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  try {
    const { count } = await api("POST", "/api/config/import", JSON.parse(await file.text()));
    await loadServers();
    alert(T("imported", { n: count }));
  } catch (err) { alert(T("import_failed", { e: err.message })); }
});

let cred = { password_set: false, available: true };
function renderCred(status = cred) {
  cred = status;
  $("cred-status").textContent = !cred.available ? T("cred_unavailable") : cred.password_set ? T("cred_set") : T("cred_unset");
  $("cred-clear").disabled = !cred.password_set;
  $("cred-password").disabled = !cred.available;
}

$("cred-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = $("cred-password");
  try {
    renderCred(await api("PUT", "/api/credentials", { password: input.value }));
    input.value = "";
  } catch (err) { alert(err.message); }
});

$("cred-clear").addEventListener("click", async () => {
  if (!confirm(T("cred_confirm"))) return;
  try { renderCred(await api("DELETE", "/api/credentials")); } catch (err) { alert(err.message); }
});

function rulesText(j) {
  return [["fail_if", j.fail_if], ["warn_if", j.warn_if], ["ok_if", j.ok_if]]
    .filter(([, v]) => v.length).map(([k, v]) => `${k}: ${v.join(" | ")}`).join("\n") || "exit code";
}

function jobCard(j, action) {
  return el("div", { class: "job-card" },
    el("div", { class: "job-head" }, el("div", {}, el("strong", {}, j.name), " ", el("span", { class: "muted" }, j.id)), action),
    j.description ? el("p", { class: "muted" }, j.description) : null,
    el("dl", {},
      el("dt", {}, T("j_command")), el("dd", {}, el("code", { class: "cmd" }, j.command)),
      el("dt", {}, T("j_rules")), el("dd", {}, el("pre", {}, rulesText(j))),
      el("dt", {}, T("j_timeout")), el("dd", {}, `${j.timeout} s`)));
}

function renderJobs() {
  const info = state.jobsInfo;
  if (!info) return;
  $("jobs-path").textContent = info.path;
  $("jobs-error").hidden = !info.error;
  $("jobs-error").textContent = info.error || "";
  $("jobs-list").replaceChildren(...(info.jobs.length ? info.jobs.map((j) => jobCard(j, null))
    : [el("p", { class: "muted" }, T("jobs_empty"))]));
  $("sugg-toggle").checked = state.settings.show_suggestions;
  $("jobs-templates").replaceChildren(...info.templates.map((tpl) => jobCard(tpl, tpl.added
    ? el("span", { class: "muted" }, T("added"))
    : el("button", { onclick: () => addTemplate(tpl.id, false), disabled: !!info.error }, T("add")))));
}

async function loadJobs() {
  try {
    state.jobsInfo = await api("GET", "/api/jobs");
    state.checks = await api("GET", "/api/checks");
    renderJobs();
  } catch (err) { alert(err.message); }
}

async function addTemplate(id, enableOnEditingServer) {
  try {
    await api("POST", `/api/jobs/templates/${encodeURIComponent(id)}`);
    await loadJobs();
    const server = state.editing;
    if (enableOnEditingServer && server) {
      await api("PUT", `/api/servers/${server.id}/checks/${encodeURIComponent(`job:${id}`)}`, { enabled: true, params: {} });
      await loadServers();
      openForm(state.servers.find((s) => s.id === server.id));
    } else {
      await loadServers();
    }
  } catch (err) { alert(err.message); }
}

$("jobs-reload").addEventListener("click", async () => { await loadJobs(); await loadServers(); });
$("sugg-toggle").addEventListener("change", async (e) => {
  try { state.settings = await api("PUT", "/api/settings", { show_suggestions: e.target.checked }); }
  catch (err) { alert(err.message); }
});

$("lang-select").addEventListener("change", async (e) => {
  try {
    state.settings = await api("PUT", "/api/settings", { language: e.target.value });
    LANG = state.settings.language;
    applyStaticText();
    await loadJobs();
    await loadServers();
    renderCred();
    if (!$("server-form").hidden) openForm(state.editing ? state.servers.find((s) => s.id === state.editing.id) : null);
    if (!$("tab-history").hidden) renderHistory();
  } catch (err) { alert(err.message); }
});

async function renderHistory() {
  try {
    const runs = await api("GET", "/api/runs");
    $("history").replaceChildren(
      el("thead", {}, el("tr", {}, [T("h_started"), T("h_finished"), "✅", "⚠️", "❌", "⛔"].map((h) => el("th", {}, h)))),
      el("tbody", {}, runs.map((r) => el("tr", { class: "clickable", onclick: () => loadRun(r.id) },
        el("td", {}, fmtTime(r.started_at)), el("td", {}, r.finished_at ? fmtTime(r.finished_at) : "—"),
        el("td", {}, r.ok), el("td", {}, r.warn), el("td", {}, r.fail), el("td", {}, r.error)))));
  } catch (err) { alert(err.message); }
}

async function loadRun(id) {
  state.run = await api("GET", `/api/runs/${id}`);
  showTab("panel");
  renderGrid();
}

function fmtTime(iso) {
  return new Date(iso).toLocaleString(LANG === "en" ? "en-GB" : "tr-TR");
}

async function loadServers() {
  state.servers = await api("GET", "/api/servers");
  renderTags();
  renderGrid();
  renderServerList();
}

(async function init() {
  try {
    state.settings = await api("GET", "/api/settings");
    LANG = state.settings.language;
    $("lang-select").value = LANG;
    applyStaticText();
    state.jobsInfo = await api("GET", "/api/jobs");
    state.checks = await api("GET", "/api/checks");
    renderCred(await api("GET", "/api/credentials"));
    await loadServers();
    const runs = await api("GET", "/api/runs");
    if (runs.length) await loadRun(runs[0].id);
  } catch (err) {
    document.querySelector("main").replaceChildren(el("p", { class: "err" }, err.message));
  }
})();
