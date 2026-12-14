import React, { useState } from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { Pill, fmt } from "../components/charts.jsx";
import { Err, Panel } from "../components/ui.jsx";

const sgn = (v) => (v > 0 ? "+" : "") + fmt(v, 1);
const NAMES = { rain: "Rainfall", tmax: "Max temperature", tmin: "Min temperature" };

export default function Simulation() {
  const { state, date } = useCtx();
  const [dt, setDt] = useState(2), [rp, setRp] = useState(-10), [win, setWin] = useState(1);
  const [res, setRes] = useState(null), [err, setErr] = useState(null), [busy, setBusy] = useState(false);
  const run = () => { setBusy(true); setErr(null);
    api.simulate({ state, date, temp_delta: dt, rain_pct: rp, window_days: win }).then(setRes).catch((e) => { setErr(e.message); setRes(null); }).finally(() => setBusy(false)); };
  const Slider = ({ label, value, set, min, max, step }) => (
    <div className="slider"><div className="row spread"><span>{label}</span><b>{value}</b></div><input type="range" min={min} max={max} step={step} value={value} onChange={(e) => set(+e.target.value)} /></div>);
  return (
    <div className="grid g2">
      <Panel title="Scenario">
        <Slider label="Temperature change (°C, applied to Tmax and Tmin)" value={dt} set={setDt} min={-5} max={5} step={0.5} />
        <Slider label="Rainfall change (%)" value={rp} set={setRp} min={-100} max={100} step={5} />
        <Slider label="Average over the last N days up to the selected date" value={win} set={setWin} min={1} max={30} step={1} />
        <button className="btn" onClick={run} disabled={busy}>{busy ? "Running…" : "Run simulation"}</button>
        <p className="note">The scenario is applied to the observed 2025 record for {state === "ALL" ? "all India" : state} and re-scored against the observed 2025 percentile distribution, so a +2 °C shift moves values up that distribution. It is a what-if tool, not a climate projection.</p>
      </Panel>
      <Panel title={res ? `Result · ${res.region} · ${res.date}` : "Result"}>
        <Err error={err} />
        {!res ? <p className="muted">Set a scenario and run it.</p> : <>
          <div className="row" style={{ fontSize: 18, marginBottom: 10 }}>ACRI <b>{fmt(res.baseline.acri, 1)}</b> → <b>{fmt(res.scenario_result.acri, 1)}</b>
            <span className={res.delta.acri > 0 ? "up" : res.delta.acri < 0 ? "down" : "flat"}>({sgn(res.delta.acri)})</span> <Pill cat={res.scenario_result.acri_category} /></div>
          <table><thead><tr><th>Measure</th><th>Baseline</th><th>Scenario</th><th>Change</th></tr></thead><tbody>
            {["rain", "tmax", "tmin"].map((k) => <tr key={k}><td>{NAMES[k]} ({k === "rain" ? "mm/day" : "°C"})</td><td>{fmt(res.baseline.values[k], 2)}</td><td>{fmt(res.scenario_result.values[k], 2)}</td><td>{sgn(res.delta.values[k])}</td></tr>)}
            {["rain", "tmax", "tmin"].map((k) => <tr key={"c" + k}><td>{NAMES[k]} risk component</td><td>{fmt(res.baseline.components[k])}</td><td>{fmt(res.scenario_result.components[k])}</td><td>{sgn(res.delta.components[k])}</td></tr>)}
            {["flood", "drought", "heat"].map((k) => <tr key={k}><td>{k[0].toUpperCase() + k.slice(1)} indicator</td><td>{fmt(res.baseline.hazards[k].index)}</td><td>{fmt(res.scenario_result.hazards[k].index)}</td><td>{sgn(res.delta.hazards[k])}</td></tr>)}
          </tbody></table></>}
      </Panel>
    </div>
  );
}
