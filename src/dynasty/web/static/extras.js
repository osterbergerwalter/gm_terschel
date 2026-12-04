"use strict";
// League map tab and the shareable trade card. Uses S, api, esc, int, pct, num,
// setPartner and tradeChanged from app.js.

const QUADS = {
  contender: { name: "Contenders", note: "Strong now and later." },
  allin: { name: "All-in", note: "Strong now, thin later. They'll pay for help this season." },
  rebuild: { name: "Rebuilders", note: "Strong later, not now. They want picks and young players." },
  middle: { name: "Stuck in the middle", note: "Weak on both. Could be sellers." },
};
const LOGO_PATHS = [
  "M10.8 0.5 H19.2 L19.9 9.9 H10.1 Z",
  "M4.8 9.9 H25.2 V12 H4.8 Z",
  "M10.2 12.9 H20.4 L20.7 15.3 L23 18 L21.2 18.7 L21.4 19.7 L20.5 20.3 L22.2 21 L23 24 Q22.4 27.4 18.6 28 L16.2 28 L16.2 29 Q21 29.4 25.5 32 H4.5 Q8.6 29.5 12.6 29 L12.6 27.2 Q9.2 25 9.2 19.8 Q9.3 16.6 10.2 12.9 Z",
];
const cssVar = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

// ---------- tabs ----------
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("on", x === b));
  $("#tab-players").hidden = b.dataset.tab !== "players";
  $("#tab-map").hidden = b.dataset.tab !== "map";
  $("#tab-warren").hidden = b.dataset.tab !== "warren";
  if (b.dataset.tab === "map") loadMap();
  const warren = b.dataset.tab === "warren";
  document.body.classList.toggle("warren-on", warren);
  document.title = warren ? "Warren · Waiver Wire" : "Abe · Trade Tool";
  $("#favicon").href = warren ? "/static/warren.svg" : "/static/abe.svg";
  if (warren) loadWarren();
}));

// ---------- league map ----------
let mapChart = null;

let mapData = null;
const median = (xs) => { const a = xs.filter((x) => x !== null && x !== undefined).sort((p, q) => p - q), n = a.length;
  return n ? (n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2) : 0; };
const MAP_GROUPS = ["QB", "RB", "WR", "TE", "Other", "Picks"];

// Scatter views: what goes across and up, and how to read it.
function mapViews(m) {
  const inSeason = m.in_season;
  // Title odds bunch near 0, so plot on a square-root scale (ticks show real %).
  const tr = (v) => (inSeason ? Math.sqrt(v * 100) : v);
  return {
    now: {
      x: (t) => t.value, y: (t) => tr(t.y), mx: m.median_value, my: tr(m.median_y),
      note: `Across: total dynasty value (players + picks). Up: ${m.y_label}. Dashed lines are the league middle.`,
      corners: ["ALL-IN", "STUCK IN THE MIDDLE", "CONTENDERS", "REBUILDERS"],
      tip: (t) => `value ${int(t.value)}, ${inSeason ? pct(t.y) + " title odds" : num(t.y) + " pts/g"}`,
      xs: { title: "Dynasty value" },
      ys: inSeason
        ? { title: { display: true, text: "Title odds (%)" }, min: 0,
            max: Math.sqrt(Math.max(...m.teams.map((t) => t.y * 100), 1)) * 1.08,
            afterBuildTicks: (ax) => { ax.ticks = [0, 1, 5, 10, 20, 40, 60, 80, 100].map((v) => ({ value: Math.sqrt(v) })).filter((t) => t.value <= ax.max); },
            ticks: { callback: (v) => `${Math.round(v * v)}%` } }
        : { title: { display: true, text: "Starter pts/g" } },
    },
    points: {
      x: (t) => t.value, y: (t) => t.starter_ppg,
      note: `Across: total dynasty value. Up: ${m.ppg_label}, from each team's best lineup. ` +
        "High and left: scoring more than its value suggests. Low and right: value that isn't scoring yet.",
      corners: ["OVERACHIEVING", "WEAK", "STRONG", "UNDERACHIEVING"],
      tip: (t) => `value ${int(t.value)}, ${num(t.starter_ppg)} pts/g`,
      xs: { title: "Dynasty value" }, ys: { title: { display: true, text: "Starter pts/g" } },
    },
    bench: {
      x: (t) => t.starters_value, y: (t) => t.bench_value,
      note: "Across: dynasty value of each team's best lineup. Up: value on the bench (depth and trade chips; picks not included). " +
        "Teams high on bench value can pay for an upgrade.",
      corners: ["DEEP, WEAK STARTERS", "THIN", "LOADED", "TOP-HEAVY"],
      tip: (t) => `starters ${int(t.starters_value)}, bench ${int(t.bench_value)}`,
      xs: { title: "Starters' value" }, ys: { title: { display: true, text: "Bench value" } },
    },
    age: {
      x: (t) => t.value, y: (t) => t.age,
      note: "Across: total dynasty value. Up: younger. Age is weighted by value, so a team's stars count more than its deep bench.",
      corners: ["YOUNG, LOW VALUE", "OLD, LOW VALUE", "YOUNG AND STRONG", "OLD AND STRONG"],
      tip: (t) => `value ${int(t.value)}, age ${num(t.age)}`,
      xs: { title: "Dynasty value" }, ys: { title: { display: true, text: "Age (value-weighted)" }, reverse: true },
    },
  };
}

async function loadMap() {
  try { mapData = await api("/api/league"); } catch (e) { $("#map-note").textContent = e.message; return; }
  drawMap();
}

function drawMap() {
  const m = mapData;
  if (!m) return;
  const view = $("#map-view").value;
  if (mapChart) mapChart.destroy();
  $("#map-groups").hidden = view !== "now";
  if (view === "positions") { drawPositions(m); return; }
  const v = mapViews(m)[view];
  const mx = v.mx ?? median(m.teams.map(v.x)), my = v.my ?? median(m.teams.map(v.y));
  $("#map-note").textContent = v.note + " Click a team to trade with them.";

  const accent = cssVar("--accent"), give = cssVar("--give"), muted = cssVar("--muted"), text = cssVar("--text"), line = cssVar("--line");
  const colorOf = (t) => (t.mine ? give : t.id === S.partner ? accent : muted);
  const teams = m.teams.filter((t) => v.x(t) !== null && v.y(t) !== null);
  const labels = {
    id: "labels",
    afterDatasetsDraw(chart) {
      const { ctx, chartArea: a, scales: { x, y } } = chart;
      ctx.save();
      // median lines
      ctx.setLineDash([5, 4]); ctx.strokeStyle = muted; ctx.globalAlpha = 0.6;
      const px = x.getPixelForValue(mx), py = y.getPixelForValue(my);
      ctx.beginPath(); ctx.moveTo(px, a.top); ctx.lineTo(px, a.bottom); ctx.moveTo(a.left, py); ctx.lineTo(a.right, py); ctx.stroke();
      // corner names: top-left, bottom-left, top-right, bottom-right
      const [tl, bl, trn, br] = v.corners;
      ctx.setLineDash([]); ctx.globalAlpha = 0.55; ctx.fillStyle = muted; ctx.font = "600 11px -apple-system, sans-serif";
      ctx.textAlign = "left"; ctx.fillText(tl, a.left + 6, a.top + 14); ctx.fillText(bl, a.left + 6, a.bottom - 6);
      ctx.textAlign = "right"; ctx.fillText(trn, a.right - 6, a.top + 14); ctx.fillText(br, a.right - 6, a.bottom - 6);
      // team names
      ctx.globalAlpha = 1; ctx.textAlign = "center";
      const corner = (txt, left, top) => {
        const w = ctx.measureText(txt).width + 12, y0 = top ? a.top : a.bottom - 18;
        return { l: left ? a.left : a.right - w, r: left ? a.left + w : a.right, t: y0, b: y0 + 18 };
      };
      const placed = [corner(tl, 1, 1), corner(bl, 1, 0), corner(trn, 0, 1), corner(br, 0, 0)];
      ctx.font = "12px -apple-system, sans-serif";
      const pts = chart.getDatasetMeta(0).data.map((pt, i) => ({ pt, t: teams[i] })).sort((p, q) => p.pt.x - q.pt.x);
      for (const { pt, t } of pts) {
        const name = t.name.length > 18 ? t.name.slice(0, 17) + "…" : t.name;
        const w = ctx.measureText(name).width, h = 13;
        const box = (dy) => ({ l: pt.x - w / 2, r: pt.x + w / 2, t: pt.y + dy - h + 2, b: pt.y + dy + 2 });
        const hit = (b) => b.t < a.top || b.b > a.bottom ||
          placed.some((p) => b.l < p.r && b.r > p.l && b.t < p.b && b.b > p.t);
        const dy = [-10, 22, -24, 36, -38, 50, -52].find((d) => !hit(box(d)));
        if (dy === undefined) continue;  // no room: the tooltip and the lists below still name it
        placed.push(box(dy));
        ctx.fillStyle = t.mine ? give : text;
        ctx.fillText(name, pt.x, pt.y + dy);
      }
      ctx.restore();
    },
  };
  mapChart = new Chart($("#map"), {
    type: "scatter",
    data: { datasets: [{
      data: teams.map((t) => ({ x: v.x(t), y: v.y(t) })),
      pointRadius: teams.map((t) => (t.mine || t.id === S.partner ? 8 : 6)),
      pointHoverRadius: 9,
      backgroundColor: teams.map(colorOf),
    }] },
    options: {
      maintainAspectRatio: false, layout: { padding: { top: 18 } },
      plugins: { legend: { display: false }, tooltip: { callbacks: {
        label: (c) => { const t = teams[c.dataIndex]; return `${t.name}: ${v.tip(t)}`; },
      } } },
      scales: {
        x: { title: { display: true, text: v.xs.title }, grid: { color: line } },
        y: { grid: { color: line }, ...v.ys },
      },
      onClick: (_, els) => { if (els.length) pickPartner(teams[els[0].index]); },
      onHover: (e, els) => { e.native.target.style.cursor = els.length && !teams[els[0].index].mine ? "pointer" : "default"; },
    },
    plugins: [labels],
  });

  $("#map-groups").innerHTML = Object.entries(QUADS).map(([k, q]) => {
    const ts = m.teams.filter((t) => t.quadrant === k);
    return `<div><h5>${q.name}</h5><p class="muted">${q.note}</p><ul>${ts.map((t) =>
      `<li class="${t.mine ? "mine" : ""}" ${t.mine ? "" : `data-partner="${esc(t.id)}"`}>${esc(t.name)}${t.mine ? " (you)" : ""}</li>`).join("") || '<li class="muted">None</li>'}</ul></div>`;
  }).join("");
}

// Value by position group: one stacked bar per team, most valuable team first.
function drawPositions(m) {
  $("#map-note").textContent = "Each team's dynasty value split by position group, most valuable team first. " +
    "Short bars in a color show where a team is thin. Click a team to trade with them.";
  const teams = [...m.teams].sort((a, b) => b.value - a.value);
  const colors = { QB: cssVar("--accent"), RB: cssVar("--give"), WR: cssVar("--warn"), TE: cssVar("--bad"), Other: cssVar("--line"), Picks: cssVar("--muted") };
  const groups = MAP_GROUPS.filter((g) => g !== "Other" || teams.some((t) => t.by_pos.Other > 0));
  mapChart = new Chart($("#map"), {
    type: "bar",
    data: {
      labels: teams.map((t) => (t.mine ? `${t.name} (you)` : t.name)),
      datasets: groups.map((g) => ({ label: g, data: teams.map((t) => t.by_pos[g]), backgroundColor: colors[g] })),
    },
    options: {
      indexAxis: "y", maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10 } },
        tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${int(c.raw)}` } } },
      scales: {
        x: { stacked: true, title: { display: true, text: "Dynasty value" }, grid: { color: cssVar("--line") } },
        y: { stacked: true, grid: { display: false },
             ticks: { color: (c) => (teams[c.index]?.mine ? cssVar("--give") : cssVar("--text")) } },
      },
      onClick: (_, els) => { if (els.length) pickPartner(teams[els[0].index]); },
      onHover: (e, els) => { e.native.target.style.cursor = els.length && !teams[els[0].index].mine ? "pointer" : "default"; },
    },
  });
}

$("#map-view").addEventListener("change", drawMap);

async function pickPartner(team) {
  if (!team || team.mine || team.id === S.partner) return;
  if ((S.get.length) && !confirm(`Switch trade partner to ${team.name}? This clears what you get.`)) return;
  S.get = [];
  await setPartner(team.id);
  tradeChanged();
  loadMap();
}

$("#map-groups").addEventListener("click", async (e) => {
  const li = e.target.closest("[data-partner]");
  if (!li) return;
  const m = await api("/api/league");
  pickPartner(m.teams.find((t) => String(t.id) === li.dataset.partner));
});

// ---------- trade card ----------
function loadImg(src) {
  return new Promise((res) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = src; });
}
const isPlayer = (id) => !/^\d{4}-\d+-\d+$/.test(id);

function wrapText(ctx, text, x, y, maxW, lineH, maxLines = 2) {
  const lines = [];
  for (const w of text.split(" ")) {
    const last = lines[lines.length - 1];
    if (last !== undefined && ctx.measureText(last + " " + w).width <= maxW) lines[lines.length - 1] = last + " " + w;
    else lines.push(w);
  }
  if (lines.length > maxLines) {
    lines.length = maxLines;
    lines[maxLines - 1] = lines[maxLines - 1].replace(/\s*\S*$/, "") + "…";
  }
  lines.forEach((l, i) => ctx.fillText(l, x, y + i * lineH));
}

// Shorten text to fit a pixel width, cutting on whole characters (keeps emoji intact).
function fit(ctx, text, maxW) {
  if (ctx.measureText(text).width <= maxW) return text;
  const chars = [...text];
  while (chars.length && ctx.measureText(chars.join("") + "…").width > maxW) chars.pop();
  return chars.join("").trimEnd() + "…";
}

async function drawCard(r) {
  const W = 1200, H = 630, c = document.createElement("canvas");
  c.width = W; c.height = H;
  const ctx = c.getContext("2d");
  const C = { bg: "#111418", panel: "#1a1e24", text: "#e6e8eb", muted: "#9aa3ad", line: "#2a3038",
    accent: "#6ea0ff", give: "#4cc3a0", get: "#6ea0ff", good: "#4cc38a", warn: "#e0a84f", bad: "#ff6b5e" };
  const font = (w, s) => `${w} ${s}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
  ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);

  // header
  ctx.save(); ctx.translate(40, 26); ctx.scale(1.5, 1.5); ctx.fillStyle = C.accent;
  LOGO_PATHS.forEach((d) => ctx.fill(new Path2D(d))); ctx.restore();
  ctx.fillStyle = C.text; ctx.font = font(700, 30); ctx.fillText("Abe", 96, 62);
  ctx.fillStyle = C.muted; ctx.font = font(400, 22); ctx.fillText("· Trade Tool", 158, 62);
  ctx.font = `italic ${font(400, 16)}`; ctx.fillText("honest trades", 290, 61);

  const me = S.meta.teams.find((t) => t.id === S.meta.my_team)?.name || "Me";
  const them = S.meta.teams.find((t) => t.id === S.partner)?.name || "Them";
  const imgs = {};
  await Promise.all([...r.give, ...r.get].filter((a) => isPlayer(a.id)).map(async (a) => { imgs[a.id] = await loadImg(`/api/headshot/${encodeURIComponent(a.id)}`); }));

  const column = (x, title, color, assets) => {
    ctx.fillStyle = C.panel; ctx.beginPath(); ctx.roundRect(x, 100, 540, 300, 14); ctx.fill();
    ctx.fillStyle = color; ctx.font = font(700, 15);
    const suffix = " SENDS";
    ctx.fillText(fit(ctx, title.toUpperCase(), 496 - ctx.measureText(suffix).width) + suffix, x + 22, 132);
    const shown = assets.slice(0, 4);
    shown.forEach((a, i) => {
      const y = 150 + i * 58;
      const img = imgs[a.id];
      ctx.save(); ctx.beginPath(); ctx.arc(x + 46, y + 24, 22, 0, Math.PI * 2); ctx.closePath();
      ctx.fillStyle = C.line; ctx.fill();
      if (img) { ctx.clip(); const s = Math.max(44 / img.width, 44 / img.height); const w = img.width * s, h = img.height * s; ctx.drawImage(img, x + 46 - w / 2, y + 24 - h / 2, w, h); }
      else if (!isPlayer(a.id)) { ctx.fillStyle = C.muted; ctx.font = font(700, 13); ctx.textAlign = "center"; ctx.fillText("PICK", x + 46, y + 29); ctx.textAlign = "left"; }
      ctx.restore();
      ctx.font = font(400, 18);
      const valueW = ctx.measureText(int(a.value)).width;
      ctx.fillStyle = C.text; ctx.font = font(600, 21);
      const label = fit(ctx, a.label, 518 - 82 - valueW - 16);
      ctx.fillText(label, x + 82, y + 31);
      ctx.fillStyle = C.muted; ctx.font = font(400, 18); ctx.textAlign = "right";
      ctx.fillText(int(a.value), x + 518, y + 31); ctx.textAlign = "left";
    });
    if (assets.length > 4) { ctx.fillStyle = C.muted; ctx.font = font(400, 16); ctx.fillText(`+ ${assets.length - 4} more`, x + 82, 388); }
    if (!assets.length) { ctx.fillStyle = C.muted; ctx.font = `italic ${font(400, 18)}`; ctx.fillText("Nothing", x + 22, 180); }
  };
  column(40, me, C.give, r.give);
  column(620, them, C.get, r.get);

  // fairness bar
  const f = r.fairness, total = f.give + f.get || 1, bx = 40, by = 428, bw = 1120;
  ctx.fillStyle = C.line; ctx.beginPath(); ctx.roundRect(bx, by, bw, 16, 8); ctx.fill();
  ctx.save(); ctx.beginPath(); ctx.roundRect(bx, by, bw, 16, 8); ctx.clip();
  ctx.fillStyle = C.give; ctx.fillRect(bx, by, bw * (f.give / total), 16);
  ctx.fillStyle = C.get; ctx.fillRect(bx + bw * (f.give / total), by, bw * (f.get / total), 16);
  ctx.restore();
  ctx.fillStyle = C.muted; ctx.font = font(400, 17);
  ctx.fillText(`Dynasty value ${int(f.give)} vs ${int(f.get)} · ${(Math.abs(f.diff) * 100).toFixed(0)}% apart · fair is within 10%`, bx, by + 42);

  // Abe's read on fairness only: the owner's private verdict stays off the shared card.
  ctx.fillStyle = f.fair ? C.good : C.warn; ctx.fillRect(40, 494, 5, 96);
  ctx.fillStyle = C.text; ctx.font = font(700, 22);
  ctx.fillText(f.fair ? "Abe says: fair deal" : `Abe says: ${(Math.abs(f.diff) * 100).toFixed(0)}% apart, not quite fair yet`, 60, 518);
  ctx.fillStyle = C.muted; ctx.font = `italic ${font(400, 19)}`;
  if (r.share_quip) wrapText(ctx, `“${r.share_quip}”`, 60, 550, f.fair ? 760 : 1080, 26, 2);

  // stamp
  if (f.fair) {
    ctx.save(); ctx.translate(1010, 540); ctx.rotate(-0.14);
    ctx.strokeStyle = C.good; ctx.fillStyle = C.good; ctx.lineWidth = 4; ctx.globalAlpha = 0.92;
    ctx.beginPath(); ctx.roundRect(-150, -42, 300, 84, 12); ctx.stroke();
    ctx.lineWidth = 1.5; ctx.beginPath(); ctx.roundRect(-142, -34, 284, 68, 8); ctx.stroke();
    ctx.textAlign = "center"; ctx.font = font(800, 26); ctx.fillText("ABE-APPROVED", 0, -2);
    ctx.font = font(700, 16); ctx.fillText("· FAIR DEAL ·", 0, 22);
    ctx.restore();
  }
  return c;
}

let cardBlob = null;
document.addEventListener("click", async (e) => {
  if (e.target.id !== "share-card" || !S.last) return;
  const b = e.target; b.disabled = true; b.textContent = "Drawing…";
  try {
    const canvas = await drawCard(S.last);
    const url = canvas.toDataURL("image/png");
    cardBlob = await new Promise((res) => canvas.toBlob(res, "image/png"));
    $("#card-img").src = url; $("#card-dl").href = url; $("#card-msg").textContent = "";
    $("#card-dlg").showModal();
  } catch (err) { alert(`Couldn't draw the card: ${err.message}`); }
  b.disabled = false; b.textContent = "Share card";
});
$("#card-copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.write([new ClipboardItem({ "image/png": cardBlob })]);
    $("#card-msg").textContent = "Copied. Paste it into your league chat.";
  } catch { $("#card-msg").textContent = "Your browser blocked copying. Use Download instead."; }
});
$("#card-close").addEventListener("click", () => $("#card-dlg").close());
