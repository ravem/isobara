# filepath: tests/test_app.py
import asyncio
import json
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from app.codes import MB_DAY, MB_HOUR
from app.main import CONFIG, Cache, app, lifespan
from app.models import ROME, slots
from app.providers import MODELS, metno, meteoblue, open_meteo
from app.summary import URL
from app.usage import Usage, KEY_URL

NOW = datetime(2026, 2, 4, 12, 20, tzinfo=ROME)
CONFIG_TEST = dict(
    METEOBLUE_API_KEY="",
    OPENROUTER_API_KEY="",
    OPENROUTER_DAILY_LIMIT="40",
)


def om(now, n=48):
    times = slots(now)[:n]
    dates = list(dict.fromkeys(t[:10] for t in times))
    return dict(
        elevation=741,
        hourly=dict(
            time=times,
            temperature_2m=[-2] * n,
            precipitation_probability=[None] * n,
            rain=[0],
            weather_code=[71] * n,
        ),
        daily=dict(
            time=dates,
            temperature_2m_max=[3] * len(dates),
            temperature_2m_min=[-4] * len(dates),
            precipitation_sum=[10] * len(dates),
        ),
    )


def metno_payload(now, n=48):
    times = slots(now)[:n]
    return {
        "properties": {
            "timeseries": [
                {
                    "time": t + ":00Z",
                    "data": {
                        "instant": {
                            "details": {
                                "air_temperature": 5.0,
                                "relative_humidity": 80.0,
                                "cloud_area_fraction": 90.0,
                                "wind_speed": 3.0,
                                "wind_from_direction": 180.0,
                            }
                        },
                        "next_1_hours": {
                            "summary": {"symbol_code": "lightrain_day"},
                            "details": {"precipitation_amount": 0.5},
                        },
                    },
                }
                for t in times
            ]
        }
    }


class Mapping(unittest.TestCase):
    def test_padding_and_probability(self):
        raw = om(NOW)
        raw["hourly"]["precipitation_probability"][0] = 0
        aux = om(NOW, 120)
        aux["hourly"]["precipitation_probability"] = [70] * 120
        aux["daily"]["precipitation_probability_max"] = [80] * 5
        p = open_meteo("icon_2i", raw, aux, NOW)
        self.assertEqual(len(p.hourly), 120)
        self.assertEqual(len(p.daily), 5)
        self.assertEqual(p.hourly[0].probability, 0)
        self.assertEqual(p.hourly[1].probability, 70)
        self.assertEqual(p.daily[0].probability, 80)
        self.assertEqual(p.hourly[0].icon, "snow")
        self.assertIsNone(p.hourly[1].rain_mm)
        self.assertIsNone(p.hourly[48].probability)
        self.assertIsNone(p.daily[-1].temp_max)
        self.assertIsNone(p.daily[-1].probability)

    def test_domain_and_partial(self):
        raw = om(NOW, 26)
        self.assertTrue(open_meteo("icon_2i", raw, {}, NOW).daily[1].partial)
        raw["hourly"]["temperature_2m"] = [None] * 26
        p = open_meteo("meteoswiss_ch2", raw, {}, NOW)
        self.assertEqual(p.status, "out_of_domain")
        self.assertEqual(p.status_message, "Località fuori dal dominio geografico MeteoSwiss")

    def test_dst(self):
        self.assertEqual(len(slots(datetime(2026, 3, 29, tzinfo=ROME))), 119)
        now = datetime(2026, 10, 25, 2, tzinfo=ROME, fold=1)
        self.assertEqual(len(slots(now)), 121)
        raw = om(now, 121)
        raw["hourly"]["temperature_2m"][3] = 9
        self.assertEqual(open_meteo("ecmwf", raw, {}, now).current.temperature, 9)

    def test_meteoblue(self):
        self.assertTrue(set(range(1, 36)) <= MB_HOUR.keys())
        self.assertTrue(set(range(1, 18)) <= MB_DAY.keys())
        raw = dict(
            units=dict(windspeed="ms-1"),
            data_1h=dict(
                time=["2026-02-04 12:00"],
                temperature=[2],
                felttemperature=[-3],
                precipitation=[4],
                snowfraction=[0.25],
                pictocode=[35],
                windspeed=[5],
                precipitation_probability=[0],
            ),
            data_day=dict(
                time=["2026-02-04"],
                precipitation=[8],
                snowfraction=[0.5],
                windspeed_max=[10],
                pictocode=[11],
            ),
        )
        p = meteoblue(raw, NOW)
        self.assertEqual((p.current.rain_mm, p.current.snow_cm, p.current.wind_kmh), (3, 1, 18))
        self.assertEqual(p.current.time, "2026-02-04T12:00")
        self.assertEqual(p.current.icon, "sleet")
        self.assertEqual(p.current.probability, 0)
        self.assertEqual(p.daily[0].snow_cm, 4)
        self.assertEqual(p.daily[0].wind_max_kmh, 36)
        raw["units"]["windspeed"] = "kmh"
        self.assertEqual(meteoblue(raw, NOW).current.wind_kmh, 5)

    def test_metno(self):
        raw = {
            "properties": {
                "timeseries": [
                    {
                        "time": "2026-02-04T11:00:00Z",
                        "data": {
                            "instant": {
                                "details": {
                                    "air_temperature": 4.5,
                                    "wind_speed": 2,
                                    "wind_from_direction": 90,
                                }
                            },
                            "next_1_hours": {
                                "summary": {"symbol_code": "heavyrain_night"},
                                "details": {"precipitation_amount": 1.2},
                            },
                        },
                    }
                ]
            }
        }
        p = metno(raw, NOW)
        self.assertEqual(p.status, "ok")
        self.assertEqual(p.current.time, "2026-02-04T12:00")
        self.assertEqual(p.current.wind_kmh, 7.2)
        self.assertEqual(p.current.icon, "heavy_rain")

    def test_icon_eu(self):
        raw = om(NOW, 120)
        raw["hourly"]["precipitation"] = [0.4] * 120
        p = open_meteo("icon_eu", raw, {}, NOW)
        self.assertEqual(MODELS["icon_eu"], "icon_eu")
        self.assertEqual(p.current.period_hours, 1)
        self.assertEqual(p.hourly[113].precipitation_mm, 0.4)
        self.assertEqual(p.daily[4].temp_max, 3)

    def test_cache(self):
        cache = Cache()
        f = SimpleNamespace(updated_at=datetime.now(ROME))
        for i in range(129):
            cache.put((i, 1), f)
        self.assertEqual(len(cache.entries), 128)
        self.assertIsNone(cache.get((0, 1)))
        self.assertIs(cache.get((128, 1)), f)
        cache = Cache(ttl=0)
        cache.put((1, 2), f)
        self.assertIsNone(cache.get((1, 2)))


class Endpoints(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(CONFIG, CONFIG_TEST))
        await self.enterAsyncContext(lifespan(app))
        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test", trust_env=False
            )
        )
        self.calls = []
        self.simulate(
            lambda req: httpx.Response(
                200,
                json=metno_payload(datetime.now(ROME))
                if req.url.host == "api.met.no"
                else om(datetime.now(ROME)),
            )
        )

    def simulate(self, handler):
        async def route(req):
            self.calls.append(req)
            return handler(req)

        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(route), trust_env=False)

    async def test_geocode(self):
        result = [
            {"name": "A", "latitude": 1, "longitude": 2, "country_code": cc, "elevation": None}
            for cc in ("FR", "IT")
        ]
        self.simulate(lambda req: httpx.Response(200, json={"results": result}))
        item = (await self.client.get("/api/geocode?q=Roma")).json()[0]
        self.assertEqual(item["country_code"], "IT")
        self.assertIsNone(item["elevation"])
        self.assertEqual(self.calls[0].url.params["language"], "it")

    async def test_geocode_poi(self):
        def route(req):
            self.calls.append(req)
            if req.url.host == "geocoding-api.open-meteo.com":
                return httpx.Response(200, json={})
            if req.url.host == "photon.komoot.io":
                return httpx.Response(
                    200,
                    json={
                        "features": [
                            {
                                "geometry": {"coordinates": [11.17384, 45.72833]},
                                "properties": {
                                    "name": "Rifugio Campogrosso",
                                    "osm_value": "alpine_hut",
                                    "city": "Recoaro Terme",
                                    "state": "Veneto",
                                    "countrycode": "IT",
                                },
                            },
                            {
                                "geometry": {"coordinates": [11.17373, 45.72839]},
                                "properties": {
                                    "name": "Rifugio Campogrosso",
                                    "osm_value": "defibrillator",
                                    "countrycode": "IT",
                                },
                            },
                        ]
                    },
                )
            return httpx.Response(200, json={"elevation": [1465.0]})

        self.simulate(route)
        res = (await self.client.get("/api/geocode?q=Rifugio%20Campogrosso")).json()
        self.assertEqual(len(res), 1)
        item = res[0]
        self.assertEqual(item["name"], "Rifugio Campogrosso")
        self.assertEqual(item["admin2"], "Recoaro Terme")
        self.assertEqual(item["country_code"], "IT")
        self.assertEqual(item["elevation"], 1465.0)
        photon = next(r for r in self.calls if r.url.host == "photon.komoot.io")
        self.assertEqual(photon.headers["User-Agent"], "IsobaraMeteo/1.0 (+https://github.com/ravem/isobara)")
        before = len(self.calls)
        again = (await self.client.get("/api/geocode?q=rifugio%20campogrosso")).json()
        self.assertEqual(len(again), 1)
        self.assertEqual(len(self.calls), before)

    async def test_forecast(self):
        route = "/api/forecast?lat=45.401&lon=11.8"
        data = (await self.client.get(route)).json()
        self.assertEqual(
            [p["status"] for p in data["providers"]],
            ["ok"] * 4 + ["unconfigured", "ok"],
        )
        self.assertNotIn("windy", [p["id"] for p in data["providers"]])
        self.assertEqual(data["elevation"], 741)
        self.assertEqual({r.url.params.get("models") for r in self.calls}, set(MODELS.values()) | {None})
        self.assertTrue(all(r.extensions["timeout"]["read"] == 10 for r in self.calls))
        met = next(r for r in self.calls if r.url.host == "api.met.no")
        self.assertEqual(met.headers["User-Agent"], "IsobaraMeteo/1.0 (+https://github.com/ravem/isobara)")
        self.assertEqual(met.url.params["lat"], "45.401")
        self.assertEqual(met.url.params["lon"], "11.8")
        await self.client.get(route.replace("401", "402"))
        self.assertEqual(len(self.calls), 6)
        await self.client.get(route + "&refresh=true")
        self.assertEqual(len(self.calls), 12)
        self.assertEqual((await self.client.get("/api/forecast?lat=91&lon=0")).status_code, 422)

    async def test_duplicate_requests(self):
        requests = [self.client.get("/api/forecast?lat=45&lon=11") for _ in range(5)]
        responses = await asyncio.gather(*requests)
        self.assertTrue(all(r.status_code == 200 for r in responses))
        self.assertEqual(len(self.calls), 6)

    async def test_aux_failure(self):
        def route(req):
            if "models" not in req.url.params:
                return httpx.Response(503)
            return httpx.Response(200, json=om(datetime.now(ROME)))

        self.simulate(route)
        forecast = (await self.client.get("/api/forecast?lat=45&lon=11")).json()
        self.assertEqual(forecast["providers"][2]["status"], "ok")
        self.assertIsNone(forecast["providers"][2]["hourly"][0]["probability"])

    async def test_errors(self):
        CONFIG.update(METEOBLUE_API_KEY="test_secret")

        def route(req):
            if req.url.params.get("models") == MODELS["meteoswiss_ch2"]:
                return httpx.Response(400)
            if req.url.params.get("models") == MODELS["icon_2i"]:
                raise httpx.ReadTimeout("test")
            if req.url.host != "api.open-meteo.com":
                return httpx.Response(401)
            return httpx.Response(200, json=om(datetime.now(ROME)))

        self.simulate(route)
        res = await self.client.get("/api/forecast?lat=45&lon=11&elevation=53.4")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("test_secret", res.text)
        self.assertEqual(
            [p["status"] for p in res.json()["providers"]],
            ["error", "out_of_domain", "ok", "ok", "error", "error"],
        )
        self.assertTrue(all(r.method == "GET" for r in self.calls))
        self.assertTrue(
            all("apikey" not in r.url.params for r in self.calls if r.url.host == "api.open-meteo.com")
        )
        self.assertEqual(
            next(r for r in self.calls if r.url.host == "my.meteoblue.com").url.params["asl"], "53"
        )

    async def test_parallel(self):
        CONFIG.update(METEOBLUE_API_KEY="test")
        gate = asyncio.Event()

        async def route(req):
            self.calls.append(req)
            if len(self.calls) == 6:
                gate.set()
            await asyncio.wait_for(gate.wait(), 1)
            return httpx.Response(200, json=om(datetime.now(ROME)))

        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(route), trust_env=False)
        res = await self.client.get("/api/forecast?lat=44&lon=12")
        self.assertEqual(res.json()["providers"][0]["status"], "ok")

    async def test_no_providers(self):
        self.simulate(lambda req: httpx.Response(200, text="Guasto"))
        response = await self.client.get("/api/forecast?lat=45&lon=12")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(p["status"] != "ok" for p in response.json()["providers"]))

    async def test_radar(self):
        self.simulate(
            lambda req: httpx.Response(
                200,
                json={
                    "host": "https://tilecache.rainviewer.com",
                    "radar": {"past": [{"time": 1234567890, "path": "/v2/radar/abc123"}]},
                },
            )
        )
        self.assertEqual((await self.client.get("/api/radar")).json()["frames"][0]["time"], 1234567890)

    def configure(self, response):
        CONFIG.update(OPENROUTER_API_KEY="private-test")

        def route(req):
            if req.url.host == "openrouter.ai":
                if isinstance(response, Exception):
                    raise response
                return response
            return httpx.Response(200, json=om(datetime.now(ROME)))

        self.simulate(route)

    async def ask(self, lat=45.4064):
        res = await self.client.post("/api/summary", json=dict(lat=lat, lon=11.8768))
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("private-test", res.text)
        return res.json()

    def router(self):
        return [r for r in self.calls if r.url.host == "openrouter.ai"]

    def completion(self):
        return httpx.Response(
            200,
            json={
                "model": "test/model:free",
                "choices": [{"finish_reason": "stop", "message": {"content": "Neve prevista."}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150, "cost": 0},
            },
        )

    async def log(self):
        res = await self.client.get("/api/usage")
        self.assertEqual(res.headers["cache-control"], "no-store")
        self.assertNotIn("private-test", res.text)
        self.assertNotIn("Neve prevista.", res.text)
        return res.json()

    async def test_openrouter_and_cache(self):
        self.configure(self.completion())
        results = await asyncio.gather(*(self.ask() for _ in range(5)))
        self.assertTrue(all(r["text"] == "Neve prevista." for r in results))
        self.assertEqual((await self.ask())["source"], "openrouter")
        self.assertEqual(len(self.router()), 1)
        req = self.router()[0]
        self.assertEqual(str(req.url), URL)
        self.assertEqual(req.headers["Authorization"], "Bearer private-test")
        self.assertNotIn(b"private-test", req.content)
        body = json.loads(req.content)
        self.assertEqual(body["model"], "openrouter/free")
        self.assertEqual(body["provider"]["max_price"], {"prompt": 0, "completion": 0})
        self.assertNotIn("tools", body)
        self.assertEqual(json.loads(body["messages"][1]["content"])["lat"], 45.406)
        snapshot = await self.log()
        t = snapshot["totals"]
        self.assertEqual(t["request"], 1)
        self.assertEqual(t["cache"] + t["shared"], 5)
        self.assertEqual((t["tokens"], t["input"], t["output"]), (150, 120, 30))
        event = next(e for e in snapshot["events"] if e["kind"] == "request")
        self.assertEqual((event["model"], event["cost"], event["http"]), ("test/model:free", 0, 200))
        self.assertEqual(snapshot["remaining"], 39)
        self.assertEqual(
            (await self.client.get("/api/forecast?lat=45.4064&lon=11.8768")).status_code, 200
        )

    async def test_summary_cache_one_hour(self):
        self.configure(self.completion())
        first = await self.ask()
        self.assertTrue(first["source"] == "openrouter" and not first["reused"])
        self.assertEqual(app.state.summaries.ttl, 3600)
        app.state.cache.entries.clear()
        second = await self.ask()
        self.assertTrue(second["reused"])
        self.assertEqual(second["text"], first["text"])
        self.assertEqual(len(self.router()), 1)
        self.assertEqual(app.state.summaries.entries[(45.41, 11.88, "")][1]["source"], "openrouter")

    async def test_summary_scoped_to_place(self):
        self.configure(self.completion())
        res = await self.client.post(
            "/api/summary",
            json=dict(
                lat=45.72833,
                lon=11.17384,
                elevation=1465,
                name="Rifugio Campogrosso",
                region="Recoaro Terme · Veneto · IT",
            ),
        )
        self.assertEqual(res.status_code, 200)
        body = json.loads(self.router()[0].content)
        payload = json.loads(body["messages"][1]["content"])
        self.assertEqual(payload["luogo"], "Rifugio Campogrosso")
        self.assertEqual(payload["zona"], "Recoaro Terme · Veneto · IT")
        self.assertEqual(payload["quota_m"], 1465)
        self.assertIn("esclusivamente il punto geografico selezionato", body["messages"][0]["content"])
        await self.client.post(
            "/api/summary", json=dict(lat=45.72833, lon=11.17384, elevation=1465, name="Campogrosso")
        )
        self.assertEqual(len(self.router()), 2)
        again = await self.client.post(
            "/api/summary",
            json=dict(
                lat=45.72833,
                lon=11.17384,
                elevation=1465,
                name="Rifugio Campogrosso",
                region="Recoaro Terme · Veneto · IT",
            ),
        )
        self.assertTrue(again.json()["reused"])
        self.assertEqual(len(self.router()), 2)

    async def test_account(self):
        self.configure(
            httpx.Response(
                200,
                json={
                    "data": {
                        "label": "private-test",
                        "creator_user_id": "private",
                        "usage_daily": 0,
                        "usage_monthly": 0.1,
                        "free_model_daily_requests": {"used": 6, "limit": 50, "remaining": 44},
                    }
                },
            )
        )
        for _ in range(2):
            r = await self.client.get("/api/usage/key")
            self.assertNotIn("private", r.text)
            self.assertEqual(r.json()["remaining"], 44)
            self.assertEqual(r.json()["daily_cost"], 0)
        self.assertEqual(len(self.router()), 1)
        self.assertEqual(str(self.router()[0].url), KEY_URL)
        t = (await self.log())["totals"]
        self.assertEqual(t["checks"], 1)
        self.assertEqual(t["request"], 0)

    async def test_key_unreachable(self):
        self.configure(httpx.Response(401))
        self.assertEqual((await self.client.get("/api/usage/key")).json()["status"], "access")
        self.assertEqual((await self.log())["totals"]["request"], 0)

    async def test_no_key(self):
        self.assertEqual((await self.ask())["source"], "numeric")
        self.assertEqual((await self.client.get("/api/usage/key")).json()["status"], "unconfigured")
        self.assertFalse(self.router())

    async def test_partial_usage(self):
        self.configure(
            httpx.Response(
                200,
                json={
                    "usage": {"prompt_tokens": 1, "completion_tokens": 2},
                    "choices": [{"finish_reason": "length"}],
                },
            )
        )
        self.assertEqual((await self.ask())["status"], "incomplete")
        s = await self.log()
        self.assertEqual(s["totals"]["tokens"], 3)
        self.assertEqual(s["totals"]["failed"], 1)
        self.assertIsNone(s["events"][0]["cost"])

    async def test_log_bound(self):
        self.configure(self.completion())
        await self.ask()
        usage = app.state.usage
        for i in range(120):
            usage.begin(SimpleNamespace(lat=45, lon=12), "cache", "reused")
        s = await self.log()
        self.assertEqual(len(s["events"]), 100)
        self.assertEqual(s["totals"]["cache"], 120)
        self.assertEqual(s["totals"]["tokens"], 150)

    async def test_local_disable(self):
        self.configure(self.completion())
        app.state.usage = Usage(0)
        self.assertEqual((await self.ask())["status"], "limit")
        self.assertEqual((await self.log())["totals"]["blocked"], 1)
        self.assertFalse(self.router())

    async def test_redact(self):
        self.configure(
            httpx.Response(
                200,
                json={
                    "model": "private-test",
                    "choices": [{"finish_reason": "stop", "message": {"content": "private-test"}}],
                },
            )
        )
        self.assertEqual((await self.ask())["source"], "numeric")
        self.assertIsNone((await self.log())["events"][0]["model"])

    async def test_quota_cooldown(self):
        self.configure(httpx.Response(429, headers={"Retry-After": "60"}))
        self.assertEqual((await self.ask())["status"], "quota")
        self.assertEqual((await self.ask(46))["status"], "quota")
        self.assertEqual(len(self.router()), 1)

    async def test_local_cap_and_reset(self):
        self.configure(httpx.Response(503))
        app.state.usage = Usage(1)
        self.assertEqual((await self.ask())["status"], "unavailable")
        self.assertEqual((await self.ask(46))["status"], "limit")
        self.assertEqual(len(self.router()), 1)
        app.state.usage.date = None
        self.assertEqual((await self.ask(47))["status"], "unavailable")
        self.assertEqual(len(self.router()), 2)
        self.assertEqual(Usage("invalid").limit, 0)

    async def test_denied_and_incomplete(self):
        self.configure(httpx.Response(403))
        self.assertEqual((await self.ask())["status"], "access")
        self.configure(httpx.Response(200, json={"choices": [{"finish_reason": "length"}]}))
        self.assertEqual((await self.ask(46))["status"], "incomplete")

    async def test_openrouter_timeout(self):
        self.configure(httpx.ReadTimeout("timeout"))
        self.assertEqual((await self.ask())["source"], "numeric")
        self.assertEqual(len(self.router()), 1)

    async def test_no_data_no_ai(self):
        self.configure(httpx.Response(503))
        self.simulate(lambda req: httpx.Response(503))
        self.assertEqual((await self.ask())["status"], "no_data")
        self.assertFalse(self.router())


if __name__ == "__main__":
    unittest.main()
