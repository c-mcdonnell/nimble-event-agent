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
    # canceled -> not actionable
    if not event.still_happening:
        return False
    # event has already happened -> not actionable
    if event.start_date is not None and event.start_date < today:
        return False
    # cfp deadline is far enough in the future -> actionable; otherwise, not
    if event.cfp_deadline is not None:
        return event.cfp_deadline - today >= MIN_LEAD_TIME
    # cfp or sponsorship available and event is far enough in the future -> actionable; otherwise not
    if (event.cfp_open or event.sponsorship_available) and event.start_date is not None:
        return event.start_date - today >= MIN_LEAD_TIME
    # event looking for sponsors -> actionable
    return bool(event.seeking_callout)


def score_event(event, today: date) -> int:
    # start at 0
    score = 0
    # speaking slot/sponsorship - highest DevRel opportunity
    if event.cfp_open or event.sponsorship_available:
      score +=2
    # other companies are already investing; worth attending
    if len(event.current_sponsors) > 0:
      score += 1
    # enough lead time to prepare
    if event.start_date is not None and event.start_date - today >= MIN_LEAD_TIME:
      score +=1
    # return the total
    return score
