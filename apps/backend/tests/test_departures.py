from datetime import UTC, datetime

from app.services.departures import parse_monitor

# TESTDATEN (verkürzt, vom Format der Wiener-Linien-Antwort abgeleitet), keine Live-Auskunft.
PAYLOAD = {
    "data": {
        "monitors": [
            {
                "locationStop": {
                    "properties": {"title": "Teststopp", "attributes": {"rbl": 147}}
                },
                "lines": [
                    {
                        "name": "40",
                        "towards": "Schottentor U",
                        "platform": "2",
                        "departures": {
                            "departure": [
                                {
                                    "departureTime": {
                                        "timePlanned": "2026-12-20T13:25:00.000+0100",
                                        "timeReal": "2026-12-20T13:27:00.000+0100",
                                    }
                                },
                                {
                                    "departureTime": {
                                        "timePlanned": "2026-12-20T13:15:00.000+0100"
                                    }
                                },
                            ]
                        },
                    }
                ],
            }
        ]
    }
}


def test_parse_monitor_keeps_planned_and_predicted_separate():
    deps = parse_monitor(PAYLOAD, datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
    assert [d.planned.isoformat() for d in deps] == [
        "2026-12-20T13:15:00+01:00",
        "2026-12-20T13:25:00+01:00",
    ]
    assert deps[0].predicted is None  # keine Prognose != pünktlich
    assert deps[1].predicted is not None
    assert deps[0].stop.provider == "wienerlinien"
    assert deps[0].stop.provider_id == "147"


def test_parse_monitor_empty():
    assert parse_monitor({"data": {"monitors": []}}, datetime.now(UTC)) == []


class FakeProvider:
    def __init__(self):
        self.calls = []

    async def get_monitor(self, rbl):
        self.calls.append(rbl)
        return PAYLOAD


def test_service_caches_per_rbl_for_15_seconds():
    import asyncio

    from app.services.departures import DepartureService

    now = [1000.0]
    provider = FakeProvider()
    # ttl_seconds=1 wird auf die Fair-Use-Untergrenze von 15 s angehoben
    service = DepartureService(provider, ttl_seconds=1, clock=lambda: now[0])

    async def run():
        await asyncio.gather(service.get_departures(147), service.get_departures(147))
        now[0] += 14
        await service.get_departures(147)
        assert provider.calls == [147]
        await service.get_departures(148)
        now[0] += 1
        await service.get_departures(147)

    asyncio.run(run())
    assert provider.calls == [147, 148, 147]


def test_service_does_not_cache_errors():
    import asyncio

    import pytest

    from app.services.departures import DepartureService

    class Failing(FakeProvider):
        async def get_monitor(self, rbl):
            self.calls.append(rbl)
            raise RuntimeError("down")

    provider = Failing()
    service = DepartureService(provider)

    async def run():
        for _ in range(2):
            with pytest.raises(RuntimeError):
                await service.get_departures(1)

    asyncio.run(run())
    assert provider.calls == [1, 1]
