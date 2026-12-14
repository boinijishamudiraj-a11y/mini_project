import React, { useMemo, useState } from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { useApi } from "../components/hooks.js";
import { MapView, Pill, RiskLegend, fmt, rampColor, riskColor } from "../components/charts.jsx";
import { Err, Loading, Panel } from "../components/ui.jsx";

const VARS = [["acri", "ACRI"], ["rain", "Rainfall (mm/day)"], ["tmax", "Max temperature (°C)"], ["tmin", "Min temperature (°C)"],
  ["flood", "Flood indicator"], ["drought", "Drought indicator"], ["heat", "Heat indicator"]];

export default function ClimateMap() {
  const { date, state, setState } = useCtx();
  const [v, setV] = useState("acri"), [layer, setLayer] = useState("states");
  const map = useApi(() => api.map(v, date), [v, date]);
  const geo = useApi(() => api.geojson(), []);
  const m = map.data;
  const index = ["acri", "flood", "drought", "heat"].includes(v);
  const ramp = v === "rain" ? "rain" : "heat";
  const colorOf = useMemo(() => {
    if (index) return riskColor;
    const lo = m?.min ?? 0, hi = m?.max ?? 1;
    return (x) => rampColor(ramp, (x - lo) / (hi - lo || 1));
  }, [m, index, ramp]);
  const byCode = useMemo(() => Object.fromEntries((m?.states || []).map((s) => [s.code, s])), [m]);
  const rows = [...(m?.states || [])].filter((s) => s.value !== null).sort((a, b) => b.value - a.value);
  return (
    <div className="grid g2">
      <Panel title={`Climate map · ${date}`} right={
        <div className="row">
          <select value={v} onChange={(e) => setV(e.target.value)} className="field" style={{ background: "#0c172d", border: "1px solid #1b2c4f", borderRadius: 6, padding: 7 }}>{VARS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
          <select value={layer} onChange={(e) => setLayer(e.target.value)} style={{ background: "#0c172d", border: "1px solid #1b2c4f", borderRadius: 6, padding: 7 }}>
            <option value="states">State averages</option><option value="cells">1° grid cells</option></select>
        </div>}>
        <Err error={map.error || geo.error} />
        {geo.data && m ? <MapView geojson={geo.data} byCode={byCode} colorOf={colorOf} selected={state === "ALL" ? null : state}
          onSelect={(c) => byCode[c]?.cells && setState(c)} cells={layer === "cells" ? m.cells : null} cellColor={colorOf}
          cellLabel={(x) => `${x} ${m.unit}`} /> : <Loading what="map" />}
        {index ? <RiskLegend /> : m && <div className="row" style={{ marginTop: 8 }}><span className="muted">{fmt(m.min)}</span>
          <div className="ramp" style={{ background: `linear-gradient(90deg, ${rampColor(ramp, 0)}, ${rampColor(ramp, 0.5)}, ${rampColor(ramp, 1)})` }} /><span className="muted">{fmt(m.max)} {m.unit}</span></div>}
        <p className="note">Observed IMD data on the 1° analysis grid (rainfall block-averaged from 0.25°). Click a state to select it.</p>
      </Panel>
      <Panel title={`States ranked · ${m?.label || ""}`}>
        <div className="scroll" style={{ maxHeight: 560, overflowY: "auto" }}>
          <table><thead><tr><th>State</th><th>Value</th><th>Cells</th>{index && <th>Level</th>}</tr></thead>
            <tbody>{rows.map((r) => <tr key={r.code} onClick={() => setState(r.code)} style={{ cursor: "pointer", background: r.code === state ? "#16264a" : undefined }}>
              <td>{r.name}</td><td>{fmt(r.value)}</td><td>{r.cells}</td>{index && <td><Pill cat={r.category} /></td>}</tr>)}</tbody></table>
        </div>
        <p className="note">States with no 1° cell centre inside them (e.g. very small states and islands) are not listed.</p>
      </Panel>
    </div>
  );
}
