# filepath: app/main.py
import asyncio
import os
import re
import ssl
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from time import monotonic

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .models import Forecast, ROME, number
from .providers import collect, request
from .summary import summarize
from .usage import Usage

STATIC = Path(__file__).parent / "static"
load_dotenv(STATIC.parents[1] / ".env")
CONFIG = {
    k: os.getenv(k, "").strip()
    for k in (
        "METEOBLUE_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENROUTER_DAILY_LIMIT",
        "OPENROUTER_MODEL",
        "SUMMARY_TTL",
        "MET_NO_USER_AGENT",
    )
}
CONFIG["OPENROUTER_DAILY_LIMIT"] = CONFIG["OPENROUTER_DAILY_LIMIT"] or "40"
CONFIG["OPENROUTER_MODEL"] = CONFIG["OPENROUTER_MODEL"] or "openrouter/free"
CONFIG["SUMMARY_TTL"] = CONFIG["SUMMARY_TTL"] or "3600"
CONFIG["MET_NO_USER_AGENT"] = CONFIG["MET_NO_USER_AGENT"] or "IsobaraMeteo/1.0 (+https://github.com/ravem/isobara)"


GEOCODE_OM = "https://geocoding-api.open-meteo.com/v1/search"
PHOTON = "https://photon.komoot.io/api/"
ELEVATION = "https://api.open-meteo.com/v1/elevation"
POI_SKIP = {
    "defibrillator",
    "bench",
    "waste_basket",
    "picnic_table",
    "bus_stop",
    "parking",
    "bicycle_parking",
    "post_box",
    "drinking_water",
    "guidepost",
}


class Cache:
    def __init__(self, ttl=1200):
        self.ttl = ttl
        self.entries = {}

    def get(self, key):
        now = monotonic()
        today = datetime.now(ROME).date()
        for k, (end, item) in list(self.entries.items()):
            if now >= end or item.updated_at.date() != today:
                del self.entries[k]
        entry = self.entries.get(key)
        return entry[1] if entry else None

    def put(self, key, item):
        self.get(key)
        self.entries.pop(key, None)
        if len(self.entries) >= 128:
            del self.entries[next(iter(self.entries))]
        self.entries[key] = monotonic() + self.ttl, item


class SummaryCache:
    """Cache separata per le risposte OpenRouter, con TTL indipendente dalle previsioni."""

    def __init__(self, ttl=3600, limit=128):
        self.ttl = ttl
        self.limit = limit
        self.entries = {}

    def get(self, key):
        now = monotonic()
        for k, (end, item) in list(self.entries.items()):
            if now >= end:
                del self.entries[k]
        entry = self.entries.get(key)
        return entry[1] if entry else None

    def put(self, key, item):
        if self.ttl <= 0:
            return
        self.get(key)
        self.entries.pop(key, None)
        while len(self.entries) >= self.limit:
            del self.entries[next(iter(self.entries))]
        self.entries[key] = monotonic() + self.ttl, item


@asynccontextmanager
async def lifespan(app):
    app.state.cache = Cache(max(0, int(os.getenv("CACHE_TTL", "1200"))))
    app.state.summaries = SummaryCache(max(0, int(os.getenv("SUMMARY_TTL") or CONFIG["SUMMARY_TTL"])))
    app.state.geocode_cache = SummaryCache(max(0, int(os.getenv("GEOCODE_TTL", "600"))))
    app.state.pending = {}
    tls = ssl.create_default_context()
    try:
        external = httpx.AsyncClient(timeout=10.0, verify=tls)
    except ImportError:
        # Un proxy SOCKS globale può richiedere estensioni assenti. Tutti i provider usano HTTPS.
        proxy = os.getenv("https_proxy") or os.getenv("HTTPS_PROXY")
        external = httpx.AsyncClient(
            timeout=10.0,
            verify=tls,
            trust_env=False,
            proxy=proxy if proxy and proxy.startswith(("https://", "http://")) else None,
        )
    async with external as client:
        app.state.client = client
        app.state.usage = Usage(CONFIG["OPENROUTER_DAILY_LIMIT"])
        yield


app = FastAPI(
    title="Isobara",
    version="1.2.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.exception_handler(Exception)
async def unhandled(request, exc):
    return JSONResponse({"detail": "Errore interno del server"}, status_code=500)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(STATIC / "index.html")


def open_meteo_places(data):
    results = []
    for item in (data.get("results") if isinstance(data, dict) else None) or []:
        if not isinstance(item, dict):
            continue
        lat, lon = number(item.get("latitude")), number(item.get("longitude"))
        if lat is None or lon is None or not item.get("name"):
            continue
        results.append(
            dict(
                name=item["name"],
                admin1=item.get("admin1") or "",
                admin2=item.get("admin2") or "",
                country_code=(item.get("country_code") or "").upper(),
                latitude=lat,
                longitude=lon,
                elevation=number(item.get("elevation")),
            )
        )
    return results


def photon_places(data):
    results = []
    features = data.get("features") if isinstance(data, dict) else None
    for item in features or []:
        if not isinstance(item, dict):
            continue
        props = item.get("properties") or {}
        geometry = item.get("geometry") or {}
        coords = geometry.get("coordinates") or []
        if not isinstance(props, dict) or not isinstance(coords, list) or len(coords) < 2:
            continue
        name = (props.get("name") or "").strip()
        kind = props.get("osm_value") or ""
        if not name or kind in POI_SKIP:
            continue
        lon, lat = number(coords[0]), number(coords[1])
        if lat is None or lon is None:
            continue
        admin2 = (
            props.get("city")
            or props.get("town")
            or props.get("village")
            or props.get("municipality")
            or props.get("county")
            or ""
        )
        results.append(
            dict(
                name=name,
                admin1=props.get("state") or "",
                admin2=admin2,
                country_code=(props.get("countrycode") or props.get("country_code") or "").upper(),
                latitude=round(lat, 5),
                longitude=round(lon, 5),
                elevation=None,
                kind=kind or None,
                source="osm",
            )
        )
    return results


async def add_elevations(client, places):
    pending = [p for p in places if p.get("elevation") is None]
    if not pending:
        return places
    try:
        data = await request(
            client,
            "GET",
            ELEVATION,
            params=dict(
                latitude=",".join(str(p["latitude"]) for p in pending),
                longitude=",".join(str(p["longitude"]) for p in pending),
            ),
        )
        values = data.get("elevation") or []
        for place, value in zip(pending, values):
            place["elevation"] = number(value)
    except Exception:
        pass
    return places


@app.get("/api/geocode")
async def geocode(q: str = Query(min_length=1, max_length=120)):
    query = " ".join(q.split())
    if not query:
        return []
    cache_key = query.lower()
    cached = app.state.geocode_cache.get(cache_key)
    if cached is not None:
        return cached
    ua = CONFIG.get("MET_NO_USER_AGENT") or "IsobaraMeteo/1.0 (+https://github.com/ravem/isobara)"
    results, failed = [], 0
    try:
        data = await request(
            app.state.client,
            "GET",
            GEOCODE_OM,
            params=dict(name=query, count=10, language="it", format="json"),
        )
        results.extend(open_meteo_places(data))
    except Exception:
        failed += 1
    try:
        data = await request(
            app.state.client,
            "GET",
            PHOTON,
            allow_list=True,
            params=dict(q=query, limit=6),
            headers={"User-Agent": ua},
        )
        results.extend(photon_places(data))
    except Exception:
        failed += 1
    if failed == 2 and not results:
        raise HTTPException(503, "Ricerca temporaneamente non disponibile. Usa la mappa.")
    merged, seen = [], set()
    ordered = sorted(results, key=lambda x: x["country_code"] != "IT")
    for item in ordered:
        key = (round(item["latitude"], 3), round(item["longitude"], 3), item["name"].lower())
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
        if len(merged) >= 10:
            break
    await add_elevations(app.state.client, merged)
    if merged:
        app.state.geocode_cache.put(cache_key, merged)
    return merged


async def retrieve(lat, lon, elevation, refresh=False):
    key = round(lat, 2), round(lon, 2)
    state = app.state
    item = state.cache.get(key)
    if item is not None and not refresh:
        return item
    if key in state.pending:
        return await asyncio.shield(state.pending[key])

    async def load():
        try:
            item = await collect(state.client, lat, lon, elevation, CONFIG)
            if any(p.status == "ok" for p in item.providers):
                state.cache.put(key, item)
            else:
                state.cache.entries.pop(key, None)
            return item
        finally:
            state.pending.pop(key, None)

    state.pending[key] = asyncio.create_task(load())
    return await asyncio.shield(state.pending[key])


@app.get("/api/forecast", response_model=Forecast)
async def forecast(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    elevation: float | None = Query(None, ge=-500, le=9000),
    refresh: bool = False,
):
    return await retrieve(lat, lon, elevation, refresh)


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    elevation: float | None = Field(default=None, ge=-500, le=9000)
    name: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)


@app.post("/api/summary")
async def summary(point: Point):
    item = await retrieve(point.lat, point.lon, point.elevation)
    # La sintesi è legata al punto e al nome scelto. Schede simultanee condividono la
    # chiamata e la cancellazione di una non interrompe le altre.
    usage = app.state.usage
    place = dict(
        name=(point.name or "").strip()[:120] or None,
        region=(point.region or "").strip()[:120] or None,
    )
    place_key = (place["name"] or "").lower()
    key = round(point.lat, 2), round(point.lon, 2), place_key
    stored = app.state.summaries.get(key)
    if stored is not None:
        usage.begin(item, "cache", "reused")
        return dict(stored, reused=True)
    task = item._summary_tasks.get(place_key)
    reused = task is not None
    if not reused:
        task = item._summary_tasks[place_key] = asyncio.create_task(
            summarize(app.state.client, item, CONFIG, usage, place)
        )
    else:
        usage.begin(item, "cache" if task.done() else "shared", "reused")
    result = await asyncio.shield(task)
    if result.get("source") == "openrouter" and result.get("status") == "ok":
        app.state.summaries.put(key, result)
    return dict(result, reused=reused)


@app.get("/api/usage")
async def usage():
    return JSONResponse(
        app.state.usage.snapshot(bool(CONFIG["OPENROUTER_API_KEY"])),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/usage/key")
async def account():
    info = await app.state.usage.account(app.state.client, CONFIG["OPENROUTER_API_KEY"])
    return JSONResponse(info, headers={"Cache-Control": "no-store"})


@app.get("/api/radar")
async def radar():
    try:
        data = await request(
            app.state.client, "GET", "https://api.rainviewer.com/public/weather-maps.json"
        )
        host = data["host"].rstrip("/")
        if not re.fullmatch(r"https://[a-z0-9.-]+\.rainviewer\.com", host):
            raise ValueError("Host radar")
        frames = [
            dict(time=int(f["time"]), path=f["path"])
            for f in data["radar"]["past"]
            if re.fullmatch(r"/v2/radar/[A-Za-z0-9_/-]+", f["path"])
        ]
        if frames:
            return dict(host=host, frames=frames, status="ok")
    except Exception:
        pass
    return dict(status="error", frames=[], status_message="Radar non disponibile. Puoi usare la mappa.")
