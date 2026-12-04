"use strict";

const S = {
  mode: "winnow", meta: null, board: [], sortKey: null, sortDir: -1,
  partner: null, give: [], get: [], labels: {}, hurt: {}, pickInfo: {}, myPicks: [], theirPicks: [],
  charts: [], evalTimer: null, evalSeq: 0, posSel: new Set(),
  offers: [], offerSeq: 0, offerKey: null, deals: [], dealSeq: 0, dealMode: null,
};
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v, d = 1) => (v === null || v === undefined ? "—" : Number(v).toFixed(d));
const int = (v) => (v === null || v === undefined ? "—" : Math.round(v).toLocaleString());
// Sleeper's public headshot CDN; picks (ids like 2028-1-5) have no photo.
const isPick = (id) => /^\d{4}-\d+-\d+$/.test(id);
const head = (id, cls = "hs", nfl = null) => isPick(id) ? "" :
  `<img class="${cls}"${teamRing(nfl)} src="https://sleepercdn.com/content/nfl/players/thumb/${encodeURIComponent(id)}.jpg" alt="" loading="lazy" onerror="this.style.visibility='hidden'">`;
// NFL team colors [primary, secondary], by Sleeper's team abbreviation.
const NFL_COLORS = {
  ARI: ["#97233F", "#000000"], ATL: ["#A71930", "#000000"], BAL: ["#241773", "#9E7C0C"], BUF: ["#00338D", "#C60C30"],
  CAR: ["#0085CA", "#101820"], CHI: ["#0B162A", "#C83803"], CIN: ["#FB4F14", "#000000"], CLE: ["#311D00", "#FF3C00"],
  DAL: ["#003594", "#869397"], DEN: ["#FB4F14", "#002244"], DET: ["#0076B6", "#B0B7BC"], GB: ["#203731", "#FFB612"],
  HOU: ["#03202F", "#A71930"], IND: ["#002C5F", "#A2AAAD"], JAX: ["#006778", "#D7A22A"], KC: ["#E31837", "#FFB81C"],
  LAC: ["#0080C6", "#FFC20E"], LAR: ["#003594", "#FFA300"], LV: ["#000000", "#A5ACAF"], MIA: ["#008E97", "#FC4C02"],
  MIN: ["#4F2683", "#FFC62F"], NE: ["#002244", "#C60C30"], NO: ["#D3BC8D", "#101820"], NYG: ["#0B2265", "#A71930"],
  NYJ: ["#125740", "#000000"], PHI: ["#004C54", "#A5ACAF"], PIT: ["#FFB612", "#101820"], SEA: ["#002244", "#69BE28"],
  SF: ["#AA0000", "#B3995D"], TB: ["#D50A0A", "#34302B"], TEN: ["#0C2340", "#4B92DB"], WAS: ["#5A1414", "#FFB612"],
};
const lum = (hex) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
// The team color that shows up best as a thin ring: primary, unless it's nearly black.
const teamAccent = (nfl) => { const c = NFL_COLORS[nfl]; return c ? (lum(c[0]) < 0.08 && lum(c[1]) > 0.08 ? c[1] : c[0]) : null; };
const teamRing = (nfl) => { const c = teamAccent(nfl); return c ? ` style="box-shadow:0 0 0 2px ${c}"` : ""; };
const POS_GROUPS = { FLEX: ["RB", "WR", "TE"], SFLEX: ["QB", "RB", "WR", "TE"] };
const ord = (n) => { const r = Math.round(n), t = r % 100; return r + (t >= 11 && t <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[r % 10] || "th")); };
const pct = (v, d = 1) => (v === null || v === undefined ? "—" : (v * 100).toFixed(d) + "%");

// What each derived number means. Shown on hover, focus or tap wherever it appears.
const DEFS = {
  kvalue: "FantasyCalc doesn't value kickers, so Abe does: points per game to expect from here (his tries per game, distance mix and accuracy, pulled toward the league average when he has few games, plus a small boost for more games indoors ahead), minus the last starting kicker's (12th best in a 12-team league). Each point per game above him is worth 435, about what this league's veteran RB, WR and TE starters get per point.",
  kickshare: "Kick share: of his NFL team's scoring trips this season (field goal tries plus extra point tries), the share that ended in a field goal try. High means drives stall in range or the coach kicks instead of going for it on 4th down: more chances for your kicker.",
  indoors: "Share of games under a roof (dome or a retractable roof). Indoors means no wind, rain or cold. Games abroad count at the home team's stadium.",
  misses: "Missed field goals and extra points per game. Each costs 1 point in your league.",
  big_leg: "Big leg: averages 0.6 or more made 50+ yard field goals per game, about 10 a season (4+ games). Long field goals score 5 (50–59) or 6 (60+) in your league.",
  indoor_k: "Indoor kicker: his home stadium has a dome or a retractable roof.",
  ppg: "Points per game this season, in your league's scoring.",
  ros: "Rest-of-season projection: Sleeper's projected points per game for the weeks left, in your league's scoring.",
  po: "Projected points per game in your fantasy playoff weeks.",
  value: "Dynasty trade value from FantasyCalc for this league's format. Higher is worth more in a trade.",
  trend: "Change in dynasty value over the last 30 days.",
  rank: "Position rank among players rostered in your league: RB3 is the 3rd best rostered RB by that number.",
  pct: "Percentile within the position, among players with 3+ games: 90th means higher than 90% of them.",
  snap: "Share of his team's offensive snaps he played.",
  sos: "Schedule rank: how many points his remaining opponents allow to his position, against every NFL team's schedule. 1 = hardest of 32, 32 = easiest.",
  posos: "Same schedule rank, for your fantasy playoff weeks only. 1 = hardest of 32.",
  peak: "Ages when players at this position usually score the most.",
  dart: "Dart throw: 24 or younger, valued at or below the median for his position, and in the top 40% at his position for height or weight. A cheap bet on upside.",
  stud: "Stud: a top-6 player at his position by both dynasty value and production (rest-of-season projection, or points per game out of season). Elite now and later.",
  starter: "Starter: ranks high enough in production (rest-of-season projection, or points per game out of season) to be in a starting lineup in your league, but isn't a stud. The cutoff is how many players at his position your league starts, counting flex spots: every team's best lineup, added up.",
  potential_stud: "Potential stud: valued in the top 12 at his position but not producing like a top 6 yet, and young (not past the first year of his position's peak: QB under 27, RB under 24, WR under 25, TE under 26). The market expects a stud.",
  previous_stud: "Previous stud: finished top 6 at his position in points per game (8+ games, your scoring) in one of the last 3 seasons, but isn't a stud now.",
  rising: "Rising: dynasty value up 15% or more in the last 30 days, for a top-36 player at his position by value.",
  falling: "Falling: dynasty value down 15% or more in the last 30 days, for a top-36 player at his position by value.",
  aging: "Aging vet: older than his position's usual peak (QB past 33, RB past 26, WR past 28, TE past 29).",
  breakout: "Breakout: in his last 3 games he scored at least 50% and 6 points per game more than his earlier average (6+ games played), and he isn't already a top-12 value at his position.",
  buy_low: "Buy low: he produces (rest-of-season projection, or points per game out of season) like a top-36 player at his position, at least 12 spots better than his value rank. The market hasn't caught up.",
  sell_high: "Sell high: he's valued as a top-36 player at his position, at least 12 spots better than he produces, and he's not young (past the first year of his position's peak).",
  outperforming: "Outperforming: top 24 at his position in points per game this season (6+ games), at least 6 spots better than his rest-of-season projection rank. Producing more than the projections expect from here; ask whether it lasts.",
  underperforming: "Underperforming: top 24 at his position by rest-of-season projection, at least 6 spots better than his points per game rank so far (6+ games). The projections expect more from him than he's shown; ask whether it comes.",
  injury_risk: "Injury risk: missed 5 or more games in at least 2 of the last 3 seasons he was in the league, or 10 or more in one of them (not counting his rookie year, when backups often sit healthy). Sleeper has no injury log, so this counts games without stats. Backup QBs are left out.",
  rookie: "Rookie: in his first NFL season.",
  backup_qb: "Backup QB: fewer than 8 starts in each of his last 2 seasons (for a rookie, second or lower on his team's depth chart). Backup QBs aren't flagged as injury risks, since most games they 'miss' are games they sat.",
  handcuff: "Handcuff: second running back on his NFL team's depth chart. He'd start if the starter got hurt.",
  colors: "Green is better, red is worse, compared with rostered players at the same position.",
};
// Board and profile tags, in the order the server sends them. Tone colors the tag.
const LABELS = {
  stud: ["stud", "stud"], starter: ["starter", "starter"], potential_stud: ["potential stud", "stud-soon"], previous_stud: ["previous stud", "stud-was"], dart: ["dart", ""], rising: ["rising", "good"], falling: ["falling", "bad"], aging: ["aging vet", "bad"],
  breakout: ["breakout", "good"], buy_low: ["buy low", "good"], sell_high: ["sell high", "bad"],
  outperforming: ["outperforming", "warn"], underperforming: ["underperforming", "warn"], injury_risk: ["injury risk", "bad"], handcuff: ["handcuff", ""], rookie: ["rookie", ""], backup_qb: ["backup QB", ""],
  big_leg: ["big leg", "good"], indoor_k: ["indoor kicker", ""],
};
const tags = (labels) => (labels || []).map((k) => LABELS[k] ? `<span class="tag ${LABELS[k][1]}" tabindex="0" data-def="${k}">${LABELS[k][0]}</span>` : "").join("");
// Injury marker: an "IR" tag for a player in an IR slot, and a cross (orange might play, red won't) for an injury status.
const STATUS_NAMES = { Sus: "Suspended", NA: "Not active", COV: "COVID list", PUP: "PUP list", NFI: "Non-football injury list" };
function hurtMark(h) {
  if (!h) return "";
  const ir = h.ir ? `<span class="tag ir" tabindex="0" data-tip="In an IR slot on his fantasy team. He doesn't count against the roster.">IR</span>` : "";
  if (!h.level) return ir;
  const text = (STATUS_NAMES[h.status] || h.status) + (h.body_part ? `: ${h.body_part}` : "");
  return `<span class="hurt ${h.level}" tabindex="0" role="img" aria-label="${esc(text)}" data-tip="${esc(text)}">✚</span>${ir}`;
}
const hurtOf = (id) => hurtMark(S.hurt[id]);
const def = (key, label) => `<span class="def" tabindex="0" data-def="${key}">${label}</span>`;

// Rostered players' numbers by position, so a number can be colored by where it stands.
function buildDist() {
  S.dist = {};
  for (const k of ["ppg", "ros_ppg", "playoff_ppg", "value"]) {
    S.dist[k] = {};
    for (const p of S.board) if (p[k] !== null && p[k] !== undefined) (S.dist[k][p.pos] ||= []).push(p[k]);
    for (const arr of Object.values(S.dist[k])) arr.sort((a, b) => a - b);
  }
}
// Share (0–1) of rostered players at the position this number beats.
function standing(key, pos, v) {
  const arr = S.dist?.[key]?.[pos];
  if (!arr || arr.length < 5 || v === null || v === undefined) return null;
  const below = arr.filter((x) => x < v).length, eq = arr.filter((x) => x === v).length;
  return (below + eq / 2) / arr.length;
}
// Five color tiers from green (top fifth) to red (bottom fifth); "" when unknown.
const heat = (s) => (s === null || s === undefined || isNaN(s) ? "" : "heat h" + (5 - Math.min(4, Math.floor(s * 5))));
const rk = (pos, r) => (r ? ` <small class="rk">${esc(pos)}${r}</small>` : "");

async function api(path, opts) {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || `Request failed (${r.status})`);
  return body;
}

// ---------- board ----------
async function loadBoard() {
  S.board = await api(`/api/board?mode=${S.mode}`);
  for (const p of S.board) { S.labels[p.id] = p.name; S.hurt[p.id] = p.hurt; }
  buildDist();
  fillTheirPlayers();
  renderBoard();
}

function filtered() {
  const q = $("#q").value.trim().toLowerCase();
  const pos = new Set([...S.posSel].flatMap((x) => POS_GROUPS[x] || [x]));
  const team = $("#f-team").value, age = parseFloat($("#f-age").value);
  const label = $("#f-label").value, hideMine = $("#f-mine").checked;
  let rows = S.board.filter((p) =>
    (!q || [p.name, p.pos, p.team_name, p.nfl_team].some((x) => String(x || "").toLowerCase().includes(q))) &&
    (!pos.size || pos.has(p.pos)) && (!team || String(p.team_id) === team) &&
    (isNaN(age) || (p.age !== null && p.age <= age)) && (!label || p.labels.includes(label)) && (!hideMine || !p.mine));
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
      <td class="name" data-open="${esc(p.id)}">${head(p.id, "hs", p.nfl_team)}${esc(p.name)}${hurtMark(p.hurt)}${tags(p.labels)}</td>
      <td>${esc(p.pos)}</td><td>${esc(p.team_name)}</td><td class="num">${num(p.age, 0)}</td>
      <td class="num ${heat(standing("ppg", p.pos, p.ppg))}">${num(p.ppg)}${rk(p.pos, p.ppg_rank)}</td>
      <td class="num ${heat(standing("ros_ppg", p.pos, p.ros_ppg))}">${num(p.ros_ppg)}${rk(p.pos, p.ros_rank)}</td>
      <td class="num ${heat(standing("playoff_ppg", p.pos, p.playoff_ppg))}">${num(p.playoff_ppg)}</td>
      <td class="num ${heat(standing("value", p.pos, p.value))}">${int(p.value)}${rk(p.pos, p.value_rank)}</td>
      <td class="num">${t}</td><td>${btn}</td></tr>`;
  }).join("");
  document.querySelectorAll("#board th").forEach((th) => th.classList.toggle("sorted", th.dataset.k === S.sortKey));
}

// ---------- drawer ----------
// Kicker section: range, accuracy, where he kicks and how often his team kicks. "" for non-kickers.
function kickingHtml(k) {
  if (!k) return "";
  const share = (v) => (v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`);
  const made = (b) => `${b.made} of ${b.att}${b.att ? ` (${share(b.pct)})` : ""}`;
  const rate = (v) => `${num(v, 1)}/g`;
  const ROOF = { dome: "dome", retractable: "retractable roof", open: "open air" };
  const home = k.home ? `${esc(k.home.team)} · ${ROOF[k.home.roof]}${k.home.altitude ? " · altitude" : ""}` : "—";
  const t = k.team;
  const teamCell = t && t.kick_share !== null
    ? `<span class="${t.kick_share_rank ? heat(1 - (t.kick_share_rank - 1) / Math.max(1, t.teams - 1)) : ""}">${share(t.kick_share)}</span>${t.kick_share_rank ? ` <small class="rk">${ord(t.kick_share_rank)} of ${t.teams}</small>` : ""}`
    : "unavailable";
  const b = k.buckets;
  const v = k.value;
  return `<h4>Kicking</h4>
    <div class="kv">
      ${v ? `<span>${def("kvalue", "Expected points")}</span><span>${num(v.expected_ppg)}/g · last starter ${num(v.replacement)}/g · value ${int(v.value)}</span>` : ""}
      <span>Field goals</span><span>${made({ made: k.fgm, att: k.fga, pct: k.fg_pct })} · ${rate(k.fga_pg)}</span>
      <span>50+ yards</span><span>${made(b["50+"])} · ${rate(k.long_att_pg)} tried, ${rate(k.long_made_pg)} made</span>
      <span>60+ yards</span><span>${made(b["60+"])}</span>
      <span>40–49 yards</span><span>${made(b["40-49"])}</span>
      <span>Under 40 yards</span><span>${made(b["0-39"])}</span>
      <span>Extra points</span><span>${made({ made: k.xpm, att: k.xpa, pct: k.xp_pct })}</span>
      <span>${def("misses", "Missed kicks")}</span><span>${rate(k.misses_pg)}</span>
      <span>Longest make</span><span>${k.long ? `${k.long} yds` : "—"}</span>
      <span>Home stadium</span><span>${home}</span>
      <span>${def("indoors", "Games indoors")}</span><span>${share(k.indoor_played)} so far${k.indoor_left !== null ? ` · ${share(k.indoor_left)} of the rest` : ""}</span>
      <span>${def("kickshare", "Team kick share")}</span><span>${teamCell}</span>
      <span>Team FG tries</span><span>${t ? rate(t.fga_pg) : "—"}</span>
    </div>`;
}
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
  const withPct = (txt, v) => v === null || v === undefined ? txt : `${txt} <span class="${heat(v / 100)}">· ${ord(v)} ${def("pct", "pct")}</span>`;
  const st = (key, v) => heat(standing(key, p.pos, v));
  // 1 = hardest of 32, so a higher rank is a friendlier schedule.
  const sosCell = (r) => (r === null || r === undefined ? "unavailable" : `<span class="${heat((r - 1) / 31)}">${r} of 32</span>`);
  const po = sch.playoff_opponents || [];
  const poText = po.length ? po.map((o) => `W${o.week} ${o.opp ? esc(o.opp) : "BYE"}`).join(" · ") : "unavailable";
  const eqItem = (r) => `<li><span class="who" data-open="${esc(r.id)}">${head(r.id)}${esc(r.name)}${hurtMark(r.hurt)} <span class="muted">${esc(r.pos)} · ${esc(r.team_name)}</span></span>
      <span class="num">${int(r.value)}</span>${r.mine ? `<button class="give" data-give="${esc(r.id)}">+ give</button>` : `<button data-get="${esc(r.id)}" data-team="${esc(r.team_id)}">+ get</button>`}</li>`;
  const ev = p.equal_value || { same_pos: [], other_pos: [] };
  const rank = (r) => rk(p.pos, r);
  const action = p.free_agent ? `<span class="muted">Free agent: pick him up in Sleeper.</span>`
    : p.mine ? `<button class="give" data-give="${esc(p.id)}">+ give</button>`
    : `<button data-get="${esc(p.id)}" data-team="${esc(p.team_id)}">+ get</button>
       <button class="ghost" data-offers="${esc(p.id)}" data-team="${esc(p.team_id)}" title="Add him to the trade and let Abe build fair offers">Find offers</button>`;
  body.innerHTML = `
    <div class="phead${teamAccent(p.nfl_team) ? " teamed" : ""}" style="${teamAccent(p.nfl_team) ? `--team:${teamAccent(p.nfl_team)}` : ""}">${head(p.id, "hs-big")}<div>
    <h2>${esc(p.name)}${hurtMark(p.hurt)}</h2>
    ${p.labels.length ? `<div class="ptags">${tags(p.labels)}</div>` : ""}
    <div class="muted">${p.pos} · ${esc(p.nfl_team || "FA")} · ${p.free_agent ? "Free agent" : esc(p.team_name)} · age ${num(c.age, 1)} · ${c.years_exp ?? "?"} yrs exp
      ${c.draft_year ? `· drafted ${c.draft_year} R${c.draft_round}` : ""}</div>
    <div style="margin-top:8px">${action}</div></div></div>
    <h4>This season</h4>
    <div class="kv">
      <span>${def("ppg", "Points per game")} (your scoring)</span><span><span class="${st("ppg", s.ppg)}">${num(s.ppg)}</span>${rank(s.ppg_rank)}</span>
      <span>${def("ros", "Rest-of-season projection")}</span><span>${s.ros_ppg === null ? "unavailable" : `<span class="${st("ros_ppg", s.ros_ppg)}">${num(s.ros_ppg)}/g</span>`}${rank(s.ros_rank)}</span>
      <span>Games played</span><span>${s.gp}</span>
      <span>${def("po", "Playoff weeks projection")}</span><span>${s.playoff_ppg === null || s.playoff_ppg === undefined ? "unavailable" : `<span class="${st("playoff_ppg", s.playoff_ppg)}">${num(s.playoff_ppg)}/g</span>`}</span>
      <span>${def("snap", "Snap share")}</span><span>${withPct(pct(s.snap_share, 0), up.snap_share)}</span>
      <span>Carries per game</span><span>${withPct(num(s.carries_pg), up.carries_pg)}</span>
      <span>Targets per game</span><span>${withPct(num(s.targets_pg), up.targets_pg)}</span>
      <span>${def("sos", "Schedule rest of year")}</span><span>${sosCell(sch.sos_rank)}</span>
      <span>${def("posos", "Playoff weeks schedule")}</span><span>${sosCell(sch.playoff_sos_rank)}</span>
      <span>Playoff opponents</span><span>${poText}</span>
      ${sch.byes.length ? `<span>Bye still ahead</span><span>week ${sch.byes.join(", ")}</span>` : ""}
    </div>
    <div class="chart"><canvas id="ch-weekly"></canvas></div>
    ${kickingHtml(p.kicking)}
    <h4>Career outlook</h4>
    <div class="kv">
      <span>${def("value", "Dynasty value")}</span><span><span class="${st("value", c.value)}">${int(c.value)}</span>${rank(c.value_rank)} ${c.trend_pct ? `<span class="${c.trend_pct > 0 ? "up" : "down"}">${c.trend_pct > 0 ? "▲" : "▼"}${Math.abs(c.trend_pct * 100).toFixed(0)}% (${def("trend", "30d")})</span>` : ""}</span>
      ${c.peak ? `<span>${def("peak", `Typical ${p.pos} peak`)}</span><span>ages ${c.peak[0]}–${c.peak[1]}</span>` : ""}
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
  for (const pk of S.theirPicks) { S.labels[pk.id] = pk.label; rememberPick(pk); }
  fillPickSelect($("#add-their-pick"), S.theirPicks, "+ add their pick");
  $("#add-their-pick").disabled = !S.partner;
  fillTheirPlayers();
}

// Partner's roster, most valuable first. Uses the board, so it refills when the board reloads.
function fillTheirPlayers() {
  const sel = $("#add-their-player");
  const roster = S.partner ? S.board.filter((p) => p.team_id === S.partner).sort((a, b) => b.value - a.value) : [];
  sel.innerHTML = '<option value="">+ add their player</option>' +
    roster.map((p) => `<option value="${esc(p.id)}">${esc(p.name)} · ${esc(p.pos)} · ${int(p.value)}</option>`).join("");
  sel.disabled = !roster.length;
}

// Likely draft slot ("likely 1.03–1.06") and how the value was blended, kept per pick id.
function rememberPick(a) {
  if (a && "note" in a) S.pickInfo[a.id] = { note: a.note, blend: a.blend };
}
const pickNote = (id) => {
  const i = S.pickInfo[id];
  return i && i.note ? ` <span class="muted" style="white-space:nowrap"${i.blend ? ` title="${esc(i.blend)}"` : ""}>${esc(i.note)}</span>` : "";
};

function fillPickSelect(sel, picks, placeholder) {
  sel.innerHTML = `<option value="">${placeholder}</option>` +
    picks.map((p) => `<option value="${p.id}"${p.blend ? ` title="${esc(p.blend)}"` : ""}>${esc(p.label)}${p.note ? ` · ${esc(p.note)}` : ""} · ${int(p.value)}</option>`).join("");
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
  const chip = (id, side) => `<li><span>${head(id)}${esc(S.labels[id] || id)}${hurtOf(id)}${pickNote(id)}</span><button data-remove="${side}:${id}" aria-label="Remove">✕</button></li>`;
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
      <div class="pieces">${pkg.give.map((a) => { rememberPick(a); return `<span>${head(a.id)}${esc(a.label)}${hurtOf(a.id)}${pickNote(a.id)} · ${int(a.value)}</span>`; }).join("")}
        ${pkg.fills_need.length ? `<span class="need">fills their need: ${esc(pkg.fills_need.join(", "))}</span>` : ""}</div>
      <div class="why">${int(pkg.give_value)} for ${int(pkg.get_value)} · ${esc(pkg.why)}</div>
      <button data-load="${i}">Load</button></li>`).join("");
  $("#offers").innerHTML = `<h4>Fair offers from your roster ${close}</h4>
    ${r.note ? `<p class="muted">${esc(r.note)}</p>` : `<ol>${items}</ol>`}`;
}

function loadOffer(i) {
  const pkg = S.offers[i];
  if (!pkg) return;
  for (const a of pkg.give) { S.labels[a.id] = a.label; rememberPick(a); }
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
      <div class="target" data-open="${esc(d.target.id)}">${head(d.target.id)}${esc(d.target.name)}${hurtOf(d.target.id)} <span class="muted">from ${esc(d.partner_name)}</span></div>
      <div class="pieces">${pkg.give.map((a) => { rememberPick(a); return `<span>${head(a.id)}${esc(a.label)}${hurtOf(a.id)}${pickNote(a.id)} · ${int(a.value)}</span>`; }).join("")}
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
  for (const a of d.package.give) { S.labels[a.id] = a.label; rememberPick(a); }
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
// ---------- definitions tooltip ----------
// Hover or keyboard focus shows it; a tap toggles it (touch screens have no hover).
function showTip(el) {
  const text = el.dataset.tip || DEFS[el.dataset.def];
  if (!text) return;
  const tip = $("#tip");
  tip.textContent = text;
  tip.hidden = false;
  tip.dataset.for = el.dataset.tip || el.dataset.def;
  const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
  const left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - 8));
  const top = r.bottom + 6 + h > innerHeight ? r.top - h - 6 : r.bottom + 6;
  tip.style.left = `${left}px`; tip.style.top = `${top}px`;
}
const TIPPED = "[data-def],[data-tip]";
const hideTip = () => { $("#tip").hidden = true; };
document.addEventListener("mouseover", (e) => { const d = e.target.closest(TIPPED); if (d) showTip(d); });
document.addEventListener("mouseout", (e) => { if (e.target.closest(TIPPED)) hideTip(); });
document.addEventListener("focusin", (e) => { const d = e.target.closest(TIPPED); if (d) showTip(d); });
document.addEventListener("focusout", hideTip);
document.addEventListener("click", (e) => {
  const d = e.target.closest(TIPPED);
  if (!d) hideTip();
  else if ($("#tip").hidden || $("#tip").dataset.for !== (d.dataset.tip || d.dataset.def)) showTip(d);
}, true);
document.addEventListener("scroll", hideTip, true);

["#q", "#f-team", "#f-age", "#f-label", "#f-mine"].forEach((s) => $(s).addEventListener("input", renderBoard));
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
$("#add-their-player").addEventListener("change", (e) => {
  const pid = e.target.value;
  e.target.value = "";
  if (pid && S.partner) addGet(pid, S.partner).catch((err) => alert(err.message));
});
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
  if (typeof resetWarren === "function") resetWarren();  // new data after Refresh or a league switch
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
  for (const pk of S.myPicks) { S.labels[pk.id] = pk.label; rememberPick(pk); }
  fillPickSelect($("#add-my-pick"), S.myPicks, "+ add your pick");
  clearOffers();  // data may have changed (refresh, league switch)
  clearDeals();
  if (S.partner) await setPartner(S.partner);
  renderSides();
  await loadBoard();
  evaluate();
}
init().catch((e) => { $("#result").innerHTML = `<p class="error">${esc(e.message)}</p>`; });
