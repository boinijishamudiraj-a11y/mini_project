"""End-to-end build:  python -m pipeline.build
raw IMD grids -> clean/align -> features -> RF + boosting -> metrics -> ACRI/hazards -> artifacts/"""
import json, time
import numpy as np
import pandas as pd
import config as C
from pipeline import data, geo, core


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    C.ART.mkdir(exist_ok=True)
    dates, cells, R, X, N, report = data.build_cube()
    T, nC = R.shape
    lat, lon = cells.lat.values, cells.lon.values
    log(f"cube: {T} days x {nC} cells")

    # ---- boundaries and cell -> state
    states = geo.load_states(C.STATES_ZIP)
    (C.ART / "states.geojson").write_text(json.dumps(geo.to_geojson(states), separators=(",", ":")))
    sidx = geo.assign_points(states, lon, lat)
    report["cells_without_state"] = int((sidx < 0).sum())
    log("cells per state assigned; outside any state:", report["cells_without_state"])

    # ---- models
    H = {"rain": R, "tmax": X, "tmin": N}
    W = core.neighbour_matrix(lat, lon)
    model_makers, boost_name = core.make_models()
    t_first = C.WARMUP_DAYS - 1                       # first origin with a full 30-day window
    t_tr_end = C.TRAIN_END_DOY - 2                    # last train origin: its target is 30 Sep
    t_te_lo, t_te_hi = C.TRAIN_END_DOY - 1, T - 2     # test origins: targets 1 Oct .. 31 Dec
    Xtr, Ytr, _ = core.build_dataset(H, W, lat, lon, t_first, t_tr_end)
    Xte, Yte, Tte = core.build_dataset(H, W, lat, lon, t_te_lo, t_te_hi)
    log("train rows", len(Xtr), "test rows", len(Xte), "features", Xtr.shape[1])

    fitted, rows = {}, []
    for mname, mk in model_makers.items():
        fitted[mname] = {}
        for v in C.VARS:
            t0 = time.time(); m = mk().fit(Xtr, Ytr[v]); fitted[mname][v] = m
            p = m.predict(Xte); p = np.maximum(p, 0) if v == "rain" else p
            rows.append({"model": mname, "variable": v, **core.metrics(Yte[v], p), "n_test": int(len(p))})
            log(mname, v, {k: round(rows[-1][k], 3) for k in ("MAE", "RMSE", "R2")}, f"{time.time()-t0:.0f}s")
    # baselines
    pers_idx = [(t) for t in range(t_te_lo, t_te_hi + 1)]
    for v in C.VARS:
        prs = np.concatenate([H[v][t] for t in pers_idx])
        rows.append({"model": "Persistence (yesterday's value)", "variable": v, **core.metrics(Yte[v], prs), "n_test": len(prs)})
        mu = np.full_like(Yte[v], Ytr[v].mean())
        rows.append({"model": "Train-period mean", "variable": v, **core.metrics(Yte[v], mu), "n_test": len(mu)})
    mdf = pd.DataFrame(rows)
    mdf.to_csv(C.ART / "metrics.csv", index=False)

    # best learned model per variable (lowest test RMSE)
    learned = mdf[mdf.model.isin(model_makers)]
    best = {v: learned[learned.variable == v].sort_values("RMSE").iloc[0].model for v in C.VARS}
    log("selected:", best)

    # ---- multi-step (recursive) skill on the test period, per horizon
    hz_rows = []
    sel = {v: fitted[best[v]][v] for v in C.VARS}
    for mname in model_makers:
        mods = fitted[mname]
        acc = {(v, h): ([], []) for v in C.VARS for h in range(1, C.HORIZONS + 1)}
        for t0 in range(t_te_lo, T - 1):
            steps = min(C.HORIZONS, T - 1 - t0)
            fc = core.recursive_forecast(mods, H, t0, W, lat, lon, steps)
            for v in C.VARS:
                for h in range(1, steps + 1):
                    acc[(v, h)][0].append(H[v][t0 + h]); acc[(v, h)][1].append(fc[v][h - 1])
        for (v, h), (y, p) in acc.items():
            hz_rows.append({"model": mname, "variable": v, "horizon": h, **core.metrics(np.concatenate(y), np.concatenate(p))})
        log("horizon skill done for", mname)
    for v in C.VARS:
        for h in range(1, C.HORIZONS + 1):
            y = np.concatenate([H[v][t0 + h] for t0 in range(t_te_lo, T - h)])
            p = np.concatenate([H[v][t0] for t0 in range(t_te_lo, T - h)])
            hz_rows.append({"model": "Persistence (yesterday's value)", "variable": v, "horizon": h, **core.metrics(y, p)})
    pd.DataFrame(hz_rows).to_csv(C.ART / "metrics_by_horizon.csv", index=False)

    # ---- one-step predictions for every date (selected model, trained on the train period only)
    P1 = {v: np.full((T, nC), np.nan) for v in C.VARS}
    for t in range(t_first, T - 1):
        Xf = core.features_at(H, t, W, lat, lon, t + 2)
        for v in C.VARS:
            p = sel[v].predict(Xf); P1[v][t + 1] = np.maximum(p, 0) if v == "rain" else p

    # ---- operational forecast: refit selected models on ALL data, roll 7 days past 31 Dec
    Xall, Yall, _ = core.build_dataset(H, W, lat, lon, t_first, T - 2)
    final = {v: model_makers[best[v]]().fit(Xall, Yall[v]) for v in C.VARS}
    FC = core.recursive_forecast(final, H, T - 1, W, lat, lon, C.HORIZONS)
    log("forecast made")

    # ---- reference distributions, ACRI, hazards (observed, predicted one-step, forecast)
    refs = core.build_refs(R, X, N)
    idx_obs = core.indices(refs, R, X, N)
    Pf = {v: np.where(np.isnan(P1[v]), H[v], P1[v]) for v in C.VARS}  # only used where predictions exist
    idx_pred = core.indices(refs, Pf["rain"], Pf["tmax"], Pf["tmin"])
    ext = {v: np.vstack([H[v], FC[v]]) for v in C.VARS}               # observed + forecast for hazard memory
    idx_fc_all = core.indices(refs, ext["rain"], ext["tmax"], ext["tmin"])
    idx_fc = {k: (v[T:] if not isinstance(v, dict) else {kk: vv[T:] for kk, vv in v.items()}) for k, v in idx_fc_all.items()}

    # ---- save
    out = {"R": R, "X": X, "N": N, "sidx": sidx, "lat": lat, "lon": lon}
    for v in C.VARS:
        out[f"P1_{v}"] = P1[v]; out[f"FC_{v}"] = FC[v]
    for k in ("acri", "flood", "drought", "heat"):
        out[f"obs_{k}"] = idx_obs[k]; out[f"pred_{k}"] = idx_pred[k]; out[f"fc_{k}"] = idx_fc[k]
    for v in C.ACRI_COMPONENTS:
        out[f"obs_comp_{v}"] = idx_obs["comp"][v]; out[f"fc_comp_{v}"] = idx_fc["comp"][v]
    for k, r in refs.items():
        s = r.state(); out[f"ref_{k}_x"] = s["x"]; out[f"ref_{k}_p"] = s["p"]
    np.savez_compressed(C.ART / "cube.npz", **{k: np.asarray(v, dtype=np.float32 if np.asarray(v).dtype.kind == "f" else None) for k, v in out.items()})

    meta = {"year": C.YEAR, "dates": [d.strftime("%Y-%m-%d") for d in dates],
            "forecast_dates": [(dates[-1] + pd.Timedelta(days=h)).strftime("%Y-%m-%d") for h in range(1, C.HORIZONS + 1)],
            "n_cells": int(nC), "grid": "1.0 deg (rainfall aggregated from 0.25 deg)",
            "states": [{"code": s["code"], "name": s["name"], "cells": int((sidx == i).sum())} for i, s in enumerate(states)],
            "split": {"train_origin_first": dates[t_first].strftime("%Y-%m-%d"), "train_target_last": dates[C.TRAIN_END_DOY - 1].strftime("%Y-%m-%d"),
                      "test_target_first": dates[C.TRAIN_END_DOY].strftime("%Y-%m-%d"), "test_target_last": dates[-1].strftime("%Y-%m-%d"),
                      "train_rows": int(len(Xtr)), "test_rows": int(len(Xte)), "n_features": int(Xtr.shape[1]), "features": core.feature_names()},
            "models": list(model_makers), "boosting_backend": boost_name, "selected_model": best,
            "acri": {"components": C.ACRI_COMPONENTS, "weights": C.ACRI_WEIGHTS, "direction": C.ACRI_DIRECTION,
                     "bins": [{"lo": a, "hi": b, "name": n} for a, b, n in C.ACRI_BINS]},
            "cleaning": report}
    (C.ART / "meta.json").write_text(json.dumps(meta, indent=1))
    (C.ART / "metrics.json").write_text(json.dumps({"test_period": [meta["split"]["test_target_first"], meta["split"]["test_target_last"]],
        "boosting_backend": boost_name, "selected_model": best, "by_model": rows,
        "by_horizon": json.loads(pd.DataFrame(hz_rows).to_json(orient="records"))}, indent=1))
    log("artifacts written to", C.ART)


if __name__ == "__main__":
    main()
