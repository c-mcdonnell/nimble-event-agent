"""Stage 1: Discover (Nimble Search).

Builds searches from a city + topic, collects result URLs, drops blocked
domains, and returns them ordered: event platforms first, general pages next,
aggregators last. Domain lists are tuned on Los Angeles + AI.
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
    "conferencealert.com",
    "conferencenext.com",
]

PRIORITY = [
    "meetup.com",
    "luma.com",
    "lu.ma",
    "eventbrite.com"
]

LOW_PRIORITY = ["aievents.now", "agentconfs.com", "dev.events", "allevents.in"]


# Filter: drop any URL containing a BLOCKED domain
def is_blocked(url: str) -> bool:
    for domain in BLOCKED:
        if domain in url:
            return True
    return False

    # determine priority


def is_priority(url: str) -> bool:
    for domain in PRIORITY:
        if domain in url:
            return True
    return False

    # determine low priority


def is_low_priority(url: str) -> bool:
    for domain in LOW_PRIORITY:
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
        f"{topic} call for speakers {city}",
        f"{topic} summit {city}",
    ]
    urls = set()

    # Loop through the queries, searching each
    for query in queries:
        results = search.invoke(
            {"query": query, "search_depth": "lite", "max_results": 10}
        )

        # filter out blocked domains
        for result in results["results"]:
            url = result["url"]
            if not is_blocked(url):
                urls.add(url)

    # determine priority URLs & return prioritized list of URLs
    priority_urls = []
    other_urls = []
    low_priority_urls = []
    for url in urls:
        if is_priority(url):
            priority_urls.append(url)
        elif is_low_priority(url):
            low_priority_urls.append(url)
        else:
            other_urls.append(url)
    return sorted(priority_urls) + sorted(other_urls) + sorted(low_priority_urls)
