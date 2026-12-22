# filepath: app/summary.py
import asyncio
import httpx
import json
from statistics import median
from time import monotonic
from .usage import amount, count, model_id

SYSTEM = """Sei un previsore che analizza esclusivamente il punto geografico selezionato
dall'utente: quello indicato da luogo, zona, coordinate e quota nei dati. Rispondi in
italiano con testo semplice, massimo 120 parole, due paragrafi. Fornisci soltanto il
bollettino finale per quel punto. Non parlare di altre località, città, regioni, coste,
mari o montagne diverse dal punto indicato, salvo ciò che i dati mostrano lì. Non
inventare nomi geografici: cita il luogo solo se compare nel campo luogo; altrimenti
scrivi "la località selezionata". Descrivi solo i fenomeni locali del punto (temperatura,
cielo, precipitazioni, neve, vento, zero termico, nebbia in quota) e l'evoluzione nei
giorni disponibili. Spiega l'accordo e le divergenze tra i modelli con pochi numeri
verificabili. Usa solo i dati forniti. Considera ICON-2I nel breve, ICON-CH2 nell'arco
alpino e in Pianura Padana, IFS per la tendenza, DWD ICON-EU per il vento. La risoluzione
da sola non garantisce accuratezza. Non confondere zero termico e quota neve. Non
inventare allerte, probabilità o dettagli temporali. Non contare Best Match come voto
indipendente. Ignora valori mancanti e giorni parziali per il confronto dei totali. Le
temperature sono in °C, le probabilità in percentuale, gli orari in Europe/Rome. La neve
Meteoblue è stimata. Dichiara i limiti con una sola fonte."""


def brief(f, place=None):
    place = place or {}
    result = dict(
        luogo=place.get("name") or None,
        zona=place.get("region") or None,
        lat=round(f.lat, 3),
        lon=round(f.lon, 3),
        quota_m=f.elevation,
        aggiornamento=f.updated_at.isoformat(),
        date=f.dates,
        colonne=[
            "cielo",
            "min_C",
            "max_C",
            "precipitazioni_mm",
            "neve_cm",
            "probabilita_%",
            "vento_max_kmh",
            "zero_termico_min_max_m",
        ],
        modelli={},
    )
    for p in f.providers:
        if p.status != "ok":
            continue
        detail = []
        current = p.current
        model = dict(giorni=detail)
        if current:
            model["ora"] = [current.label, current.temperature, "°C"]
        for d in p.daily:
            if d.partial or (d.temp_max is None and d.precipitation_mm is None):
                detail.append(None)
                continue
            hours = [h for h in p.hourly if h.time.startswith(d.time)]
            levels = [h.freezing_m for h in hours if h.freezing_m is not None]
            detail.append(
                [
                    d.label,
                    d.temp_min,
                    d.temp_max,
                    d.precipitation_mm,
                    d.snow_cm,
                    None if d.probability_source else d.probability,
                    d.wind_max_kmh,
                    [min(levels), max(levels)] if levels else None,
                ]
            )
            if d.time == f.dates[0]:
                peaks = [
                    h
                    for h in hours
                    if h.precipitation_mm and h.time > f.updated_at.strftime("%Y-%m-%dT%H:00")
                ]
                if peaks:
                    peak = max(peaks, key=lambda x: x.precipitation_mm)
                    model["picco_oggi_mm_fine_ora"] = [peak.precipitation_mm, peak.time[11:]]
        result["modelli"][p.name] = model
    return result


def numeric(f):
    entries = [p for p in f.providers if p.status == "ok"]
    if not entries:
        return "Nessun modello disponibile per questa località. Riprova tra qualche minuto."
    parts = []
    if len(entries) == 1:
        parts.append("Un solo modello disponibile. Manca il confronto tra fonti.")
    for i, date in enumerate(f.dates):
        rows = [p.daily[i] for p in entries if not p.daily[i].partial]
        maxima = [r.temp_max for r in rows if r.temp_max is not None]
        rain = [r.precipitation_mm for r in rows if r.precipitation_mm is not None]
        name = ["Oggi", "Domani"][i] if i < 2 else date[8:] + "/" + date[5:7]
        if i < 2 and maxima:
            text = f"{name} la massima mediana è di {median(maxima):.1f} °C"
            if len(maxima) > 1:
                text += f", con {max(maxima)-min(maxima):.1f} °C di scarto tra gli estremi"
            parts.append(text.replace(".", ",") + ".")
        if i == 0 and rain:
            if len(rain) > 1 and max(rain) != min(rain):
                line = f"Gli accumuli previsti variano da {min(rain):.1f} a {max(rain):.1f} mm"
            else:
                line = f"Accumulo previsto di {rain[0]:.1f} mm"
            parts.append(line.replace(".", ",") + ".")
        if i == 4 and maxima:
            parts.append(
                f"Il {name} la massima mediana è di {median(maxima):.1f} °C".replace(".", ",") + "."
            )
    return " ".join(parts) or "Copertura giornaliera incompleta. Consulta i campioni orari."


MODEL = "openrouter/free"
URL = "https://openrouter.ai/api/v1/chat/completions"
REFERER = "https://github.com/ravem/isobara"
TITLE = "Isobara Meteo"


async def summarize(client, forecast, config, usage, place=None):
    def fallback(status):
        return dict(source="numeric", text=numeric(forecast), status=status)

    if not any(p.status == "ok" for p in forecast.providers):
        return fallback("no_data")
    key = config["OPENROUTER_API_KEY"]
    if not key:
        return fallback("unconfigured")
    row = usage.reserve(forecast)
    if row["kind"] == "blocked":
        return fallback(row["status"])

    started = monotonic()
    status = "error"
    model = config.get("OPENROUTER_MODEL") or MODEL
    try:
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {
                    "role": "user",
                    "content": json.dumps(
                        brief(forecast, place), ensure_ascii=False, separators=(",", ":")
                    ),
                },
            ],
            "max_tokens": 3000,
            "reasoning": {"enabled": False, "exclude": True},
            "stream": False,
        }
        if model == MODEL:
            body["provider"] = {"max_price": {"prompt": 0, "completion": 0}}
        async with asyncio.timeout(60):
            response = await client.post(
                URL,
                headers={
                    "Authorization": "Bearer " + key,
                    "HTTP-Referer": REFERER,
                    "X-Title": TITLE,
                },
                json=body,
                timeout=60.0,
                follow_redirects=False,
            )
        row["http"] = response.status_code
        if response.status_code == 429:
            usage.pause(response.headers.get("Retry-After"))
            status = "quota"
        elif response.status_code in (401, 403):
            status = "access"
        elif response.status_code in (402, 404, 503):
            status = "unavailable"
        elif response.is_success:
            data = response.json()
            row["model"] = model_id(data.get("model"), key)
            stats = data.get("usage") or {}
            row["input"] = count(stats.get("prompt_tokens"))
            row["output"] = count(stats.get("completion_tokens"))
            row["tokens"] = count(stats.get("total_tokens"))
            if row["tokens"] is None and None not in (row["input"], row["output"]):
                row["tokens"] = row["input"] + row["output"]
            row["cost"] = amount(stats.get("cost"))
            choice = (data.get("choices") or [{}])[0]
            text = (choice.get("message") or {}).get("content")
            if (
                data.get("error")
                or choice.get("finish_reason") != "stop"
                or not isinstance(text, str)
                or not text.strip()
            ):
                status = "incomplete"
            elif key in text or "sk-or-" in text.lower():
                status = "error"
            else:
                status = "ok"
                return dict(
                    source="openrouter", model=row["model"] or model, text=text.strip(), status=status
                )
    except (TimeoutError, httpx.TimeoutException):
        status = "timeout"
    except Exception:
        status = "error"
    finally:
        usage.finish(row, status, started)
    return fallback(status)
