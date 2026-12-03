"use strict";

const S = {
  mode: "winnow", meta: null, board: [], sortKey: null, sortDir: -1,
  partner: null, give: [], get: [], labels: {}, myPicks: [], theirPicks: [],
  charts: [], evalTimer: null, evalSeq: 0, posSel: new Set(),
  offers: [], offerSeq: 0, offerKey: null, deals: [], dealSeq: 0, dealMode: null,
};
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v, d = 1) => (v === null || v === undefined ? "—" : Number(v).toFixed(d));
const int = (v) => (v === null || v === undefined ? "—" : Math.round(v).toLocaleString());
// Sleeper's public headshot CDN; picks (ids like 2028-1-5) have no photo.
const isPick = (id) => /^\d{4}-\d+-\d+$/.test(id);
const head = (id, cls = "hs") => isPick(id) ? "" :
  `<img class="${cls}" src="https://sleepercdn.com/content/nfl/players/thumb/${encodeURIComponent(id)}.jpg" alt="" loading="lazy" onerror="this.style.visibility='hidden'">`;
const POS_GROUPS = { FLEX: ["RB", "WR", "TE"], SFLEX: ["QB", "RB", "WR", "TE"] };
const ord = (n) => { const r = Math.round(n), t = r % 100; return r + (t >= 11 && t <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[r % 10] || "th")); };
const pct = (v, d = 1) => (v === null || v === undefined ? "—" : (v * 100).toFixed(d) + "%");

async function api(path, opts) {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || `Request failed (${r.status})`);
  return body;
}

// ---------- board ----------
async function loadBoard() {
  S.board = await api(`/api/board?mode=${S.mode}`);
  for (const p of S.board) S.labels[p.id] = p.name;
  renderBoard();
}

function filtered() {
  const q = $("#q").value.trim().toLowerCase();
  const pos = new Set([...S.posSel].flatMap((x) => POS_GROUPS[x] || [x]));
  const team = $("#f-team").value, age = parseFloat($("#f-age").value);
  const dart = $("#f-dart").checked, hideMine = $("#f-mine").checked;
  let rows = S.board.filter((p) =>
    (!q || [p.name, p.pos, p.team_name, p.nfl_team].some((x) => String(x || "").toLowerCase().includes(q))) &&
    (!pos.size || pos.has(p.pos)) && (!team || String(p.team_id) === team) &&
    (isNaN(age) || (p.age !== null && p.age <= age)) && (!dart || p.dart) && (!hideMine || !p.mine));
  if (S.sortKey) {
    const k = S.sortKey;
    rows = [...rows].sort((a, b) => {
      const x = a[k], y = b[k];
      if (x === y) return 0;
      if (x === null || x === undefined) return 1;
      if (y === null || y === undefined) return -1;
      return (x > y ? 1 : -1) * S.sortDir;
    });
  }
  return rows;
}

function renderBoard() {
  const inTrade = new Set([...S.give, ...S.get]);
  $("#board tbody").innerHTML = filtered().map((p) => {
    const t = p.trend_pct ? `<span class="${p.trend_pct > 0 ? "up" : "down"}">${p.trend_pct > 0 ? "▲" : "▼"}${Math.abs(p.trend_pct * 100).toFixed(0)}%</span>` : "";
    const btn = inTrade.has(p.id) ? `<span class="muted">in trade</span>`
      : p.mine ? `<button class="give" data-give="${p.id}">+ give</button>` : `<button data-get="${p.id}" data-team="${p.team_id}">+ get</button>`;
    return `<tr class="${p.mine ? "mine" : ""}">
      <td class="name" data-open="${esc(p.id)}">${head(p.id)}${esc(p.name)}${p.dart ? '<span class="tag">dart</span>' : ""}</td>
      <td>${esc(p.pos)}</td><td>${esc(p.team_name)}</td><td class="num">${num(p.age, 0)}</td>
      <td class="num">${num(p.ppg)}</td><td class="num">${num(p.ros_ppg)}</td><td class="num">${num(p.playoff_ppg)}</td><td class="num">${int(p.value)}</td>
      <td class="num">${t}</td><td>${btn}</td></tr>`;
  }).join("");
  document.querySelectorAll("#board th").forEach((th) => th.classList.toggle("sorted", th.dataset.k === S.sortKey));
}

// ---------- drawer ----------
async function openPlayer(pid) {
  const d = $("#drawer"), body = $("#drawer-body");
  d.hidden = false;
  body.innerHTML = '<p class="muted">Loading…</p>';
  let p;
  try { p = await api(`/api/player/${pid}`); } catch (e) { body.innerHTML = `<p class="error">${esc(e.message)}</p>`; return; }
  const s = p.season, c = p.career, ph = p.physical, inj = p.injury, sch = p.schedule;
  const ht = ph.height ? `${Math.floor(ph.height / 12)}'${ph.height % 12}"` : "—";
  const games = Object.entries(inj.games).sort((a, b) => b[0] - a[0]).map(([y, g]) => `<span>${y}</span><span>${g} of 17 games</span>`).join("");
  const up = s.usage_pct || {};
  const withPct = (txt, v) => v === null || v === undefined ? txt : `${txt} <span class="muted">· ${ord(v)} pct</span>`;
  const po = sch.playoff_opponents || [];
  const poText = po.length ? po.map((o) => `W${o.week} ${o.opp ? esc(o.opp) : "BYE"}`).join(" · ") : "unavailable";
  const eqItem = (r) => `<li><span class="who" data-open="${esc(r.id)}">${head(r.id)}${esc(r.name)} <span class="muted">${esc(r.pos)} · ${esc(r.team_name)}</span></span>
      <span class="num">${int(r.value)}</span>${r.mine ? `<button class="give" data-give="${esc(r.id)}">+ give</button>` : `<button data-get="${esc(r.id)}" data-team="${esc(r.team_id)}">+ get</button>`}</li>`;
  const ev = p.equal_value || { same_pos: [], other_pos: [] };
  const rank = (r) => (r ? ` <span class="muted">(${p.pos}${r})</span>` : "");
  const action = p.mine ? `<button class="give" data-give="${esc(p.id)}">+ give</button>`
    : `<button data-get="${esc(p.id)}" data-team="${esc(p.team_id)}">+ get</button>
       <button class="ghost" data-offers="${esc(p.id)}" data-team="${esc(p.team_id)}" title="Add him to the trade and let Abe build fair offers">Find offers</button>`;
  body.innerHTML = `
    <div class="phead">${head(p.id, "hs-big")}<div>
    <h2>${esc(p.name)}</h2>
    <div class="muted">${p.pos} · ${esc(p.nfl_team || "FA")} · ${esc(p.team_name)} · age ${num(c.age, 1)} · ${c.years_exp ?? "?"} yrs exp
      ${c.draft_year ? `· drafted ${c.draft_year} R${c.draft_round}` : ""}</div>
    <div style="margin-top:8px">${action}</div></div></div>
    <h4>This season</h4>
    <div class="kv">
      <span>Points per game (your scoring)</span><span>${num(s.ppg)}${rank(s.ppg_rank)}</span>
      <span>Rest-of-season projection</span><span>${s.ros_ppg === null ? "unavailable" : num(s.ros_ppg) + "/g"}${rank(s.ros_rank)}</span>
      <span>Games played</span><span>${s.gp}</span>
      <span>Playoff weeks projection</span><span>${s.playoff_ppg === null || s.playoff_ppg === undefined ? "unavailable" : num(s.playoff_ppg) + "/g"}</span>
      <span>Snap share</span><span>${withPct(pct(s.snap_share, 0), up.snap_share)}</span>
      <span>Carries per game</span><span>${withPct(num(s.carries_pg), up.carries_pg)}</span>
      <span>Targets per game</span><span>${withPct(num(s.targets_pg), up.targets_pg)}</span>
      <span>Schedule rest of year (1 = hardest of 32)</span><span>${sch.sos_rank ?? "unavailable"}</span>
      <span>Playoff weeks schedule</span><span>${sch.playoff_sos_rank ?? "unavailable"}</span>
      <span>Playoff opponents</span><span>${poText}</span>
      ${sch.byes.length ? `<span>Bye still ahead</span><span>week ${sch.byes.join(", ")}</span>` : ""}
    </div>
    <div class="chart"><canvas id="ch-weekly"></canvas></div>
    <h4>Career outlook</h4>
    <div class="kv">
      <span>Dynasty value</span><span>${int(c.value)} ${c.trend_pct ? `<span class="${c.trend_pct > 0 ? "up" : "down"}">${c.trend_pct > 0 ? "▲" : "▼"}${Math.abs(c.trend_pct * 100).toFixed(0)}% (30d)</span>` : ""}</span>
      ${c.peak ? `<span>Typical ${p.pos} peak</span><span>ages ${c.peak[0]}–${c.peak[1]}</span>` : ""}
    </div>
    <div class="chart"><canvas id="ch-age"></canvas></div>
    <h4>Equal value · ${esc(p.pos)}</h4>
    <ul class="eqv">${ev.same_pos.map(eqItem).join("") || '<li class="muted">None</li>'}</ul>
    <h4>Equal value · other positions</h4>
    <ul class="eqv">${ev.other_pos.map(eqItem).join("") || '<li class="muted">None</li>'}</ul>
    <h4>Physical profile</h4>
    <div class="kv">
      <span>Height</span><span>${ht} ${ph.height_pct !== null ? `<span class="muted">(${ph.height_pct.toFixed(0)}th pct ${p.pos})</span>` : ""}</span>
      <span>Weight</span><span>${ph.weight ?? "—"} lb ${ph.weight_pct !== null ? `<span class="muted">(${ph.weight_pct.toFixed(0)}th pct ${p.pos})</span>` : ""}</span>
      <span>Athletic testing</span><span class="muted">not available yet</span>
    </div>
    <h4>Injury history</h4>
    <div class="kv">
      <span>Current status</span><span>${inj.status ? esc(inj.status + (inj.body_part ? ` (${inj.body_part})` : "")) : "healthy"}</span>
      ${games || '<span class="muted">No prior NFL seasons</span><span></span>'}
    </div>`;
  drawCharts(p);
}

function drawCharts(p) {
  S.charts.forEach((ch) => ch.destroy());
  S.charts = [];
  if (!window.Chart) return;
  const css = getComputedStyle(document.documentElement);
  const color = (v) => css.getPropertyValue(v).trim();
  Chart.defaults.color = color("--muted");
  Chart.defaults.borderColor = color("--line");
  const w = p.season.weekly;
  S.charts.push(new Chart($("#ch-weekly"), {
    data: {
      labels: w.map((x) => "W" + x.week),
      datasets: [
        { type: "bar", label: "Actual", data: w.map((x) => x.actual), backgroundColor: color("--accent") },
        { type: "line", label: "Projected", data: w.map((x) => x.proj), borderColor: color("--warn"), pointRadius: 2, tension: 0.2 },
      ],
    },
    options: { maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10 } } }, scales: { y: { beginAtZero: true } } },
  }));
  const peak = p.career.peak, age = p.career.age;
  if (!peak || !age) return;
  const ages = []; for (let a = 21; a <= 36; a++) ages.push(a);
  const curve = ages.map((a) => (a < peak[0] ? 100 - (peak[0] - a) * 12 : a <= peak[1] ? 100 : Math.max(0, 100 - (a - peak[1]) * 15)));
  const here = ages.map((a) => (a === Math.round(age) ? curve[ages.indexOf(a)] : null));
  S.charts.push(new Chart($("#ch-age"), {
    type: "line",
    data: {
      labels: ages,
      datasets: [
        { label: `Typical ${p.pos} production`, data: curve, borderColor: color("--muted"), pointRadius: 0, tension: 0.3 },
        { label: p.name, data: here, borderColor: color("--accent"), backgroundColor: color("--accent"), pointRadius: 6, showLine: false },
      ],
    },
    options: { maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 10 } } }, scales: { y: { display: false, min: 0, max: 110 } } },
  }));
}

// ---------- trade ----------
async function setPartner(id) {
  S.partner = id ? Number(id) : null;
  $("#partner").value = id || "";
  const picks = S.partner ? await api(`/api/picks/${S.partner}`) : [];
  if (S.partner !== (id ? Number(id) : null)) return;  // partner changed while loading
  S.theirPicks = picks;
  for (const pk of S.theirPicks) S.labels[pk.id] = pk.label;
  fillPickSelect($("#add-their-pick"), S.theirPicks, "+ add their pick");
  $("#add-their-pick").disabled = !S.partner;
}

function fillPickSelect(sel, picks, placeholder) {
  sel.innerHTML = `<option value="">${placeholder}</option>` +
    picks.map((p) => `<option value="${p.id}">${esc(p.label)} · ${int(p.value)}</option>`).join("");
}

async function addGet(pid, teamId) {
  teamId = Number(teamId);
  if (S.partner && S.partner !== teamId) {
    const name = S.meta.teams.find((t) => t.id === teamId)?.name || "that team";
    if (!confirm(`Switch your trade partner to ${name}? This clears what you get.`)) return;
    S.get = [];
  }
  if (S.partner !== teamId) await setPartner(teamId);
  if (!S.get.includes(pid)) S.get.push(pid);
  tradeChanged();
}

function addGive(id) {
  if (!S.give.includes(id)) S.give.push(id);
  tradeChanged();
}

function renderSides() {
  const chip = (id, side) => `<li><span>${head(id)}${esc(S.labels[id] || id)}</span><button data-remove="${side}:${id}" aria-label="Remove">✕</button></li>`;
  $("#give").innerHTML = S.give.map((id) => chip(id, "give")).join("");
  $("#get").innerHTML = S.get.map((id) => chip(id, "get")).join("");
  $("#find-offers").disabled = !(S.partner && S.get.length);
}

function tradeChanged() {
  syncOffers();
  renderSides();
  renderBoard();
  clearTimeout(S.evalTimer);
  S.evalTimer = setTimeout(evaluate, 300);
}

async function evaluate() {
  const box = $("#result");
  if (!S.partner || (!S.give.length && !S.get.length)) {
    S.evalSeq++;  // drop any response still in flight for the old trade
    box.classList.remove("loading");
    box.innerHTML = `<p class="muted">${S.partner ? "Add players or picks to evaluate a trade." : "Pick a team, or click + get on a player."}</p>`;
    return;
  }
  const seq = ++S.evalSeq;
  box.classList.add("loading");
  try {
    const r = await api("/api/evaluate", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ give: S.give, get: S.get, partner: S.partner, mode: S.mode }),
    });
    if (seq === S.evalSeq) renderResult(r);
  } catch (e) {
    if (seq === S.evalSeq) box.innerHTML = `<p class="error">${esc(e.message)}</p>`;
  } finally {
    if (seq === S.evalSeq) box.classList.remove("loading");
  }
}

const VERDICT = { propose: "Good deal: propose it", counter: "Counter", lopsided: "Too lopsided for them", pass: "Pass" };

function renderResult(r) {
  const f = r.fairness, rec = r.recommendation, total = f.give + f.get || 1;
  const partnerName = S.meta.teams.find((t) => t.id === S.partner)?.name || "Them";
  const oddsRow = (label, k, fmt) => r.odds ? `<tr><td>${label}</td>
      <td class="num">${fmt(r.odds.me.before[k])} → <b>${fmt(r.odds.me.after[k])}</b></td>
      <td class="num">${fmt(r.odds.partner.before[k])} → ${fmt(r.odds.partner.after[k])}</td></tr>` : "";
  S.last = r;
  $("#result").innerHTML = `
    <div class="rec ${rec.verdict}"><b>${VERDICT[rec.verdict] || rec.verdict}</b>${esc(rec.reason)}
      ${rec.quip ? `<div class="quip">“${esc(rec.quip)}” <span class="muted">— Abe</span></div>` : ""}</div>
    <button id="share-card" class="ghost" style="margin-bottom:8px">Share card</button>
    <h4>Fairness (dynasty value)</h4>
    <div class="fairbar"><div class="g" style="width:${(f.give / total) * 100}%"></div><div class="r" style="width:${(f.get / total) * 100}%"></div><div class="band"></div></div>
    <p style="margin:4px 0">You give ${int(f.give)} · you get ${int(f.get)} → <b>${f.fair ? "fair" : "not fair"}</b> (${(f.diff * 100).toFixed(0)}%, fair within ±10%)</p>
    ${r.callouts.length ? `<h4>Call-outs</h4><ul class="callouts">${r.callouts.map((c) => `<li>${esc(c.text)}</li>`).join("")}</ul>` : ""}
    <h4>This season</h4>
    ${r.odds ? `<table><tr><th></th><th class="num">You</th><th class="num">${esc(partnerName)}</th></tr>
      ${oddsRow("Title odds", "title", (v) => pct(v))}
      ${oddsRow("Playoff odds", "playoffs", (v) => pct(v, 0))}
      ${oddsRow("Proj starter pts/wk", "proj_ppw", (v) => num(v))}</table>`
      : `<p class="muted">Title odds unavailable (offseason, playoffs under way, or no projections).${r.ppg_delta !== null ? ` Starter points/game based on last season: ${r.ppg_delta >= 0 ? "+" : ""}${num(r.ppg_delta)}.` : ""}</p>`}
    <p class="muted" style="margin-top:8px">Your roster's dynasty value: ${r.value_delta >= 0 ? "+" : ""}${int(r.value_delta)}</p>`;
}

// ---------- trade finder: offers ----------
// Offers are for one (partner, players you get, mode). Any change to those makes them stale.
const offerKey = () => JSON.stringify([S.partner, S.get, S.mode]);

function clearOffers() {
  S.offerSeq++;  // drop any response still in flight
  S.offers = []; S.offerKey = null;
  const box = $("#offers");
  box.hidden = true; box.innerHTML = "";
}

function syncOffers() {
  if (S.offerKey !== null && S.offerKey !== offerKey()) clearOffers();
}

async function findOffers() {
  if (!S.partner || !S.get.length) return;
  const seq = ++S.offerSeq, key = offerKey();
  S.offerKey = key;
  const box = $("#offers");
  box.hidden = false;
  box.innerHTML = '<p class="muted">Finding fair offers…</p>';
  let r;
  try {
    r = await api("/api/offers", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ get: S.get, partner: S.partner, mode: S.mode }),
    });
  } catch (e) {
    if (seq === S.offerSeq && key === offerKey()) box.innerHTML = `<p class="error">${esc(e.message)}</p>`;
    return;
  }
  if (seq !== S.offerSeq || key !== offerKey()) return;  // the trade changed while Abe was searching
  S.offers = r.packages;
  renderOffers(r);
}

function renderOffers(r) {
  const close = '<button data-offers-close aria-label="Close offers">✕</button>';
  const items = r.packages.map((pkg, i) => `<li>
      <div class="pieces">${pkg.give.map((a) => `<span>${head(a.id)}${esc(a.label)} · ${int(a.value)}</span>`).join("")}
        ${pkg.fills_need.length ? `<span class="need">fills their need: ${esc(pkg.fills_need.join(", "))}</span>` : ""}</div>
      <div class="why">${int(pkg.give_value)} for ${int(pkg.get_value)} · ${esc(pkg.why)}</div>
      <button data-load="${i}">Load</button></li>`).join("");
  $("#offers").innerHTML = `<h4>Fair offers from your roster ${close}</h4>
    ${r.note ? `<p class="muted">${esc(r.note)}</p>` : `<ol>${items}</ol>`}`;
}

function loadOffer(i) {
  const pkg = S.offers[i];
  if (!pkg) return;
  for (const a of pkg.give) S.labels[a.id] = a.label;
  S.give = pkg.give.map((a) => a.id);
  tradeChanged();
}

// ---------- trade finder: "I need a …" ----------
function clearDeals() {
  S.dealSeq++;
  S.deals = []; S.dealMode = null;
  $("#find-need").disabled = false;  // a cancelled search never reaches its own finally
  const box = $("#deals");
  box.hidden = true; box.innerHTML = "";
}

async function findDeals() {
  const pos = $("#need-pos").value, mode = S.mode, seq = ++S.dealSeq;
  const box = $("#deals"), btn = $("#find-need");
  // A search the page stops waiting for still finishes on the server; fine for one local user.
  box.hidden = false;
  box.innerHTML = `<p class="muted">Looking around the league for a ${esc(pos)}…</p>`;
  btn.disabled = true;
  try {
    const r = await api(`/api/finder?pos=${encodeURIComponent(pos)}&mode=${encodeURIComponent(mode)}`);
    if (seq !== S.dealSeq || mode !== S.mode || pos !== $("#need-pos").value) return;  // a newer search or mode won
    S.deals = r.deals; S.dealMode = mode;
    renderDeals(r, pos);
  } catch (e) {
    if (seq === S.dealSeq) box.innerHTML = `<p class="error">${esc(e.message)}</p>`;
  } finally {
    if (seq === S.dealSeq) btn.disabled = false;
  }
}

function renderDeals(r, pos) {
  const items = r.deals.map((d, i) => {
    const pkg = d.package;
    return `<li>
      <div class="target" data-open="${esc(d.target.id)}">${head(d.target.id)}${esc(d.target.name)} <span class="muted">from ${esc(d.partner_name)}</span></div>
      <div class="pieces">${pkg.give.map((a) => `<span>${head(a.id)}${esc(a.label)} · ${int(a.value)}</span>`).join("")}
        ${pkg.fills_need.length ? `<span class="need">fills their need: ${esc(pkg.fills_need.join(", "))}</span>` : ""}</div>
      <div class="why">${int(pkg.give_value)} for ${int(pkg.get_value)} · ${esc(pkg.why)}</div>
      <button data-load-deal="${i}">Load</button></li>`;
  }).join("");
  $("#deals").innerHTML = `<h4>${esc(pos)} upgrades with a fair offer <button data-deals-close aria-label="Close">✕</button></h4>
    ${r.note ? `<p class="muted">${esc(r.note)}</p>` : `<ol>${items}</ol>`}`;
}

async function loadDeal(i) {
  const d = S.deals[i];
  if (!d) return;
  const same = S.partner === d.partner && S.get.length === 1 && S.get[0] === d.target.id;
  if ((S.give.length || S.get.length) && !same && !confirm(`Replace your current trade with this one for ${d.target.name}?`)) return;
  if (S.partner !== d.partner) await setPartner(d.partner);
  S.labels[d.target.id] = d.target.name;
  for (const a of d.package.give) S.labels[a.id] = a.label;
  S.get = [d.target.id];
  S.give = d.package.give.map((a) => a.id);
  tradeChanged();
}

// ---------- wiring ----------
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-open],[data-get],[data-give],[data-remove],[data-mode],[data-pos],[data-offers],[data-offers-close],[data-load],[data-load-deal],[data-deals-close],th[data-k]");
  if (!t) return;
  const fail = (err) => alert(err.message);
  if (t.dataset.loadDeal !== undefined) loadDeal(Number(t.dataset.loadDeal)).catch(fail);
  else if (t.hasAttribute("data-deals-close")) clearDeals();
  else if (t.dataset.offers) {
    const pid = t.dataset.offers, team = Number(t.dataset.team);
    addGet(pid, team).then(() => { if (S.partner === team && S.get.includes(pid)) findOffers(); }).catch(fail);
  } else if (t.hasAttribute("data-offers-close")) clearOffers();
  else if (t.dataset.load !== undefined) loadOffer(Number(t.dataset.load));
  else if (t.dataset.open) openPlayer(t.dataset.open);
  else if (t.dataset.get) addGet(t.dataset.get, t.dataset.team);
  else if (t.dataset.give) addGive(t.dataset.give);
  else if (t.dataset.remove) {
    const [side, id] = t.dataset.remove.split(":");
    S[side] = S[side].filter((x) => x !== id);
    tradeChanged();
  } else if (t.dataset.mode) {
    S.mode = t.dataset.mode;
    document.querySelectorAll(".mode button").forEach((b) => b.classList.toggle("on", b === t));
    S.sortKey = null;
    syncOffers();
    if (!$("#deals").hidden && S.dealMode !== S.mode) clearDeals();  // includes a search still running
    loadBoard().then(evaluate);
  } else if (t.dataset.pos) {
    S.posSel.has(t.dataset.pos) ? S.posSel.delete(t.dataset.pos) : S.posSel.add(t.dataset.pos);
    t.classList.toggle("on", S.posSel.has(t.dataset.pos));
    renderBoard();
  } else if (t.dataset.k) {
    S.sortDir = S.sortKey === t.dataset.k ? -S.sortDir : (["name", "pos", "team_name"].includes(t.dataset.k) ? 1 : -1);
    S.sortKey = t.dataset.k;
    renderBoard();
  }
});
["#q", "#f-team", "#f-age", "#f-dart", "#f-mine"].forEach((s) => $(s).addEventListener("input", renderBoard));
$("#drawer-close").addEventListener("click", () => { $("#drawer").hidden = true; });
$("#partner").addEventListener("change", async (e) => {
  S.get = [];
  await setPartner(e.target.value);
  tradeChanged();
});
$("#find-offers").addEventListener("click", findOffers);
$("#find-need").addEventListener("click", findDeals);
$("#need-pos").addEventListener("change", clearDeals);
$("#add-my-pick").addEventListener("change", (e) => { if (e.target.value) addGive(e.target.value); e.target.value = ""; });
$("#add-their-pick").addEventListener("change", (e) => {
  if (e.target.value && !S.get.includes(e.target.value)) S.get.push(e.target.value);
  e.target.value = "";
  tradeChanged();
});
$("#refresh").addEventListener("click", async () => {
  const b = $("#refresh");
  b.disabled = true; b.textContent = "Refreshing…";
  try { await api("/api/refresh", { method: "POST" }); await init(); } catch (e) { alert(e.message); }
  b.disabled = false; b.textContent = "Refresh";
});

async function init() {
  const status = await api("/api/setup/status");
  if (!status.ready) { showSetup(status.error); return; }
  S.meta = await api("/api/meta");
  const vt = $("#values-tag");
  vt.hidden = !S.meta.values;
  vt.textContent = `Values: ${S.meta.values}`;
  vt.title = "FantasyCalc trade values for this league's format";
  const mine = S.meta.teams.find((t) => t.id === S.meta.my_team);
  $("#status").textContent = `${mine ? mine.name : ""} · ${S.meta.season} week ${S.meta.week}${S.meta.in_season ? "" : " · odds unavailable"}`;
  const tep = $("#tep");
  tep.hidden = !S.meta.te_premium;
  tep.textContent = `TE premium +${S.meta.te_premium}`;
  tep.title = "TEs get this bonus per catch. Points and odds include it; FantasyCalc trade values don't.";
  const others = S.meta.teams.filter((t) => t.id !== S.meta.my_team);
  $("#partner").innerHTML = '<option value="">— pick a team —</option>' + others.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("");
  $("#f-team").innerHTML = '<option value="">All teams</option>' + S.meta.teams.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("");
  S.myPicks = await api(`/api/picks/${S.meta.my_team}`);
  for (const pk of S.myPicks) S.labels[pk.id] = pk.label;
  fillPickSelect($("#add-my-pick"), S.myPicks, "+ add your pick");
  clearOffers();  // data may have changed (refresh, league switch)
  clearDeals();
  if (S.partner) await setPartner(S.partner);
  renderSides();
  await loadBoard();
  evaluate();
}
init().catch((e) => { $("#result").innerHTML = `<p class="error">${esc(e.message)}</p>`; });
