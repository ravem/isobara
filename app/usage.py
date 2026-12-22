# filepath: app/usage.py
import asyncio
import math
import re
from collections import Counter, deque
from datetime import datetime, timezone, timedelta
from time import monotonic

KEY_URL = "https://openrouter.ai/api/v1/key"


def utcnow():
    return datetime.now(timezone.utc)


def amount(value):
    if type(value) in (float, int) and 0 <= value <= 1e15 and math.isfinite(value):
        return value
    return None


def count(value):
    return value if type(value) is int and amount(value) is not None else None


def model_id(value, key):
    if (
        isinstance(value, str)
        and re.fullmatch(r"[a-zA-Z0-9._:/-]{1,140}", value)
        and "sk-or-" not in value.lower()
        and (not key or key not in value)
    ):
        return value
    return None


class Usage:
    """Stato per processo. I totali del giorno non dipendono dalla rotazione del registro."""

    def __init__(self, limit):
        try:
            self.limit = min(40, max(0, int(limit)))
        except (ValueError, TypeError):
            self.limit = 0
        self.started = utcnow()
        self.date = self.started.date()
        self.pause_until = 0
        self.events = deque(maxlen=100)
        self.totals = Counter()
        self.remote = None
        self.next_check = 0
        self.lock = asyncio.Lock()

    def roll(self):
        day = utcnow().date()
        if self.date != day:
            self.date = day
            self.totals.clear()
            self.pause_until = self.next_check = 0
            self.remote = None

    def begin(self, f, kind, status):
        self.roll()
        row = dict(
            time=utcnow().isoformat(),
            lat=round(f.lat, 2),
            lon=round(f.lon, 2),
            kind=kind,
            status=status,
            http=None,
            duration_ms=None,
            model=None,
            input=None,
            output=None,
            tokens=None,
            cost=None,
        )
        self.events.appendleft(row)
        self.totals[kind] += 1
        return row

    def reserve(self, f):
        # Controllo e prenotazione avvengono senza await nello stesso ciclo di eventi.
        self.roll()
        if self.totals["request"] >= self.limit:
            return self.begin(f, "blocked", "limit")
        if monotonic() < self.pause_until:
            return self.begin(f, "blocked", "quota")
        return self.begin(f, "request", "pending")

    def finish(self, row, status, start):
        row.update(status=status, duration_ms=round((monotonic() - start) * 1000))
        self.roll()
        self.next_check = 0
        if row["time"][:10] != self.date.isoformat():
            return
        self.totals["ok" if status == "ok" else "failed"] += 1
        for field in ("tokens", "input", "output"):
            if row[field] is not None:
                self.totals[field] += row[field]
        if row["tokens"] is None:
            self.totals["missing"] += 1

    def pause(self, seconds):
        try:
            delay = int(seconds)
        except (ValueError, TypeError):
            delay = 300
        self.pause_until = monotonic() + min(86400, max(60, delay))

    def snapshot(self, configured):
        self.roll()
        reset = datetime.combine(self.date + timedelta(days=1), datetime.min.time(), timezone.utc)
        counts = {
            k: self.totals[k]
            for k in (
                "request",
                "ok",
                "failed",
                "cache",
                "shared",
                "blocked",
                "tokens",
                "input",
                "output",
                "missing",
                "checks",
            )
        }
        return dict(
            configured=configured,
            limit=self.limit,
            started=self.started.isoformat(),
            reset=reset.isoformat(),
            totals=counts,
            events=list(self.events),
            remaining=max(0, self.limit - counts["request"]),
            cooldown=max(0, math.ceil(self.pause_until - monotonic())),
        )

    async def account(self, client, key):
        """Espone solo contatori numerici. Non inoltra etichette, identificativi o errori grezzi."""
        if not key:
            return {"status": "unconfigured"}
        async with self.lock:
            self.roll()
            if self.remote and monotonic() < self.next_check:
                return self.remote
            self.totals["checks"] += 1
            result = {"status": "error", "checked": utcnow().isoformat()}
            try:
                async with asyncio.timeout(10):
                    r = await client.get(
                        KEY_URL,
                        headers={"Authorization": "Bearer " + key},
                        timeout=10.0,
                        follow_redirects=False,
                    )
                if r.status_code in (401, 403):
                    result["status"] = "access"
                elif r.status_code == 429:
                    result["status"] = "quota"
                else:
                    r.raise_for_status()
                    d = r.json()["data"]
                    daily = d.get("free_model_daily_requests") or {}
                    result.update(
                        status="ok",
                        used=count(daily.get("used")),
                        limit=count(daily.get("limit")),
                        remaining=count(daily.get("remaining")),
                        daily_cost=amount(d.get("usage_daily")),
                        monthly_cost=amount(d.get("usage_monthly")),
                    )
            except Exception:
                pass
            self.remote = result
            self.next_check = monotonic() + 60
            return result
