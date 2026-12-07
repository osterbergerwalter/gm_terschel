"use strict";
// Warren tab: free agents worth a roster spot. Uses api, esc, num, int, head, tags from app.js.

let warrenData = null;

function resetWarren() {
  warrenData = null;
  $("#warren-body").innerHTML = '<p class="muted">Warren is shopping…</p>';
  $("#warren-quip").textContent = "";
  $("#warren-roster").textContent = "";
  if (!$("#tab-warren").hidden) loadWarren();
}

async function loadWarren() {
  if (warrenData) return;
  try {
    warrenData = await api("/api/warren");
  } catch (e) {
    $("#warren-body").innerHTML = `<p class="error">${esc(e.message)}</p>`;
    return;
  }
  renderWarren(warrenData);
}

function warrenRow(r, extra) {
  return `<tr>
    <td class="name" data-open="${esc(r.id)}">${head(r.id, "hs", r.nfl_team)}${esc(r.name)}${tags(r.labels)}
      <div class="reason muted">${esc(r.reason)}</div></td>
    <td>${esc(r.pos)}</td><td>${esc(r.nfl_team)}</td><td class="num">${num(r.age, 0)}</td>
    <td class="num">${extra}</td></tr>`;
}

function warrenSection(title, rows, extraHead, extra) {
  if (!rows.length) return "";
  return `<h4>${esc(title)}</h4><table class="warren-table"><thead><tr><th>Player</th><th>Pos</th><th>NFL</th>
    <th class="num">Age</th><th class="num">${esc(extraHead)}</th></tr></thead>
    <tbody>${rows.map((r) => warrenRow(r, extra(r))).join("")}</tbody></table>`;
}

function renderWarren(w) {
  $("#warren-quip").textContent = w.quip;
  $("#warren-roster").innerHTML = w.drop
    ? `Roster full. Suggested drop: <span class="who" data-open="${esc(w.drop.id)}">${esc(w.drop.name)}</span> <span class="muted">${esc(w.drop.pos)} · ${esc(w.drop.reason)}</span>`
    : `${w.open_spots} open roster spot${w.open_spots === 1 ? "" : "s"}.`;
  const takeover = (r) => (r.takeover_ppg === null || r.takeover_ppg === undefined ? "—" : `${num(r.takeover_ppg)}/g`);
  const odds = (r) => (r.odds ? `${(r.odds.without * 100).toFixed(0)}% → ${(r.odds.with * 100).toFixed(0)}%` : takeover(r));
  $("#warren-body").innerHTML = [
    w.notes.map((n) => `<p class="muted">${esc(n)}</p>`).join(""),
    warrenSection("Handcuffs · yours", w.handcuffs.yours, "If he takes over", odds),
    warrenSection("Handcuffs · around the league", w.handcuffs.league, "If he takes over", takeover),
    warrenSection("Young WRs getting play", w.young_wrs, "Targets/g", (r) => num(r.targets_pg)),
    warrenSection("Dart throws", w.darts, "Value", (r) => int(r.value)),
    warrenSection("Kickers", w.kickers, "Pts/wk", (r) => num(r.ppg)),
  ].join("");
}
