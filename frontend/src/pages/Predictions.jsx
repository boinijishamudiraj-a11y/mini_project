import React, { useState } from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { useApi } from "../components/hooks.js";
import { LineChart, fmt } from "../components/charts.jsx";
import { Err, Loading, Panel, Tabs } from "../components/ui.jsx";

const short = (m) => m.replace(" (XGBoost not installed)", "").replace("Persistence (yesterday's value)", "Persistence");

export default function Predictions() {
  const { state, meta } = useCtx();
  const [v, setV] = useState("rain");
  const p = useApi(() => api.predictions(v, state), [v, state]);
  const d = p.data;
  const testIdx = d ? d.dates.indexOf(d.test_start) : -1;
  const hmodels = d ? [...new Set(d.metrics_by_horizon.map((r) => r.model))] : [];
  const colors = ["#4f9bff", "#e6b422", "#8fa0c4"];
  return (
    <div className="grid">
      <Panel title={`Observed vs one-day-ahead prediction · ${d?.region || ""}`} right={<Tabs value={v} onChange={setV} options={[["rain", "Rainfall"], ["tmax", "Max temp"], ["tmin", "Min temp"]]} />}>
        <Err error={p.error} />
        {!d ? <Loading /> : <>
          <LineChart labels={d.dates.map((x) => x.slice(5))} unit={d.unit} marker={testIdx}
            series={[{ name: "Observed", values: d.observed, color: "#4f9bff" }, { name: `Predicted (${short(d.selected_model)})`, values: d.predicted_one_day_ahead, color: "#e6b422", dash: true }]} height={250} />
          <p className="note">Left of the dashed line the model was trained (in-sample); right of it ({d.test_start} onward) predictions are on unseen data.
            {d.selected_region_test_metrics && <> For {d.region} on the test period: MAE {fmt(d.selected_region_test_metrics.MAE, 2)}, RMSE {fmt(d.selected_region_test_metrics.RMSE, 2)}, R² {fmt(d.selected_region_test_metrics.R2, 2)} (area-mean series).</>}</p>
        </>}
      </Panel>
      {d && <div className="grid g2">
        <Panel title="Test-period accuracy, all cells pooled">
          <table><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th></tr></thead><tbody>
            {d.metrics_all_cells.map((r) => <tr key={r.model} style={{ fontWeight: r.model === d.selected_model ? 700 : 400 }}><td>{short(r.model)}</td><td>{fmt(r.MAE, 3)}</td><td>{fmt(r.RMSE, 3)}</td><td>{fmt(r.R2, 3)}</td></tr>)}
          </tbody></table>
          <p className="note">Units: {d.unit}. Bold = model used on the dashboard. Persistence and train-mean are reference baselines. Boosting backend: {meta.boosting_backend}.</p>
        </Panel>
        <Panel title="Skill by lead time (recursive forecast, RMSE)">
          <LineChart labels={[1, 2, 3, 4, 5, 6, 7].map((h) => `${h}d`)} unit={d.unit}
            series={hmodels.map((m, i) => ({ name: short(m), color: colors[i % 3], values: d.metrics_by_horizon.filter((r) => r.model === m).sort((a, b) => a.horizon - b.horizon).map((r) => r.RMSE) }))} height={200} />
        </Panel>
      </div>}
    </div>
  );
}
