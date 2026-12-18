"""Detector configuration with the provisional defaults from docs/DECISIONS.md §5.

All thresholds are diagnostic heuristics, never SLOs. Any change yields a new config_hash.
"""

import hashlib
import json

from pydantic import Field

from app.domain.common import STEP_SECONDS, Contract

DETECTOR_VERSION = "detectors-2026.12.18"
CONFIG_HASH_HEX_CHARS = 12


class SignalThresholds(Contract):
    min_abs_effect: float | None = None
    min_rel_factor: float | None = None
    abs_floor: float = Field(gt=0, description="Scale floor for zero/low MAD.")
    absolute_high: float | None = None
    absolute_critical: float | None = None
    absolute_min_minutes: int = 15


_T = SignalThresholds
_MIB = 1024.0 * 1024.0
_DEFAULT_SIGNALS: dict[str, SignalThresholds] = {
    "cpu_utilization": _T(min_abs_effect=0.10, abs_floor=0.01, absolute_high=0.90),
    "cpu_iowait": _T(min_abs_effect=0.05, abs_floor=0.005, absolute_high=0.20),
    "memory_utilization": _T(min_abs_effect=0.10, abs_floor=0.01, absolute_high=0.90),
    "memory_pressure": _T(min_abs_effect=0.05, abs_floor=0.005, absolute_high=0.20),
    "io_pressure": _T(min_abs_effect=0.05, abs_floor=0.005, absolute_high=0.30),
    "filesystem_used_ratio": _T(
        min_abs_effect=0.05,
        abs_floor=0.005,
        absolute_high=0.90,
        absolute_critical=0.95,
        absolute_min_minutes=5,
    ),
    "filesystem_inodes_used_ratio": _T(
        min_abs_effect=0.05,
        abs_floor=0.005,
        absolute_high=0.90,
        absolute_critical=0.95,
        absolute_min_minutes=5,
    ),
    "disk_busy_ratio": _T(min_abs_effect=0.20, abs_floor=0.01, absolute_high=0.90),
    "disk_io_bytes": _T(min_rel_factor=2.0, min_abs_effect=_MIB, abs_floor=100 * 1024.0),
    "network_bytes": _T(min_rel_factor=2.0, min_abs_effect=100 * 1024.0, abs_floor=1024.0),
    "network_errors": _T(min_abs_effect=1.0, abs_floor=0.01),
    "container_cpu": _T(min_rel_factor=1.25, min_abs_effect=0.1, abs_floor=0.01),
    "container_memory_working_set": _T(
        min_rel_factor=1.25, min_abs_effect=50 * _MIB, abs_floor=_MIB
    ),
    "container_memory_limit_ratio": _T(min_rel_factor=1.25, abs_floor=0.01, absolute_high=0.90),
    "container_throttling_ratio": _T(min_rel_factor=1.25, abs_floor=0.01, absolute_high=0.25),
    "request_rate": _T(min_rel_factor=2.0, min_abs_effect=0.2, abs_floor=0.05),
    "server_error_ratio": _T(
        min_abs_effect=0.02, abs_floor=0.002, absolute_high=0.05, absolute_min_minutes=5
    ),
    "rpc_error_ratio": _T(
        min_abs_effect=0.02, abs_floor=0.002, absolute_high=0.05, absolute_min_minutes=5
    ),
    "not_found_rate": _T(min_rel_factor=2.0, min_abs_effect=0.1, abs_floor=0.05),
    "client_error_rate": _T(min_rel_factor=2.0, min_abs_effect=0.1, abs_floor=0.05),
    "latency_quantile": _T(min_rel_factor=1.5, min_abs_effect=0.05, abs_floor=0.005),
    "proxy_connections_active": _T(min_rel_factor=2.0, min_abs_effect=20.0, abs_floor=1.0),
    "proxy_connections_dropped": _T(min_abs_effect=0.1, abs_floor=0.01),
    "database_connections_ratio": _T(
        min_abs_effect=0.10,
        abs_floor=0.01,
        absolute_high=0.80,
        absolute_critical=0.95,
        absolute_min_minutes=5,
    ),
    "database_replication_lag": _T(
        min_rel_factor=2.0, min_abs_effect=30.0, abs_floor=1.0, absolute_high=300.0
    ),
    "database_transaction_rate": _T(min_rel_factor=2.0, min_abs_effect=1.0, abs_floor=0.1),
    "database_rollback_ratio": _T(min_rel_factor=2.0, min_abs_effect=0.05, abs_floor=0.005),
    "database_temp_bytes": _T(min_rel_factor=2.0, min_abs_effect=_MIB, abs_floor=100 * 1024.0),
    "database_longest_transaction": _T(min_rel_factor=2.0, min_abs_effect=60.0, abs_floor=1.0),
    "database_query_rate": _T(min_rel_factor=2.0, min_abs_effect=5.0, abs_floor=0.5),
    "database_slow_query_ratio": _T(min_rel_factor=2.0, min_abs_effect=0.01, abs_floor=0.001),
    "database_lock_waits": _T(min_rel_factor=2.0, min_abs_effect=1.0, abs_floor=0.1),
    "database_tmp_disk_tables": _T(min_rel_factor=2.0, min_abs_effect=1.0, abs_floor=0.1),
    "database_memory_ratio": _T(min_abs_effect=0.10, abs_floor=0.01),
    "database_evictions": _T(min_rel_factor=2.0, min_abs_effect=1.0, abs_floor=0.1),
    "database_command_latency": _T(min_rel_factor=2.0, min_abs_effect=0.0005, abs_floor=0.00001),
    "database_cache_miss_ratio": _T(min_rel_factor=1.5, min_abs_effect=0.10, abs_floor=0.01),
    "database_operation_latency": _T(min_rel_factor=2.0, min_abs_effect=0.001, abs_floor=0.00001),
    "database_cache_fill_ratio": _T(
        min_abs_effect=0.10, abs_floor=0.01, absolute_high=0.95, absolute_min_minutes=5
    ),
    "database_cache_dirty_ratio": _T(
        min_rel_factor=2.0,
        min_abs_effect=0.02,
        abs_floor=0.002,
        absolute_high=0.10,
        absolute_critical=0.20,
        absolute_min_minutes=5,
    ),
    "database_lock_queue": _T(min_rel_factor=3.0, min_abs_effect=5.0, abs_floor=1.0),
    "database_collection_scan_ratio": _T(min_rel_factor=1.5, min_abs_effect=0.05, abs_floor=0.005),
    "database_write_conflicts": _T(min_rel_factor=3.0, min_abs_effect=1.0, abs_floor=0.1),
    "runtime_eventloop_lag": _T(
        min_rel_factor=2.0, min_abs_effect=0.05, abs_floor=0.005, absolute_high=0.5
    ),
    "runtime_heap_used": _T(min_rel_factor=1.25, min_abs_effect=50 * _MIB, abs_floor=_MIB),
    "runtime_gc_time_ratio": _T(min_abs_effect=0.05, abs_floor=0.005, absolute_high=0.25),
    "runtime_active_handles": _T(min_rel_factor=2.0, min_abs_effect=50.0, abs_floor=1.0),
    "runtime_goroutines": _T(min_rel_factor=2.0, min_abs_effect=100.0, abs_floor=1.0),
    "runtime_threads": _T(min_rel_factor=2.0, min_abs_effect=20.0, abs_floor=1.0),
    "runtime_gc_pause_ratio": _T(
        min_rel_factor=2.0, min_abs_effect=0.005, abs_floor=0.0005, absolute_high=0.05
    ),
    "runtime_cpu": _T(min_rel_factor=1.25, min_abs_effect=0.1, abs_floor=0.01),
    "runtime_fds_ratio": _T(
        min_abs_effect=0.10,
        abs_floor=0.01,
        absolute_high=0.80,
        absolute_critical=0.95,
        absolute_min_minutes=5,
    ),
    "storage_volume_slots_ratio": _T(
        min_abs_effect=0.05,
        abs_floor=0.005,
        absolute_high=0.90,
        absolute_critical=0.98,
        absolute_min_minutes=5,
    ),
    "storage_read_only_volumes": _T(min_abs_effect=1.0, abs_floor=0.5),
    "search_degraded_ratio": _T(
        min_abs_effect=0.01, abs_floor=0.001, absolute_high=0.05, absolute_min_minutes=10
    ),
    "search_queue_ratio": _T(
        min_abs_effect=0.10,
        abs_floor=0.01,
        absolute_high=0.50,
        absolute_critical=0.90,
        absolute_min_minutes=5,
    ),
    "search_task_queue_latency": _T(
        min_rel_factor=2.0, min_abs_effect=120.0, abs_floor=5.0, absolute_high=1800.0
    ),
    "search_task_backlog": _T(min_rel_factor=2.0, min_abs_effect=100.0, abs_floor=1.0),
    "search_task_db_ratio": _T(
        min_abs_effect=0.05,
        abs_floor=0.005,
        absolute_high=0.80,
        absolute_critical=0.95,
        absolute_min_minutes=5,
    ),
    "search_index_documents": _T(min_rel_factor=1.1, min_abs_effect=100.0, abs_floor=1.0),
    "storage_assign_errors": _T(min_rel_factor=2.0, min_abs_effect=0.05, abs_floor=0.01),
    "storage_filer_failures": _T(min_rel_factor=2.0, min_abs_effect=0.05, abs_floor=0.01),
    "edge_origin_error_ratio": _T(
        min_abs_effect=0.01, abs_floor=0.001, absolute_high=0.02, absolute_min_minutes=5
    ),
    "edge_cache_hit_ratio": _T(min_abs_effect=0.15, abs_floor=0.01),
    "security_event_rate": _T(min_rel_factor=3.0, min_abs_effect=0.1, abs_floor=0.01),
    "app_error_rate": _T(min_rel_factor=3.0, min_abs_effect=0.02, abs_floor=0.005),
    "app_unhandled_error_rate": _T(min_rel_factor=3.0, min_abs_effect=0.01, abs_floor=0.002),
    "app_error_users": _T(min_rel_factor=2.0, min_abs_effect=5.0, abs_floor=1.0),
    "hids_alert_rate": _T(min_rel_factor=3.0, min_abs_effect=0.03, abs_floor=0.005),
    "hids_high_alert_rate": _T(min_rel_factor=3.0, min_abs_effect=0.005, abs_floor=0.001),
    "hids_auth_failure_rate": _T(min_rel_factor=3.0, min_abs_effect=0.03, abs_floor=0.005),
    "fim_change_rate": _T(min_rel_factor=3.0, min_abs_effect=0.05, abs_floor=0.005),
    "app_transaction_failure_ratio": _T(
        min_abs_effect=0.03, abs_floor=0.003, absolute_high=0.10, absolute_min_minutes=10
    ),
}


class RelatedConfig(Contract):
    """Related metrics (T023): bounds and thresholds of the deterministic comparisons."""

    window_pad_minutes: int = Field(default=120, ge=0)
    """Observations compared on each side of the finding's episode."""
    max_window_minutes: int = Field(default=1440, gt=0)
    """Longer windows keep their latest part (with the episode's end)."""
    max_lag_minutes: int = Field(default=30, ge=0)
    """Shifts tried, in steps, in both directions."""
    change_z: float = Field(default=3.0, gt=0)
    """|robust z| from which a step counts as an unusual change (candidate eligibility)."""
    deviation_clip: float = Field(default=10.0, gt=0)
    """Deviations are clipped to ±this, so a floored scale cannot dominate the coefficient."""
    min_coefficient: float = Field(default=0.6, gt=0, le=1)
    """|coefficient| from which a correlation comparison is kept."""
    min_episode_deviation: float = Field(default=1.0, gt=0)
    """Mean |robust z| the candidate needs during the episode, in the direction the
    coefficient implies."""
    min_overlap_share: float = Field(default=0.5, gt=0, le=1)
    """Share of the candidate's unusual window steps that must lie near the finding's
    (interval overlap)."""
    lag_tolerance: float = Field(default=0.05, ge=0)
    """Shifts within this of the best |coefficient| count as equally good."""
    min_paired_steps: int = Field(default=24, ge=3)
    min_paired_coverage: float = Field(default=0.5, gt=0, le=1)
    duplicate_coefficient: float = Field(default=0.98, gt=0, le=1)
    """Raw values agreeing this closely may be the same measurement."""
    max_candidates_per_finding: int = Field(default=40, ge=1)
    max_evaluations: int = Field(default=4000, ge=1)
    """Comparisons per run; findings are served in report order (most severe first)."""
    max_per_finding: int = Field(default=5, ge=1, le=5)


class DetectorConfig(Contract):
    version: str = DETECTOR_VERSION
    step_seconds: int = STEP_SECONDS
    rate_window_seconds: int = 300
    baseline_max_days: int = 14
    baseline_min_adequate_days: int = 3
    baseline_day_min_coverage: float = 0.7
    bucket_min_coverage: float = 0.5
    time_of_day_min_days: int = 7
    time_of_day_half_width_hours: int = 1
    mad_scale: float = 1.4826
    relative_scale_floor: float = 0.05
    z_threshold: float = 4.0
    min_episode_steps: int = 3
    max_merge_gap_steps: int = 2
    min_ratio_requests_per_step: int = 30
    top_routes_per_service: int = 20
    client_error_max_severity: str = "medium"
    shortfall_min_minutes: int = 15
    relation_slack_minutes: int = 30
    related: RelatedConfig = Field(default_factory=RelatedConfig)
    signals: dict[str, SignalThresholds] = Field(default_factory=lambda: dict(_DEFAULT_SIGNALS))

    @property
    def config_hash(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()[:CONFIG_HASH_HEX_CHARS]
