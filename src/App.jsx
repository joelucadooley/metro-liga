import { useState, useEffect } from "react";

// ── City config ──────────────────────────────────────────────────────────────
// Line colours are the ones each operator uses on its own site.

const CITIES = {
  barcelona: {
    id:"barcelona", name:"Barcelona", code:"BCN", color:"#E3000B",
    statusUrl:"https://raw.githubusercontent.com/joelucadooley/metro-liga/main/data/status.json",
    lines:{
      L1:{color:"#E3000B",text:"#fff"}, L2:{color:"#9B2D82",text:"#fff"},
      L3:{color:"#3FAA4B",text:"#fff"}, L4:{color:"#F5C300",text:"#000"},
      L5:{color:"#0069B4",text:"#fff"}, L9N:{color:"#F37021",text:"#fff"},
      L9S:{color:"#F37021",text:"#fff"}, L10N:{color:"#31A8E0",text:"#000"},
      L10S:{color:"#31A8E0",text:"#000"}, L11:{color:"#8DC63F",text:"#000"},
    },
  },
  madrid: {
    id:"madrid", name:"Madrid", code:"MAD", color:"#003087",
    statusUrl:"https://raw.githubusercontent.com/joelucadooley/metro-liga/main/data/madrid_status.json",
    lines:{
      L1:{color:"#67C0DD",text:"#000"}, L2:{color:"#E0292F",text:"#fff"},
      L3:{color:"#FDD700",text:"#000"}, L4:{color:"#CF7700",text:"#fff"},
      L5:{color:"#98BE13",text:"#000"}, L6:{color:"#C0BAB0",text:"#000"},
      L7:{color:"#F19C0C",text:"#000"}, L8:{color:"#EBA6C9",text:"#000"},
      L9:{color:"#9E2F8A",text:"#fff"}, L10:{color:"#005FA9",text:"#fff"},
      L11:{color:"#009739",text:"#fff"}, L12:{color:"#AF9F00",text:"#fff"},
      R:{color:"#005FA9",text:"#fff"},
    },
  },
  valencia: {
    id:"valencia", name:"Valencia", code:"VLC", color:"#c9a800",
    statusUrl:"https://raw.githubusercontent.com/joelucadooley/metro-liga/main/data/valencia_status.json",
    lines:{
      L1:{color:"#F5C400",text:"#000"}, L2:{color:"#E5007D",text:"#fff"},
      L3:{color:"#EE1C25",text:"#fff"}, L5:{color:"#009A44",text:"#fff"},
      L7:{color:"#CE7D28",text:"#fff"}, L9:{color:"#A47E52",text:"#fff"},
    },
  },
  segunda: {
    id:"segunda", name:"Segunda", code:"2ª", color:"#555",
    statusUrl:"https://raw.githubusercontent.com/joelucadooley/metro-liga/main/data/segunda_status.json",
    lines:{
      SVQ_L1:{color:"#01820B",text:"#fff",pip:"L1",label:"Sevilla"},
      BIL_L1:{color:"#D93E14",text:"#fff",pip:"L1",label:"Bilbao"},
      BIL_L2:{color:"#242324",text:"#fff",pip:"L2",label:"Bilbao"},
      MAL_L1:{color:"#E03020",text:"#fff",pip:"L1",label:"Málaga"},
      MAL_L2:{color:"#1F3BD1",text:"#fff",pip:"L2",label:"Málaga"},
      GRN_L1:{color:"#1FACA5",text:"#fff",pip:"L1",label:"Granada"},
      PMI_M1:{color:"#FFDD00",text:"#000",pip:"M1",label:"Palma"},
    },
  },
};

const REFRESH_SEC = 300;
const STALE_HOURS = 2;   // say so if the data hasn't been updated for this long
const GITHUB_URL  = "https://github.com/joelucadooley/metro-liga";

function buildStandings(lines) {
  return Object.entries(lines)
    .map(([name,d]) => ({
      name,
      seasonPts:d.seasonPts??0, checks:d.checks??0,
      wins:d.wins??0, draws:d.draws??0, losses:d.losses??0,
      recentForm:d.recentForm??[],
      currentSeverity:d.severity??"unknown",
      currentDetail:d.description??null,
      noSource:d.noSource??false,
    }))
    .sort((a,b) => b.seasonPts-a.seasonPts || b.wins-a.wins
      || a.name.localeCompare(b.name, undefined, { numeric:true }));
}

// Three up and three down, or two and two in a table of six or fewer.
function zoneSize(n) {
  return n > 6 ? 3 : 2;
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function summarise(standings, updated) {
  if (!updated || Date.now() - updated > STALE_HOURS * 3600e3) {
    const when = updated?.toLocaleString("en-GB", {
      weekday:"short", day:"numeric", month:"short", hour:"2-digit", minute:"2-digit",
    });
    return when ? `No update since ${when}` : "Waiting for first data…";
  }
  const count = sev => standings.filter(s => s.currentSeverity === sev).length;
  const incidents = count("incident");
  const stations  = count("minor");
  const unread    = count("unknown");
  // Lines that normally report but can't be read right now
  const lost      = standings.filter(s => s.currentSeverity === "unknown" && !s.noSource).length;

  const parts = [];
  if (incidents) parts.push(plural(incidents, "service incident"));
  if (stations)  parts.push(`${stations} with station issues`);
  if (lost)      parts.push(`${lost} not reporting`);
  if (parts.length) return parts.join(" · ");
  return unread ? "No problems reported" : "All lines clear";
}

// ── Styles ───────────────────────────────────────────────────────────────────

const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Oswald:wght@300;400;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, #root {
  margin: 0; padding: 0; width: 100%;
  overflow-x: hidden;
}
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

.app {
  min-height: 100vh;
  display: flow-root;   /* keeps the card's margin inside, so no white strip below it */
  font-family: 'Oswald', sans-serif;
  color: #111;
  transition: background 0.4s;
}

/* ── Header (full width, white) ── */
.hdr {
  background: #fff;
  border-bottom: 1px solid #e8e8ee;
}
.hdr-top {
  display: flex;
  align-items: stretch;
  max-width: 1200px;
  margin: 0 auto;
}
.hdr-badge {
  padding: 0;
  display: flex; flex-direction: column; justify-content: center; align-items: center;
  flex-shrink: 0; width: 90px; min-width: 90px; min-height: 90px;
  transition: background .3s;
}
.hdr-badge-sup {
  font-family: 'JetBrains Mono', monospace;
  font-size: .44rem; letter-spacing: .2em; text-transform: uppercase;
  color: rgba(255,255,255,.65); line-height: 1; margin-bottom: .2rem;
}
.hdr-badge-title {
  font-size: 1.7rem; font-weight: 700; text-transform: uppercase;
  color: #fff; line-height: .95;
}
.hdr-mid {
  flex: 1; padding: .6rem 1.2rem;
  display: flex; flex-direction: column; justify-content: center; gap: .1rem;
  min-width: 0;
}
.hdr-sub {
  font-family: 'JetBrains Mono', monospace;
  font-size: .46rem; letter-spacing: .12em; text-transform: uppercase; color: #bbb;
}
.hdr-status {
  font-size: .88rem; color: #777; font-weight: 300;
}
.hdr-time {
  padding: .6rem 1.2rem;
  font-family: 'JetBrains Mono', monospace;
  font-size: .44rem; color: #ccc; text-align: right;
  display: flex; align-items: center;
}

/* ── City tabs ── */
.city-tabs {
  display: flex; background: #fff;
  border-bottom: 1px solid #e8e8ee;
  overflow-x: auto;
  padding: 0 1.2rem;
  max-width: 1200px;
  margin: 0 auto;
  /* hide scrollbar */
  scrollbar-width: none;
}
.city-tabs::-webkit-scrollbar { display: none; }
.city-tab {
  padding: .42rem .9rem;
  font-family: 'Oswald', sans-serif; font-size: .82rem; font-weight: 600;
  text-transform: uppercase; letter-spacing: .08em;
  color: #bbb; cursor: pointer; border: none; background: none;
  border-bottom: 2px solid transparent; margin-bottom: -1px;
  transition: all .15s; white-space: nowrap; flex-shrink: 0;
}
.city-tab:hover { color: #888; }
.city-tab.active { color: #111; }

/* ── Card wrapper ── */
.card {
  max-width: 1200px;
  margin: 1rem auto;
  background: #fff;
  border-radius: 4px;
  overflow: hidden;
  box-shadow: 0 2px 24px rgba(0,0,0,.3);
}

/* ── HTML Table ── */
table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}
thead th {
  font-family: 'JetBrains Mono', monospace;
  font-size: .44rem; letter-spacing: .16em; text-transform: uppercase;
  color: #bbb; font-weight: 400;
  padding: .38rem 0;
  border-bottom: 2px solid #eee;
}
th.col-num  { width: 36px; padding-left: 1.1rem; text-align: left; }
th.col-line { text-align: left; padding-left: .5rem; }
th.col-pts  { width: 58px; text-align: right; }
th.col-now  { width: 44px; text-align: right; padding-right: 1.1rem; }

tbody tr { height: 46px; border-bottom: 1px solid #f2f2f6; }
tbody tr:last-child { border-bottom: none; }
tbody tr:hover td { background: #fafafa; }

/* Left border by zone */
tbody tr.top  td:first-child { border-left: 3px solid #2a7a2a; }
tbody tr.mid  td:first-child { border-left: 3px solid #e0e0e8; }
tbody tr.releg td:first-child { border-left: 3px solid #c0392b; }

td { vertical-align: middle; padding: 0; }
td.col-num {
  width: 36px; padding-left: 1.1rem;
  font-family: 'JetBrains Mono', monospace; font-size: .75rem; color: #ccc;
}
td.col-line { padding-left: .5rem; }
td.col-pts  { width: 58px; text-align: right; }
td.col-form { width: 90px; text-align: center; }
td.col-now  { width: 44px; text-align: right; padding-right: 1.1rem; font-size: .95rem; }

/* Zone separator rows */
tr.zone-sep td {
  padding: .22rem 1.1rem;
  font-family: 'JetBrains Mono', monospace; font-size: .44rem;
  letter-spacing: .16em; text-transform: uppercase;
  color: #aaa; background: #f5f5f8;
  border-bottom: 1px solid #eee;
  border-left: 3px solid #ddd;
}
tr.zone-sep.top td  { color: #2a7a2a; border-left-color: #2a7a2a; background: #f2faf2; }
tr.zone-sep.releg td { color: #c0392b; border-left-color: #c0392b; background: #fef5f5; }

/* Line cell */
.line-cell {
  display: flex; align-items: center; gap: .5rem;
  overflow: hidden; width: 100%; max-width: 100%;
}
.pip {
  width: 30px; height: 30px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: .5rem; font-weight: 700; flex-shrink: 0;
  letter-spacing: -.02em;
}
.line-info {
  flex: 1; min-width: 0; overflow: hidden;
  display: flex; flex-direction: row;
  align-items: center; gap: 6px;
}
.line-city {
  font-family: 'JetBrains Mono', monospace; font-size: .46rem; color: #999;
  white-space: nowrap; min-width: 50px;
}
.desc-wrap { overflow: hidden; flex: 1; min-width: 0; display: flex; align-items: center; }
.desc-text {
  font-family: 'JetBrains Mono', monospace; font-size: .42rem;
  white-space: nowrap; display: inline-block; font-style: italic;
  animation: marquee linear infinite;
}
.desc-text.minor    { color: #a06000; }
.desc-text.incident { color: #c0392b; }
.desc-text.unknown  { color: #999; }
@keyframes marquee {
  0%   { transform: translateX(0); }
  100% { transform: translateX(-50%); }
}

/* Points cell */
.pts-num {
  font-family: 'JetBrains Mono', monospace;
  font-size: 1rem; color: #222; font-weight: 500; line-height: 1;
}
.pts-rec {
  font-family: 'JetBrains Mono', monospace;
  font-size: .4rem; color: #ccc; margin-top: 1px;
}

/* Form dots — text-align:center on td guarantees centering */
.form-dots {
  display: inline-flex; gap: 3px; align-items: center;
}
.fd {
  width: 11px; height: 11px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: .3rem; font-weight: 500;
}
.fd.W { background: #d4edda; color: #1a7a2a; }
.fd.D { background: #fff3cd; color: #856404; }
.fd.L { background: #f8d7da; color: #c0392b; }
.fd.none { background: #eee; }

/* Now symbols */
.now-ok  { color: #27ae60; }
.now-alt { color: #e67e22; }
.now-inc { color: #c0392b; }
.now-na  { color: #ccc; font-size: .7rem; }

/* Legend */
.legend {
  display: flex; gap: .9rem; padding: .45rem 1.1rem;
  border-top: 1px solid #f0f0f4;
  align-items: center; flex-wrap: wrap;
}
.legend-item {
  display: flex; align-items: center; gap: .3rem;
  font-family: 'JetBrains Mono', monospace; font-size: .44rem; color: #aaa;
}

/* Footer */
.footer {
  padding: .4rem 1.1rem;
  font-family: 'JetBrains Mono', monospace; font-size: .4rem;
  color: #bbb; display: flex; gap: 1rem; flex-wrap: wrap;
  border-top: 1px solid #f0f0f4;
}
.footer a { color: #999; text-decoration: none; }
.footer a:hover { color: #555; }

/* Loading */
.loading {
  padding: 3rem 1rem; text-align: center;
  font-family: 'JetBrains Mono', monospace; font-size: .6rem; color: #aaa;
}

/* Mobile: hide form column */
@media (max-width: 600px) {
  .hdr-time { display: none; }
  .city-tab { padding: .42rem .6rem; font-size: .72rem; }
  .hdr-badge { width: 70px; min-width: 70px; min-height: 70px; }
  .hdr-badge-title { font-size: 1.35rem; }
  .card { margin: 0; border-radius: 0; box-shadow: none; }
  th.col-num, td.col-num { padding-left: .8rem; }
  th.col-now, td.col-now { padding-right: .8rem; }
  .hdr-top    { max-width: 100%; }
  .city-tabs  { max-width: 100%; padding: 0 .6rem; }
}
`;

// ── Row ──────────────────────────────────────────────────────────────────────

function Row({ s, pos, total, city }) {
  const meta    = city.lines[s.name] || { color:"#999", text:"#fff" };
  const isTop   = pos < zoneSize(total);
  const isReleg = pos >= total - zoneSize(total);
  const cls     = isTop ? "top" : isReleg ? "releg" : "mid";

  const form = [...Array(5)].map((_,i) => {
    const off = 5 - s.recentForm.length;
    return i >= off ? s.recentForm[i - off] : null;
  });

  const sev     = s.currentSeverity;
  const pipText = meta.pip   || s.name;
  const label   = meta.label || null;
  const desc    = sev !== "clear" ? s.currentDetail : null;
  const dur     = desc ? `${Math.max(5, desc.length * 0.13)}s` : "0s";

  const nowEl = sev === "incident" ? <span className="now-inc">✗</span>
    : sev === "minor" ? <span className="now-alt">!</span>
    : sev === "clear" ? <span className="now-ok">✓</span>
    :                   <span className="now-na" title="No data">?</span>;

  return (
    <tr className={cls}>
      <td className="col-num">{pos + 1}</td>
      <td className="col-line">
        <div className="line-cell">
          <div className="pip" style={{ background: meta.color, color: meta.text }}>
            {pipText}
          </div>
          <div className="line-info">
            {label && <div className="line-city">{label}</div>}
            <div className="form-dots">
              {form.map((r,i) => (
                <div key={i} className={`fd ${r ?? "none"}`}>{r ?? ""}</div>
              ))}
            </div>
            {desc && (
              <div className="desc-wrap">
                <span className={`desc-text ${sev}`} style={{ animationDuration: dur }}>
                  {desc}&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;{desc}
                </span>
              </div>
            )}
          </div>
        </div>
      </td>
      <td className="col-pts">
        <div className="pts-num">{s.seasonPts}</div>
        <div className="pts-rec">
          {s.checks > 0 ? `${s.wins}W ${s.draws}D ${s.losses}L` : "—"}
        </div>
      </td>
      <td className="col-now">{nowEl}</td>
    </tr>
  );
}

// ── Table ────────────────────────────────────────────────────────────────────

function Table({ standings, city }) {
  const n = standings.length;

  const thead = (
    <thead>
      <tr>
        <th className="col-num">#</th>
        <th className="col-line">Line</th>
        <th className="col-pts">Pts</th>
        <th className="col-now">Now</th>
      </tr>
    </thead>
  );

  const rows = [];
  const size = zoneSize(n);
  standings.forEach((s, i) => {
    if (i === 0)                      rows.push(<tr key="z0" className="zone-sep top"><td colSpan={4}>Champions Metro Zone</td></tr>);
    if (i === size)                   rows.push(<tr key="z1" className="zone-sep mid"><td colSpan={4}>Mid-table</td></tr>);
    if (i === n - size)               rows.push(<tr key="z2" className="zone-sep releg"><td colSpan={4}>Relegation Zone</td></tr>);
    rows.push(<Row key={s.name} s={s} pos={i} total={n} city={city} />);
  });

  return (
    <table>
      {thead}
      <tbody>{rows}</tbody>
    </table>
  );
}

// ── App ──────────────────────────────────────────────────────────────────────

export default function App() {
  const [cityId, setCityId]   = useState("barcelona");
  const [results, setResults] = useState({});   // one entry per city: { data, err }
  const city = CITIES[cityId];
  const { data, err } = results[cityId] ?? {};
  const loading = !results[cityId];

  useEffect(() => {
    const stop = new AbortController();
    const load = async () => {
      try {
        const res = await fetch(`${city.statusUrl}?t=${Date.now()}`, { signal: stop.signal });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = await res.json();
        setResults(r => ({ ...r, [city.id]: { data: json, err: null } }));
      } catch (e) {
        if (stop.signal.aborted) return;   // switched to another city meanwhile
        setResults(r => ({ ...r, [city.id]: { data: r[city.id]?.data, err: e.message } }));
      }
    };
    load();
    const timer = setInterval(load, REFRESH_SEC * 1000);
    return () => { stop.abort(); clearInterval(timer); };
  }, [city]);

  const standings = data?.lines ? buildStandings(data.lines) : null;
  const updated   = data?.updated ? new Date(data.updated) : null;
  const monthStr  = (updated ?? new Date()).toLocaleDateString("en-GB", { month:"long", year:"numeric" });
  const timeStr   = updated?.toLocaleTimeString("en-GB", { hour:"2-digit", minute:"2-digit" }) ?? "";
  const dateStr   = updated?.toLocaleDateString("en-GB", { weekday:"short", day:"numeric", month:"short" }) ?? "";
  const anyUnread = standings?.some(s => s.currentSeverity === "unknown");

  const statusText = loading ? "Loading…"
    : standings ? summarise(standings, updated)
    : err ? "Could not load data"
    : "Waiting for first data…";

  const badgeBg = city.id === "segunda"
    ? "linear-gradient(135deg,#EE1C25,#003082)"
    : city.color;

  // Darken the city colour for the background
  const appBg = city.id === "segunda"
    ? "linear-gradient(160deg,#1a0608,#050818)"
    : `color-mix(in srgb, ${city.color} 35%, #111)`;

  return (
    <div className="app" style={{ background: appBg }}>
      <style>{CSS}</style>

      {/* Header */}
      <div className="hdr">
        <div className="hdr-top">
          <div className="hdr-badge" style={{ background: badgeBg }}>
            <div className="hdr-badge-sup">{city.code} Metro</div>
            <div className="hdr-badge-title">Liga</div>
          </div>
          <div className="hdr-mid">
            <div className="hdr-sub">{city.name} · {monthStr}</div>
            <div className="hdr-status">{statusText}</div>
          </div>
          {updated && (
            <div className="hdr-time">
              Updated {dateStr} {timeStr}
            </div>
          )}
        </div>

        {/* Tabs */}
        <div className="city-tabs">
          {Object.values(CITIES).map(c => (
            <button
              key={c.id}
              className={`city-tab ${cityId === c.id ? "active" : ""}`}
              style={cityId === c.id ? { borderBottomColor: c.color, color: "#111" } : {}}
              onClick={() => setCityId(c.id)}
            >
              {c.name}
            </button>
          ))}
        </div>
      </div>

      {/* Content card */}
      <div className="card">
        {err && (
          <div style={{ padding:".5rem 1.1rem", background:"#fff0f0", fontSize:".52rem",
                        fontFamily:"'JetBrains Mono',monospace", color:"#c00" }}>
            ⚠ {err}
          </div>
        )}

        {loading ? (
          <div className="loading">Loading {city.name} metro liga…</div>
        ) : standings ? (
          <Table standings={standings} city={city} />
        ) : null}

        {/* Legend */}
        {!loading && standings && (
          <div className="legend">
            <div className="legend-item">
              <span style={{ color:"#27ae60", fontSize:"1rem" }}>✓</span> Clean run (3 pts)
            </div>
            <div className="legend-item">
              <span style={{ color:"#e67e22", fontSize:"1rem" }}>!</span> Station issues (1 pt)
            </div>
            <div className="legend-item">
              <span style={{ color:"#c0392b", fontSize:"1rem" }}>✗</span> Service incident (0 pts)
            </div>
            {anyUnread && (
              <div className="legend-item">
                <span style={{ color:"#aaa", fontSize:"1rem" }}>?</span> No data
              </div>
            )}
          </div>
        )}

        {/* Footer */}
        <div className="footer">
          <span>Metro Liga · Spanish metro reliability</span>
          <span>
            Created by{" "}
            <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">
              Joe Luca Dooley
            </a>
          </span>
        </div>
      </div>
    </div>
  );
}
