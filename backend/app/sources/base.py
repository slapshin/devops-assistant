"""Limits, windows and the kind adapter shared by every source kind."""

from collections.abc import Awaitable, Callable, Collection
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

import httpx

from app.domain.common import Scope, SourceKind
from app.domain.projects import ConnectionTest

HISTORY_DAYS = 28
"""Days collected before T: the 14-day trend plus up to 14 baseline days for its oldest day."""

MAX_RESPONSE_BYTES = 64 * 1024 * 1024
CHUNK_SECONDS = 7 * 86400


@dataclass
class ClientLimits:
    timeout_seconds: float = 30.0
    concurrency: int = 4
    retries: int = 1
    max_response_bytes: int = MAX_RESPONSE_BYTES
    chunk_seconds: int = CHUNK_SECONDS
    cache_entries: int = 256
    cache_ttl_seconds: float = 600.0


@dataclass(frozen=True)
class SourceKindAdapter[C, S]:
    """Everything the shared connection code needs to know about one source kind.

    ``C`` is the kind's resolved connection, ``S`` its open source. Each kind's ``connect``
    module exports one; ``app.sources.connections`` keeps them in its registry.
    """

    kind: SourceKind
    url_field: str
    """Field of the kind's source input holding its URL (``synthetic://<scenario>`` offline)."""
    scenarios: Collection[str]
    """Synthetic scenarios the kind serves."""
    connect: Callable[[C, httpx.AsyncBaseTransport | None], AbstractAsyncContextManager[S]]
    """Opens the source; its clients are closed when the context exits."""
    probe: Callable[[S, Scope], Awaitable[ConnectionTest]]
    """Connection test of an open source; source errors become a failed test, not an error."""
