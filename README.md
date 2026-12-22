# LA DevRel Event Intelligence Agent

Finds AI developer events in the greater Los Angeles area from the live web and sorts them for a DevRel team. 

**Confirmed openings** have an explicit CFP, sponsorship offer or "looking for speakers" callout, with time left to act: at least 3 days before a listed CFP deadline, otherwise at least 14 days before the event. 

**Outreach leads** are upcoming meetups and hackathons, at least 14 days out, with no explicit call: worth contacting the organizer. It uses [Nimble](https://nimbleway.com) to search and read the event pages, an LLM to pull facts from them, and plain Python rules to decide what's actionable.

## Architecture

```
Discover ──▶ Extract ──▶ Parse ──▶ Score ──▶ Verify (optional)
```

| Stage | What it does | File |
| --- | --- | --- |
| **Discover** | **Nimble Search** runs six queries (meetup, hackathon, conference, CFP, call for speakers, summit), drops blocked domains, puts event platforms first and aggregators last, keeps the top 25 URLs | `agent/discover.py` |
| **Extract** | **Nimble Extract** fetches each page fully rendered, so dates, CFP text and sponsor lists that snippets leave out are there to read | `agent/extract.py` |
| **Parse** | The LLM fills a Pydantic `Event` schema with facts **from the page only**, leaving a field null when the page doesn't state it, plus a word-for-word evidence quote. It makes no judgments: it's told not to decide whether dates have passed. One page can produce many events | `agent/parse.py`, `agent/schema.py` |
| **Score** | **Code** decides: in scope (Greater LA, not online), actionable, outreach lead, and a 0–4 score | `agent/score.py` |
| **Verify** | Optional (`--verify`). For each final event, **Nimble Extract** refetches its page live and the LLM decides: confirmed, changed (canceled, postponed or new date) or need more. On "need more" the LLM writes its own search query; **Nimble Search** finds a page, Extract reads it, and the model decides again. Capped at 2 extra searches per event (`MAX_RETRIES`) | `agent/verify.py` |

**The LLM extracts facts; code makes the judgments.** That keeps date math reliable and makes every decision testable (23 unit tests) and explainable. The model can't "interpret" the rules.

## Setup

```bash
git clone https://github.com/c-mcdonnell/nimble-event-agent.git && cd nimble-event-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env`:

| Key | Needed for |
| --- | --- |
| `NIMBLE_API_KEY` | Search and Extract |
| `GOOGLE_API_KEY` | Gemini (default LLM) |
| `ANTHROPIC_API_KEY` | Optional: only if you set `LLM_PROVIDER=claude` |

Just want to replay the results? `--cached`, `test_score.py` and `score_baseline.py` make no API calls, but the Nimble and model tools load at startup, so a `.env` file must exist. The copied `.env.example`, placeholders and all, is enough.

Check the keys work:

```bash
python scripts/hello_nimble.py
python scripts/hello_llm.py
```

## How to run

```bash
python scripts/run_pipeline.py                       # full run, Los Angeles + AI (about 30 min on Gemini's free tier)
python scripts/run_pipeline.py "Los Angeles" "AI agents"   # city + topic (domain and scope lists are LA-tuned; adjust for chosen city)
python scripts/run_pipeline.py --cached              # instant offline replay: no Nimble or LLM calls
python scripts/run_pipeline.py --cached --verify     # replay, then re-check the final events live (Nimble + LLM calls, about 1–3 min)
python scripts/test_score.py                         # 23 tests for the scoring rules
```
Parsed events, the URL list and baseline outputs are committed, so --cached and score_baseline.py reproduce these results on a fresh clone. Raw page text isn't committed; a full run fetches it again.

The pipeline prints both tiers, counts the rest by reason, and saves everything to `outputs/pipeline/results.json`.

To rerun the evaluation: `python scripts/baseline.py` then `python scripts/score_baseline.py`.

`baseline.py` uses the eval-set events as input: it fetches each snippet and page (Nimble) and saves what the model extracted (Gemini). `score_baseline.py` compares those saved results to the eval set, with no API calls.
Rerun `baseline.py` only if the prompt, schema, model or list of events changes; after fixing eval-set values or scoring rules, rerun `score_baseline.py` alone.

## Results

### Baseline: search snippet vs. extracted page

`answer_key/answer_key.csv` holds the eval set: 14 events. For each one, the same prompt and model parsed (a) the top search snippet from Nimble Search and (b) the page fetched with Nimble Extract. Only the input differs. Then 5 fields (start date, location, CFP open, sponsorship available, sponsors) were compared to the eval set.

The table covers the 10 in-scope Greater LA events, whose eval-set values I verified by hand on each event's own page (50 comparisons per row). The other 4 rows (AILA World Congress, Split the Difference, Immigration Impact Awards, UCalgary & WeCloudData) are out-of-scope traps that the scope rule filters out; their eval-set values weren't verified, so they're left out of the table. `score_baseline.py` prints all 14; including the traps, the totals are snippet 24 correct / 42 missed / 4 wrong and Extract 48 / 16 / 6.

| Source | Correct | Missed | Wrong | Start dates right |
| --- | --- | --- | --- | --- |
| Search snippet | 24% | 74% | 2% | 2 / 10 |
| **Nimble Extract** | **74%** | 26% | **0%** | **9 / 10** |

Snippets mostly don't contain the event details being scored. On the 10 in-scope events, Extract found three times as many as snippets (37 vs. 12 of 50), and every value it gave matched the eval set. When the page didn't state something, the model left the field empty instead of guessing.

### Pipeline output

Los Angeles + AI, replayed with `--cached` on 2026-12-08 from a demo dataset that combines two full runs (URL caps of 15 and 25), so `urls.json` lists 34 URLs; 3 were never parsed. Tiers depend on today's date, so counts shift from day to day.

| Tier | Count |
| --- | --- |
| Confirmed openings | 2 (Agentic AI Summit, 2027 Law and AI Summit; both score 4) |
| Outreach leads | 4 (e.g. Physical AI Workshop and Meetup, IrvineHacks 2027) |
| Not actionable | 341: 220 out of scope, 50 past, 21 too soon (< 14 days), 50 no opening |

Most of the "out of scope" events come from aggregator listings that cover many cities.

## Design decisions

- **Two lead times.** Writing a CFP proposal takes days, not weeks, so a listed CFP deadline needs 3+ days left (`MIN_CFP_LEAD_TIME`). Showing up or sponsoring needs real planning, so otherwise the event must be 14+ days out (`MIN_LEAD_TIME`).

- **Two tiers.** A *confirmed opening* is in Greater LA and either has a CFP deadline at least 3 days out, has an open CFP or sponsorship with the event at least 14 days out, or has an explicit "looking for speakers/sponsors" callout. Very few events pass that bar. Small meetups and hackathons often take speakers and sponsors without saying so on the page, so in-scope ones at least 14 days out become *outreach leads* instead of being dropped. Only meetups and hackathons can be leads: conferences run formal CFPs, so if no open CFP shows on the page, it's usually closed; community events find speakers and sponsors informally.
- **Rules in code, not the prompt.** `is_in_scope`, `is_actionable`, `is_outreach_lead` and `score_event` are plain functions with unit tests. The prompt only asks for facts, and Pydantic rejects output that doesn't fit the schema (e.g. an event with no source URL or evidence quote).
- **Tuned to LA + AI for V1.** The Greater LA place list, the blocked, priority and low-priority domains, and the search queries were all tuned on this one city and topic. Other cities run but will be filtered as out of scope until the place list is generalized. The list matches place names in the location text, so it can miss places: Huntington Beach, Beverly Hills and Glendale were added after spot-checking. A V2 would geocode locations instead.
- **Caching.** Extracted pages (`outputs/pipeline/raw/`) and parsed events (`outputs/pipeline/parsed/`) are cached per URL, so reruns skip Nimble and the LLM for pages already seen. Pages are cached before parsing, so a parse failure doesn't waste the Extract call. `--cached` also reuses the saved URL list, so a replay makes no API calls at all. Delete `parsed/` after changing the prompt or schema.
- **Model-agnostic.** `agent/llm.py` is the only place a model is named. Set `LLM_PROVIDER=claude` in `.env` to switch from Gemini to Claude.

## Limitations and next steps

**Known limitations**

- **Audience fit isn't checked.** A law conference (2027 Law and AI Summit) made the top tier.
- **Event type is sometimes mislabeled** by the model. This matters because only meetups and hackathons can become outreach leads.
- **Scope and source lists are tuned to LA + AI** for V1.
- **Listing pages often lack CFP details**, so events found only on a listing tend to land in "no opening" or outreach leads.
- **Verify's evidence quote isn't checked against the page.** The prompt requires a word-for-word quote, but code doesn't confirm it appears in the page text.
- **Verify can accept an aggregator listing as confirmation**, and it takes only the top search result, so a weak query can land on a listing or a page it already read.
- **Only 503 errors are retried.** Any other API error marks that page (or that Verify check) as failed, and the run continues with the rest.

**Next steps**

- **Harden Verify**: check the evidence quote is on the page, skip URLs already read, reject aggregator domains as confirmation, and expire cached pages after N days so the main run doesn't rely on stale data.
- **Audience-fit rule** in `score.py`, so off-target events like the law summit drop out of the top tier.
- **Learn low-value sources automatically**, instead of hand-maintaining the blocked and low-priority domain lists, based on which sources keep producing out-of-scope or past events.

## Project layout

| Path | What it is |
| --- | --- |
| `agent/` | Pipeline stages, schema, LLM selection |
| `scripts/run_pipeline.py` | End-to-end run |
| `scripts/test_score.py` | Scoring rule tests |
| `scripts/baseline.py`, `scripts/score_baseline.py` | Snippet vs. Extract evaluation |
| `answer_key/answer_key.csv` | Hand-checked events used for evaluation |
| `answer_key/url_triage.csv` | Hand-labeled discovered URLs (listing, past, wrong city, noise...) |

## Technologies

- **Nimble**: Search and Extract, via `langchain-nimble`
- **LangChain**: tool and model wrappers, structured output
- **Gemini** (`gemini-2.5-flash`), swappable to **Claude** with one env var
- **Pydantic**: the contract between stages
- **Ruff**: linting
