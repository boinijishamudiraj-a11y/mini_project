import React from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { useApi } from "../components/hooks.js";
import { fmt } from "../components/charts.jsx";
import { Err, Loading, Panel } from "../components/ui.jsx";

const short = (m) => m.replace(" (XGBoost not installed)", "");

export default function Reports() {
  const { meta, state, date } = useCtx();
  const m = useApi(() => api.metrics(), []);
  const ov = useApi(() => api.overview(state, date), [state, date]);
  return (
    <div className="grid">
      <Panel title="Report" right={<div className="row no-print">
        <a className="btn ghost" href={api.reportUrl("states")}>Download state summary (CSV)</a>
        <a className="btn ghost" href={api.reportUrl("metrics")}>Download model metrics (CSV)</a>
        <button className="btn" onClick={() => window.print()}>Print / save as PDF</button></div>}>
        <Err error={m.error || ov.error} />
        {ov.data && <table><tbody>
          <tr><td>Region / date</td><td>{ov.data.region} · {ov.data.date}</td></tr>
          <tr><td>Observed rainfall / Tmax / Tmin</td><td>{fmt(ov.data.observed.rain)} mm · {fmt(ov.data.observed.tmax)} °C · {fmt(ov.data.observed.tmin)} °C</td></tr>
          <tr><td>ACRI</td><td>{fmt(ov.data.acri.value, 1)} ({ov.data.acri.category})</td></tr>
          <tr><td>Flood / drought / heat indicator</td><td>{["flood", "drought", "heat"].map((k) => `${ov.data.hazards[k].category} (${fmt(ov.data.hazards[k].index, 0)})`).join(" · ")}</td></tr>
          <tr><td>Data</td><td>{meta.data_note}</td></tr>
        </tbody></table>}
      </Panel>
      <Panel title={m.data ? `Model accuracy on unseen data (${m.data.test_period[0]} to ${m.data.test_period[1]})` : "Model accuracy"}>
        {!m.data ? <Loading /> : <div className="scroll"><table><thead><tr><th>Variable</th><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th></tr></thead>
          <tbody>{m.data.by_model.map((r, i) => <tr key={i}><td>{r.variable}</td><td>{short(r.model)}</td><td>{fmt(r.MAE, 3)}</td><td>{fmt(r.RMSE, 3)}</td><td>{fmt(r.R2, 3)}</td></tr>)}</tbody></table></div>}
        {m.data && <p className="note">Training: {m.data.split.train_origin_first} to {m.data.split.train_target_last} ({m.data.split.train_rows.toLocaleString()} cell-days). Test: {m.data.split.test_rows.toLocaleString()} cell-days. Rainfall in mm/day, temperatures in °C.</p>}
      </Panel>
    </div>
  );
}
