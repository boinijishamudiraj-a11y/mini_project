"""Boundary handling: EPSG:7755 (WGS84 / India NSF LCC) -> lon/lat, simplification, point-in-polygon."""
import json
import zipfile
import numpy as np
from matplotlib.path import Path as MPath

# EPSG:7755 parameters (Lambert Conformal Conic 2SP, WGS84)
_A = 6378137.0
_F = 1 / 298.257223563
_E2 = 2 * _F - _F * _F
_E = np.sqrt(_E2)


def _m(p):
    return np.cos(p) / np.sqrt(1 - _E2 * np.sin(p) ** 2)


def _t(p):
    return np.tan(np.pi / 4 - p / 2) / ((1 - _E * np.sin(p)) / (1 + _E * np.sin(p))) ** (_E / 2)


_P1, _P2, _P0, _L0 = np.radians(12.5), np.radians(28.5), np.radians(24.0), np.radians(80.0)
_N = (np.log(_m(_P1)) - np.log(_m(_P2))) / (np.log(_t(_P1)) - np.log(_t(_P2)))
_FF = _m(_P1) / (_N * _t(_P1) ** _N)
_R0 = _A * _FF * _t(_P0) ** _N


def lcc_to_lonlat(x, y):
    x = np.asarray(x, float) - 4_000_000.0
    y = np.asarray(y, float) - 4_000_000.0
    rho = np.hypot(x, _R0 - y)
    theta = np.arctan2(x, _R0 - y)
    tt = (rho / (_A * _FF)) ** (1 / _N)
    p = np.pi / 2 - 2 * np.arctan(tt)
    for _ in range(8):
        p = np.pi / 2 - 2 * np.arctan(tt * ((1 - _E * np.sin(p)) / (1 + _E * np.sin(p))) ** (_E / 2))
    return np.degrees(theta / _N + _L0), np.degrees(p)


def rdp(pts, eps):
    """Iterative Ramer-Douglas-Peucker on an (n,2) array."""
    n = len(pts)
    if n < 4:
        return pts
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        seg = pts[a + 1:b]
        p, q = pts[a], pts[b]
        d = q - p
        norm = np.hypot(*d)
        if norm == 0:
            dist = np.hypot(*(seg - p).T)
        else:
            dist = np.abs(d[0] * (seg[:, 1] - p[1]) - d[1] * (seg[:, 0] - p[0])) / norm
        i = int(np.argmax(dist))
        if dist[i] > eps:
            k = a + 1 + i
            keep[k] = True
            stack.append((a, k))
            stack.append((k, b))
    return pts[keep]


def load_states(zip_path, eps=0.01):
    """Return list of dicts {code, name, polys:[[ring,...],...]} in lon/lat, simplified to ~eps degrees."""
    with zipfile.ZipFile(zip_path) as z:
        name = [n for n in z.namelist() if n.lower().endswith("json")][0]
        gj = json.loads(z.read(name))
    states = []
    for f in gj["features"]:
        pr = f["properties"]
        polys = []
        for poly in f["geometry"]["coordinates"]:
            rings = []
            for k, ring in enumerate(poly):
                arr = np.asarray(ring, float)[:, :2]
                lon, lat = lcc_to_lonlat(arr[:, 0], arr[:, 1])
                s = rdp(np.column_stack([lon, lat]), eps)
                if len(s) >= 4 and (k == 0 or abs(_area(s)) > eps * eps * 4):
                    rings.append(s)
            if rings:
                polys.append(rings)
        states.append({"code": pr["state"], "name": pr["state_name"].strip(), "polys": polys})
    return states


def _area(r):
    x, y = r[:, 0], r[:, 1]
    return 0.5 * np.sum(x[:-1] * y[1:] - x[1:] * y[:-1])


def to_geojson(states, ndigits=3):
    feats = []
    for s in states:
        coords = [[np.round(r, ndigits).tolist() for r in poly] for poly in s["polys"]]
        feats.append({"type": "Feature", "properties": {"code": s["code"], "name": s["name"]},
                      "geometry": {"type": "MultiPolygon", "coordinates": coords}})
    return {"type": "FeatureCollection", "features": feats}


def assign_points(states, lon, lat):
    """Index of the state containing each point (-1 if none)."""
    pts = np.column_stack([lon, lat])
    out = -np.ones(len(pts), int)
    for si, s in enumerate(states):
        for poly in s["polys"]:
            outer = MPath(poly[0])
            inside = outer.contains_points(pts)
            for hole in poly[1:]:
                inside &= ~MPath(hole).contains_points(pts)
            out[inside & (out < 0)] = si
    return out
