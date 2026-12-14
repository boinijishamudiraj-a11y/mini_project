"""Feature engineering, models, evaluation, ACRI and hazard indices (pure numpy/pandas/sklearn)."""
import numpy as np
from scipy.stats import rankdata
import config as C

# ----------------------------------------------------------------------------- features
def neighbour_matrix(lat, lon):
    """Row-normalised 3x3 spatial averaging matrix between valid cells (self included)."""
    d_lat = np.abs(lat[:, None] - lat[None, :]); d_lon = np.abs(lon[:, None] - lon[None, :])
    A = ((d_lat <= 1.0) & (d_lon <= 1.0)).astype(float)
    return A / A.sum(1, keepdims=True)


def feature_names():
    names = []
    for v in C.VARS:
        names += [f"{v}_t", f"{v}_lag1", f"{v}_lag2", f"{v}_lag3", f"{v}_lag7",
                  f"{v}_mean3", f"{v}_mean7", f"{v}_mean30", f"{v}_nbr_t", f"{v}_nbr_mean7"]
    names += ["rain_sum7", "rain_sum30", "days_since_rain", "dtr_t", "doy_sin", "doy_cos", "lat", "lon"]
    return names


def features_at(H, t, W, lat, lon, doy_next):
    """Feature matrix (cells, F) using only observations/forecasts up to day index t (inclusive)."""
    cols = []
    for v in C.VARS:
        x = H[v]
        lag = lambda k: x[max(t - k, 0)]
        m7 = x[max(t - 6, 0):t + 1].mean(0)
        cols += [x[t], lag(1), lag(2), lag(3), lag(7), x[max(t - 2, 0):t + 1].mean(0), m7,
                 x[max(t - 29, 0):t + 1].mean(0), W @ x[t], W @ m7]
    r = H["rain"]
    cols += [r[max(t - 6, 0):t + 1].sum(0), r[max(t - 29, 0):t + 1].sum(0)]
    wet = (r[max(t - 59, 0):t + 1] >= C.RAINY_DAY_MM)[::-1]
    cols.append(np.where(wet.any(0), wet.argmax(0), len(wet)).astype(float))
    cols.append(H["tmax"][t] - H["tmin"][t])
    ang = 2 * np.pi * doy_next / 365.0
    n = len(lat)
    cols += [np.full(n, np.sin(ang)), np.full(n, np.cos(ang)), lat, lon]
    return np.column_stack(cols)


def build_dataset(H, W, lat, lon, t_lo, t_hi):
    """Rows for origins t in [t_lo, t_hi]; target = value on day t+1."""
    Xs, Ys, T = [], {v: [] for v in C.VARS}, []
    for t in range(t_lo, t_hi + 1):
        Xs.append(features_at(H, t, W, lat, lon, t + 2))      # doy of target day (1-based)
        for v in C.VARS:
            Ys[v].append(H[v][t + 1])
        T.append(np.full(len(lat), t))
    return np.vstack(Xs), {v: np.concatenate(y) for v, y in Ys.items()}, np.concatenate(T)


# ----------------------------------------------------------------------------- models
def make_models():
    from sklearn.ensemble import RandomForestRegressor
    rf = lambda: RandomForestRegressor(**C.RF_PARAMS)
    try:
        import xgboost as xgb
        boost, name = (lambda: xgb.XGBRegressor(**C.XGB_PARAMS)), "XGBoost"
    except ImportError:
        from sklearn.ensemble import HistGradientBoostingRegressor
        boost = lambda: HistGradientBoostingRegressor(max_iter=300, max_depth=6, learning_rate=0.05,
                                                      random_state=C.SEED)
        name = "HistGradientBoosting (XGBoost not installed)"
    return {"Random Forest": rf, name: boost}, name


def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p)
    err = y - p
    ss_tot = ((y - y.mean()) ** 2).sum()
    return {"MAE": float(np.abs(err).mean()), "RMSE": float(np.sqrt((err ** 2).mean())),
            "R2": float(1 - (err ** 2).sum() / ss_tot) if ss_tot > 0 else float("nan")}


def recursive_forecast(models, H, t0, W, lat, lon, steps):
    """Roll the models forward `steps` days from origin t0, feeding predictions back as inputs."""
    ext = {v: np.vstack([H[v][:t0 + 1], np.zeros((steps, H[v].shape[1]))]) for v in C.VARS}
    out = {v: [] for v in C.VARS}
    for k in range(steps):
        X = features_at(ext, t0 + k, W, lat, lon, t0 + k + 2)
        for v in C.VARS:
            p = models[v].predict(X)
            p = np.maximum(p, 0.0) if v == "rain" else p
            ext[v][t0 + k + 1] = p
            out[v].append(p)
    return {v: np.array(a) for v, a in out.items()}


# ----------------------------------------------------------------------------- ACRI / hazards
class Reference:
    """Empirical distribution of a variable over all observed cell-days: P = 100 (rank-1)/(N-1)."""
    def __init__(self, values):
        v = np.asarray(values, float).ravel()
        ranks = rankdata(v, method="average")
        pct = 100.0 * (ranks - 1) / (len(v) - 1)
        u, idx = np.unique(v, return_index=True)
        self.x = u
        self.p = pct[idx]

    def __call__(self, x):
        return np.interp(x, self.x, self.p)        # values outside the observed range clamp to 0 / 100

    def state(self):
        return {"x": self.x.astype("float32"), "p": self.p.astype("float32")}

    @classmethod
    def from_state(cls, x, p):
        o = cls.__new__(cls); o.x = np.asarray(x, float); o.p = np.asarray(p, float); return o


def dry_spell(R):
    """Current run length (days) of consecutive dry days (< 2.5 mm), counted from 1 January."""
    out = np.zeros_like(R)
    run = np.zeros(R.shape[1])
    for t in range(R.shape[0]):
        run = np.where(R[t] < C.RAINY_DAY_MM, run + 1, 0)
        out[t] = run
    return out


def rain3(R):
    out = np.empty_like(R)
    for t in range(R.shape[0]):
        out[t] = R[max(t - 2, 0):t + 1].sum(0)
    return out


def raw_hazard_vars(R, X):
    return {"flood": rain3(R), "drought": dry_spell(R), "heat": X}


def build_refs(R, X, N):
    refs = {"rain": Reference(R), "tmax": Reference(X), "tmin": Reference(N)}
    hz = raw_hazard_vars(R, X)
    refs["flood"] = Reference(hz["flood"]); refs["drought"] = Reference(hz["drought"])
    return refs


def indices(refs, R, X, N):
    """Risk components, ACRI and the three hazard indices (all 0-100, shape (T, cells))."""
    raw = {"rain": R, "tmax": X, "tmin": N}
    comp = {}
    for v in C.ACRI_COMPONENTS:
        p = refs[v](raw[v])
        comp[v] = p if C.ACRI_DIRECTION[v] > 0 else 100.0 - p
    acri = sum(C.ACRI_WEIGHTS[v] * comp[v] for v in C.ACRI_COMPONENTS)
    hz = raw_hazard_vars(R, X)
    return {"comp": comp, "acri": acri, "flood": refs["flood"](hz["flood"]),
            "drought": refs["drought"](hz["drought"]), "heat": comp["tmax"]}


def category(x):
    """0-20 Very Low, >20-40 Low, >40-60 Moderate, >60-80 High, >80-100 Very High."""
    x = float(x)
    for lo, hi, name in C.ACRI_BINS:
        if x <= hi:
            return name
    return C.ACRI_BINS[-1][2]
