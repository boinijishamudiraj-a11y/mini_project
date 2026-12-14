<<<<<<< HEAD
# AI-Powered Climate Digital Twin of India

IMD 2025 gridded data (rainfall 0.25°, Tmax/Tmin 1°) → cleaning and alignment → Random Forest + gradient boosting
forecasts → ACRI → FastAPI backend → React dashboard.

```
backend/   FastAPI + the data/ML pipeline      frontend/   React (Vite) dashboard
```

## Run it (Python 3.10+, Node 18+)

The trained results are already in `backend/artifacts/`, so you can start the API and the website straight away.

```bash
# 1) backend
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m tests.smoke_test                               # optional: sanity checks
uvicorn app.main:app --port 8000                         # API docs at http://localhost:8000/docs

# 2) frontend (second terminal)
cd frontend
npm install
npm run dev                                              # open http://localhost:5173
```

`npm run dev` proxies `/api` to `localhost:8000`. For a different API address set `VITE_API_URL=http://host:port`.

### Re-train from the raw files (about 3 minutes on one CPU)

```bash
cd backend
python -m pipeline.build
```

This re-reads `backend/data/raw/`, rebuilds everything in `backend/artifacts/`
(`metrics.csv`, `metrics.json`, `metrics_by_horizon.csv`, `meta.json`, `cube.npz`, `states.geojson`) and uses
**XGBoost automatically if it is installed** (it is in `requirements.txt`). The numbers shipped here were produced
without XGBoost (see NOTES.md), so re-training on your machine will replace the "HistGradientBoosting" rows with real XGBoost rows.

## What is computed

| Step | Detail |
|---|---|
| Cleaning | IMD fill values (−999 rain, 99.9 temp) → missing; range checks; gaps inside the land mask filled by linear interpolation in time (23 Tmax and 31 Tmin values) |
| Spatial alignment | Rainfall is area-weighted block-averaged from 0.25° onto the 1° temperature grid → 306 common cells |
| Features (38) | current value, lags 1/2/3/7, rolling means 3/7/30, 3×3 neighbour means, 7/30-day rain sums, days since rain, diurnal range, day-of-year sin/cos, lat, lon |
| Target | next-day rainfall, Tmax, Tmin per cell |
| Split | time-ordered: targets 31 Jan–30 Sep train (74,358 cell-days), 1 Oct–31 Dec test (28,152 cell-days) |
| Models | Random Forest; XGBoost (or HistGradientBoosting if XGBoost is absent); baselines: persistence and train-mean |
| ACRI | percentile P = 100(rank−1)/(N−1) over all cell-days, equal weights over rain/Tmax/Tmin, 0–100, bins 0–20 Very Low … >80–100 Very High |

## API (contract mirrored in `frontend/src/api.js`)

`GET /api/meta · /overview · /map · /geojson · /timeseries · /predictions · /forecast · /metrics · /acri · /ranking · /alerts · /hazards · /reports/{states|metrics}.csv`
and `POST /api/simulate` (`{state, date, temp_delta, rain_pct, window_days}`). Bad input returns HTTP 422 with an explanation.

See **NOTES.md** for assumptions and what could not be done.
=======
# mini_project
>>>>>>> a9811f4837e872f613a266522006cd2cb23b58d0
