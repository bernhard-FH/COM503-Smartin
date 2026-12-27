from datetime import UTC, datetime, timedelta

import pytest

from app.ai.tools import describe_transfer
from app.domain.transit import Leg, Stop
from app.services.transfers import assess_transfers

# TESTDATEN, keine Live-Auskunft. Ankunft 20:56, Fußweg 8 min.
ARRIVAL = datetime(2026, 12, 27, 19, 56, tzinfo=UTC)
STOP = Stop(provider="oebb-hafas", provider_id="1", name="Wien Hbf")


def minutes(value):
    return timedelta(minutes=value)


def leg(start, end, **extra):
    return Leg(
        origin=STOP, destination=STOP, planned_departure=start, planned_arrival=end, **extra
    )


def legs(gap, walk=8, arriving=None, departing=None):
    departure = ARRIVAL + minutes(gap)
    result = [leg(ARRIVAL - minutes(20), ARRIVAL, line="S1", **(arriving or {}))]
    if walk:
        result.append(leg(ARRIVAL, ARRIVAL + minutes(walk), walking=True))
    result.append(leg(departure, departure + minutes(10), line="U1", **(departing or {})))
    return result


@pytest.mark.parametrize(
    ("gap", "walk", "rating"),
    [
        (11, 8, "ok"),
        (10, 8, "tight"),
        (8, 8, "tight"),
        (7, 8, "missed"),
        (3, 0, "ok"),
        (2, 0, "tight"),
    ],
)
def test_rating_uses_margin_after_walking(gap, walk, rating):
    (transfer,) = assess_transfers(legs(gap, walk))
    assert transfer.rating == rating
    assert (transfer.available_minutes, transfer.walking_minutes) == (gap, walk)
    assert transfer.realtime is False


def test_prediction_takes_precedence_over_plan():
    late = {"predicted_arrival": ARRIVAL + minutes(5)}
    on_time = {"predicted_departure": ARRIVAL + minutes(12)}
    (transfer,) = assess_transfers(legs(12, arriving=late, departing=on_time))
    assert transfer.rating == "missed"  # 7 min Zeit für 8 min Fußweg
    assert transfer.realtime is True
    assert describe_transfer(transfer) == (
        "Umstieg: geht sich voraussichtlich NICHT aus (7 min Zeit, Fußweg 8 min)"
    )


def test_connection_leaving_before_arrival():
    (transfer,) = assess_transfers(legs(4, arriving={"predicted_arrival": ARRIVAL + minutes(9)}))
    assert transfer.rating == "missed"
    assert "Anschluss fährt vor der Ankunft ab" in describe_transfer(transfer)


def test_cancelled_ride_makes_transfer_impossible():
    (transfer,) = assess_transfers(legs(20, departing={"cancelled": True}))
    assert transfer.rating == "cancelled"
    assert "nicht möglich" in describe_transfer(transfer)


def test_walk_at_start_or_end_is_no_transfer():
    ride, walk = leg(ARRIVAL, ARRIVAL + minutes(5)), leg(ARRIVAL, ARRIVAL, walking=True)
    assert assess_transfers([walk, ride, walk]) == []
    first, _, second = legs(12)
    assert [t.to_leg for t in assess_transfers([walk, first, second])] == [2]
