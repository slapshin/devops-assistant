"""The report size budget: what a stored report may weigh, and how an analysis that
exceeds it is trimmed (T007, T023).

A report is measured as its UTF-8 JSON snapshot, the bytes ``SqliteReportRepository`` stores
and refuses beyond ``MAX_REPORT_BYTES``. Trimming degrades in a fixed order, disclosing each
step as an exclusion: related-metric comparisons first (``related_dropped``, findings
unchanged), then supporting evidence (``evidence_dropped``, report ``partial``), then daily
episode lists (``evidence_dropped``; counts stay complete).
"""

from app.domain.correlation import RelatedState
from app.domain.report import AnalysisReport, Exclusion, ReportState

MAX_REPORT_BYTES = 20 * 1024 * 1024
MAX_EPISODES_PER_DAY_WHEN_OVER_BUDGET = 50


def report_bytes(report: AnalysisReport) -> int:
    """The size of the report's stored JSON snapshot."""
    return len(report.model_dump_json().encode())


def fit_report(report: AnalysisReport, max_bytes: int = MAX_REPORT_BYTES) -> AnalysisReport:
    """The report trimmed step by step until it fits ``max_bytes``; unchanged if it fits.

    The last step is applied even if the result still does not fit: saving then fails.
    """
    if report_bytes(report) <= max_bytes:
        return report

    slim = _drop_related_metrics(report)
    if report_bytes(slim) > max_bytes:
        slim = _keep_primary_evidence(slim)
    if report_bytes(slim) > max_bytes:
        slim = _truncate_daily_episodes(slim)
    return AnalysisReport.model_validate(slim.model_dump())


def _drop_related_metrics(report: AnalysisReport) -> AnalysisReport:
    """Drop the supplementary related-metric comparisons and charts, disclosing it per finding;
    the findings and their own evidence stay complete."""
    related = report.related_metrics
    if related is None or not related.comparisons:
        return report

    evaluations = [
        e.model_copy(
            update={
                "state": RelatedState.DROPPED_BUDGET,
                "retained": 0,
                "omitted": e.omitted + e.retained,
            }
        )
        if e.retained
        else e
        for e in related.evaluations
    ]
    exclusion = Exclusion(
        code="related_dropped",
        message=f"{len(related.comparisons)} related-metric comparisons and their charts dropped "
        "to respect the report size budget.",
    )
    slim = related.model_copy(update={"evaluations": evaluations, "comparisons": [], "charts": []})
    return report.model_copy(
        update={"related_metrics": slim, "exclusions": [*report.exclusions, exclusion]}
    )


def _keep_primary_evidence(report: AnalysisReport) -> AnalysisReport:
    """Keep only each finding's first evidence series; mark the report partial."""
    primary = {f.evidence_ids[0] for f in report.findings}
    dropped = [e for e in report.evidence if e.evidence_id not in primary]
    findings = [f.model_copy(update={"evidence_ids": f.evidence_ids[:1]}) for f in report.findings]

    exclusions = list(report.exclusions)
    if dropped:
        exclusions.append(
            Exclusion(
                code="evidence_dropped",
                message=f"{len(dropped)} supporting evidence series (operands, p99) dropped to "
                "respect the report size budget.",
            )
        )

    return report.model_copy(
        update={
            "findings": findings,
            "evidence": [e for e in report.evidence if e.evidence_id in primary],
            "exclusions": exclusions,
            "state": ReportState.PARTIAL,
        }
    )


def _truncate_daily_episodes(report: AnalysisReport) -> AnalysisReport:
    limit = MAX_EPISODES_PER_DAY_WHEN_OVER_BUDGET
    trends = [t.model_copy(update={"episodes": t.episodes[:limit]}) for t in report.trends]
    exclusions = [
        *report.exclusions,
        Exclusion(
            code="evidence_dropped",
            message=f"Daily episode lists truncated to {limit} per day (counts are complete).",
        ),
    ]
    return report.model_copy(update={"trends": trends, "exclusions": exclusions})
