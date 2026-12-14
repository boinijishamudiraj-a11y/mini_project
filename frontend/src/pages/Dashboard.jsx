import React, { useMemo, useState } from "react";
import { api } from "../api.js";
import { useCtx } from "../App.jsx";
import { useApi } from "../components/hooks.js";
import { BarChart, LineChart, MapView, Pill, RISK, RiskLegend, fmt, riskColor } from "../components/charts.jsx";
import { Delta, Err, Loading, Panel, Tabs } from "../components/ui.jsx";

const Kpi = ({ title, value, unit, sub, children }) => (
  <div className="panel kpi"><div className="t">{title}</div><div className="v">{value}<small>{unit}</small></div><div className="s">{sub}</div>{children}</div>
);

export default function Dashboard() {
  const { state, setState, date, setPage } = useCtx();
  const ov = useApi(() => api.overview(state, date), [state, date]);
  const map = useApi(() => api.map("acri", date), [date]);
  const geo = useApi(() => api.geojson(), []);
  const fc = useApi(() => api.forecast(state), [state]);
  const ts = useApi(() => api.timeseries("rain", state), [state]);
  const al = useApi(() => api.alerts(state, date), [state, date]);
  const rk = useApi(() => api.ranking(date, "acri"), [date]);
  const [tab, setTab] = useState("rain");
  const byCode = useMemo(() => Object.fromEntries((map.data?.states || []).map((s) => [s.code, s])), [map.data]);

  if (ov.error) return <Err error={ov.error} />;
  if (!ov.data) return <Loading what="overview" />;
  const o = ov.data, nd = o.next_day;
  const hz = o.hazards;
  const f = fc.data;
  const fcLabels = f ? f.dates.map((d) => d.slice(5)) : [];
  const ranking = rk.data?.rows || [];
  const top = ranking.slice(0, 4);
  const sel = ranking.find((r) => r.code === state);
  const cmp = sel && !top.find((t) => t.code === sel.code) ? [...top, sel] : top;

  return (
    <div className="grid">
      <div className="grid g6">
        <Kpi title={`Rainfall · ${nd.date}`} value={fmt(nd.values?.rain)} unit="mm/day" sub={<Delta value={nd.change_vs_today?.rain} unit=" mm" neutral />}>
          <div className="s">Observed {o.date}: {fmt(o.observed.rain)} mm</div></Kpi>
        <Kpi title={`Max temperature · ${nd.date}`} value={fmt(nd.values?.tmax)} unit="°C" sub={<Delta value={nd.change_vs_today?.tmax} unit=" °C" neutral />}>
          <div className="s">Min {fmt(nd.values?.tmin)} °C · observed max {fmt(o.observed.tmax)} °C</div></Kpi>
        <Kpi title={`ACRI · ${o.date}`} value={fmt(o.acri.value, 0)} unit="/100" sub={<Pill cat={o.acri.category} />}>
          <div className="s">Next day (model): {nd.acri === null ? "–" : `${fmt(nd.acri, 0)} ${nd.acri_category}`}</div></Kpi>
        {[["flood", "Flood indicator"], ["drought", "Drought indicator"], ["heat", "Heat indicator"]].map(([k, label]) => (
          <Kpi key={k} title={label} value={<span style={{ color: RISK[hz[k].category] }}>{hz[k].category}</span>} unit="" sub={`index ${fmt(hz[k].index, 0)} / 100`} />
        ))}
      </div>
      <p className="note" style={{ margin: 0 }}>Next-day values are one-day-ahead model predictions ({nd.kind}). Region: {o.region} ({o.cells} grid cells).</p>

      <div className="grid g2">
        <Panel title="Climate risk map (ACRI)" right={<button className="btn ghost" onClick={() => setPage("map")}>Open map</button>}>
          {geo.data && map.data ? <MapView geojson={geo.data} byCode={byCode} colorOf={riskColor} selected={state === "ALL" ? null : state}
            onSelect={(c) => (byCode[c]?.cells ? setState(c) : null)} /> : <Loading what="map" />}
          <RiskLegend />
          <p className="note">States are coloured by the mean ACRI of the 1° cells whose centre lies inside them; grey = no cell centre inside.</p>
        </Panel>
        <div className="grid" style={{ alignContent: "start" }}>
          <Panel title={`7-day forecast from ${f?.origin || "…"}`} right={<Tabs value={tab} onChange={setTab} options={[["rain", "Rainfall"], ["temp", "Temperature"], ["acri", "ACRI"]]} />}>
            {fc.error ? <Err error={fc.error} /> : !f ? <Loading what="forecast" /> : tab === "rain" ? <BarChart labels={fcLabels} values={f.values.rain} unit="mm/day" />
              : tab === "acri" ? <BarChart labels={fcLabels} values={f.acri} colors={f.acri.map(riskColor)} decimals={0} />
              : <LineChart labels={fcLabels} unit="°C" series={[{ name: "Tmax", values: f.values.tmax, color: "#f0883e" }, { name: "Tmin", values: f.values.tmin, color: "#4f9bff" }]} />}
            <p className="note">Recursive model forecast beyond the last observation; accuracy falls with lead time (Predictions page).</p>
          </Panel>
          <MiniSim />
        </div>
      </div>

      <div className="grid g3">
        <Panel title="Monthly rainfall">
          {ts.data ? <LineChart labels={ts.data.monthly.months.map((m) => m.slice(5))} unit="mm" series={[{ name: "Monthly total of area-mean daily rainfall", values: ts.data.monthly.values, color: "#4f9bff" }]} /> : <Loading />}
        </Panel>
        <Panel title="Alerts from the data" right={<span className="muted">{al.data ? `${al.data.total} flagged` : ""}</span>}>
          {al.data?.alerts.length ? al.data.alerts.map((a, i) => (
            <div className="alert" key={i}><i className="dot" style={{ background: RISK[a.level] }} /><div><b>{a.title}</b><span>{a.detail}</span></div></div>
          )) : <p className="muted">No hazard indicator is High or Very High on {date}.</p>}
        </Panel>
        <Panel title="State comparison (ACRI)">
          {cmp.length ? <BarChart labels={cmp.map((r) => r.code)} values={cmp.map((r) => r.value)} highlight={state} decimals={0} unit="ACRI" /> : <Loading />}
          <p className="note">Highest-ACRI states on {date}{sel ? ", plus your selection" : ""}.</p>
        </Panel>
      </div>
    </div>
  );
}

function MiniSim() {
  const { state, date, setPage } = useCtx();
  const [dt, setDt] = useState(2), [rp, setRp] = useState(-10);
  const [res, setRes] = useState(null), [err, setErr] = useState(null), [busy, setBusy] = useState(false);
  const run = () => { setBusy(true); setErr(null); api.simulate({ state, date, temp_delta: +dt, rain_pct: +rp }).then(setRes).catch((e) => setErr(e.message)).finally(() => setBusy(false)); };
  return (
    <Panel title="What-if simulation" right={<button className="btn ghost" onClick={() => setPage("simulation")}>Full tool</button>}>
      <div className="row">
        <label className="field">Temperature change (°C)<select value={dt} onChange={(e) => setDt(e.target.value)}>{[-2, -1, 0, 1, 2, 3, 4].map((v) => <option key={v}>{v}</option>)}</select></label>
        <label className="field">Rainfall change (%)<select value={rp} onChange={(e) => setRp(e.target.value)}>{[-30, -20, -10, 0, 10, 20, 30].map((v) => <option key={v}>{v}</option>)}</select></label>
        <button className="btn" onClick={run} disabled={busy} style={{ alignSelf: "flex-end" }}>Simulate</button>
      </div>
      <Err error={err} />
      {res && <p style={{ marginBottom: 0 }}>ACRI on {res.date}: <b>{fmt(res.baseline.acri, 1)}</b> → <b>{fmt(res.scenario_result.acri, 1)}</b>{" "}
        (<span className={res.delta.acri > 0 ? "up" : "down"}>{res.delta.acri > 0 ? "+" : ""}{fmt(res.delta.acri, 1)}</span>) · {res.scenario_result.acri_category}</p>}
    </Panel>
  );
}
