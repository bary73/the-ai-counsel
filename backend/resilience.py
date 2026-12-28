"""Bounded recovery for OpenRouter free models. No implicit paid routes."""
import math
import os
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def free_route(model):
    name = (model or "").removeprefix("openrouter:")
    return name == "openrouter/free" or bool(
        re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+:free", name)
    )


def skip_preflight(models):
    # Stage 1 already isolates per-model errors. A probe for every member
    # consumes quota and lets one failed probe block all other members.
    return len(set(models)) > 1 or any(map(free_route, models))


def reserves(models):
    """Only explicitly configured free routes may receive a new copy of a prompt."""
    if not models or not all(map(free_route, models)):
        return []
    used = {m.removeprefix("openrouter:") for m in models}
    result = []
    for value in os.getenv("COUNCIL_FREE_RESERVES", "").split(","):
        name = value.strip().removeprefix("openrouter:")
        if free_route(name) and name not in used:
            used.add(name)
            result.append("openrouter:" + name)
    return result[:2]


def retry_seconds(value):
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        try:
            delta = parsedate_to_datetime(value) - datetime.now(timezone.utc)
            return max(1, math.ceil(delta.total_seconds()))
        except (TypeError, ValueError, OverflowError, AttributeError):
            return 60


# Process-local, keyed by route, not by vendor. A shared-pool failure on one
# model is not evidence that all routes on the account are unavailable.
_paused = {}


def cooldown(model):
    entry = _paused.get(model)
    if entry:
        until, reason = entry
        seconds = math.ceil(until - time.monotonic())
        if seconds > 0:
            return dict(content=None, error="rate_limited",
                        error_message=f"{reason}. Retry in {seconds}s", retry_after=seconds)
        _paused.pop(model, None)


def rate_limit(model, response):
    try:
        meta = response.json()["error"]["metadata"]
    except (ValueError, KeyError, TypeError):
        meta = {}
    if not isinstance(meta, dict):
        meta = {}
    # Never include the raw provider payload, account IDs or credentials.
    source = meta.get("limit_source")
    if not isinstance(source, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", source):
        source = "unknown"
    reason = f"HTTP 429: {source}"
    wait = min(retry_seconds(response.headers.get("Retry-After")), 2147483647)
    if free_route(model):
        until = time.monotonic() + wait
        if until >= _paused.get(model, (0,))[0]:
            _paused[model] = (until, reason)
    return dict(content=None, error="rate_limited", retry_after=wait,
                error_message=f"{reason}. Retry in {wait}s")
