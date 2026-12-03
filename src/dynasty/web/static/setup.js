"use strict";
// Start screen: Sleeper username -> league -> team. Loaded before app.js.

const SETUP = { user_id: null, league: null };

function showSetup(error) {
  const box = document.querySelector("#setup");
  box.hidden = false;
  document.querySelector("#setup-error").textContent = error || "";
  const u = document.querySelector("#setup-user");
  u.value = localStorage.getItem("abe-username") || "";
  document.querySelector("#setup-leagues").innerHTML = "";
  document.querySelector("#setup-teams").innerHTML = "";
  document.querySelector("#setup-close").hidden = !(typeof S !== "undefined" && S.meta);
  u.focus();
}

async function setupApi(path, opts) {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || `Request failed (${r.status})`);
  return body;
}

const setupEsc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function findLeagues(e) {
  e.preventDefault();
  const name = document.querySelector("#setup-user").value.trim();
  const out = document.querySelector("#setup-leagues"), err = document.querySelector("#setup-error");
  document.querySelector("#setup-teams").innerHTML = "";
  if (!name) return;
  err.textContent = ""; out.innerHTML = '<p class="muted">Looking you up…</p>';
  try {
    const leagues = await setupApi(`/api/setup/leagues?username=${encodeURIComponent(name)}`);
    localStorage.setItem("abe-username", name);
    if (!leagues.length) { out.innerHTML = '<p class="muted">No NFL leagues for this season on that account.</p>'; return; }
    SETUP.user_id = leagues[0].user_id;
    out.innerHTML = "<h4>Your leagues</h4>" + leagues.map((l) =>
      `<button class="pick" data-league="${setupEsc(l.league_id)}">${setupEsc(l.name)}
        <span class="muted">${setupEsc(l.kind)} · ${setupEsc(l.teams)} teams</span></button>`).join("");
  } catch (x) { out.innerHTML = ""; err.textContent = x.message; }
}

async function pickLeague(id) {
  SETUP.league = id;
  const out = document.querySelector("#setup-teams"), err = document.querySelector("#setup-error");
  document.querySelectorAll("#setup-leagues .pick").forEach((b) => b.classList.toggle("on", b.dataset.league === id));
  out.innerHTML = '<p class="muted">Loading teams…</p>';
  try {
    const teams = await setupApi(`/api/setup/teams?league_id=${encodeURIComponent(id)}&user_id=${encodeURIComponent(SETUP.user_id || "")}`);
    teams.sort((a, b) => b.mine - a.mine);
    out.innerHTML = "<h4>Which team is yours?</h4>" + teams.map((t) =>
      `<button class="pick${t.mine ? " mine" : ""}" data-roster="${setupEsc(t.roster_id)}">${setupEsc(t.name)}${t.mine ? ' <span class="muted">(you)</span>' : ""}</button>`).join("");
  } catch (x) { out.innerHTML = ""; err.textContent = x.message; }
}

async function loadLeague(rosterId) {
  const err = document.querySelector("#setup-error"), msg = document.querySelector("#setup-loading");
  document.querySelector("#setup").classList.add("busy");
  msg.hidden = false; err.textContent = "";
  try {
    await setupApi("/api/setup", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ league_id: SETUP.league, roster_id: Number(rosterId) }) });
    location.reload();
  } catch (x) {
    err.textContent = x.message;
    msg.hidden = true;
    document.querySelector("#setup").classList.remove("busy");
  }
}

document.querySelector("#setup-form").addEventListener("submit", findLeagues);
document.querySelector("#setup").addEventListener("click", (e) => {
  const l = e.target.closest("[data-league]"), t = e.target.closest("[data-roster]");
  if (l) pickLeague(l.dataset.league);
  else if (t) loadLeague(t.dataset.roster);
});
document.querySelector("#setup-close").addEventListener("click", () => { document.querySelector("#setup").hidden = true; });
document.querySelector("#switch-league").addEventListener("click", () => showSetup());
