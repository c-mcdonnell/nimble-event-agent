"""Stage 1: Discover (Nimble Search).

Input:  a city + topic, e.g. ("Los Angeles", "AI agents")
Output: a list of candidate event URLs to look at more closely

YOU WRITE THIS (Phase 2). Steps:
  1. Build a handful of search queries (meetups, hackathons, conferences, CFPs)
  2. Call Nimble Search for each one
  3. Keep the URLs that look like event pages; drop duplicates
"""

# Imports
from dotenv import load_dotenv
from langchain_nimble import NimbleSearchTool

load_dotenv()
search = NimbleSearchTool()

# Create list of blocked domains and priority domains
BLOCKED = [
    "youtube.com",
    "reddit.com",
    "facebook.com",
    "linkedin.com",
]

PRIORITY = [
    "meetup.com",
    "luma.com",
]

 # Filter: drop any URL containing a BLOCKED domain
def is_blocked(url: str) -> bool:
  for domain in BLOCKED:
    if domain in url:
      return True
  return False

  #determine priority
def is_priority(url: str) -> bool:
  for domain in PRIORITY:
    if domain in url:
      return True
  return False

def discover_events(city: str, topic: str) -> list[str]:

    # Build a list of queries from city + topic
    queries = [
        f"{topic} meetup {city}",
        f"{topic} hackathon {city}",
        f"{topic} conference {city}",
        f"{topic} cfp {city}",
    ]
    urls = set()
    
    # Loop through the queries, searching each
    for query in queries:
      
      results = search.invoke({
        "query": query,
        "search_depth": "lite",
        "max_results": 10
      })

    # filter out blocked domains
      for result in results["results"]:
        url = result["url"]
        if not is_blocked(url):
          urls.add(url)

    #determine priority URLs & return prioritized list of URLs
    priority_urls = []
    other_urls = []
    for url in urls:
      if is_priority(url):
        priority_urls.append(url)
      else:
        other_urls.append(url)
    return sorted(priority_urls) + sorted(other_urls)