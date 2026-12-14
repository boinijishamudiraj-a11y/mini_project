"""All API logic as plain functions returning JSON-ready dicts. main.py only wires them to HTTP routes."""
import csv, io, json
from functools import lru_cache
import numpy as np
import pandas as pd
import config as C
from pipeline import core

VARIABLES = {
    "rain": {"label": "Rainfall", "unit": "mm/day"}, "tmax": {"label": "Max temperature", "unit": "°C"},
    "tmin": {"label": "Min temperature", "unit": "°C"}, "acri": {"label": "ACRI", "unit": "0-100"},
    "flood": {"label": "Flood indicator", "unit": "0-100"}, "drought": {"label": "Drought indicator", "unit": "0-100"},
    "heat": {"label": "Heat indicator", "unit": "0-100"},
}
RAW_VARS = ("rain", "tmax", "tmin")


class BadRequest(ValueError):
    pass


@lru_cache(maxsize=1)
def store():
    if not (C.ART / "cube.npz").exists():
        raise FileNotFoundError("artifacts missing - run `python -m pipeline.build` first")
    z = np.load(C.ART / "cube.npz")
    d = {k: z[k] for k in z.files}
    meta = json.loads((C.ART / "meta.json").read_text())
    d["meta"] = meta
    d["metrics"] = json.loads((C.ART / "metrics.json").read_text())
    d["dates"] = meta["dates"]
    d["refs"] = {k: core.Reference.from_state(d[f"ref_{k}_x"], d[f"ref_{k}_p"]) for k in
                 ("rain", "tmax", "tmin", "flood", "drought")}
    d["geojson"] = json.loads((C.ART / "states.geojson").read_text())
    return d


def _num(x, nd=2):
    if x is None or (isinstance(x, (float, np.floating)) and not np.isfinite(x)):
        return None
    return round(float(x), nd)


def _series(a, nd=2):
    return [_num(v, nd) for v in np.asarray(a, float)]


def _state_mask(state):
    s = store()
    if state in (None, "", "ALL"):
        return np.ones(len(s["lat"]), bool), "India"
    codes = [x["code"] for x in s["meta"]["states"]]
    if state not in codes:
        raise BadRequest(f"unknown state '{state}'")
    i = codes.index(state)
    m = s["sidx"] == i
    if not m.any():
        raise BadRequest(f"{s['meta']['states'][i]['name']} has no 1-degree grid cell centre inside it")
    return m, s["meta"]["states"][i]["name"]


def _date_idx(date):
    dates = store()["dates"]
    if date in (None, ""):
        return len(dates) - 1
    if date not in dates:
        raise BadRequest(f"date must be between {dates[0]} and {dates[-1]}")
    return dates.index(date)


def _variable(v):
    if v not in VARIABLES:
        raise BadRequest(f"variable must be one of {list(VARIABLES)}")
    return v


def _obs(v):
    s = store()
    return {"rain": s["R"], "tmax": s["X"], "tmin": s["N"]}.get(v) if v in RAW_VARS else s[f"obs_{v}"]


def _mean(M, mask):
    return np.asarray(M, float)[..., mask].mean(-1)


def _cat(x):
    return core.category(x) if x is not None else None


# ---------------------------------------------------------------- endpoints
def meta():
    s = store(); m = dict(s["meta"])
    m.pop("cleaning", None)
    m["split"] = {k: v for k, v in m["split"].items() if k != "features"}
    m["variables"] = VARIABLES
    m["states"] = [x for x in m["states"]]
    m["first_date"], m["last_date"] = s["dates"][0], s["dates"][-1]
    m["data_note"] = ("One year (2025) of IMD gridded data. No INSAT, AQI, district or population data were supplied, "
                      "so none are shown.")
    return m


def overview(state="ALL", date=None):
    s = store(); mask, name = _state_mask(state); i = _date_idx(date); T = len(s["dates"])
    obs = {v: _num(_mean(_obs(v)[i], mask)) for v in RAW_VARS}
    prev = {v: _mean(_obs(v)[i - 1], mask) if i else None for v in RAW_VARS}
    if i + 1 < T:
        pdate = s["dates"][i + 1]
        pred = {v: _mean(s[f"P1_{v}"][i + 1], mask) for v in RAW_VARS}
        pacri = _mean(s["pred_acri"][i + 1], mask) if not np.isnan(s["P1_rain"][i + 1]).all() else None
        kind = "held-out test" if i + 1 > C.TRAIN_END_DOY - 1 else "training period (in-sample)"
    else:
        pdate = s["meta"]["forecast_dates"][0]
        pred = {v: _mean(s[f"FC_{v}"][0], mask) for v in RAW_VARS}
        pacri = _mean(s["fc_acri"][0], mask); kind = "true forecast (no observation exists)"
    pred_ok = all(np.isfinite(x) for x in pred.values())
    acri = float(_mean(s["obs_acri"][i], mask))
    hz = {k: float(_mean(s[f"obs_{k}"][i], mask)) for k in ("flood", "drought", "heat")}
    return {
        "region": name, "state": state or "ALL", "date": s["dates"][i], "cells": int(mask.sum()),
        "observed": obs,
        "change_vs_previous_day": {v: _num(obs[v] - prev[v]) if prev[v] is not None else None for v in RAW_VARS},
        "next_day": {"date": pdate, "kind": kind, "model": s["meta"]["selected_model"],
                     "values": {v: _num(pred[v]) for v in RAW_VARS} if pred_ok else None,
                     "acri": _num(pacri) if pred_ok and pacri is not None else None,
                     "acri_category": _cat(pacri) if pred_ok and pacri is not None else None,
                     "change_vs_today": {v: _num(pred[v] - obs[v]) for v in RAW_VARS} if pred_ok else None},
        "acri": {"value": _num(acri), "category": _cat(acri),
                 "components": {v: _num(_mean(s[f"obs_comp_{v}"][i], mask)) for v in C.ACRI_COMPONENTS}},
        "hazards": {k: {"index": _num(v), "category": _cat(v)} for k, v in hz.items()},
    }


def _values_for(v, i, src="observed"):
    s = store()
    if src == "observed":
        return _obs(v)[i]
    raise BadRequest("source must be 'observed'")


def map_data(variable="acri", date=None):
    s = store(); v = _variable(variable); i = _date_idx(date)
    cell = _obs(v)[i]
    states = []
    for k, st in enumerate(s["meta"]["states"]):
        m = s["sidx"] == k
        val = float(cell[m].mean()) if m.any() else None
        states.append({"code": st["code"], "name": st["name"], "value": _num(val), "cells": int(m.sum()),
                       "category": _cat(val) if (val is not None and v not in RAW_VARS) else None})
    cells = [{"lat": float(a), "lon": float(b), "value": _num(c)} for a, b, c in zip(s["lat"], s["lon"], cell)]
    vals = cell
    return {"variable": v, **VARIABLES[v], "date": s["dates"][i], "states": states, "cells": cells,
            "min": _num(vals.min()), "max": _num(vals.max()), "geojson_url": "/api/geojson"}


def geojson():
    return store()["geojson"]


def _monthly(dates, y, how):
    df = pd.DataFrame({"d": pd.to_datetime(dates), "y": y}).set_index("d")["y"]
    g = df.resample("MS")
    r = g.sum(min_count=1) if how == "sum" else g.mean()
    return {"months": [d.strftime("%Y-%m") for d in r.index], "values": _series(r.values)}


def timeseries(variable="rain", state="ALL"):
    s = store(); v = _variable(variable); mask, name = _state_mask(state)
    obs = _mean(_obs(v), mask); dates = s["dates"]
    out = {"variable": v, **VARIABLES[v], "region": name, "dates": dates, "observed": _series(obs)}
    out["monthly"] = _monthly(dates, obs, "sum" if v == "rain" else "mean")
    out["monthly"]["aggregation"] = "total of daily area-mean (mm)" if v == "rain" else "mean"
    out["stats"] = {"mean": _num(obs.mean()), "min": _num(obs.min()), "max": _num(obs.max()),
                    "max_date": dates[int(obs.argmax())], "min_date": dates[int(obs.argmin())]}
    return out


def predictions(variable="rain", state="ALL"):
    s = store(); v = _variable(variable)
    if v not in RAW_VARS:
        raise BadRequest("predictions exist for rain, tmax, tmin")
    mask, name = _state_mask(state)
    obs = _mean(s[{"rain": "R", "tmax": "X", "tmin": "N"}[v]], mask)
    pred = _mean(s[f"P1_{v}"], mask)
    split = C.TRAIN_END_DOY
    te = slice(split, len(obs))
    ok = np.isfinite(pred[te])
    sm = core.metrics(obs[te][ok], pred[te][ok]) if ok.any() else None
    allm = [r for r in s["metrics"]["by_model"] if r["variable"] == v]
    hz = [r for r in s["metrics"]["by_horizon"] if r["variable"] == v]
    return {"variable": v, **VARIABLES[v], "region": name, "dates": s["dates"], "observed": _series(obs),
            "predicted_one_day_ahead": _series(pred), "test_start": s["dates"][split],
            "selected_model": s["meta"]["selected_model"][v],
            "selected_region_test_metrics": {k: _num(x, 3) for k, x in sm.items()} if sm else None,
            "metrics_all_cells": allm, "metrics_by_horizon": hz,
            "note": "Region metrics use the area-mean of the cells; 'all cells' metrics pool every cell-day."}


def forecast(state="ALL"):
    s = store(); mask, name = _state_mask(state)
    out = {"region": name, "dates": s["meta"]["forecast_dates"], "origin": s["dates"][-1],
           "model": s["meta"]["selected_model"], "values": {}}
    for v in RAW_VARS:
        out["values"][v] = _series(_mean(s[f"FC_{v}"], mask))
    a = _mean(s["fc_acri"], mask)
    out["acri"] = _series(a); out["acri_category"] = [_cat(x) for x in a]
    out["note"] = ("Recursive forecast: each day's prediction feeds the next, so error grows with lead time "
                   "(see metrics_by_horizon).")
    return out


def metrics():
    s = store()
    return {**s["metrics"], "split": {k: v for k, v in s["meta"]["split"].items() if k != "features"},
            "features": s["meta"]["split"]["features"]}


def state_ranking(date=None, variable="acri"):
    m = map_data(variable, date)
    rows = [r for r in m["states"] if r["value"] is not None]
    rows.sort(key=lambda r: -r["value"])
    return {"date": m["date"], "variable": variable, "rows": rows}


def acri_detail(state="ALL"):
    s = store(); mask, name = _state_mask(state)
    a = _mean(s["obs_acri"], mask)
    comp = {v: _series(_mean(s[f"obs_comp_{v}"], mask)) for v in C.ACRI_COMPONENTS}
    dates = s["dates"]
    cats = pd.Series([_cat(x) for x in a]).value_counts().to_dict()
    ms = _monthly(dates, a, "mean")
    # month x state matrix
    mat = []
    for k, st in enumerate(s["meta"]["states"]):
        m = s["sidx"] == k
        if m.any():
            mm = _monthly(dates, s["obs_acri"][:, m].mean(1), "mean")
            mat.append({"code": st["code"], "name": st["name"], "values": mm["values"]})
    return {"region": name, "dates": dates, "acri": _series(a), "components": comp, "monthly": ms,
            "days_per_category": cats, "peak": {"date": dates[int(a.argmax())], "value": _num(a.max())},
            "trough": {"date": dates[int(a.argmin())], "value": _num(a.min())},
            "matrix": {"months": ms["months"], "rows": mat},
            "definition": s["meta"]["acri"]}


def simulate(state="ALL", date=None, temp_delta=0.0, rain_pct=0.0, window_days=1):
    s = store(); mask, name = _state_mask(state); i = _date_idx(date)
    if not -10 <= temp_delta <= 10:
        raise BadRequest("temp_delta must be between -10 and +10 °C")
    if not -100 <= rain_pct <= 300:
        raise BadRequest("rain_pct must be between -100 and +300 %")
    if not 1 <= window_days <= 90:
        raise BadRequest("window_days must be between 1 and 90")
    R, X, N = s["R"], s["X"], s["N"]
    R2, X2, N2 = R * (1 + rain_pct / 100.0), X + temp_delta, N + temp_delta
    base, scen = (core.indices(s["refs"] | {}, R, X, N), core.indices(s["refs"], R2, X2, N2))
    lo = max(0, i - window_days + 1)

    def pack(ix, RR, XX, NN):
        mean = lambda M: float(_mean(M[lo:i + 1], mask).mean())
        return {"values": {"rain": _num(mean(RR)), "tmax": _num(mean(XX)), "tmin": _num(mean(NN))},
                "components": {v: _num(mean(ix["comp"][v])) for v in C.ACRI_COMPONENTS},
                "acri": _num(mean(ix["acri"])), "acri_category": _cat(mean(ix["acri"])),
                "hazards": {k: {"index": _num(mean(ix[k])), "category": _cat(mean(ix[k]))} for k in ("flood", "drought", "heat")}}
    b, c = pack(base, R, X, N), pack(scen, R2, X2, N2)
    delta = {"acri": _num(c["acri"] - b["acri"]),
             "components": {v: _num(c["components"][v] - b["components"][v]) for v in C.ACRI_COMPONENTS},
             "hazards": {k: _num(c["hazards"][k]["index"] - b["hazards"][k]["index"]) for k in b["hazards"]},
             "values": {v: _num(c["values"][v] - b["values"][v]) for v in RAW_VARS}}
    return {"region": name, "date": s["dates"][i], "window_days": window_days,
            "scenario": {"temp_delta": temp_delta, "rain_pct": rain_pct},
            "baseline": b, "scenario_result": c, "delta": delta,
            "note": ("Scenario applied to the observed 2025 record and scored against the observed 2025 percentile "
                     "distribution. A what-if tool, not a climate projection.")}


def alerts(state="ALL", date=None):
    s = store(); i = _date_idx(date); mask, name = _state_mask(state)
    out = []
    levels = {"Very High": 2, "High": 1}
    for k, st in enumerate(s["meta"]["states"]):
        m = s["sidx"] == k
        if not m.any() or (mask.sum() != len(mask) and not np.array_equal(m, mask)):
            continue
        for hz, label in (("flood", "Flood indicator"), ("drought", "Drought indicator"), ("heat", "Heat indicator")):
            val = float(s[f"obs_{hz}"][i][m].mean()); cat = _cat(val)
            if cat in levels:
                out.append({"level": cat, "sev": levels[cat] * 100 + val, "title": f"{label} {cat.lower()} in {st['name']}",
                            "detail": f"index {val:.0f}/100 on {s['dates'][i]}"})
    hot = int((s["X"][i][mask] >= C.HOT_DAY_C).sum()); heavy = int((s["R"][i][mask] >= C.HEAVY_RAIN_MM).sum())
    if hot:
        out.append({"level": "High", "sev": 150, "title": f"Tmax ≥ {C.HOT_DAY_C:.0f} °C in {hot} of {int(mask.sum())} cells in {name}",
                    "detail": f"{s['dates'][i]}; hottest cell {float(s['X'][i][mask].max()):.1f} °C"})
    if heavy:
        out.append({"level": "High", "sev": 150, "title": f"Cell rainfall ≥ {C.HEAVY_RAIN_MM} mm in {heavy} cells in {name}",
                    "detail": f"{s['dates'][i]}; wettest cell {float(s['R'][i][mask].max()):.1f} mm"})
    out.sort(key=lambda a: -a["sev"])
    for a in out:
        a.pop("sev")
    return {"date": s["dates"][i], "region": name, "alerts": out[:8], "total": len(out)}


def hazards_summary():
    s = store(); rows = []
    dry = core.dry_spell(s["R"])
    for k, st in enumerate(s["meta"]["states"]):
        m = s["sidx"] == k
        if not m.any():
            rows.append({"code": st["code"], "name": st["name"], "cells": 0})
            continue
        r = {"code": st["code"], "name": st["name"], "cells": int(m.sum()),
             "mean_acri": _num(s["obs_acri"][:, m].mean()),
             "hot_days_40": _num((s["X"][:, m] >= C.HOT_DAY_C).sum(0).mean(), 1),
             "hot_days_45": _num((s["X"][:, m] >= C.SEVERE_HOT_DAY_C).sum(0).mean(), 1),
             "heavy_rain_days": _num((s["R"][:, m] >= C.HEAVY_RAIN_MM).sum(0).mean(), 1),
             "annual_rain_mm": _num(s["R"][:, m].sum(0).mean(), 0),
             "longest_dry_spell_days": _num(dry[:, m].max(0).mean(), 0),
             "mean_flood_index": _num(s["obs_flood"][:, m].mean()), "mean_drought_index": _num(s["obs_drought"][:, m].mean()),
             "mean_heat_index": _num(s["obs_heat"][:, m].mean())}
        rows.append(r)
    return {"rows": rows, "definitions": {
        "flood": "percentile of 3-day rainfall total (pooled over all cell-days)",
        "drought": f"percentile of the current dry-spell length (days < {C.RAINY_DAY_MM} mm, counted from 1 Jan)",
        "heat": "percentile of daily maximum temperature",
        "hot_days_40": f"mean number of days per cell with Tmax >= {C.HOT_DAY_C:.0f} °C (IMD absolute criterion; the departure-from-normal criterion needs a climatology that one year cannot provide)",
        "heavy_rain_days": f"mean number of days per cell with 1-degree area-mean rainfall >= {C.HEAVY_RAIN_MM} mm (IMD 'heavy rain' bound)"}}


def report_csv(kind="states"):
    buf = io.StringIO(); w = csv.writer(buf)
    if kind == "states":
        rows = [r for r in hazards_summary()["rows"] if r["cells"]]
        w.writerow(rows[0].keys())
        for r in rows:
            w.writerow(r.values())
    elif kind == "metrics":
        rows = store()["metrics"]["by_model"]
        w.writerow(rows[0].keys())
        for r in rows:
            w.writerow(r.values())
    else:
        raise BadRequest("kind must be 'states' or 'metrics'")
    return buf.getvalue()
