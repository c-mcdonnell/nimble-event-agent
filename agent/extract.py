"""Stage 2: Extract (Nimble Extract).

Input:  an event page URL
Output: the page's rendered content, ready for the LLM to turn into an Event

Why Extract and not search snippets: sponsor logo grids, CFP pages and
dates often only exist on the fully rendered page.

YOU WRITE THIS (Phase 2).
"""


def extract_page(url: str) -> str:
    raise NotImplementedError("Phase 2: write the Nimble Extract call here")
