from pydantic import AwareDatetime, BaseModel, Field


class Stop(BaseModel):
    provider: str
    provider_id: str
    name: str


class Leg(BaseModel):
    origin: Stop
    destination: Stop
    line: str | None = None
    planned_departure: AwareDatetime
    predicted_departure: AwareDatetime | None = None
    planned_arrival: AwareDatetime
    predicted_arrival: AwareDatetime | None = None
    cancelled: bool = False


class Journey(BaseModel):
    source: str
    fetched_at: AwareDatetime
    legs: list[Leg] = Field(min_length=1)
