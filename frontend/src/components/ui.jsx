import React from "react";

export const Err = ({ error }) => (error ? <div className="err">{error}</div> : null);
export const Loading = ({ what = "data" }) => <div className="loading">Loading {what}…</div>;

export function Tabs({ options, value, onChange }) {
  return (
    <div className="tabs">
      {options.map(([k, label]) => <button key={k} className={k === value ? "on" : ""} onClick={() => onChange(k)}>{label}</button>)}
    </div>
  );
}

export function Delta({ value, unit = "", goodWhenDown = false, neutral = false, label = "vs today" }) {
  if (value === null || value === undefined) return <span className="flat">no comparison available</span>;
  const cls = value === 0 || neutral ? "flat" : (value > 0) !== goodWhenDown ? "up" : "down";
  return <span className={cls}>{value > 0 ? "▲" : value < 0 ? "▼" : "•"} {Math.abs(value).toFixed(1)}{unit} {label}</span>;
}

export const Panel = ({ title, right, children, className = "" }) => (
  <section className={`panel ${className}`}>
    {(title || right) && <div className="row spread" style={{ marginBottom: 10 }}><h2 style={{ margin: 0 }}>{title}</h2>{right}</div>}
    {children}
  </section>
);
