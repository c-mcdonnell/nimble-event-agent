from datetime import date

from agent.llm import get_llm
from agent.schema import Event

# 1. create the structured LLM once, at the top
structured_llm = get_llm().with_structured_output(Event)

def parse_event(text: str, url: str) -> Event:
    prompt = f"""

    You are a research assistant helping to find speaking opportunities for a developer relations team in Los Angeles and determine which events to speak at or sponsor.
    Read the event page below and fill in the event details.

    Rules:
    - Use ONLY information on this page. Do not make assumptions, use outside knowledge, or guess.
    - If the page doesn't state something, leave the field empty (null). Do not write "unknown".
    - Report dates exactly as the page gives them. Don't make judgments about whether dates have passed.
    - event_type: "conference" (multi-session event with a speaker lineup, summits, expos), 
    "meetup" (community gathering, build night, workshop), "hackathon" (competitive build event)
    - still_happening: false only if the page says it was cancelled or postponed; otherwise true
    - cfp_open / sponsorships available: true only if the page explicitly invites speakers or sponsors to apply
    - evidence_quote: copy one exact sentence from the page that supports the event's date or its speaker/sponsor status. Copy it word for word.
    - current_sponsors: list only organizations that are explicitly stated as sponsors or partners or co-hosts. Not speakers' employers or the venue unless explicitly stated.

    Today's date: {date.today()}
    Source URL: {url}

    Page text:
    {text}
    """

    return structured_llm.invoke(prompt)
 