"""Stage 1: Discover (Nimble Search).

Input:  a city + topic, e.g. ("Los Angeles", "AI agents")
Output: a list of candidate event URLs to look at more closely

YOU WRITE THIS (Phase 2). Steps:
  1. Build a handful of search queries (meetups, hackathons, conferences, CFPs)
  2. Call Nimble Search for each one
  3. Keep the URLs that look like event pages; drop duplicates
"""


def discover_events(city: str, topic: str) -> list[str]:
    raise NotImplementedError("Phase 2: write the Nimble Search calls here")
