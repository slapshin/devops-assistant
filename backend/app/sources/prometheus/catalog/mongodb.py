"""MongoDB signals (Percona mongodb_exporter)."""

from app.domain.common import EntityKind, SignalFamily, Unit
from app.sources.prometheus.catalog.base import (
    Direction,
    Role,
    SignalDef,
    aggregate,
    q,
    sel,
    sum_rate,
)

# percona/mongodb_exporter (v0.40+) with its native serverStatus names (`mongodb_ss_*`); the
# compatibility-mode `mongodb_mongod_*` duplicates are not used. `instance` is one mongod: the
# exporter address with one exporter per mongod, its usual deployment. Every signal is
# server-wide; replica-set, sharding, per-database and per-collection metrics are not covered.
MONGO = ("job", "instance")
MONGO_TRAFFIC = "mongo_operations"
MONGO_QUERIES = "mongo_queries"

_UP = "mongodb_up"
_CONNECTIONS = "mongodb_ss_connections"
_OPCOUNTERS = "mongodb_ss_opcounters"
_LATENCY = "mongodb_ss_opLatencies_latency"
_OPS = "mongodb_ss_opLatencies_ops"
_CACHE_USED = "mongodb_ss_wt_cache_bytes_currently_in_the_cache"
_CACHE_DIRTY = "mongodb_ss_wt_cache_tracked_dirty_bytes_in_the_cache"
_CACHE_MAX = "mongodb_ss_wt_cache_maximum_bytes_configured"
_LOCK_QUEUE = "mongodb_ss_globalLock_currentQueue"
_COLLECTION_SCANS = "mongodb_ss_metrics_queryExecutor_collectionScans_nonTailable"
_WRITE_CONFLICTS = "mongodb_ss_metrics_operation_writeConflicts"
_ASSERTS = "mongodb_ss_asserts"
_CURSOR_TIMEOUTS = "mongodb_ss_metrics_cursor_timedOut"

# Transactions are left out: their latency spans the whole transaction, not one operation.
_LATENCY_OPS = 'op_type=~"reads|writes|commands"'
# User asserts are client errors (duplicate keys, validation) counted by the million.
_SERVER_ASSERTS = 'assert_type=~"regular|warning|msg|tripwire"'
_MICROSECONDS = 1_000_000
_CURRENT = 'conn_type="current"'
_AVAILABLE = 'conn_type="available"'
_REJECTED = 'conn_type="rejected"'
_TOTAL_QUEUE = 'count_type="total"'
_QUERY_OPS = 'legacy_op_type="query"'


def _max(metric: str, *matchers: str) -> str:
    return aggregate("max", MONGO, sel(metric, *matchers))


def _rate(metric: str, *matchers: str, fn: str = "rate") -> str:
    return sum_rate(metric, MONGO, *matchers, fn=fn)


def _cache_ratio(signal: str, used: str, description: str) -> SignalDef:
    return SignalDef(
        signal,
        SignalFamily.DATABASE,
        Unit.RATIO,
        EntityKind.DATABASE,
        MONGO,
        q(f"{_max(used)} / {aggregate('max', MONGO, sel(_CACHE_MAX) + ' > 0')}", used, _CACHE_MAX),
        description=description,
    )


MONGODB_CATALOG: tuple[SignalDef, ...] = (
    SignalDef(
        "mongo_down",
        SignalFamily.DATABASE,
        Unit.COUNT,
        EntityKind.DATABASE,
        MONGO,
        q("1 - " + _max(_UP), _UP),
        description="1 while the exporter cannot connect to mongod.",
    ),
    SignalDef(
        "mongo_connections_used_ratio",
        SignalFamily.DATABASE,
        Unit.RATIO,
        EntityKind.DATABASE,
        MONGO,
        q(
            f"{_max(_CONNECTIONS, _CURRENT)}"
            f" / ({_max(_CONNECTIONS, _CURRENT)} + {_max(_CONNECTIONS, _AVAILABLE)} > 0)",
            _CONNECTIONS,
        ),
        description="Current connections vs current + available (the incoming limit).",
    ),
    SignalDef(
        "mongo_connections_rejected",
        SignalFamily.DATABASE,
        Unit.COUNT,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_CONNECTIONS, _REJECTED, fn="increase"), _CONNECTIONS),
        description="Connections rejected per step (MongoDB 8+; absent on older servers).",
    ),
    SignalDef(
        MONGO_TRAFFIC,
        SignalFamily.DATABASE,
        Unit.PER_SECOND,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_OPCOUNTERS), _OPCOUNTERS),
        direction=Direction.BOTH,
        description="Operations per second (opcounters: insert, query, update, delete, getmore, "
        "command).",
    ),
    SignalDef(
        "mongo_op_latency_mean",
        SignalFamily.DATABASE,
        Unit.SECONDS,
        EntityKind.DATABASE,
        MONGO,
        q(
            f"{_rate(_LATENCY, _LATENCY_OPS)} / ({_rate(_OPS, _LATENCY_OPS)} > 0)"
            f" / {_MICROSECONDS}",
            _LATENCY,
            _OPS,
        ),
        description="Mean server-side latency of reads, writes and commands (opLatencies).",
    ),
    _cache_ratio(
        "mongo_cache_used_ratio",
        _CACHE_USED,
        "WiredTiger cache fill vs its configured size (eviction targets 80 %).",
    ),
    _cache_ratio(
        "mongo_cache_dirty_ratio",
        _CACHE_DIRTY,
        "Dirty bytes in the WiredTiger cache vs its configured size (eviction targets 5 %).",
    ),
    SignalDef(
        "mongo_lock_queue",
        SignalFamily.DATABASE,
        Unit.COUNT,
        EntityKind.DATABASE,
        MONGO,
        q(
            aggregate(
                "max",
                MONGO,
                f"max_over_time({sel(_LOCK_QUEUE, _TOTAL_QUEUE)}[{{w}}])",
            ),
            _LOCK_QUEUE,
        ),
        description="Operations queued for a lock (peak per step).",
    ),
    SignalDef(
        "mongo_write_conflicts",
        SignalFamily.DATABASE,
        Unit.PER_SECOND,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_WRITE_CONFLICTS), _WRITE_CONFLICTS),
        description="Write conflicts per second (retried internally by mongod).",
    ),
    SignalDef(
        "mongo_asserts",
        SignalFamily.DATABASE,
        Unit.COUNT,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_ASSERTS, _SERVER_ASSERTS, fn="increase"), _ASSERTS),
        description="Server assertions per step (regular, warning, msg, tripwire; not user).",
    ),
    SignalDef(
        "mongo_cursor_timeouts",
        SignalFamily.DATABASE,
        Unit.COUNT,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_CURSOR_TIMEOUTS, fn="increase"), _CURSOR_TIMEOUTS),
        description="Cursors closed by the server's idle timeout per step.",
    ),
    SignalDef(
        MONGO_QUERIES,
        SignalFamily.DATABASE,
        Unit.PER_SECOND,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_OPCOUNTERS, _QUERY_OPS), _OPCOUNTERS),
        role=Role.OPERAND,
    ),
    SignalDef(
        "mongo_collection_scans",
        SignalFamily.DATABASE,
        Unit.PER_SECOND,
        EntityKind.DATABASE,
        MONGO,
        q(_rate(_COLLECTION_SCANS), _COLLECTION_SCANS),
        role=Role.OPERAND,
    ),
)
