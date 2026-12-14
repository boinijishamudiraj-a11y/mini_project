"""Load IMD binary grids, clean, handle missing values, and align them in space and time."""
import numpy as np
import pandas as pd
import config as C


def _read(path, shape, missing_test):
    raw = np.fromfile(path, dtype="<f4")
    per_day = shape[0] * shape[1]
    if raw.size % per_day:
        raise ValueError(f"{path.name}: {raw.size} values is not a multiple of {per_day}")
    arr = raw.reshape(-1, *shape).astype("float64")
    arr[missing_test(arr)] = np.nan
    return arr


def load_raw():
    rain = _read(C.RAIN_FILE, C.RAIN_SHAPE, lambda a: a < -900)
    tmax = _read(C.TMAX_FILE, C.TEMP_SHAPE, lambda a: a > 99)
    tmin = _read(C.TMIN_FILE, C.TEMP_SHAPE, lambda a: a > 99)
    n = {rain.shape[0], tmax.shape[0], tmin.shape[0]}
    if len(n) != 1:
        raise ValueError(f"datasets have different numbers of days: {n}")
    dates = pd.date_range(f"{C.YEAR}-01-01", periods=rain.shape[0], freq="D")
    return dates, rain, tmax, tmin


def clean(name, arr, report):
    """Range-check, remove duplicates (none possible in a regular grid), interpolate short gaps in time."""
    lo, hi = C.LIMITS[name]
    bad = (arr < lo) | (arr > hi)
    report[name] = {"out_of_range_set_to_nan": int(bad.sum())}
    arr = arr.copy()
    arr[bad] = np.nan
    land = (~np.isnan(arr)).any(0)                       # cells that ever carry data = land mask
    holes = np.isnan(arr) & land[None]
    report[name]["land_cells"] = int(land.sum())
    report[name]["missing_values_inside_land_mask"] = int(holes.sum())
    if holes.any():
        flat = arr.reshape(arr.shape[0], -1)
        for j in np.where(holes.reshape(arr.shape[0], -1).any(0))[0]:
            s = pd.Series(flat[:, j]).interpolate(limit_direction="both")   # linear in time, edges held
            flat[:, j] = s.values
        arr = flat.reshape(arr.shape)
    report[name]["missing_values_after_fill"] = int((np.isnan(arr) & land[None]).sum())
    return arr


def rain_to_temp_grid(rain025):
    """Area-weighted block mean of the 0.25 deg rainfall onto the 1.0 deg temperature grid.
    Temperature node (lat0 + i, lon0 + j) coincides with rainfall node index 4*(…); a 1 deg cell covers
    nodes -2..+2 with edge weights 0.5 (edge nodes are half inside the cell)."""
    w1 = np.array([0.5, 1, 1, 1, 0.5])
    W = np.outer(w1, w1)
    ny, nx = C.TEMP_SHAPE
    i0 = int(round((C.TEMP_LAT0 - C.RAIN_LAT0) / C.RAIN_STEP))
    j0 = int(round((C.TEMP_LON0 - C.RAIN_LON0) / C.RAIN_STEP))
    out = np.full((rain025.shape[0], ny, nx), np.nan)
    for i in range(ny):
        for j in range(nx):
            ci, cj = i0 + 4 * i, j0 + 4 * j
            ys, xs = slice(ci - 2, ci + 3), slice(cj - 2, cj + 3)
            if ys.start < 0 or xs.start < 0 or ys.stop > rain025.shape[1] or xs.stop > rain025.shape[2]:
                continue
            blk = rain025[:, ys, xs]
            m = ~np.isnan(blk)
            ws = (m * W).sum((1, 2))
            vals = np.where(m, blk, 0) * W
            with np.errstate(invalid="ignore", divide="ignore"):
                out[:, i, j] = np.where(ws >= 0.5 * W.sum(), vals.sum((1, 2)) / ws, np.nan)  # need >=50% area covered
    return out


def build_cube():
    """Return dates, cell table, and (T, C) matrices of rain/tmax/tmin on the common 1 deg grid + a report."""
    dates, rain, tmax, tmin = load_raw()
    report = {"days": len(dates), "raw_rain_shape": list(rain.shape), "raw_temp_shape": list(tmax.shape)}
    rain = clean("rain", rain, report)
    tmax = clean("tmax", tmax, report)
    tmin = clean("tmin", tmin, report)
    rain1 = rain_to_temp_grid(rain)
    rain_cells = ~np.isnan(rain1).all(0)
    temp_cells = (~np.isnan(tmax)).any(0) & (~np.isnan(tmin)).any(0)
    both = rain_cells & temp_cells
    report["aligned_grid"] = {"cells_temperature": int(temp_cells.sum()), "cells_rain_aggregated": int(rain_cells.sum()),
                              "cells_common": int(both.sum()),
                              "temperature_only_dropped": int((temp_cells & ~rain_cells).sum()),
                              "rain_only_dropped": int((rain_cells & ~temp_cells).sum())}
    ii, jj = np.where(both)
    cells = pd.DataFrame({"i": ii, "j": jj, "lat": C.TEMP_LAT0 + ii * C.TEMP_STEP, "lon": C.TEMP_LON0 + jj * C.TEMP_STEP})
    R = rain1[:, ii, jj]; X = tmax[:, ii, jj]; N = tmin[:, ii, jj]
    # residual gaps on the aligned grid (rain aggregation near coasts) -> interpolate in time
    for nm, M in (("rain", R), ("tmax", X), ("tmin", N)):
        n = int(np.isnan(M).sum())
        report["aligned_grid"][f"residual_nan_{nm}"] = n
        if n:
            for j in np.where(np.isnan(M).any(0))[0]:
                M[:, j] = pd.Series(M[:, j]).interpolate(limit_direction="both").values
    report["tmin_gt_tmax_cell_days"] = int((N > X).sum())
    return dates, cells, R, X, N, report
