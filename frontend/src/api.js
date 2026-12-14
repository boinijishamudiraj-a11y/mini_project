// API contract between this frontend and the FastAPI backend (backend/app/main.py).
// Every function returns parsed JSON or throws an Error whose message is the server's explanation.
const BASE = import.meta.env.VITE_API_URL || "";

async function request(path, options) {
  let res;
  try {
    res = await fetch(`${BASE}${path}`, options);
  } catch {
    throw new Error("Cannot reach the API. Start the backend: uvicorn app.main:app --port 8000");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch { /* keep statusText */ }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json();
}

const qs = (o) =>
  Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");

export const api = {
  meta: () => request("/api/meta"),                                              // dates, states, models, split, ACRI definition
  overview: (state, date) => request(`/api/overview?${qs({ state, date })}`),    // cards for the dashboard
  map: (variable, date) => request(`/api/map?${qs({ variable, date })}`),        // per-state + per-cell values
  geojson: () => request("/api/geojson"),                                        // simplified state boundaries (lon/lat)
  timeseries: (variable, state) => request(`/api/timeseries?${qs({ variable, state })}`),
  predictions: (variable, state) => request(`/api/predictions?${qs({ variable, state })}`),
  forecast: (state) => request(`/api/forecast?${qs({ state })}`),                // 7 days after the last observation
  metrics: () => request("/api/metrics"),                                        // MAE / RMSE / R2 per model, per horizon
  acri: (state) => request(`/api/acri?${qs({ state })}`),
  ranking: (date, variable) => request(`/api/ranking?${qs({ date, variable })}`),
  alerts: (state, date) => request(`/api/alerts?${qs({ state, date })}`),
  hazards: () => request("/api/hazards"),
  simulate: (body) => request("/api/simulate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  reportUrl: (kind) => `${BASE}/api/reports/${kind}.csv`,
};
