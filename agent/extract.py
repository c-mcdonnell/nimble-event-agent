"""Stage 2: Extract (Nimble Extract).

Input:  an event page URL
Output: the page's rendered content, ready for the LLM to turn into an Event

Why Extract and not search snippets: sponsor logo grids, CFP pages and
dates often only exist on the fully rendered page.

YOU WRITE THIS (Phase 2).

"""
from dotenv import load_dotenv
from langchain_nimble import NimbleExtractTool

load_dotenv()
extract = NimbleExtractTool()


def extract_page(url: str) -> str:
    result = extract.invoke({"url": url})
    if result.startswith("Nimble API extract failed"):
        raise RuntimeError(result)
    return result
