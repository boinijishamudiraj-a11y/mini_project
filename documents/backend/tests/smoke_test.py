"""Checks the artifacts and service layer without needing FastAPI.   python -m tests.smoke_test"""
import numpy as np
import config as C
from app import services as S
from pipeline import core


def main():
    s = S.store()
    assert s["R"].shape == s["X"].shape == s["N"].shape and s["R"].shape[0] == 365
    assert not np.isnan(s["R"]).any() and not np.isnan(s["X"]).any() and not np.isnan(s["N"]).any()
    assert 0 <= s["obs_acri"].min() and s["obs_acri"].max() <= 100
    assert abs(sum(C.ACRI_WEIGHTS.values()) - 1) < 1e-12
    assert [core.category(v) for v in (0, 20, 20.01, 40, 60, 80, 80.01, 100)] == \
        ["Very Low", "Very Low", "Low", "Low", "Moderate", "High", "Very High", "Very High"]
    # ACRI must equal the equal-weight mean of its components
    comp = sum(s[f"obs_comp_{v}"] for v in C.ACRI_COMPONENTS) / len(C.ACRI_COMPONENTS)
    assert np.allclose(comp, s["obs_acri"], atol=1e-3)
    # a zero scenario must change nothing
    d = S.simulate("ALL", "2025-06-15", 0, 0, 1)["delta"]
    assert d["acri"] == 0 and all(v == 0 for v in d["hazards"].values())
    # warmer + same rain must not lower ACRI
    assert S.simulate("ALL", "2025-06-15", 2, 0, 1)["delta"]["acri"] > 0
    # train period never sees test targets
    assert C.TRAIN_END_DOY == 273 and s["dates"][C.TRAIN_END_DOY - 1] == "2025-09-30"
    for fn, args in [(S.meta, ()), (S.overview, ("TS", "2025-05-20")), (S.map_data, ("rain", "2025-07-01")),
                     (S.forecast, ("ALL",)), (S.hazards_summary, ()), (S.alerts, ("ALL", "2025-05-20"))]:
        fn(*args)
    print("all checks passed")


if __name__ == "__main__":
    main()
