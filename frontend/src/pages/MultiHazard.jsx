import React, { useMemo, useState } from "react";
import { api } from "../api.js";
import { useApi } from "../components/hooks.js";
import { BarChart, fmt } from "../components/charts.jsx";
import { Err, Loading, Panel, Tabs } from "../components/ui.jsx";

const COLS = [["mean_acri", "Mean ACRI"], ["mean_flood_index", "Flood idx"], ["mean_drought_index", "Drought idx"], ["mean_heat_index", "Heat idx"],
  ["hot_days_40", "Days ≥40 °C"], ["hot_days_45", "Days ≥45 °C"], ["heavy_rain_days", "Heavy-rain days"], ["longest_dry_spell_days", "Longest dry spell (d)"], ["annual_rain_mm", "Annual rain (mm)"]];

export default function MultiHazard() {
  const h = useApi(() => api.hazards(), []);
  const [metric, setMetric] = useState("mean_flood_index");
  const rows = useMemo(() => (h.data?.rows || []).filter((r) => r.cells > 0).sort((a, b) => b[metric] - a[metric]), [h.data, metric]);
  if (h.error) return <Err error={h.error} />;
  if (!h.data) return <Loading />;
  const top = rows.slice(0, 10);
  return (
    <div className="grid">
      <Panel title="Hazard indicators by state, 2025" right={<Tabs value={metric} onChange={setMetric} options={[["mean_flood_index", "Flood"], ["mean_drought_index", "Drought"], ["mean_heat_index", "Heat"], ["hot_days_40", "Hot days"]]} />}>
        <BarChart labels={top.map((r) => r.code)} values={top.map((r) => r[metric])} decimals={metric === "hot_days_40" ? 0 : 0} unit={COLS.find((c) => c[0] === metric)[1]} />
        <p className="note">Top 10 states by the selected measure.</p>
      </Panel>
      <Panel title="All states">
        <div className="scroll"><table><thead><tr><th>State</th><th>Cells</th>{COLS.map(([k, l]) => <th key={k} className="sortable" onClick={() => setMetric(k)}>{l}{metric === k ? " ▼" : ""}</th>)}</tr></thead>
          <tbody>{rows.map((r) => <tr key={r.code}><td>{r.name}</td><td>{r.cells}</td>{COLS.map(([k]) => <td key={k}>{fmt(r[k], k.includes("idx") || k.includes("index") || k === "mean_acri" ? 1 : 0)}</td>)}</tr>)}</tbody></table></div>
      </Panel>
      <Panel title="How the indicators are defined">
        <table><tbody>{Object.entries(h.data.definitions).map(([k, v]) => <tr key={k}><td style={{ verticalAlign: "top" }}>{k}</td><td style={{ whiteSpace: "normal", textAlign: "left" }}>{v}</td></tr>)}</tbody></table>
        <p className="note">These are indicators computed from one year of rainfall and temperature, not validated flood, drought or heatwave forecasts. Probabilities are not computed.</p>
      </Panel>
    </div>
  );
}
