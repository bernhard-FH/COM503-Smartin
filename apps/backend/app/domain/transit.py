from pydantic import AwareDatetime, BaseModel, Field


class Stop(BaseModel):
    provider: str
    provider_id: str
    name: str


class Location(BaseModel):
    """Vom Nutzer freigegebener Standort (WGS 84). Wird weder gespeichert noch geloggt."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0, description="Genauigkeit in Metern")


class NearbyStop(Stop):
    """Haltestelle mit Luftlinie zum Standort; die Gehstrecke kann länger sein."""

    distance_m: int


class Leg(BaseModel):
    origin: Stop
    destination: Stop
    line: str | None = None
    planned_departure: AwareDatetime
    predicted_departure: AwareDatetime | None = None
    planned_arrival: AwareDatetime
    predicted_arrival: AwareDatetime | None = None
    departure_platform: str | None = None
    arrival_platform: str | None = None
    walking: bool = False
    cancelled: bool = False


class Journey(BaseModel):
    source: str
    fetched_at: AwareDatetime
    legs: list[Leg] = Field(min_length=1)


class Departure(BaseModel):
    """Abfahrt an einem Steig. `predicted` ist None, wenn keine Echtzeitprognose vorliegt."""

    source: str
    fetched_at: AwareDatetime
    stop: Stop
    line: str
    towards: str
    platform: str | None = None
    planned: AwareDatetime
    predicted: AwareDatetime | None = None
    cancelled: bool = False
