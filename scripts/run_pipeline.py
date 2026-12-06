"""Run the full pipeline for one city + topic.

  1. Discover candidate URLs (Nimble Search)
  2. Extract each page (Nimble Extract, cached) and parse every event on it
  3. Drop duplicates, split actionable / not actionable, rank by score
  4. Print a ranked table and save everything to outputs/pipeline/results.json

Run from the project folder:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py "San Francisco" "AI agents"
    python scripts/run_pipeline.py --cached   # reuse outputs/pipeline/urls.json, skip Discover

Caches (all under outputs/pipeline/, keyed by a hash of the URL):
    raw/<hash>.json     extracted page text (skips Nimble Extract)
    parsed/<hash>.json  events parsed from that page (skips the LLM)
    urls.json           the discovered URL list (used by --cached)
With --cached and warm caches, a rerun makes no Nimble or LLM calls.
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
from agent.score import is_actionable, score_event

MAX_URLS = 15
RAW_DIR = "outputs/pipeline/raw"
PARSED_DIR = "outputs/pipeline/parsed"
URLS_PATH = "outputs/pipeline/urls.json"
RESULTS_PATH = "outputs/pipeline/results.json"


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


def get_events(url):
    """Return (events, used_api) for a page, reusing cached parsed events if we have them."""
    parsed_path = f"{PARSED_DIR}/{url_key(url)}.json"

    if os.path.exists(parsed_path):
        print("    loading cached events...")
        with open(parsed_path) as f:
            data = json.load(f)
        return [Event.model_validate(e) for e in data["events"]], False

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


def main(city="Los Angeles", topic="AI", cached=False):
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PARSED_DIR, exist_ok=True)
    today = date.today()

    # 1. Discover candidate URLs; priority domains are already first, keep the top 15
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
    for i, url in enumerate(urls, start=1):
        print(f"[{i}/{len(urls)}] {url}")
        used_api = True
        try:
            found, used_api = get_events(url)
            print(f"    found {len(found)} event(s)")
            events.extend(found)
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

    # 4. Split into actionable / not actionable
    actionable = [e for e in events if is_actionable(e, today)]
    not_actionable = [e for e in events if not is_actionable(e, today)]

    # 5. Rank the actionable events, highest score first
    ranked = sorted(actionable, key=lambda e: score_event(e, today), reverse=True)

    # 6. Print the ranked table
    print(f"\n{len(ranked)} actionable event(s):\n")
    print(f"{'Score':<6}{'Name':<40}{'Date':<12}{'Type':<11}{'Location':<25}URL")
    for e in ranked:
        print(
            f"{score_event(e, today):<6}"
            f"{e.name[:38]:<40}"
            f"{str(e.start_date or '?'):<12}"
            f"{e.event_type:<11}"
            f"{e.location[:23]:<25}"
            f"{e.source_url}"
        )
    print(f"\n{len(not_actionable)} event(s) not actionable")
    if failed:
        print(f"{len(failed)} page(s) failed")

    # 7. Save everything
    results = {
        "city": city,
        "topic": topic,
        "run_date": str(today),
        "urls": urls,
        "actionable": [
            {"score": score_event(e, today), **e.model_dump(mode="json")} for e in ranked
        ],
        "not_actionable": [e.model_dump(mode="json") for e in not_actionable],
        "failed": failed,
    }
    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved {RESULTS_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the event pipeline for one city + topic.")
    parser.add_argument("city", nargs="?", default="Los Angeles")
    parser.add_argument("topic", nargs="?", default="AI")
    parser.add_argument(
        "--cached",
        action="store_true",
        help=f"load the URL list from {URLS_PATH} instead of running Discover",
    )
    args = parser.parse_args()
    main(args.city, args.topic, cached=args.cached)
