# Notes: assumptions and things not done

## Not possible with what was supplied
- **No React app / `src/api.js` was attached**, so I built the frontend from scratch and defined the API contract myself (`frontend/src/api.js`).
- **No INSAT files** → ACRI uses 3 components (rainfall, Tmax, Tmin), each weight 1/3. The paper's LST and SST components are not in this build.
- **AQI, crop stress, flood/drought/heatwave probabilities and "prediction confidence" from your reference screenshot are not shown**: there is no data behind them and you asked for no invented values. Hazard cards show data-derived indicators (percentile-based) instead.
- **Boundaries are state level**, so there is no district selector. Seven states/UTs (Andaman & Nicobar, Chandigarh, Dadra & Nagar Haveli and Daman & Diu, Delhi, Goa, Lakshadweep, Puducherry) have no 1° cell centre inside them and have no state-level numbers.
- **LSTM was not trained** (no deep-learning library available in my environment).
- **XGBoost was not available in my environment** (no network). The shipped metrics use scikit-learn's HistGradientBoostingRegressor in its place and are labelled that way everywhere. `pipeline/build.py` switches to real XGBoost automatically when it is installed.
- **I could not run real FastAPI or `npm install`/Vite here.** I tested `app/main.py` by importing it against a stand-in for FastAPI and calling every route (all return correct JSON, bad input returns 422), and tested the React source by bundling it with esbuild and driving all eight pages in headless Chromium with no console errors. Please run the README commands once on your machine.

## Assumptions
- Analysis grid is the 1° temperature grid; rainfall cells need ≥50% of their 1° area covered to count.
- A cell belongs to a state if its centre is inside the (simplified, ~1 km) boundary; 24 cells fall in no state (coast/borders) and count only in the all-India figures.
- The boundary file's CRS is EPSG:7755 (metres); I reprojected it to lon/lat myself (checked: Telangana lands at 77.2–81.3°E, 15.9–19.9°N).
- ACRI: all components "higher = higher risk" (rainfall → flood side); ties get average rank; the percentile reference is all 2025 cell-days pooled, so states are comparable. Change `ACRI_DIRECTION` in `config.py` to alter this.
- "Next day" on the dashboard is the model's one-day-ahead prediction for the selected date + 1. For dates before 1 Oct it was made by a model that saw that period in training (in-sample), and the dashboard says so. Only 1 Oct onwards is held-out. The 7-day forecast (1–7 Jan 2026) comes from models refitted on all of 2025, rolled forward recursively.
- IMD thresholds used in indicators: rainy day ≥2.5 mm, heavy rain ≥64.5 mm, hot day Tmax ≥40 °C. The IMD heatwave departure-from-normal rule needs a climatology, which one year cannot give, so "hot days" are not "heatwaves".

## Results you should know about
- For Tmax and Tmin, **persistence (yesterday's value) beats both learned models** on the test months (R² 0.930 vs 0.907 for Tmax; 0.978 vs 0.958 for Tmin). For rainfall the models beat persistence on RMSE and R² (0.31 vs −0.28), but persistence has slightly lower MAE. With one year of data and a train/test split that puts Oct–Dec entirely in the test set, this is not surprising, but it means the temperature models add no skill over persistence here.
- Recursive forecast skill falls quickly with lead time; rainfall R² drops to about zero by day 4 (see `metrics_by_horizon.csv`).
