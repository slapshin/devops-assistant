import asyncio
from datetime import UTC, datetime

import pytest

from app.ai.providers import Explainer
from app.analysis.engine import RobustDetector
from app.domain.correlation import RelatedState
from app.domain.detector_config import DetectorConfig
from app.domain.interfaces import CancellationToken
from app.domain.jobs import StageProgress
from app.domain.report import AnalysisReport, ReportState
from app.report_budget import MAX_EPISODES_PER_DAY_WHEN_OVER_BUDGET, fit_report, report_bytes
from app.service import AnalysisPipeline
from app.sources.prometheus.synthetic import SyntheticMetricsSource
from tests.helpers import StaticSources, make_scope


class Nop:
    async def update(self, progress: StageProgress) -> None:
        pass


@pytest.fixture(scope="module")
def full() -> AnalysisReport:
    """An incident report with related metrics, supporting evidence and episodes."""
    pipeline = AnalysisPipeline(
        StaticSources(SyntheticMetricsSource("incident")),
        RobustDetector(),
        DetectorConfig(),
        Explainer(None),
    )
    request = pipeline.request_for(make_scope(), datetime(2026, 9, 30, 10, 5, tzinfo=UTC))
    report = asyncio.run(
        pipeline.run("01999a2b-0000-7000-8000-0000000000b1", request, Nop(), CancellationToken())
    )
    assert report.related_metrics is not None and report.related_metrics.comparisons
    assert any(len(f.evidence_ids) > 1 for f in report.findings)
    return report


def codes(report: AnalysisReport) -> list[str]:
    return [e.code for e in report.exclusions]


def test_a_report_within_budget_is_unchanged(full: AnalysisReport) -> None:
    assert fit_report(full, report_bytes(full)) is full


def test_related_metrics_are_dropped_first(full: AnalysisReport) -> None:
    without_related = report_bytes(full.model_copy(update={"related_metrics": None}))

    report = fit_report(full, without_related + 64 * 1024)

    related = report.related_metrics
    assert related is not None and not related.comparisons and not related.charts
    assert codes(report) == [*codes(full), "related_dropped"]
    assert report.state is full.state
    assert report.findings == full.findings and report.evidence == full.evidence
    dropped = [e for e in related.evaluations if e.state is RelatedState.DROPPED_BUDGET]
    assert dropped and all(e.retained == 0 and e.omitted > 0 for e in dropped)


def test_supporting_evidence_is_dropped_next_and_makes_the_report_partial(
    full: AnalysisReport,
) -> None:
    related_dropped = fit_report(full, report_bytes(full) - 1)

    report = fit_report(full, report_bytes(related_dropped) - 1)

    assert report.state is ReportState.PARTIAL
    assert codes(report) == [*codes(full), "related_dropped", "evidence_dropped"]
    assert all(len(f.evidence_ids) == 1 for f in report.findings)
    assert {e.evidence_id for e in report.evidence} == {f.evidence_ids[0] for f in full.findings}
    assert report.trends == full.trends


def test_episode_lists_are_truncated_last(full: AnalysisReport) -> None:
    report = fit_report(full, 1)

    trimmed = ["related_dropped", "evidence_dropped", "evidence_dropped"]
    assert codes(report) == [*codes(full), *trimmed]
    assert all(len(t.episodes) <= MAX_EPISODES_PER_DAY_WHEN_OVER_BUDGET for t in report.trends)
    assert report.findings and len(report.trends) == len(full.trends)


def test_the_budget_counts_utf8_bytes_not_characters(full: AnalysisReport) -> None:
    scope = full.scope.model_copy(update={"project_name": "Prüfstände " * 100})
    report = full.model_copy(update={"scope": scope})
    characters = len(report.model_dump_json())

    fitted = fit_report(report, characters)

    assert report_bytes(report) > characters
    assert "related_dropped" in codes(fitted)
