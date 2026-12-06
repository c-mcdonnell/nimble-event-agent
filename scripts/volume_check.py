# scripts/volume_check.py
# 1. Imports: json, load_dotenv, NimbleSearchTool
import json
import os

from dotenv import load_dotenv
from langchain_nimble import NimbleSearchTool

# 2. Load .env and create the search tool
load_dotenv()
search = NimbleSearchTool()

# 3. A list of queries
sample_queries = [
    "AI Hackathons in LA",
    "meetup.com Los angeles AI events",
    "LA Tech Week AI events",
    "LLM meet ups Los Angeles",
    "generative AI conference Los Angeles 2027",
    "lu.ma Los Angeles AI events",
    "AI agent meet ups LA",
    "AILA community events"
]

# 4. An empty set to collect unique URLs
urls = set()

# 5. Loop over the queries:
#      - call search with query, search_depth="lite", max_results=10
#      - save the result to outputs/search_results/<something unique per query>.json
#      - add each result's URL to the set

os.makedirs("outputs/search_results", exist_ok=True)

for i, query in enumerate(sample_queries, start=1):

    results = search.invoke({
        "query": query,
        "search_depth": "lite",
        "max_results": 10
    })

    #save output to JSON
    with open(f"outputs/search_results/search_{i}.json", "w") as f:
        json.dump(results, f, indent=2)
        
    #collect the urls
    for output in results["results"]:
        urls.add(output["url"])
# 6. Print how many unique URLs you found, and the URLs themselves
print(len(urls))
print(sorted(urls))