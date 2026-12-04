"""Stage 4: Score.

Rules live HERE in code, not only in the prompt, so they can't be
ignored or "interpreted" by the model.

YOU WRITE THIS (Phase 2). Starting rules from the plan:
  - Actionable = CFP or sponsorship deadline at least 14 days out,
    OR an explicit "looking for speakers/sponsors" callout
  - Not actionable but recurring -> watch list, not dropped
  - Undated or stale source -> lower evidence score
"""
from datetime import date, timedelta

MIN_LEAD_TIME = timedelta(days=14)


def is_actionable(event, today: date) -> bool:
    raise NotImplementedError("Phase 2: write the actionable rule here")


def score_event(event, today: date):
    raise NotImplementedError("Phase 2: write the scorecard here")
