from datetime import timedelta

from app.domain.transit import Leg, Transfer

# Unter dieser Reserve (nach Abzug des Fußwegs) gilt ein Umstieg als knapp.
TIGHT_MARGIN = timedelta(minutes=3)


def leg_minutes(leg: Leg) -> int:
    """Geplante Dauer eines Abschnitts in Minuten, z. B. eines Fußwegs."""
    return round((leg.planned_arrival - leg.planned_departure).total_seconds() / 60)


def assess_transfers(legs: list[Leg]) -> list[Transfer]:
    """Schätzt für jeden Umstieg ab, ob die Zeit reicht.

    Reserve = nächste Abfahrt - Ankunft - Fußweg. Prognosen haben Vorrang vor Planzeiten;
    `realtime` ist nur gesetzt, wenn für Ankunft und Abfahrt eine Prognose vorliegt.
    """
    result: list[Transfer] = []
    rides = [index for index, leg in enumerate(legs) if not leg.walking]
    for before, after in zip(rides, rides[1:], strict=False):
        arriving, departing = legs[before], legs[after]
        walking = sum(leg_minutes(leg) for leg in legs[before + 1 : after])
        available = (departing.predicted_departure or departing.planned_departure) - (
            arriving.predicted_arrival or arriving.planned_arrival
        )
        margin = available - timedelta(minutes=walking)
        if arriving.cancelled or departing.cancelled:
            rating = "cancelled"
        elif margin < timedelta(0):
            rating = "missed"
        elif margin < TIGHT_MARGIN:
            rating = "tight"
        else:
            rating = "ok"
        result.append(
            Transfer(
                to_leg=after,
                available_minutes=available // timedelta(minutes=1),  # abgerundet
                walking_minutes=walking,
                rating=rating,
                realtime=bool(arriving.predicted_arrival and departing.predicted_departure),
            )
        )
    return result
