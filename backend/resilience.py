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


def configured_reserves(settings):
    values = getattr(settings, "free_reserves", None)
    if values is None:
        values = os.getenv("COUNCIL_FREE_RESERVES", "").split(",")
    result = []
    for value in values:
        name = value.strip().removeprefix("openrouter:")
        route = "openrouter:" + name
        if free_route(name) and route not in result and len(name) <= 180:
            result.append(route)
    return result[:2]


def validate_reserves(values):
    if len(values) > 2 or not all(free_route(v) and len(v.removeprefix("openrouter:")) <= 180 for v in values):
        raise ValueError("Choose at most two free OpenRouter routes")
    routes = ["openrouter:" + v.removeprefix("openrouter:") for v in values]
    if len(routes) != len(set(routes)):
        raise ValueError("Duplicate reserve")
    return routes


def reserves(models, settings=None):
    """Only explicitly configured free routes may receive a new copy of a prompt."""
    if not models or not all(map(free_route, models)):
        return []
    used = {m.removeprefix("openrouter:") for m in models}
    if settings is None:
        from .settings import get_settings
        settings = get_settings()
    return [route for route in configured_reserves(settings)
            if route.removeprefix("openrouter:") not in used]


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
