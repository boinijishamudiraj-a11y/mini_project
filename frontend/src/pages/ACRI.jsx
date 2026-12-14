import React from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { useApi } from "../components/hooks.js";
import { BarChart, LineChart, Pill, RISK, RiskLegend, fmt, riskColor } from "../components/charts.jsx";
import { Err, Loading, Panel } from "../components/ui.jsx";

const NAMES = { rain: "Rainfall", tmax: "Max temperature", tmin: "Min temperature" };

export default function ACRI() {
  const { state, date } = useCtx();
  const a = useApi(() => api.acri(state), [state]);
  const rk = useApi(() => api.ranking(date, "acri"), [date]);
  const d = a.data;
  if (a.error) return <Err error={a.error} />;
  if (!d) return <Loading what="ACRI" />;
  const def = d.definition;
  const cats = Object.keys(RISK);
  return (
    <div className="grid">
      <Panel title="Adaptive Climate Risk Index">
        <p style={{ margin: 0, lineHeight: 1.6 }}>
          For each variable, every observation is converted to a percentile, P = 100 × (rank − 1) / (N − 1), over all cell-days of 2025.
          Components are averaged with equal weights ({def.components.map((c) => `${NAMES[c]} ${fmt(def.weights[c], 3)}`).join(", ")}) to give a 0–100 score.
          Higher rainfall and higher temperature count as higher risk. No INSAT land- or sea-surface temperature was supplied, so only these three components are used.
        </p>
        <div className="legend">{def.bins.map((b) => <span key={b.name}><i style={{ background: RISK[b.name] }} />{b.name} ({b.lo === 0 ? "0" : ">" + b.lo}–{b.hi})</span>)}</div>
      </Panel>
      <Panel title={`Daily ACRI and components · ${d.region}`}>
        <LineChart labels={d.dates.map((x) => x.slice(5))} height={240}
          series={[{ name: "ACRI", values: d.acri, color: "#ffffff" }, { name: "Rainfall component", values: d.components.rain, color: "#4f9bff", dash: true },
            { name: "Tmax component", values: d.components.tmax, color: "#f0883e", dash: true }, { name: "Tmin component", values: d.components.tmin, color: "#a3c93a", dash: true }]} />
        <p className="note">Peak {fmt(d.peak.value, 1)} on {d.peak.date}; lowest {fmt(d.trough.value, 1)} on {d.trough.date}.</p>
      </Panel>
      <div className="grid g2">
        <Panel title="Days per ACRI category">
          <BarChart labels={cats} values={cats.map((c) => d.days_per_category[c] || 0)} colors={cats.map((c) => RISK[c])} decimals={0} unit="days" />
        </Panel>
        <Panel title={`State ranking on ${date}`}>
          {rk.data ? <div className="scroll" style={{ maxHeight: 250, overflowY: "auto" }}><table><thead><tr><th>State</th><th>ACRI</th><th>Level</th></tr></thead>
            <tbody>{rk.data.rows.map((r) => <tr key={r.code}><td>{r.name}</td><td>{fmt(r.value, 1)}</td><td><Pill cat={r.category} /></td></tr>)}</tbody></table></div> : <Loading />}
        </Panel>
      </div>
      <Panel title="Monthly mean ACRI by state">
        <div className="scroll"><table><thead><tr><th>State</th>{d.matrix.months.map((m) => <th key={m}>{m.slice(5)}</th>)}</tr></thead>
          <tbody>{d.matrix.rows.map((r) => <tr key={r.code}><td>{r.name}</td>{r.values.map((v, i) => <td key={i} style={{ background: riskColor(v, 0.4), textAlign: "center" }}>{fmt(v, 0)}</td>)}</tr>)}</tbody></table></div>
        <RiskLegend />
      </Panel>
    </div>
  );
}
