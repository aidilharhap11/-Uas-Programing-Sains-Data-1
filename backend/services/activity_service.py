"""
activity_service.py
Helpers for the dashboard "Recent Activity" feed.

Activity items are currently derived directly from session state inside the
route layer; this module is reserved for future persistence of an activity
log (e.g. recording uploads, cleaning operations and report exports).
"""


def describe_action(action, detail=""):
    """Return a short, human-readable label for an activity entry."""
    labels = {
        "upload": "Dataset uploaded",
        "clean": "Cleaning operation applied",
        "report": "Report generated",
        "export": "Data exported",
    }
    base = labels.get(action, "Activity")
    return f"{base}: {detail}" if detail else base
