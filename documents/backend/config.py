"""Central configuration. Every constant used by the pipeline and API lives here."""
from pathlib import Path

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
ART = ROOT / "artifacts"

YEAR = 2025
RAIN_FILE = RAW / "Rainfall_ind2025_rfp25.grd"
TMAX_FILE = RAW / "Maxtemp_MaxT_2025.GRD"
TMIN_FILE = RAW / "Mintemp_MinT_2025.GRD"
STATES_ZIP = RAW / "state_nwic_geojson.zip"

# ---- IMD grid definitions (verified against the files: sizes, land masks, Meghalaya max) ----
RAIN_SHAPE = (129, 135)          # (lat, lon) per day, 0.25 deg
RAIN_LAT0, RAIN_LON0, RAIN_STEP = 6.5, 66.5, 0.25
TEMP_SHAPE = (31, 31)            # (lat, lon) per day, 1.0 deg
TEMP_LAT0, TEMP_LON0, TEMP_STEP = 7.5, 67.5, 1.0
RAIN_MISSING = -999.0            # IMD rainfall fill value
TEMP_MISSING = 99.9              # IMD temperature fill value (values > 99 are missing)

# physical plausibility limits used when cleaning
LIMITS = {"rain": (0.0, 1500.0), "tmax": (-20.0, 60.0), "tmin": (-40.0, 45.0)}

# ---- Modelling ----
TRAIN_END_DOY = 273              # train targets up to 30 Sep, test targets 1 Oct - 31 Dec
WARMUP_DAYS = 30                 # first 30 days are only used to fill the 30-day rolling windows
HORIZONS = 7
VARS = ["rain", "tmax", "tmin"]
SEED = 42
RF_PARAMS = dict(n_estimators=60, max_features=0.33, min_samples_leaf=5, max_samples=0.5,
                 n_jobs=-1, random_state=SEED)
XGB_PARAMS = dict(n_estimators=300, max_depth=6, learning_rate=0.05, subsample=0.8,
                  colsample_bytree=0.8, random_state=SEED, n_jobs=-1)

# ---- ACRI (as specified in the paper) ----
# Equal weights over the components that exist in the supplied data (no INSAT LST/SST files were supplied).
ACRI_COMPONENTS = ["rain", "tmax", "tmin"]
ACRI_WEIGHTS = {c: 1.0 / len(ACRI_COMPONENTS) for c in ACRI_COMPONENTS}
# +1: higher value = higher risk (percentile used as is);  -1: lower value = higher risk (100 - percentile)
ACRI_DIRECTION = {"rain": +1, "tmax": +1, "tmin": +1}
ACRI_BINS = [(0, 20, "Very Low"), (20, 40, "Low"), (40, 60, "Moderate"), (60, 80, "High"), (80, 100, "Very High")]

# ---- Hazard indicator conventions (IMD) ----
RAINY_DAY_MM = 2.5               # IMD: a day with >= 2.5 mm is a rainy day (dry day otherwise)
HEAVY_RAIN_MM = 64.5             # IMD: lower bound of "heavy rain"
HOT_DAY_C = 40.0                 # IMD heatwave absolute threshold for plains (departure criterion needs normals)
SEVERE_HOT_DAY_C = 45.0
