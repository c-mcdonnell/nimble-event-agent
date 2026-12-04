"""Stage 3: Verify (Nimble Search + Extract). The one agentic stage.

Input:  a draft Event
Output: a verified Event (or None if the evidence doesn't hold up)

The LLM decides: is the evidence good enough? If not (e.g. no CFP date
on the page), it searches again for the missing piece.
MAX_RETRIES stops it looping forever (and running up a bill).

YOU WRITE THIS (Phase 2).
"""
MAX_RETRIES = 2


def verify_event(event):
    raise NotImplementedError("Phase 2: write the verify loop here")
