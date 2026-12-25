"""Optional Langfuse 2.x integration. No network client is enabled by default."""
import logging
import re


def report_decision(client, trace_id: str | None, status: str) -> None:
    """Attach a human outcome to an existing interview trace, never a quality rating."""
    if client is None or not trace_id or not re.fullmatch(r"[a-fA-F0-9-]{16,64}", trace_id):
        return
    try:
        client.score(trace_id=trace_id, name="recruiter_decision",
                     value=status, data_type="CATEGORICAL")
    except Exception:
        logging.warning("Could not record recruiter outcome. Decision already saved.")
