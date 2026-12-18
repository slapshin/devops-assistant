"""Source connections: opening, probing and previewing a project's data sources (T012, T014).

Every analysis, connection test or rule preview resolves the source's credential, opens its
own clients and closes them afterwards, so editing or deleting a project, or rotating a
credential, never pulls a client out from under a running job. Callers say *what* to do with
a source; how each kind is opened, probed and closed is its ``SourceKindAdapter`` in
``ADAPTERS``, the only place a kind is picked.

Every API operation has an end-to-end bound that covers opening, querying and closing: a
connection test ``PROBE_TIMEOUT_SECONDS``, a rule preview the Prometheus
``PREVIEW_TIMEOUT_SECONDS``. Health probes a project's sources concurrently, so it is bounded
by one connection test, not by their number. A timeout is a failed result, never an error.
"""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from datetime import datetime
from typing import Any

import httpx

from app.domain.common import LabelMatcher, Scope, SourceKind
from app.domain.custom_rules import CustomRule, CustomRulePreview
from app.domain.interfaces import MetricsSource, OpenedSource
from app.domain.projects import (
    ConnectionTest,
    Project,
    PrometheusSourceInput,
    SourceConnection,
    SourceInput,
    synthetic_url,
)
from app.sources.base import SourceKindAdapter
from app.sources.cloudflare.connect import CLOUDFLARE
from app.sources.grafana.connect import GRAFANA
from app.sources.probe import PROBE_TIMEOUT_SECONDS, probe_time, timed_out
from app.sources.prometheus.connect import PROMETHEUS, preview_prometheus
from app.sources.sentry.connect import SENTRY
from app.sources.wazuh.connect import WAZUH
from app.storage.projects import SqliteProjectRepository

DRAFT_PROJECT_ID = "draft"
DRAFT_PROJECT_NAME = "Connection test"

_KINDS: tuple[SourceKindAdapter[Any, Any], ...] = (PROMETHEUS, CLOUDFLARE, SENTRY, WAZUH, GRAFANA)
ADAPTERS: dict[SourceKind, SourceKindAdapter[Any, Any]] = {a.kind: a for a in _KINDS}
"""The adapter of every source kind."""


class SourceNotConfigured(Exception):
    """The project has no data source."""


class ScenarioUnknown(Exception):
    """A ``synthetic://`` URL names no scenario of its kind; ``field`` is relative to the source."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


def check_scenario(source: SourceInput) -> None:
    """Raise ScenarioUnknown when the source is synthetic with an unknown scenario."""
    adapter = ADAPTERS[source.kind]
    scenario = synthetic_url(getattr(source, adapter.url_field))
    if scenario is not None and scenario not in adapter.scenarios:
        raise ScenarioUnknown(
            adapter.url_field,
            f"unknown synthetic scenario; expected one of {sorted(adapter.scenarios)}",
        )


def draft_scope(matchers: list[LabelMatcher]) -> Scope:
    return Scope(project_id=DRAFT_PROJECT_ID, project_name=DRAFT_PROJECT_NAME, matchers=matchers)


class SourceConnections:
    """Opens, probes and previews project sources; the analysis ``SourceProvider``.

    ``transport`` replaces the HTTP transport of every real client (tests). ``override``
    replaces every project's sources in analyses with one Prometheus source (tests and
    fixtures inject fakes this way); connection tests and previews still open real or
    synthetic sources.
    """

    def __init__(
        self,
        projects: SqliteProjectRepository,
        transport: httpx.AsyncBaseTransport | None = None,
        override: MetricsSource | None = None,
    ) -> None:
        self.projects = projects
        self.transport = transport
        self.override = override

    @asynccontextmanager
    async def open(self, scope: Scope) -> AsyncGenerator[list[OpenedSource]]:
        """Every stored source of the project. Raises SourceNotConfigured, SecretsUnreadable."""
        if self.override is not None:
            yield [OpenedSource(SourceKind.PROMETHEUS, self.override)]
            return

        connections = await self.projects.connections(scope.project_id)
        if not connections:
            raise SourceNotConfigured(scope.project_id)
        async with AsyncExitStack() as stack:
            yield [
                OpenedSource(conn.kind, await stack.enter_async_context(self._connect(conn)))
                for conn in connections
            ]

    async def test_draft(self, source: SourceInput, matchers: list[LabelMatcher]) -> ConnectionTest:
        """Connection test of an unsaved source.

        Raises ScenarioUnknown, CredentialInvalid and SecretsUnreadable.
        """
        check_scenario(source)
        conn = await self.projects.resolve_connection(source)
        return await self._probe(conn, draft_scope(matchers))

    async def health(self, project: Project) -> list[ConnectionTest]:
        """Connection test of each stored source, in order, probed concurrently.

        Raises SecretsUnreadable.
        """
        connections = await self.projects.connections(project.project_id)
        scope = Scope(
            project_id=project.project_id, project_name=project.name, matchers=project.matchers
        )
        async with asyncio.TaskGroup() as group:
            probes = [group.create_task(self._probe(conn, scope)) for conn in connections]
        return [probe.result() for probe in probes]

    async def preview_rule(
        self,
        source: PrometheusSourceInput,
        rule: CustomRule,
        matchers: list[LabelMatcher],
        end_time: datetime,
    ) -> CustomRulePreview:
        """One custom rule over the 24 h before ``end_time``; query errors and a timeout are
        in the result.

        Raises ScenarioUnknown, CredentialInvalid and SecretsUnreadable.
        """
        check_scenario(source)
        conn = await self.projects.resolve_connection(source)
        opening = ADAPTERS[SourceKind.PROMETHEUS].connect(conn, self.transport)
        return await preview_prometheus(opening, rule, draft_scope(matchers), end_time)

    async def _probe(self, conn: SourceConnection, scope: Scope) -> ConnectionTest:
        """Connection test bounded end to end: opening and closing the source included."""
        checked_at = probe_time()
        probe = ADAPTERS[conn.kind].probe
        try:
            async with asyncio.timeout(PROBE_TIMEOUT_SECONDS):
                async with self._connect(conn) as source:
                    return await probe(source, scope)
        except TimeoutError:
            return timed_out(conn.kind, checked_at)

    def _connect(self, conn: SourceConnection) -> AbstractAsyncContextManager[MetricsSource]:
        """The open source of a connection; closed when the context exits."""
        return ADAPTERS[conn.kind].connect(conn, self.transport)
