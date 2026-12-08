"""Stage 4: Score.

Rules live HERE in code, not only in the prompt, so they can't be
ignored or "interpreted" by the model.

YOU WRITE THIS (Phase 2). Starting rules from the plan:
        - Actionable = CFP or sponsorship deadline at least 3 days out,
                OR an explicit "looking for speakers/sponsors" callout
        - Not actionable but recurring -> watch list, not dropped
        - Undated or stale source -> lower evidence score
"""

from datetime import date, timedelta

MIN_LEAD_TIME = timedelta(days=14)
MIN_CFP_LEAD_TIME = timedelta(days=3)

GREATER_LA = [
    # counties, plus cities and areas that show up in event locations
    "los angeles",
    "orange county",
    "ventura",
    "manhattan beach",
    "hawthorne",
    "santa monica",
    "culver city",
    "venice",
    "pasadena",
    "irvine",
    "hollywood",
    "burbank",
    "long beach",
    "el segundo",
    "playa vista",
    "anaheim",
    "costa mesa",
    "newport beach",
    "santa ana",
    "west hollywood",
    "huntington beach", 
    "beverly hills", 
    "marina del rey", 
    "glendale",
    "whittier",
    "torrance", 
    "malibu", 
    "inglewood", 
    "fullerton",
]


def is_in_scope(event) -> bool:

    # check location exists
    if not event.location:
        return False

    location = event.location.lower()
    # no location -> can't confirm it's in Greater LA
    if not location:
        return False

    # location mentions "online" or "virtual" -> out of scope
    if "online" in location or "virtual" in location:
        return False

    # location contains any GREATER_LA place -> in scope
    for place in GREATER_LA:
        if place in location:
            return True
    # otherwise -> out of scope
    return False


def is_actionable(event, today: date) -> bool:
    # canceled -> not actionable
    if not event.still_happening:
        return False
    # event has already happened -> not actionable
    if event.start_date is not None and event.start_date < today:
        return False
    # cfp deadline is far enough in the future -> actionable; otherwise, not
    if event.cfp_deadline is not None:
        return event.cfp_deadline - today >= MIN_CFP_LEAD_TIME
    # cfp or sponsorship available and event is far enough in the future -> actionable; otherwise not
    if (event.cfp_open or event.sponsorship_available) and event.start_date is not None:
        return event.start_date - today >= MIN_LEAD_TIME
    # event looking for sponsors -> actionable
    return bool(event.seeking_callout)


def is_outreach_lead(event, today: date) -> bool:
    # already a confirmed opening -> not a lead (it's in the top tier instead)
    if is_actionable(event,today):
        return False
    # cancelled -> False
    if not event.still_happening:
        return False
    # no date -> False (can't confirm there's time)
    if not event.start_date:
        return False
    # less than 14 days away (or already past) -> False
    if event.start_date - today < MIN_LEAD_TIME:
        return False
    # out of scope -> False (use your is_in_scope)
    if not is_in_scope(event):
        return False
    # not a meetup or hackathon -> False
    if event.event_type not in ["hackathon", "meetup"]:
        return False
      # otherwise -> True
    return True


def score_event(event, today: date) -> int:
    # start at 0
    score = 0
    # speaking slot/sponsorship - highest DevRel opportunity
    if event.cfp_open or event.sponsorship_available:
        score += 2
    # other companies are already investing; worth attending
    if len(event.current_sponsors) > 0:
        score += 1
    # enough lead time to prepare
    if event.start_date is not None and event.start_date - today >= MIN_LEAD_TIME:
        score += 1
    # return the total
    return score
