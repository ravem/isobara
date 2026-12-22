# filepath: app/models.py
from datetime import datetime, timedelta
from math import isfinite
from typing import Literal
from zoneinfo import ZoneInfo
from pydantic import BaseModel, Field, PrivateAttr

ROME = ZoneInfo("Europe/Rome")
NAMES = {
    "icon_2i": "ItaliaMeteo ARPAE · ICON-2I",
    "meteoswiss_ch2": "MeteoSwiss · ICON-CH2",
    "ecmwf": "ECMWF · IFS 0,25°",
    "meteoblue": "Meteoblue",
    "icon_eu": "DWD · ICON-EU",
    "metno": "MET Norway · Locationforecast",
}


def number(x):
    try:
        n = float(x)
        return n if isfinite(n) and n > -900 else None
    except (ValueError, TypeError, OverflowError):
        return None


def days(now):
    return [(now.date() + timedelta(days=i)).isoformat() for i in range(5)]


def slots(now):
    start = now.replace(hour=0, minute=0, second=0, microsecond=0, fold=0)
    end = start + timedelta(days=5)
    return [
        datetime.fromtimestamp(t, ROME).strftime("%Y-%m-%dT%H:00")
        for t in range(int(start.timestamp()), int(end.timestamp()), 3600)
    ]


def indexed(times):
    counts = {}
    for t in times:
        n = counts.get(t, 0)
        yield t, n
        counts[t] = n + 1


class Condition(BaseModel):
    time: str
    code: int | None = None
    label: str | None = None
    icon: str | None = None
    probability: float | None = None
    probability_source: str | None = None
    precipitation_mm: float | None = None
    rain_mm: float | None = None
    snow_cm: float | None = None


class Hour(Condition):
    temperature: float | None = None
    apparent: float | None = None
    humidity: float | None = None
    cloud_cover: float | None = None
    wind_kmh: float | None = None
    wind_deg: float | None = None
    gust_kmh: float | None = None
    freezing_m: float | None = None
    period_hours: float | None = None


class Day(Condition):
    temp_min: float | None = None
    temp_max: float | None = None
    wind_max_kmh: float | None = None
    partial: bool = False


class Provider(BaseModel):
    id: str
    name: str
    status: Literal["ok", "error", "unconfigured", "out_of_domain"] = "ok"
    status_message: str = ""
    current: Hour | None = None
    hourly: list[Hour] = Field(default_factory=list)
    daily: list[Day] = Field(default_factory=list)


class Forecast(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    elevation: float | None
    updated_at: datetime
    timezone: str = "Europe/Rome"
    providers: list[Provider]
    dates: list[str]
    timeline: list[str]
    openrouter_configured: bool
    _summary_tasks = PrivateAttr(default_factory=dict)


def provider(pid, **data):
    return Provider(id=pid, name=NAMES[pid], **data)


def aligned(rows, times, cls):
    by_key = dict(zip(indexed(r.time for r in rows), rows))
    return [by_key.get(k) or cls(time=k[0]) for k in indexed(times)]


def complete(pid, now, hours, daily, current=None, note=""):
    hours = aligned(hours, slots(now), Hour)
    daily = aligned(daily, days(now), Day)
    if not any(h.temperature is not None for h in hours):
        if pid == "meteoswiss_ch2":
            return outside()
        return provider(pid, status="error", status_message="Temperature orarie non disponibili")
    if current is None:
        key = (now.strftime("%Y-%m-%dT%H:00"), now.fold)
        current = dict(zip(indexed(h.time for h in hours), hours)).get(key)
        if current and current.temperature is None:
            current = None
    return provider(pid, current=current, hourly=hours, daily=daily, status_message=note)


def outside():
    return provider(
        "meteoswiss_ch2",
        status="out_of_domain",
        status_message="Località fuori dal dominio geografico MeteoSwiss",
    )
