# filepath: app/providers.py
import asyncio
import math
from collections import Counter
from datetime import datetime
import httpx

from .codes import MB_DAY, MB_HOUR, describe
from .models import Day, Forecast, Hour, ROME, complete, days, indexed, number, outside, provider, slots

OM = "https://api.open-meteo.com/v1/forecast"
METNO = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
METNO_UA = "IsobaraMeteo/1.0 (+https://github.com/ravem/isobara)"
METNO_SYMBOLS = {
    "clearsky": ("Sereno", "clear"),
    "fair": ("Poco nuvoloso", "partly_cloudy"),
    "partlycloudy": ("Parzialmente nuvoloso", "partly_cloudy"),
    "cloudy": ("Coperto", "cloudy"),
    "fog": ("Nebbia", "fog"),
    "lightrain": ("Pioggia debole", "rain"),
    "rain": ("Pioggia", "rain"),
    "heavyrain": ("Pioggia forte", "heavy_rain"),
    "lightrainshowers": ("Rovesci deboli", "rain"),
    "rainshowers": ("Rovesci", "rain"),
    "heavyrainshowers": ("Rovesci violenti", "heavy_rain"),
    "lightsleet": ("Nevischio debole", "sleet"),
    "sleet": ("Nevischio", "sleet"),
    "heavysleet": ("Nevischio intenso", "sleet"),
    "lightsnow": ("Neve debole", "snow"),
    "snow": ("Neve", "snow"),
    "heavysnow": ("Neve intensa", "snow"),
    "lightsnowshowers": ("Rovesci di neve", "snow"),
    "snowshowers": ("Rovesci di neve", "snow"),
    "heavysnowshowers": ("Rovesci di neve intensa", "snow"),
    "lightrainandthunder": ("Pioggia debole e temporali", "thunderstorm"),
    "rainandthunder": ("Pioggia e temporali", "thunderstorm"),
    "heavyrainandthunder": ("Forte pioggia e temporali", "thunderstorm"),
    "sleetandthunder": ("Nevischio e temporali", "thunderstorm"),
    "snowandthunder": ("Neve e temporali", "thunderstorm"),
    "rainshowersandthunder": ("Rovesci e temporali", "thunderstorm"),
    "snowshowersandthunder": ("Rovesci di neve e temporali", "thunderstorm"),
}
MODELS = {
    "icon_2i": "italia_meteo_arpae_icon_2i",
    "meteoswiss_ch2": "meteoswiss_icon_ch2",
    "ecmwf": "ecmwf_ifs025",
    "icon_eu": "icon_eu",
}
CURRENT = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,"
    "snowfall,weather_code,cloud_cover,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
)
HOURLY = CURRENT.replace("precipitation,", "precipitation_probability,precipitation,").replace(
    "wind_gusts_10m", "freezing_level_height"
)
DAILY = (
    "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,rain_sum,"
    "snowfall_sum,precipitation_probability_max,wind_speed_10m_max"
)
TIMEOUT = 10.0


def value(obj, key, i=None):
    v = obj.get(key)
    if i is not None:
        v = v[i] if isinstance(v, list) and i < len(v) else None
    return number(v)


def series(data, group, key):
    block = data.get(group) or {}
    return {k: value(block, key, i) for i, k in enumerate(indexed(block.get("time", [])))}


def open_meteo(pid, data, aux, now):
    by_hour = series(aux, "hourly", "precipitation_probability")
    by_day = series(aux, "daily", "precipitation_probability_max")
    h, d = data.get("hourly") or {}, data.get("daily") or {}

    def hour(block, t, i=None, occurrence=0):
        get = lambda k: value(block, k, i)
        temp = get("temperature_2m")
        if temp is None:
            return Hour(time=t)
        prob = get("precipitation_probability")
        source = None
        if prob is None and i is not None:
            prob = by_hour.get((t, occurrence))
            if prob is not None:
                source = "Open-Meteo Best Match"
        return Hour(
            time=t,
            temperature=temp,
            apparent=get("apparent_temperature"),
            humidity=get("relative_humidity_2m"),
            precipitation_mm=get("precipitation"),
            rain_mm=get("rain"),
            snow_cm=get("snowfall"),
            cloud_cover=get("cloud_cover"),
            wind_kmh=get("wind_speed_10m"),
            wind_deg=get("wind_direction_10m"),
            gust_kmh=get("wind_gusts_10m"),
            freezing_m=get("freezing_level_height"),
            probability=prob,
            probability_source=source,
            period_hours=1 if i is not None else (get("interval") or 900) / 3600,
            **describe(get("weather_code")),
        )

    hours = [hour(h, t, i, n) for i, (t, n) in enumerate(indexed(h.get("time", [])))]
    daily = []
    timeline = slots(now)
    for i, t in enumerate(d.get("time", [])):
        get = lambda k: value(d, k, i)
        count = sum(x.time.startswith(t) and x.temperature is not None for x in hours)
        if not count:
            continue
        partial = count < sum(x.startswith(t) for x in timeline)
        prob = get("precipitation_probability_max")
        source = None
        if prob is None and not partial:
            prob = by_day.get((t, 0))
            if prob is not None:
                source = "Open-Meteo Best Match"
        daily.append(
            Day(
                time=t,
                temp_max=get("temperature_2m_max"),
                temp_min=get("temperature_2m_min"),
                rain_mm=get("rain_sum"),
                snow_cm=get("snowfall_sum"),
                partial=partial,
                precipitation_mm=get("precipitation_sum"),
                probability=prob,
                probability_source=source,
                wind_max_kmh=get("wind_speed_10m_max"),
                **describe(get("weather_code")),
            )
        )
    c = data.get("current") or {}
    current = hour(c, c["time"]) if c.get("time") and value(c, "temperature_2m") is not None else None
    note = "Orizzonte max 72h" if pid == "icon_2i" else ""
    return complete(pid, now, hours, daily, current, note)


def speed(v, unit):
    if v is None:
        return None
    unit = str(unit).lower().replace("*", "").replace(" ", "")
    if unit in ("ms-1", "m/s", "mps", "ms⁻¹", "ms^-1"):
        return round(v * 3.6, 2)
    if unit in ("kmh", "km/h", "kmh-1", "kph", "kmh⁻¹"):
        return round(v, 2)
    return None


def meteoblue(data, now):
    unit = (data.get("units") or {}).get("windspeed", "ms-1")
    hours, daily = [], []
    for group, table in [("data_1h", MB_HOUR), ("data_day", MB_DAY)]:
        block = data.get(group) or {}
        for i, t in enumerate(block.get("time", [])):
            get = lambda k: value(block, k, i)
            p, f = get("precipitation"), get("snowfraction")
            rain = snow = None
            if p == 0:
                rain = snow = 0
            elif p is not None and f is not None and 0 <= f <= 1:
                snow, rain = round(p * f, 2), round(p * (1 - f), 2)
            prob = get("precipitation_probability")
            base = dict(
                probability=prob if prob is not None else get("precipitationprobability"),
                precipitation_mm=p,
                snow_cm=snow,
                rain_mm=rain,
                **describe(get("pictocode"), table),
            )
            if group == "data_1h":
                dt = datetime.fromisoformat(t)
                if dt.tzinfo:
                    dt = dt.astimezone(ROME)
                hours.append(
                    Hour(
                        time=dt.strftime("%Y-%m-%dT%H:00"),
                        temperature=get("temperature"),
                        apparent=get("felttemperature"),
                        wind_kmh=speed(get("windspeed"), unit),
                        wind_deg=get("winddirection"),
                        humidity=get("relativehumidity"),
                        period_hours=1,
                        **base,
                    )
                )
            else:
                daily.append(
                    Day(
                        time=t[:10],
                        temp_max=get("temperature_max"),
                        temp_min=get("temperature_min"),
                        wind_max_kmh=speed(get("windspeed_max"), unit),
                        **base,
                    )
                )
    return complete("meteoblue", now, hours, daily, note="Neve fresca stimata con rapporto 10:1")


def metno_symbol(raw):
    base = str(raw or "").strip().lower()
    for suffix in ("_day", "_night", "_polartwilight"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    return METNO_SYMBOLS.get(base, (None, None))


def metno(data, now):
    props = data.get("properties") if isinstance(data, dict) else None
    rows = (props or {}).get("timeseries") or []
    hours = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("time"), str):
            continue
        try:
            dt = datetime.fromisoformat(row["time"].replace("Z", "+00:00")).astimezone(ROME)
        except ValueError:
            continue
        block = row.get("data") or {}
        details = (block.get("instant") or {}).get("details") or {}
        n1 = block.get("next_1_hours") or {}
        n1_details = n1.get("details") or {}
        symbol = (n1.get("summary") or {}).get("symbol_code")
        label, icon = metno_symbol(symbol)
        wind = number(details.get("wind_speed"))
        hours.append(
            Hour(
                time=dt.strftime("%Y-%m-%dT%H:00"),
                temperature=number(details.get("air_temperature")),
                humidity=number(details.get("relative_humidity")),
                cloud_cover=number(details.get("cloud_area_fraction")),
                wind_kmh=None if wind is None else round(wind * 3.6, 2),
                wind_deg=number(details.get("wind_from_direction")),
                gust_kmh=(
                    None
                    if number(details.get("wind_speed_of_gust")) is None
                    else round(number(details.get("wind_speed_of_gust")) * 3.6, 2)
                ),
                precipitation_mm=number(n1_details.get("precipitation_amount")),
                period_hours=1,
                label=label,
                icon=icon,
            )
        )
    buckets = {}
    for h in hours:
        if h.temperature is None:
            continue
        bucket = buckets.setdefault(h.time[:10], {"t": [], "p": 0.0, "pm": False, "w": [], "i": Counter()})
        bucket["t"].append(h.temperature)
        if h.precipitation_mm is not None:
            bucket["p"] += h.precipitation_mm
            bucket["pm"] = True
        if h.wind_kmh is not None:
            bucket["w"].append(h.wind_kmh)
        if h.icon:
            bucket["i"][(h.label, h.icon)] += 1
    daily = []
    for day, bucket in buckets.items():
        label, icon = bucket["i"].most_common(1)[0][0] if bucket["i"] else (None, None)
        daily.append(
            Day(
                time=day,
                temp_max=max(bucket["t"]),
                temp_min=min(bucket["t"]),
                precipitation_mm=round(bucket["p"], 1) if bucket["pm"] else None,
                wind_max_kmh=max(bucket["w"]) if bucket["w"] else None,
                label=label,
                icon=icon,
            )
        )
    return complete("metno", now, hours, daily, note="Modello globale MET Norway")


async def request(client, method, url, allow_list=False, **kwargs):
    async with asyncio.timeout(TIMEOUT):
        result = await client.request(method, url, timeout=TIMEOUT, **kwargs)
        result.raise_for_status()
        data = result.json()
        if allow_list:
            if not isinstance(data, (dict, list)):
                raise ValueError("Risposta errata")
        elif not isinstance(data, dict) or data.get("error"):
            raise ValueError("Risposta errata")
        return data


def failure(pid, exc):
    msg = "Risposta assente o non valida"
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 400 and pid == "meteoswiss_ch2":
            return outside()
        msg = {
            401: "Chiave API non valida",
            403: "Accesso negato o chiave non valida",
            429: "Limite di richieste raggiunto",
        }.get(code, f"Errore HTTP {code}")
    elif isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        msg = "Tempo di attesa superato (10 s)"
    elif isinstance(exc, httpx.RequestError):
        msg = "Connessione al servizio non riuscita"
    return provider(pid, status="error", status_message=msg)


async def collect(client, lat, lon, elevation, settings):
    now = datetime.now(ROME)
    params = dict(latitude=lat, longitude=lon, timezone="Europe/Rome", forecast_days=5)
    common = dict(current=CURRENT, hourly=HOURLY, daily=DAILY)
    calls = {
        pid: request(client, "GET", OM, params=dict(params, models=model, **common))
        for pid, model in MODELS.items()
    }
    calls["aux"] = request(
        client,
        "GET",
        OM,
        params=dict(params, hourly="precipitation_probability", daily="precipitation_probability_max"),
    )
    metno_ua = settings.get("MET_NO_USER_AGENT") or METNO_UA
    calls["metno"] = request(
        client,
        "GET",
        METNO,
        params=dict(lat=round(lat, 4), lon=round(lon, 4)),
        headers={"User-Agent": metno_ua},
    )
    if settings["METEOBLUE_API_KEY"]:
        mb = dict(
            lat=lat,
            lon=lon,
            apikey=settings["METEOBLUE_API_KEY"],
            format="json",
            tz="Europe/Rome",
            forecast_days=5,
        )
        if elevation is not None:
            mb["asl"] = int(elevation)
        calls["meteoblue"] = request(
            client, "GET", "https://my.meteoblue.com/packages/basic-1h_basic-day", params=mb
        )
    raw = dict(zip(calls, await asyncio.gather(*calls.values(), return_exceptions=True)))
    if elevation is None:
        elevation = next(
            (
                value(r, "elevation")
                for key, r in raw.items()
                if key in (*MODELS, "aux") and isinstance(r, dict) and value(r, "elevation") is not None
            ),
            None,
        )
    aux = raw["aux"] if isinstance(raw["aux"], dict) else {}
    result = []
    for pid in (*MODELS, "meteoblue", "metno"):
        reply = raw.get(pid)
        try:
            if pid == "meteoblue" and not settings["METEOBLUE_API_KEY"]:
                item = provider(pid, status="unconfigured", status_message="Chiave API non configurata")
            elif pid not in raw:
                item = provider(pid, status="unconfigured", status_message="Chiave API non configurata")
            elif isinstance(reply, BaseException):
                item = failure(pid, reply)
            elif pid in MODELS:
                try:
                    item = open_meteo(pid, reply, aux, now)
                except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                    item = open_meteo(pid, reply, {}, now)
            elif pid == "metno":
                item = metno(reply, now)
            else:
                item = meteoblue(reply, now)
        except Exception as exc:
            item = failure(pid, exc)
        result.append(item)
    return Forecast(
        lat=lat,
        lon=lon,
        elevation=elevation,
        updated_at=now,
        dates=days(now),
        timeline=slots(now),
        providers=result,
        openrouter_configured=bool(settings["OPENROUTER_API_KEY"]),
    )
