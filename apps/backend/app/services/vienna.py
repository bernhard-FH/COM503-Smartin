from datetime import datetime
from zoneinfo import ZoneInfo

VIENNA = ZoneInfo("Europe/Vienna")


def as_aware(moment: datetime) -> datetime:
    """Zeitangaben ohne Zeitzone gelten als `Europe/Vienna`; explizite Zonen bleiben erhalten."""
    return moment.replace(tzinfo=VIENNA) if moment.tzinfo is None else moment
