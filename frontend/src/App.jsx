import React, { createContext, useContext, useState } from "react";
import { api } from "./api.js";
import { useApi } from "./components/hooks.js";
import { Err, Loading } from "./components/ui.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import ClimateMap from "./pages/ClimateMap.jsx";
import Trends from "./pages/Trends.jsx";
import Predictions from "./pages/Predictions.jsx";
import ACRI from "./pages/ACRI.jsx";
import Simulation from "./pages/Simulation.jsx";
import MultiHazard from "./pages/MultiHazard.jsx";
import Reports from "./pages/Reports.jsx";

export const Ctx = createContext(null);
export const useCtx = () => useContext(Ctx);

const PAGES = [
  ["dashboard", "Dashboard", Dashboard], ["map", "Climate Map", ClimateMap], ["trends", "Trends", Trends],
  ["predictions", "Predictions", Predictions], ["acri", "ACRI", ACRI], ["simulation", "Simulation", Simulation],
  ["hazards", "Multi-Hazard", MultiHazard], ["reports", "Reports", Reports],
];

export default function App() {
  const { data: meta, error } = useApi(() => api.meta(), []);
  const [page, setPage] = useState("dashboard");
  const [state, setState] = useState("ALL");
  const [date, setDate] = useState(null);
  if (error) return <div style={{ padding: 24 }}><Err error={error} /></div>;
  if (!meta) return <Loading what="metadata" />;
  const d = date || meta.last_date;
  const Page = PAGES.find((p) => p[0] === page)[2];
  const sel = meta.selected_model;
  return (
    <Ctx.Provider value={{ meta, state, setState, date: d, setDate, setPage }}>
      <div className="app">
        <header className="top">
          <div className="brand"><h1>Climate Digital Twin of India</h1><p>IMD gridded data · {meta.year} · machine-learning forecasts and ACRI</p></div>
          <div className="filters">
            <label className="field">Region<select disabled><option>India</option></select></label>
            <label className="field">State
              <select value={state} onChange={(e) => setState(e.target.value)}>
                <option value="ALL">All India</option>
                {meta.states.filter((s) => s.cells > 0).map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
              </select>
            </label>
            <label className="field">Date
              <input type="date" min={meta.first_date} max={meta.last_date} value={d} onChange={(e) => e.target.value && setDate(e.target.value)} />
            </label>
          </div>
        </header>
        <nav className="side">
          {PAGES.map(([k, label]) => <button key={k} className={k === page ? "on" : ""} onClick={() => setPage(k)}>{label}</button>)}
          <div className="status">
            <b>Models</b><br /><span className="ok">Trained</span><br />
            Rainfall: {sel.rain.split(" (")[0]}<br />Tmax: {sel.tmax.split(" (")[0]}<br />Tmin: {sel.tmin.split(" (")[0]}<br />
            <br />Test period<br /><b>{meta.split.test_target_first} → {meta.split.test_target_last}</b>
          </div>
        </nav>
        <main><Page /></main>
      </div>
    </Ctx.Provider>
  );
}
