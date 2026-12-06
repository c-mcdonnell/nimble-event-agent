"""The contract between pipeline stages (Pydantic).

Any data that comes back from Nimble or the LLM has to fit this shape
before the next stage runs. A missing source or a date that isn't a
real date raises an error instead of quietly passing junk along.

Starter version: edit the fields as you learn what Nimble actually
returns in Phase 0.
"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, HttpUrl


class Event(BaseModel):
    # Basics
    name: str
    event_type: Literal["conference", "meetup", "hackathon"]
    start_date: date | None = None
    location: str
    still_happening: bool

    # Audience
    topic_tags: list[str] = []
    expected_size: int | None = None

    # Ways in
    cfp_open: bool | None = None          # None = couldn't tell
    cfp_deadline: date | None = None
    sponsorship_available: bool | None = None
    seeking_callout: str | None = None    # e.g. "We're looking for speakers"

    # Who's there
    current_sponsors: list[str] = []

    # Provenance: required, so an event with no evidence can't get through
    source_url: HttpUrl
    evidence_quote: str
    source_date: date | None = None       # None = undated, scored lower


class EventList(BaseModel):
    # A listing page can hold many events (or none)
    events: list[Event]


class ScoredEvent(BaseModel):
    event: Event
    actionable: bool
    score: float
    rationale: str
