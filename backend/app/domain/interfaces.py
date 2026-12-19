"""Boundary interfaces implemented by later tasks (T004 metrics, T005 analysis, T006 AI, T007
storage and orchestration). Kept free of web framework and LLM SDK types."""

import asyncio
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from pydantic import Field

from app.domain.common import Contract, Scope, Severity, SourceKind, UtcDatetime
from app.domain.correlation import RelatedMetrics
from app.domain.custom_rules import CustomRule
from app.domain.detector_config import DetectorConfig
from app.domain.diagnostics import ScopeDiagnostics
from app.domain.explanation import Explanation, ExplanationInput, ExplanationStatus
from app.domain.findings import DailyTrend, Evidence, Finding, SignalCoverage, TrendSummary
from app.domain.jobs import AnalysisJob, JobError, JobState, StageProgress
from app.domain.metrics import MetricCapability, MetricSeries
from app.domain.notifications import DeliveryOutcome
from app.domain.report import (
    AnalysisReport,
    AnalysisRequest,
    AnalysisWindows,
    EventTotal,
    Exclusion,
    SourceInfo,
)


class ProjectActivity(Contract):
    latest: AnalysisJob | None = None
    """Newest finished job."""
    active: AnalysisJob | None = None
    """Queued or running job."""
    report_count: int = 0


class SourceErrorKind(StrEnum):
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"
    BAD_QUERY = "bad_query"
    TOO_LARGE = "too_large"
    SERVER_ERROR = "server_error"
    AUTH = "auth"


class SourceError(Exception):
    """A data source failed; ``message`` never contains credentials."""

    def __init__(self, kind: SourceErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


class Cancelled(Exception):
    """Raised at a cancellation checkpoint."""


class CancellationToken:
    """Cooperative cancellation checked between queries and stages."""

    def __init__(self) -> None:
        self._event = asyncio.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self.cancelled:
            raise Cancelled


class ProgressReporter(Protocol):
    async def update(self, progress: StageProgress) -> None: ...


class MappingKind(StrEnum):
    OTEL_SERVICE = "otel_service"
    """target_info.service_instance_id -> cAdvisor container id -> cAdvisor instance (host)."""
    SWARM_SERVICE = "swarm_service"
    """docker_swarm_task_info{state="running"}.node_hostname."""


class EntityMapping(Contract):
    """A service-to-host relationship established by shared label values at one instant."""

    kind: MappingKind
    service: str = Field(description="OTel job label or Swarm service_name.")
    host: str = Field(description="Host alias, equal to node/cAdvisor instance.")
    observed_at: UtcDatetime


class CollectionResult(Contract):
    series: list[MetricSeries]
    exclusions: list[Exclusion]
    mappings: list[EntityMapping] = Field(default_factory=list)
    custom_rules: list[CustomRule] = Field(
        default_factory=list,
        description="Custom rules the source collected; their series carry the rules' signals.",
    )
    totals: list[EventTotal] = Field(
        default_factory=list, description="Daily event totals the source counted."
    )
    diagnostics: list[ScopeDiagnostics] = Field(
        default_factory=list, description="What the source's filter selected (T022)."
    )


class MetricsSource(Protocol):
    """Read-only, scope-enforcing access to one data source as metric series (T004, T014).

    Implemented for Prometheus-compatible APIs and synthetic demo data; every source kind
    turns its data into series on the analysis step grid.
    """

    async def source_info(self) -> SourceInfo: ...

    async def capabilities(
        self, scope: Scope, windows: AnalysisWindows
    ) -> list[MetricCapability]: ...

    async def collect(
        self,
        scope: Scope,
        windows: AnalysisWindows,
        capabilities: Sequence[MetricCapability],
        progress: ProgressReporter,
        cancel: CancellationToken,
    ) -> CollectionResult: ...


@dataclass(frozen=True)
class OpenedSource:
    kind: SourceKind
    source: MetricsSource


class SourceProvider(Protocol):
    """Opens every configured source of a project for the duration of one analysis."""

    def open(self, scope: Scope) -> AbstractAsyncContextManager[list[OpenedSource]]: ...


class DetectionResult(Contract):
    findings: list[Finding]
    evidence: list[Evidence]
    trends: list[DailyTrend]
    trend_summary: TrendSummary | None = None
    coverage: list[SignalCoverage]
    exclusions: list[Exclusion]
    related_metrics: RelatedMetrics | None = None


class Detector(Protocol):
    """Deterministic, pure analysis over collected series (T005)."""

    def detect(
        self,
        request: AnalysisRequest,
        windows: AnalysisWindows,
        capabilities: Sequence[MetricCapability],
        collection: CollectionResult,
        config: DetectorConfig,
    ) -> DetectionResult: ...


class ExplanationError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class ExplanationProvider(Protocol):
    """Replaceable AI adapter (T006). Raises ExplanationError on failure."""

    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    async def explain(self, explanation_input: ExplanationInput) -> Explanation: ...


class AnalysisService(Protocol):
    """Framework-independent analysis entry point shared by web, future CLI, and schedules (T007).

    Owns the detector configuration: requests come from ``request_for``, and ``run`` raises
    ValueError for a request stamped with another detector version or config hash.
    Returns a report whose state is completed or partial; raises Cancelled on cancellation.
    """

    def request_for(self, scope: Scope, end_time: datetime) -> AnalysisRequest:
        """The request for ``scope`` at the step-aligned ``end_time``."""
        ...

    async def run(
        self,
        analysis_id: str,
        request: AnalysisRequest,
        progress: ProgressReporter,
        cancel: CancellationToken,
    ) -> AnalysisReport: ...


class ReportRepository(Protocol):
    """Job and report persistence (implemented by app.storage.repository, T007)."""

    async def create_job(self, job: AnalysisJob) -> None: ...

    async def get_job(self, analysis_id: str) -> AnalysisJob | None: ...

    async def find_active(self, request: AnalysisRequest) -> AnalysisJob | None: ...

    async def count_active(self) -> dict[JobState, int]: ...

    async def list_jobs(
        self, project_id: str | None, limit: int, cursor: str | None
    ) -> tuple[list[AnalysisJob], str | None]: ...

    async def project_activity(self, project_ids: Sequence[str]) -> dict[str, ProjectActivity]: ...

    async def mark_running(self, analysis_id: str, at: datetime) -> AnalysisJob | None: ...

    async def update_stage(self, analysis_id: str, progress: StageProgress) -> None: ...

    async def finish_job(
        self,
        analysis_id: str,
        state: JobState,
        error: JobError | None,
        *,
        explanation_status: ExplanationStatus | None = None,
        finding_counts: dict[Severity, int] | None = None,
        daily_episodes: list[int | None] | None = None,
        report_available: bool = False,
    ) -> AnalysisJob: ...

    async def set_notifications(self, analysis_id: str, outcomes: list[DeliveryOutcome]) -> None:
        """Record how a finished job's report was delivered to each target (T026)."""
        ...

    async def save_report(self, report: AnalysisReport) -> None: ...

    async def get_report(self, analysis_id: str) -> AnalysisReport | None: ...

    async def prune_reports(self, project_id: str) -> int:
        """Delete finished analyses beyond the project's ``keep_reports``; return the count."""
        ...

    async def fail_interrupted(self) -> int:
        """Mark queued/running jobs failed with interrupted_by_restart; return the count."""
        ...

    async def stats(self) -> tuple[int, int]:
        """(report count, database bytes)."""
        ...


class JobNotifier(Protocol):
    """Delivers a finished scheduled job's report to its targets (T026); never raises."""

    async def job_finished(self, job: AnalysisJob) -> list[DeliveryOutcome]:
        """One outcome per enabled target; empty when the schedule has none."""
        ...
