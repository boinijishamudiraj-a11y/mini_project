import React, { useState } from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { useApi } from "../components/hooks.js";
import { BarChart, LineChart, fmt } from "../components/charts.jsx";
import { Err, Loading, Panel, Tabs } from "../components/ui.jsx";

export default function Trends() {
  const { state } = useCtx();
  const [v, setV] = useState("rain");
  const ts = useApi(() => api.timeseries(v, state), [v, state]);
  const t = ts.data;
  return (
    <div className="grid">
      <Panel title={`Trends · ${t?.region || ""}`} right={<Tabs value={v} onChange={setV} options={[["rain", "Rainfall"], ["tmax", "Max temp"], ["tmin", "Min temp"], ["acri", "ACRI"]]} />}>
        <Err error={ts.error} />
        {!t ? <Loading /> : <LineChart labels={t.dates.map((d) => d.slice(5))} unit={t.unit} series={[{ name: `Daily ${t.label} (area mean)`, values: t.observed, color: "#4f9bff" }]} height={240} />}
      </Panel>
      {t && <div className="grid g2">
        <Panel title={`Monthly ${t.monthly.aggregation}`}>
          <BarChart labels={t.monthly.months.map((m) => m.slice(5))} values={t.monthly.values} unit={t.unit} decimals={v === "rain" ? 0 : 1} />
        </Panel>
        <Panel title="Summary of the 2025 record">
          <table><tbody>
            <tr><td>Mean daily value</td><td>{fmt(t.stats.mean)} {t.unit}</td></tr>
            <tr><td>Maximum</td><td>{fmt(t.stats.max)} {t.unit} on {t.stats.max_date}</td></tr>
            <tr><td>Minimum</td><td>{fmt(t.stats.min)} {t.unit} on {t.stats.min_date}</td></tr>
          </tbody></table>
          <p className="note">Only one year of data was supplied, so these are 2025 values, not long-term climate trends.</p>
        </Panel>
      </div>}
    </div>
  );
}
