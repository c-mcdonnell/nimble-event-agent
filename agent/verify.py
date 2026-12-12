"""Planned (V2): Verify. Not used yet.

Re-check each draft event live (Nimble Search + Extract) before it is shown,
so changes like a cancellation or a moved date are caught. MAX_RETRIES caps
how many extra searches it can make for one event.
"""
MAX_RETRIES = 2


def verify_event(event):
    raise NotImplementedError("Verify is planned for V2 and not built yet")
