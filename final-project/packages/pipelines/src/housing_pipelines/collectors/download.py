"""Download with retries, shared by the collectors."""

import time
from collections.abc import Callable
from typing import Any

import httpx

RETRY_SECONDS = 5


def download[T](
    client: httpx.Client,
    url: str,
    parse: Callable[[httpx.Response], T],
    params: dict[str, Any] | None = None,
    attempts: int = 3,
) -> T:
    """Request a URL and parse the answer, trying again if either fails.

    SSSB sometimes answers with an empty or error page and status 200, so `parse` must
    raise ValueError if the answer isn't what it expects.
    """
    for attempts_left in reversed(range(attempts)):
        try:
            return parse(client.get(url, params=params).raise_for_status())
        except (httpx.HTTPError, ValueError):
            if attempts_left == 0:
                raise
            time.sleep(RETRY_SECONDS)
    raise ValueError("attempts must be at least 1")
