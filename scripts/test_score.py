import sys
from datetime import date
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from agent.schema import Event
from agent.score import is_actionable

TODAY = date(2026, 12, 5)  # fixed, so results don't change day to day


def make_event(**changes):
    """A basic upcoming event; pass changes to test one thing at a time."""
    fields = {
    "name": "Test event",
    "event_type": "meetup",
    "location": "Los Angeles",
    "still_happening": True,
    "source_url": "https://example.com",
    "evidence_quote": "test",
    }
    fields.update(changes)
    return Event(**fields)


tests = [
    ("cancelled", make_event(still_happening=False), False),
    ("already happened", make_event(start_date=date(2026, 11, 1), cfp_open=True), False),
    ("CFP deadline far away", make_event(cfp_deadline=date(2027, 1, 15)), True),
    ("CFP deadline too soon", make_event(cfp_deadline=date(2026, 12, 10), cfp_open=True), False),
    ("CFP open, event far away", make_event(cfp_open=True, start_date=date(2027, 3, 1)), True),
    ("CFP open, event too soon", make_event(cfp_open=True, start_date=date(2026, 12, 10)), False),
    ("CFP closed", make_event(cfp_open=False, start_date=date(2027, 3, 1)), False),
    ("seeking speakers callout", make_event(seeking_callout="We're looking for speakers!"), True),
    ("nothing to act on", make_event(start_date=date(2027, 3, 1)), False),
]

for label, event, expected in tests:
    result = is_actionable(event, TODAY)
    status = "PASS" if result == expected else "FAIL"
    print(f"{status}  {label}: got {result}, expected {expected}")

from agent.score import score_event  # noqa: E402   (put this with the other imports)

score_tests = [
    ("nothing special", make_event(), 0),
    ("everything", make_event(cfp_open=True, current_sponsors=["Pinecone"], start_date=date(2027, 3, 1)), 4),
    ("sponsors only", make_event(current_sponsors=["Tavily"]), 1),
    ("CFP open, event too soon", make_event(cfp_open=True, start_date=date(2026, 12, 10)), 2)
]

for label, event, expected in score_tests:
    result = score_event(event, TODAY)
    status = "PASS" if result == expected else "FAIL"
    print(f"{status}  score: {label}: got {result}, expected {expected}")