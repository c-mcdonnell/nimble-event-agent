"""Phase 0 checkpoint: make your first raw Nimble calls and read what comes back.

Run from the project folder:
    python scripts/hello_nimble.py

Goal: look at the output and name the fields you'll actually use.
"""
from dotenv import load_dotenv
from langchain_nimble import NimbleExtractTool, NimbleSearchTool


load_dotenv()  # reads NIMBLE_API_KEY from .env

search = NimbleSearchTool()
extract = NimbleExtractTool()

# 1. What inputs does each tool expect? (Check this before calling.)
# print("Search tool inputs:", search.args)
# print("Extract tool inputs:", extract.args)


# 2. A search. If this errors, adjust the input names to match what step 1 printed.
# results = search.invoke({"query": "AI agents meetup Los Angeles"})
# print("\n--- SEARCH RESULT ---")
# print(results)


# 3. An extract. Swap in a real LA event URL from the search results.
# page = extract.invoke({"url": ["https://example.com/some-event"]})
page = extract.invoke({"url": "https://www.meetup.com/la-ai-llms/"})
print("\n--- EXTRACT RESULT ---")
print(page) 
