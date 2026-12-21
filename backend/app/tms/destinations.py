"""Build TMS URLs only from the server-configured base. Callers pass paths, never URLs.

This prevents a key from being forwarded to any host other than the configured,
allowlisted TMS (for example the different host named in the pilot pack README).
"""
from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

from app.config import ALLOWED_TMS_HOSTS

_PATH_RE = re.compile(r"^/v1/[A-Za-z0-9/_\-{}.]*$")


class DisallowedDestination(ValueError):
    pass


def build_tms_url(base_url: str, path: str) -> str:
    base = urlsplit(base_url)
    if base.scheme != "https" or base.hostname not in ALLOWED_TMS_HOSTS:
        raise DisallowedDestination("configured TMS base is not allowed")
    if "://" in path or path.startswith("//") or ".." in path or not _PATH_RE.match(path):
        raise DisallowedDestination("TMS path must be a relative /v1/ path")
    return base_url.rstrip("/") + path


def path_segment(value: str) -> str:
    """Encode an untrusted value (e.g. an AWB) as a single path segment."""
    if not value or len(value) > 64:
        raise DisallowedDestination("invalid path segment")
    return quote(value, safe="")
