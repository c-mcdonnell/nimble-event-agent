"""Score the baseline: compare snippet_event and page_event to the answer key.

Row N of answer_key/answer_key.csv (1-based) matches outputs/baseline/N.json.
Each field comparison is one of:
  correct - matches the key (key unknown + model null also counts as correct)
  missed  - model returned null/empty, but the key has a real value
  wrong   - model returned a value that doesn't match the key
            (including any value where the key says unknown)

Run from the project folder:
    python scripts/score_baseline.py
"""
import csv
import json
import os
from datetime import datetime

KEY_PATH = "answer_key/answer_key.csv"
OUT_PATH = "outputs/baseline/scores.csv"
FIELDS = ["start_date", "location", "cfp_open", "sponsorship_available", "current_sponsors"]
SOURCES = ["snippet", "page"]


def is_empty(value):
    """Null, blank, an empty list/set, or the literal string 'null' all mean 'no answer'."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in ("", "null", "unknown")
    if isinstance(value, (list, set)):
        return len(value) == 0
    return False


# --- Turn answer-key cells into comparable values (None = unknown) ---

def key_date(cell):
    """Key dates look like 2026-12-07 (or older 12/7/26 style). Convert to ISO (YYYY-MM-DD) like the model's."""
    cell = cell.strip()
    if is_empty(cell):
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%y", "%m/%d/%Y"):
        try:
            return datetime.strptime(cell, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Unrecognized date in answer key: {cell!r}")


def key_bool(cell):
    """Map yes/no/unknown to True/False/None (case-insensitive; blank = unknown)."""
    return {"yes": True, "no": False}.get(cell.strip().lower())


def key_sponsors(cell):
    """Sponsors are separated by semicolons. 'no' means no sponsors (empty set); blank = unknown."""
    cell = cell.strip()
    if cell.lower() == "no":
        return set()
    if is_empty(cell):
        return None
    return {s.strip().lower() for s in cell.split(";") if s.strip()}


def key_locations(cell):
    """Acceptable locations are separated by semicolons. Blank = unknown."""
    if is_empty(cell):
        return None
    return [s.strip().lower() for s in cell.split(";") if s.strip()] or None


# --- Field-specific match rules (only called when both sides have a value) ---

def match_date(key, model):
    # Dates must match exactly.
    return key == model


def match_location(key, model):
    # Correct if any acceptable key value appears anywhere in the model's location text (case-insensitive).
    return any(k in model.lower() for k in key)


def match_bool(key, model):
    return key == model


def match_sponsors(key, model):
    # Compare as case-insensitive sets, so order and capitalization don't matter.
    return key == {s.strip().lower() for s in model}


def score(key, model, match):
    """Return correct / missed / wrong for one field."""
    if is_empty(model):
        # Model said nothing. Correct if the key is unknown or also empty
        # (e.g. key says 'no' sponsors and the model returned []), else missed.
        return "correct" if is_empty(key) else "missed"
    if key is None:
        # Model gave a value but the key says unknown: that's a guess, so wrong.
        return "wrong"
    return "correct" if match(key, model) else "wrong"


def key_values(row):
    """Pull the five fields from one answer-key row. None = unknown."""
    return {
        "start_date": key_date(row["start_date"]),
        # The key holds one or more acceptable locations separated by semicolons; blank = unknown.
        "location": key_locations(row["location"]),
        "cfp_open": key_bool(row["cfp_open"]),
        "sponsorship_available": key_bool(row["sponsorship_available"]),
        # The key's column is called 'sponsors'.
        "current_sponsors": key_sponsors(row["sponsors"]),
    }


MATCHERS = {
    "start_date": match_date,
    "location": match_location,
    "cfp_open": match_bool,
    "sponsorship_available": match_bool,
    "current_sponsors": match_sponsors,
}


def main():
    with open(KEY_PATH) as f:
        rows = list(csv.DictReader(f))

    details = []  # one dict per (event, source, field)
    for i, row in enumerate(rows, start=1):
        path = f"outputs/baseline/{i}.json"
        if not os.path.exists(path):
            print(f"Skipping row {i}: {path} not found")
            continue
        with open(path) as f:
            result = json.load(f)

        key = key_values(row)
        for source in SOURCES:
            event = result[f"{source}_event"]
            for field in FIELDS:
                details.append({
                    "row": i,
                    "event_name": row["event_name"].strip(),
                    "source": source,
                    "field": field,
                    "key_value": key[field],
                    "model_value": event.get(field),
                    "outcome": score(key[field], event.get(field), MATCHERS[field]),
                })

    # Per-event table: each cell is snippet/page outcome, e.g. "M/C" = snippet missed, page correct.
    letter = {"correct": "C", "missed": "M", "wrong": "W"}
    lookup = {(d["row"], d["source"], d["field"]): d["outcome"] for d in details}
    event_rows = sorted({(d["row"], d["event_name"]) for d in details})

    print("Cells are snippet/page: C = correct, M = missed, W = wrong\n")
    header = f"{'#':>3}  {'event':<40}" + "".join(f"{f:>23}" for f in FIELDS)
    print(header)
    print("-" * len(header))
    for i, name in event_rows:
        cells = "".join(
            f"{letter[lookup[(i, 'snippet', f)]] + '/' + letter[lookup[(i, 'page', f)]]:>23}"
            for f in FIELDS
        )
        print(f"{i:>3}  {name[:40]:<40}{cells}")

    # Totals of correct / missed / wrong for snippet vs. page.
    print(f"\n{'source':<10}{'correct':>9}{'missed':>9}{'wrong':>9}")
    for source in SOURCES:
        counts = [sum(1 for d in details if d["source"] == source and d["outcome"] == o)
                  for o in ("correct", "missed", "wrong")]
        print(f"{source:<10}" + "".join(f"{c:>9}" for c in counts))

    # Save every comparison so individual misses can be inspected.
    with open(OUT_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(details[0].keys()))
        writer.writeheader()
        for d in details:
            # Write sets as sorted, semicolon-separated text so the CSV stays readable.
            d = {k: "; ".join(sorted(v)) if isinstance(v, (set, list)) else v for k, v in d.items()}
            writer.writerow(d)
    print(f"\nSaved {len(details)} comparisons to {OUT_PATH}")


if __name__ == "__main__":
    main()
