"""Verify: re-check a final event live before a team acts on it. The agentic step.

Input:  an Event from the final tiers (confirmed opening or outreach lead)
Output: a Check (confirmed / changed / not confirmed) and the steps it took

How it works:
  1. Refetch the event's own page with Nimble Extract, so a cancellation
     or a moved date since the page was cached gets caught.
  2. The model reads the page and decides: confirmed, changed, or
     "need more". For "need more" it writes a search query for what's missing.
  3. If it asked for more, run that Nimble Search, extract the top result,
     and let the model decide again.
MAX_RETRIES caps the extra searches, so it can't loop forever (or run up a bill).
"""
import time
from datetime import date
from typing import Literal

from langchain_nimble import NimbleSearchTool
from pydantic import BaseModel

from agent.extract import extract_page
from agent.llm import get_llm

MAX_RETRIES = 2          # at most 2 extra searches per event
MAX_PAGE_CHARS = 20000   # keep each prompt a reasonable size


class Check(BaseModel):
    status: Literal["confirmed", "changed", "need_more"]
    still_happening: bool | None = None
    start_date: date | None = None
    note: str                         # one sentence: what the page shows
    evidence_quote: str | None = None
    search_query: str | None = None   # only when status is need_more


checker = get_llm().with_structured_output(Check)
search = NimbleSearchTool()


def ask_model(event, text, url, tries=3):
    """Ask the model to judge the evidence, retrying with a 10-second pause on a 503."""
    prompt = f"""
    You are double-checking an event before a developer relations team acts on it.

    What we have on file:
    - Name: {event.name}
    - Date: {event.start_date}
    - Location: {event.location}
    - Call for speakers open: {event.cfp_open} (deadline: {event.cfp_deadline})
    - Sponsorship available: {event.sponsorship_available}

    Read the page below and choose a status:
    - "changed": the page says the event was canceled or postponed, or it shows a
      different date than the one on file.
    - "confirmed": the page is about this event and confirms its date.
    - "need_more": this page doesn't confirm the date (for example, it's a listing or
      a different page). Then write ONE short web search query that would find the
      event's own page.

    Rules:
    - Use ONLY this page. Don't guess or use outside knowledge.
    - still_happening: false only if the page says canceled or postponed.
    - evidence_quote: copy one sentence from the page, word for word, that supports your status.
    - note: one plain sentence on what the page shows.

    Today's date: {date.today()}
    Page URL: {url}

    Page text:
    {text[:MAX_PAGE_CHARS]}
    """
    for attempt in range(1, tries + 1):
        try:
            return checker.invoke(prompt)
        except Exception as e:
            if "503" not in str(e) or attempt == tries:
                raise
            print(f"      got a 503, retrying in 10s ({attempt}/{tries})...")
            time.sleep(10)


def verify_event(event):
    """Return (check, steps): the model's final decision and what it did to get there."""
    url = str(event.source_url)
    steps = [f"refetched {url}"]
    text = extract_page(url)

    for attempt in range(MAX_RETRIES + 1):
        check = ask_model(event, text, url)
        # Stop when the model is satisfied, out of retries, or gave no query
        if check.status != "need_more" or attempt == MAX_RETRIES or not check.search_query:
            return check, steps

        # The model asked for more: search, then read the top result
        steps.append(f"searched: {check.search_query}")
        results = search.invoke(
            {"query": check.search_query, "search_depth": "lite", "max_results": 1}
        )["results"]
        if not results:
            steps.append("no results")
            return check, steps
        url = results[0]["url"]
        steps.append(f"read {url}")
        text = extract_page(url)
