"""Baseline: compare parsing a search snippet vs. a fully extracted page.

For each event in the answer key:
  1. Search for the event name and build a snippet from the top result
  2. Extract the event's page
  3. Parse both into Events and save them side by side

Run from the project folder:
    python scripts/baseline.py
"""
import csv
import json
import os
import sys
import time
from pathlib import Path

# Make agent/ importable (same as hello_llm.py)
sys.path.append(str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from langchain_nimble import NimbleSearchTool

from agent.extract import extract_page
from agent.parse import parse_event

# Load API keys from .env and create the search tool
load_dotenv()
search = NimbleSearchTool()

# Read the answer key
with open("answer_key/answer_key.csv") as f:
    rows = list(csv.DictReader(f))

os.makedirs("outputs/baseline/raw", exist_ok=True)


def parse_with_retry(text, url, tries=3):
    """Call parse_event, retrying with a 10-second pause on a 503 (model overloaded)."""
    for attempt in range(1, tries + 1):
        try:
            return parse_event(text, url)
        except Exception as e:
            if "503" not in str(e) or attempt == tries:
                raise
            print(f"    got a 503, retrying in 10s ({attempt}/{tries})...")
            time.sleep(10)


# Start small: only the first row
for i, row in enumerate(rows[:1], start=1):
    name = row["event_name"].strip()
    url = row["url"].strip()
    print(f"[{i}] {name}")

    raw_path = f"outputs/baseline/raw/{i}.json"
    if os.path.exists(raw_path):
        # 1. Reuse the cached Nimble results so we don't pay for them again
        print("    loading cached search + page...")
        with open(raw_path) as f:
            raw = json.load(f)
        snippet = raw["snippet"]
        page = raw["page"]
    else:
        # 1a. Search for the event name and build a snippet from the top result
        print("    searching...")
        results = search.invoke({
            "query": name,
            "search_depth": "lite",
            "max_results": 1,
        })
        top = results["results"][0] if results["results"] else {}
        snippet = f"{top.get('title', '')}\n{top.get('description', '')}"

        # 1b. Extract the full event page
        print("    extracting page...")
        page = extract_page(url)

        # 1c. Cache both before parsing, so a parse failure doesn't waste them
        with open(raw_path, "w") as f:
            json.dump({"snippet": snippet, "page": page}, f, indent=2)
        print(f"    cached {raw_path}")

    # 2. Parse both the snippet and the page into Events
    print("    parsing snippet...")
    snippet_event = parse_with_retry(snippet, url)
    print("    parsing page...")
    page_event = parse_with_retry(page, url)

    # 3. Save everything to outputs/baseline/<row number>.json
    output = {
        "event_name": name,
        "url": url,
        "snippet": snippet,
        "snippet_event": snippet_event.model_dump(mode="json"),
        "page_event": page_event.model_dump(mode="json"),
    }
    with open(f"outputs/baseline/{i}.json", "w") as f:
        json.dump(output, f, indent=2)
    print(f"    saved outputs/baseline/{i}.json")

    # Be polite to the APIs between rows
    time.sleep(5)
