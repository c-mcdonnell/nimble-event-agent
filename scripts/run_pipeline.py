"""Run the full pipeline for one city + topic.

  1. Discover candidate URLs (Nimble Search)
  2. Extract each page (Nimble Extract, cached) and parse every event on it
  3. Drop duplicates and sort into tiers using the rules in agent/score.py:
       confirmed openings  in scope + actionable, ranked by score
       outreach leads      is_outreach_lead, soonest first
       not actionable      counted by reason (out of scope, past, too soon, no opening)
  4. Print both tables and save them to outputs/pipeline/results.json

Run from the project folder:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py "San Francisco" "AI agents"
    python scripts/run_pipeline.py --cached   # offline: cached URLs, pages and events only
    python scripts/run_pipeline.py --cached --verify   # then re-check the final events live

Caches (all under outputs/pipeline/, keyed by a hash of the URL):
    raw/<hash>.json     extracted page text (skips Nimble Extract)
    parsed/<hash>.json  events parsed from that page (skips the LLM)
    urls.json           the discovered URL list (used by --cached)
With --cached the run makes no Nimble or LLM calls: pages with no cached
events are skipped and listed as not cached.
Delete parsed/ after changing the parse prompt or the Event schema.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

# Make agent/ importable (same as baseline.py)
sys.path.append(str(Path(__file__).resolve().parent.parent))

from agent.discover import discover_events
from agent.extract import extract_page
from agent.parse import parse_events
from agent.schema import Event
from agent.verify import verify_event
from agent.score import (
    MIN_LEAD_TIME,
    is_actionable,
    is_in_scope,
    is_outreach_lead,
    score_event,
)

MAX_URLS = 25
RAW_DIR = "outputs/pipeline/raw"
PARSED_DIR = "outputs/pipeline/parsed"
URLS_PATH = "outputs/pipeline/urls.json"
RESULTS_PATH = "outputs/pipeline/results.json"
VERIFY_PATH = "outputs/pipeline/verify.json"


def parse_with_retry(text, url, tries=3):
    """Call parse_events, retrying with a 10-second pause on a 503 (model overloaded)."""
    for attempt in range(1, tries + 1):
        try:
            return parse_events(text, url)
        except Exception as e:
            if "503" not in str(e) or attempt == tries:
                raise
            print(f"    got a 503, retrying in 10s ({attempt}/{tries})...")
            time.sleep(10)


def url_key(url):
    """Short, stable cache file name for a URL (discover order can change between runs)."""
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def get_page(url):
    """Extract a page, reusing the cached copy if we've fetched it before."""
    raw_path = f"{RAW_DIR}/{url_key(url)}.json"

    if os.path.exists(raw_path):
        print("    loading cached page...")
        with open(raw_path) as f:
            return json.load(f)["page"]

    print("    extracting page...")
    page = extract_page(url)
    # Cache before parsing, so a parse failure doesn't waste the Nimble call
    with open(raw_path, "w") as f:
        json.dump({"url": url, "page": page}, f, indent=2)
    return page


class NotCached(Exception):
    """Raised in --cached mode for a page whose events were never cached."""


def get_events(url, offline=False):
    """Return (events, used_api) for a page, reusing cached parsed events if we have them.

    With offline=True, never call Nimble or the LLM: raise NotCached instead.
    """
    parsed_path = f"{PARSED_DIR}/{url_key(url)}.json"

    if os.path.exists(parsed_path):
        print("    loading cached events...")
        with open(parsed_path) as f:
            data = json.load(f)
        return [Event.model_validate(e) for e in data["events"]], False

    if offline:
        raise NotCached(url)

    page = get_page(url)
    found = parse_with_retry(page, url)
    # Cache even an empty list, so a page with no events isn't re-parsed every run
    with open(parsed_path, "w") as f:
        json.dump(
            {"url": url, "events": [e.model_dump(mode="json") for e in found]}, f, indent=2
        )
    return found, True


def load_urls(city, topic):
    """Load the URL list saved by a previous Discover run."""
    if not os.path.exists(URLS_PATH):
        sys.exit(f"--cached: {URLS_PATH} not found; run once without --cached first")
    with open(URLS_PATH) as f:
        saved = json.load(f)
    if (saved["city"], saved["topic"]) != (city, topic):
        sys.exit(
            f"--cached: {URLS_PATH} is for {saved['topic']!r} in {saved['city']}, "
            f"not {topic!r} in {city}; rerun without --cached"
        )
    return saved["urls"]


def not_actionable_reason(event, today):
    """Why an event is in neither tier. Checked in order; the first match wins."""
    if not is_in_scope(event):
        return "out of scope"
    if event.start_date is not None and event.start_date < today:
        return "past"
    if event.start_date is not None and event.start_date - today < MIN_LEAD_TIME:
        return "too soon"
    # Everything else: undated, canceled, or no CFP/sponsorship/callout we can act on
    return "no opening"


REASONS = ["out of scope", "past", "too soon", "no opening"]


def print_table(events, today, with_score=False):
    header = f"{'Score':<6}" if with_score else ""
    print(f"{header}{'Name':<40}{'Date':<12}{'Type':<11}{'Location':<25}URL")
    for e in events:
        score = f"{score_event(e, today):<6}" if with_score else ""
        print(
            f"{score}"
            f"{e.name[:38]:<40}"
            f"{str(e.start_date or '?'):<12}"
            f"{e.event_type:<11}"
            f"{e.location[:23]:<25}"
            f"{e.source_url}"
        )


def main(city="Los Angeles", topic="AI", cached=False, verify=False):
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PARSED_DIR, exist_ok=True)
    today = date.today()

    # 1. Discover candidate URLs; priority domains are already first, keep the top 25
    if cached:
        urls = load_urls(city, topic)
        print(f"Loaded {len(urls)} URLs from {URLS_PATH}\n")
    else:
        print(f"Discovering events for {topic!r} in {city}...")
        urls = discover_events(city, topic)[:MAX_URLS]
        with open(URLS_PATH, "w") as f:
            json.dump({"city": city, "topic": topic, "urls": urls}, f, indent=2)
        print(f"  {len(urls)} URLs to check (saved to {URLS_PATH})\n")

    # 2. Extract + parse each page (a listing page can return several events)
    events = []
    failed = []
    not_cached = []
    for i, url in enumerate(urls, start=1):
        print(f"[{i}/{len(urls)}] {url}")
        used_api = True
        try:
            found, used_api = get_events(url, offline=cached)
            print(f"    found {len(found)} event(s)")
            events.extend(found)
        except NotCached:
            used_api = False
            print("    not cached, skipping (--cached makes no API calls)")
            not_cached.append(url)
        except Exception as e:
            # One bad page shouldn't stop the whole run
            print(f"    FAILED: {e}")
            failed.append({"url": url, "error": str(e)})
        # Be polite to the APIs between pages (no need when everything came from cache)
        if used_api and i < len(urls):
            time.sleep(5)

    # 3. Remove duplicates: same name + start date counts as the same event
    unique = {}
    for event in events:
        key = (event.name.strip().lower(), event.start_date)
        unique.setdefault(key, event)
    events = list(unique.values())

    # 4. Sort into tiers using the rules in agent/score.py
    confirmed = [e for e in events if is_in_scope(e) and is_actionable(e, today)]
    leads = [e for e in events if is_outreach_lead(e, today)]
    tiered = {id(e) for e in confirmed + leads}
    not_actionable = [e for e in events if id(e) not in tiered]

    # 5. Rank: confirmed by score (highest first), leads by date (soonest first)
    confirmed.sort(key=lambda e: score_event(e, today), reverse=True)
    leads.sort(key=lambda e: e.start_date)  # is_outreach_lead requires a start_date

    # 6. Print both tables, then the not-actionable counts
    print(f"\n{len(confirmed)} confirmed opening(s):\n")
    print_table(confirmed, today, with_score=True)
    print(f"\n{len(leads)} outreach lead(s):\n")
    print_table(leads, today)

    reasons = {id(e): not_actionable_reason(e, today) for e in not_actionable}
    print(f"\n{len(not_actionable)} event(s) not actionable:")
    for reason in REASONS:
        count = sum(1 for r in reasons.values() if r == reason)
        print(f"  {reason:<14}{count}")
    if failed:
        print(f"{len(failed)} page(s) failed")
    if not_cached:
        print(f"{len(not_cached)} page(s) skipped, not cached")

    # 7. Save everything
    results = {
        "city": city,
        "topic": topic,
        "run_date": str(today),
        "urls": urls,
        "confirmed_openings": [
            {"score": score_event(e, today), **e.model_dump(mode="json")} for e in confirmed
        ],
        "outreach_leads": [e.model_dump(mode="json") for e in leads],
        "not_actionable": [
            {"reason": reasons[id(e)], **e.model_dump(mode="json")} for e in not_actionable
        ],
        "failed": failed,
        "not_cached": not_cached,
    }
    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved {RESULTS_PATH}")

    # 8. Optional: re-check the final events live (makes Nimble + LLM calls, even with --cached)
    if verify:
        run_verify(confirmed + leads)


def run_verify(final):
    """Verify each final event live and save what the model decided."""
    print(f"\nVerifying {len(final)} event(s) live...")
    checks = []
    for i, event in enumerate(final, start=1):
        print(f"[{i}/{len(final)}] {event.name}")
        try:
            check, steps = verify_event(event)
        except Exception as e:
            # One failed check shouldn't stop the rest
            print(f"    FAILED: {e}")
            checks.append({"name": event.name, "status": "failed", "error": str(e)})
            continue
        for step in steps:
            print(f"    {step}")
        print(f"    -> {check.status.upper()}: {check.note}")
        checks.append({"name": event.name, "steps": steps, **check.model_dump(mode="json")})
        if i < len(final):
            time.sleep(5)
    with open(VERIFY_PATH, "w") as f:
        json.dump(checks, f, indent=2)
    print(f"Saved {VERIFY_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the event pipeline for one city + topic.")
    parser.add_argument("city", nargs="?", default="Los Angeles")
    parser.add_argument("topic", nargs="?", default="AI")
    parser.add_argument(
        "--cached",
        action="store_true",
        help=f"offline: load URLs from {URLS_PATH} and use only cached events (no API calls)",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="after tiering, re-check each final event live (Nimble Extract + Search, LLM)",
    )
    args = parser.parse_args()
    main(args.city, args.topic, cached=args.cached, verify=args.verify)
