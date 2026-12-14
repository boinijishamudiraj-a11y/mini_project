"""FastAPI application.  Run:  uvicorn app.main:app --reload --port 8000   (from the backend/ folder)"""
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app import services as S

app = FastAPI(title="Climate Digital Twin API", version="1.0",
              description="IMD 2025 gridded rainfall / Tmax / Tmin, ML forecasts and the ACRI.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def call(fn, *a, **k):
    try:
        return fn(*a, **k)
    except S.BadRequest as e:
        raise HTTPException(status_code=422, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))


class SimulationRequest(BaseModel):
    state: str = "ALL"
    date: Optional[str] = None
    temp_delta: float = Field(0.0, description="°C added to Tmax and Tmin")
    rain_pct: float = Field(0.0, description="% change in rainfall")
    window_days: int = Field(1, description="average the result over the N days ending at `date`")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return call(S.meta)


@app.get("/api/overview")
def overview(state: str = "ALL", date: Optional[str] = None):
    return call(S.overview, state, date)


@app.get("/api/map")
def map_data(variable: str = "acri", date: Optional[str] = None):
    return call(S.map_data, variable, date)


@app.get("/api/geojson")
def geojson():
    return call(S.geojson)


@app.get("/api/timeseries")
def timeseries(variable: str = "rain", state: str = "ALL"):
    return call(S.timeseries, variable, state)


@app.get("/api/predictions")
def predictions(variable: str = "rain", state: str = "ALL"):
    return call(S.predictions, variable, state)


@app.get("/api/forecast")
def forecast(state: str = "ALL"):
    return call(S.forecast, state)


@app.get("/api/metrics")
def metrics():
    return call(S.metrics)


@app.get("/api/acri")
def acri(state: str = "ALL"):
    return call(S.acri_detail, state)


@app.get("/api/ranking")
def ranking(date: Optional[str] = None, variable: str = "acri"):
    return call(S.state_ranking, date, variable)


@app.post("/api/simulate")
def simulate(req: SimulationRequest):
    return call(S.simulate, req.state, req.date, req.temp_delta, req.rain_pct, req.window_days)


@app.get("/api/alerts")
def alerts(state: str = "ALL", date: Optional[str] = None):
    return call(S.alerts, state, date)


@app.get("/api/hazards")
def hazards():
    return call(S.hazards_summary)


@app.get("/api/reports/{kind}.csv")
def report(kind: str):
    return Response(content=call(S.report_csv, kind), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={kind}.csv"})
