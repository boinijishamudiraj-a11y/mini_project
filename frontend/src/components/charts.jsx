import React, { useMemo, useState } from "react";

export const RISK = { "Very Low": "#3fb950", Low: "#a3c93a", Moderate: "#e6b422", High: "#f0883e", "Very High": "#f85149" };
const STOPS = [[0, [63, 185, 80]], [25, [163, 201, 58]], [50, [230, 180, 34]], [75, [240, 136, 62]], [100, [248, 81, 73]]];
const lerp = (a, b, t) => Math.round(a + (b - a) * t);
export function riskColor(v, alpha = 1) {              // 0-100 -> green..red
  const x = Math.max(0, Math.min(100, v));
  for (let i = 1; i < STOPS.length; i++) {
    if (x <= STOPS[i][0]) {
      const [p0, c0] = STOPS[i - 1], [p1, c1] = STOPS[i], t = (x - p0) / (p1 - p0);
      return `rgba(${lerp(c0[0], c1[0], t)},${lerp(c0[1], c1[1], t)},${lerp(c0[2], c1[2], t)},${alpha})`;
    }
  }
  return `rgba(248,81,73,${alpha})`;
}
const BLUES = [[220, 235, 250], [90, 160, 240], [20, 80, 200]];
const HEAT = [[255, 237, 160], [254, 140, 60], [190, 20, 40]];
export function rampColor(ramp, t) {
  const r = ramp === "rain" ? BLUES : HEAT, x = Math.max(0, Math.min(1, t)) * 2, i = Math.min(1, Math.floor(x)), f = x - i;
  return `rgb(${lerp(r[i][0], r[i + 1][0], f)},${lerp(r[i][1], r[i + 1][1], f)},${lerp(r[i][2], r[i + 1][2], f)})`;
}
export const fmt = (v, d = 1) => (v === null || v === undefined ? "–" : Number(v).toFixed(d));
export const Pill = ({ cat }) => cat ? <span className="pill" style={{ background: RISK[cat] + "33", color: RISK[cat] }}>{cat}</span> : null;

function niceTicks(lo, hi, n = 5) {
  if (hi === lo) hi = lo + 1;
  const step0 = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(step0)), r = step0 / mag;
  const step = (r < 1.5 ? 1 : r < 3 ? 2 : r < 7 ? 5 : 10) * mag;
  const out = []; for (let v = Math.floor(lo / step) * step; ; v += step) { out.push(+v.toFixed(6)); if (v >= hi - 1e-9) break; }
  return out;
}

export function BarChart({ labels, values, highlight, color = "#1f6feb", height = 190, unit = "", colors, decimals = 1 }) {
  const W = 520, H = height, m = { l: 40, r: 8, t: 18, b: 24 };
  const nums = values.map((v) => (v === null ? 0 : v)), hi = Math.max(...nums, 0), lo = Math.min(...nums, 0);
  const ticks = niceTicks(lo, hi), top = ticks[ticks.length - 1], bot = ticks[0];
  const y = (v) => m.t + (1 - (v - bot) / (top - bot)) * (H - m.t - m.b);
  const bw = (W - m.l - m.r) / labels.length;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img">
      {ticks.map((t) => <g key={t}><line x1={m.l} x2={W - m.r} y1={y(t)} y2={y(t)} stroke="#1b2c4f" /><text x={m.l - 6} y={y(t) + 4} textAnchor="end">{t}</text></g>)}
      {nums.map((v, i) => (
        <g key={i}>
          <rect x={m.l + i * bw + bw * 0.18} width={bw * 0.64} y={Math.min(y(v), y(0))} height={Math.abs(y(v) - y(0))} rx="2"
            fill={colors ? colors[i] : highlight === labels[i] ? "#e6b422" : color} />
          <text x={m.l + i * bw + bw / 2} y={Math.min(y(v), y(0)) - 4} textAnchor="middle" style={{ fill: "#e8eefc" }}>{fmt(values[i], decimals)}</text>
          <text x={m.l + i * bw + bw / 2} y={H - 7} textAnchor="middle">{labels[i]}</text>
        </g>
      ))}
      {unit && <text x={4} y={10}>{unit}</text>}
    </svg>
  );
}

export function LineChart({ labels, series, height = 210, unit = "", marker }) {
  const W = 900, H = height, m = { l: 44, r: 10, t: 12, b: 24 };
  const all = series.flatMap((s) => s.values).filter((v) => v !== null && v !== undefined);
  const ticks = niceTicks(Math.min(...all), Math.max(...all)), top = ticks[ticks.length - 1], bot = ticks[0];
  const n = labels.length, x = (i) => m.l + (i / Math.max(n - 1, 1)) * (W - m.l - m.r);
  const y = (v) => m.t + (1 - (v - bot) / (top - bot)) * (H - m.t - m.b);
  const path = (vals) => { let d = "", pen = false; vals.forEach((v, i) => { if (v === null || v === undefined) { pen = false; return; } d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`; pen = true; }); return d; };
  const step = Math.max(1, Math.ceil(n / 8));
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img">
        {ticks.map((t) => <g key={t}><line x1={m.l} x2={W - m.r} y1={y(t)} y2={y(t)} stroke="#1b2c4f" /><text x={m.l - 6} y={y(t) + 4} textAnchor="end">{t}</text></g>)}
        {labels.map((l, i) => i % step === 0 && <text key={i} x={x(i)} y={H - 7} textAnchor="middle">{l}</text>)}
        {marker !== undefined && marker >= 0 && <g><line x1={x(marker)} x2={x(marker)} y1={m.t} y2={H - m.b} stroke="#8fa0c4" strokeDasharray="3 3" /><text x={x(marker) + 4} y={m.t + 10}>test period →</text></g>}
        {series.map((s) => <path key={s.name} d={path(s.values)} fill="none" stroke={s.color} strokeWidth="1.8" strokeDasharray={s.dash ? "5 4" : undefined} />)}
        {unit && <text x={4} y={9}>{unit}</text>}
      </svg>
      <div className="legend">{series.map((s) => <span key={s.name}><i style={{ background: s.color }} />{s.name}</span>)}</div>
    </div>
  );
}

// ------- map: equirectangular projection, no tiles, works offline
const LON0 = 68, LON1 = 98, LAT0 = 6, LAT1 = 37.5, K = Math.cos((22 * Math.PI) / 180), WIDTH = 560;
const SX = WIDTH / ((LON1 - LON0) * K), HEIGHT = (LAT1 - LAT0) * SX;
const px = (lon, lat) => [((lon - LON0) * K * SX).toFixed(1), ((LAT1 - lat) * SX).toFixed(1)];

export function MapView({ geojson, byCode, colorOf, selected, onSelect, cells, cellColor, cellLabel }) {
  const [tip, setTip] = useState(null);
  const paths = useMemo(() => (geojson?.features || []).map((f) => ({
    code: f.properties.code, name: f.properties.name,
    d: f.geometry.coordinates.map((poly) => poly.map((ring) => "M" + ring.map(([lo, la]) => px(lo, la).join(",")).join("L") + "Z").join("")).join(""),
  })), [geojson]);
  const cellSize = SX * 1.0;
  return (
    <div className="map-wrap">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} width="100%" style={{ background: "#08122a", borderRadius: 8 }}>
        {paths.map((p) => {
          const v = byCode?.[p.code];
          const fill = cells ? "#13224a" : v && v.value !== null ? colorOf(v.value) : "#1a2540";
          return <path key={p.code} d={p.d} fill={fill} stroke={selected === p.code ? "#fff" : "#0a1226"} strokeWidth={selected === p.code ? 1.6 : 0.5}
            fillRule="evenodd" style={{ cursor: "pointer" }} onClick={() => onSelect?.(p.code)}
            onMouseMove={(e) => { const r = e.currentTarget.ownerSVGElement.getBoundingClientRect(); setTip({ x: e.clientX - r.left + 12, y: e.clientY - r.top + 12, t: `${p.name}: ${v && v.value !== null ? v.value : "no 1° cell inside"}` }); }}
            onMouseLeave={() => setTip(null)} />;
        })}
        {cells && cells.map((c, i) => { const [x, y] = px(c.lon, c.lat); return <rect key={i} x={x - cellSize / 2} y={y - cellSize / 2} width={cellSize} height={cellSize} fill={cellColor(c.value)} opacity="0.92"
          onMouseMove={(e) => { const r = e.currentTarget.ownerSVGElement.getBoundingClientRect(); setTip({ x: e.clientX - r.left + 12, y: e.clientY - r.top + 12, t: `${c.lat}°N ${c.lon}°E: ${cellLabel ? cellLabel(c.value) : c.value}` }); }} onMouseLeave={() => setTip(null)} />; })}
        {cells && paths.map((p) => <path key={"o" + p.code} d={p.d} fill="none" stroke="#9fb3d9" strokeWidth="0.5" pointerEvents="none" />)}
      </svg>
      {tip && <div className="tip" style={{ left: tip.x, top: tip.y }}>{tip.t}</div>}
    </div>
  );
}

export function RiskLegend() {
  return <div className="legend">{Object.entries(RISK).map(([k, c]) => <span key={k}><i style={{ background: c }} />{k}</span>)}</div>;
}
