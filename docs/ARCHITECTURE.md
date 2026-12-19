# Architecture and implementation boundaries

Status: planning, 2026-09-30. No application is implemented. T001 defaults are recorded in [DECISIONS.md](DECISIONS.md) and [UI_SPEC.md](UI_SPEC.md). The [product plan](PRODUCT_PLAN.md) records confirmed requirements; [T001](tasks/T001-decisions-and-design.md) makes the remaining defaults concrete.

## Proposed stack and runtime

Use a Python backend with FastAPI and a Vue.js/TypeScript web UI, packaged for local/self-hosted Docker operation. Vue.js is an owner decision (2026-09-30); the remaining stack choices are planning defaults, not requirements supplied by the user. Keep the analysis engine independent of HTTP, UI, scheduling, and AI providers so future entry points reuse it.

Use SQLite for analysis job status and report snapshots. Start with one application process and a bounded background job runner; Redis, distributed workers, and a separate time-series database are unnecessary for the first version. Metrics remain in the existing metrics backend.

The backend reads `AI_PROVIDER=openai`, `OPENAI_API_KEY`, and `OPENAI_MODEL`. Select an available model during implementation; do not hard-code a model into domain logic. The browser calls only the application backend. Local execution is the initial deployment assumption; deployment beyond localhost requires a separate access-control decision.

Port 8428 suggests single-node VictoriaMetrics, but the product has not been verified. Support the common Prometheus API and preserve any configured URL path prefix. VictoriaMetrics documents this port and its query URL formats in its [API examples](https://docs.victoriametrics.com/url-examples/).

## Projects (T011–T013)

A **project** is the unit of analysis: a name, up to 10 label matchers that select its Prometheus series (PromQL operators `=`, `!=`, `=~`, `!~`, e.g. `project="shop", env=~"prod|staging"`; required only with a Prometheus source, and then at least one `=` or `=~` matcher that does not match an empty value), and at most one **data source** per kind. Kinds: a Prometheus-compatible metrics source (URL, TLS verification, none/bearer/basic auth, and up to 20 custom PromQL rules analysed like catalog signals, T020) and a Cloudflare zone (zone ID, optional hostnames, API token; edge traffic and security events via the GraphQL Analytics API, `app/sources/cloudflare/`). and Sentry projects (organization slug, up to 10 project slugs analysed as separate entities, optional environment and tag filters, auth token; error events, unhandled errors, affected users and traced transactions via the `events-timeseries` REST API, `app/sources/sentry/`), and Wazuh agents (indexer URL, agent names, groups (resolved from the dashboard's `wazuh-monitoring-*` index) and/or agent labels, alerts index pattern, user and password; all alerts, high-level alerts, authentication failures and file integrity changes per agent via aggregation searches on the Wazuh indexer, `app/sources/wazuh/`), and Grafana alert rules (Grafana URL, organization, folders, rule UIDs and/or rule labels, optional instance label matchers, service account token; firing and no-data instances per rule replayed from the alert state history, `app/sources/grafana/`). A kind is a `SourceKind` member, a source union member and a `MetricsSource` adapter that turns its data into series on the analysis grid; `project_sources` stores one row per (project, kind) with JSON config and Fernet-encrypted secrets, so no migration is needed per kind.

An analysis opens every source of the project (`SourceProvider.open` yields one `OpenedSource` per kind), runs discovery and collection per source, and merges capabilities (tagged with their `source`), series and exclusions before detection. A source that fails is disclosed as `source_unavailable` exclusions for the families it provides (`SOURCE_FAMILIES`) and makes the report `partial`; only when every source fails does the job fail. Reports list every source in `sources` (schema 2.1); coverage rows cover only the families of the project's sources.

- Projects are created in the UI and stored in SQLite (`projects`, `project_sources`). Secrets are write-only through the API and encrypted with `SECRET_KEY` or a generated `DATA_DIR/secret.key`.
- Secrets live only in **credentials** (`credentials` table, T021). A credential belongs to one source kind and holds one of that kind's mechanisms (`app/domain/auth.py`). A source references a credential of its kind, or uses none where the kind allows it. The credential's secret is resolved at each connection, so rotating it updates every project using it. A credential in use cannot be deleted or change kind.
- `Scope` is `{project_id, project_name, matchers}`. `promql.render` requires every matcher (with its operator) in every selector block, so no query (including ratio operands) can leave the project; a scope without a restricting `=`/`=~` matcher is refused.
- `SourceConnections` (`app/sources/connections.py`) resolves each source's credential, opens its client for each analysis, connection test or custom-rule preview and closes it afterwards, including on errors and cancellation; editing a project never affects a running job. Callers never choose a kind's opener or probe: each kind's `connect.py` exports a `SourceKindAdapter` (URL field, synthetic scenarios, connect, probe) and `SourceConnections` looks it up in its `ADAPTERS` registry; the Prometheus custom-rule preview and its time bound live in `prometheus/connect.py`.
- Every job and report belongs to one project (`analysis_jobs.project_id`, cascading to reports). Deleting a project deletes its analyses; it is refused while one is queued or running.
- A project may have a **report schedule** (`ReportSchedule`, `app/domain/schedule.py`): a local `HH:MM` time, an IANA time zone and weekdays (all by default). `ReportScheduler` (`app/scheduler.py`) checks every 30 s and submits due runs to the `JobRunner` with `trigger: scheduled`. Each run analyses the 24 h ending at the scheduled instant (floored to the step). `projects.schedule_anchor` records the instant runs are handled up to: saving a changed schedule resets it to the save time (it never fires for earlier times), runs missed by more than 6 h are skipped, a full queue is retried on the next tick, and projects without a metrics source are skipped.
- **Notification channels** (T026) are configured once for the app (`NotificationChannel` in `app/domain/notifications.py`, `SqliteChannelRepository` in `app/storage/channels.py`, table `notification_channels`): a name, a description and a destination discriminated by `kind` (`EmailDestination`: recipients; `TelegramDestination` (T027): `chat_id`, optional `message_thread_id`, and the bot token, Fernet-encrypted in `secrets` and write-only like credentials). A channel says only *where*. A schedule lists up to 10 channels it sends to, each with its own policy (`ScheduleNotification`: `channel_id`, `enabled`, `when: always | problems`, `min_severity`), stored as rows of `schedule_notifications` (the channel is a restricting foreign key, so a channel in use cannot be deleted); the schedule JSON holds only timing, so editing notifications never re-anchors a schedule. When a scheduled job finishes, `JobRunner` calls its `JobNotifier` (`app/notifications/notifier.py`: `ReportNotifier`), which reads the project's current schedule and the channels' current destinations, builds one channel-neutral `ReportMessage` from the report summary (`message.py`: the content rules: never "healthy" with unevaluated signals, partial/failed called out, AI summary unverified, top 10 findings), applies each notification's policy (`policy.py`) and delivers to all channels concurrently through the driver of each kind (`drivers/__init__.py`: `build_drivers`, and `ChannelDrivers`, the registry that reports a missing or unavailable driver the same way for delivery and operations). A driver implements `ChannelDriver` (`drivers/base.py`: `unavailable()`, `deliver(destination, secrets, message, silent)`, `test()`; errors as `DeliveryError` with a secret-free reason): `drivers/email/` (`render.py` subject/plain/escaped HTML, `transport.py` `SmtpTransport` or the `EMAIL_PROVIDER=fake` outbox) and `drivers/telegram/` (`client.py` minimal Bot API client on `httpx` that never lets the token-bearing URL escape, `render.py` HTML parse mode within 4096 UTF-16 units, `fake.py`, `driver.py`: silent when no problem, chat lookup). Outcomes are stored on the job (`AnalysisJob.notifications`) and never change its state. On-demand operations live in `ChannelOperations` (`app/notifications/operations.py`): kind availability, test messages and Telegram chat discovery; each resolves the draft or stored secret (`BOT_TOKEN` in `app/domain/notifications.py` names it) and turns failures into safe errors (a driver's `DeliveryError` reason, else the exception type only), which the API maps to problems. `/api/notification-channels` (CRUD, `/kinds`, `/test`, `/telegram/chats`) backs the *Notification channels* page and the schedule's channel picker.
- A project may set **report retention** (`keep_reports`, null keeps all). `SqliteReportRepository.prune_reports` deletes the project's finished analyses older than its newest N reports (reports cascade; queued/running jobs are never touched). The `JobRunner` prunes after each saved report (a pruning error is logged and never changes the job's outcome), and saving the project prunes immediately, so lowering N takes effect at once.
- Migration 0003 turned each distinct pre-project `(project, env)` into a project and rewrote saved snapshots to report schema 2.0; the deprecated `METRICS_*` settings are imported once into those projects at startup.

### Source editing in the web form

`frontend/src/lib/projectSources/` owns source draft defaults and hydration, normalization, validation, submission ordering, connection-test freshness, custom-rule preview context and source error placement. Its fixed source catalog coordinates save and connection-test rules. Persisted contracts remain generated from the backend's Pydantic models.

`projects.ts` composes those source rules with project metadata, scheduling and retention. `prepareProjectSubmission` captures the payload and its field-error mapper together, so a late validation response uses the submitted source order even if the user has since enabled or disabled sources. Disabled source draft values and credential references remain available for re-enabling.

`useSourceEditor` owns local connection-test results and warnings while the existing TanStack Query mutation owns requests. An in-flight test retains its original connection signature: when it completes after an edit, the result is shown as stale. Validation errors still appear on the originating source, including late responses after edits. Custom-rule preview validates the Prometheus connection and scope independently of unfinished rules. Custom rules remain in connection-test requests, but are excluded from connection freshness and the preview base, preserving the existing behavior.

## Version policy

- Resolve current stable, mutually compatible runtimes, frameworks, SDKs, and tooling when T001/T002 execute. Record versions, lookup date, official sources, and reasons for compatibility exceptions in `docs/DECISIONS.md`.
- Pin selected runtime/image versions and commit dependency lockfiles. Keep native startup, build, CI, and Docker configuration consistent.
- Recheck decisions during setup if they have become stale. Do not copy runtime or package versions from the family-tree project.
- Model selection remains configuration; verify availability and the structured-output capability required by the OpenAI adapter at implementation time.

## Application boundaries

| Boundary | Responsibility | Proposed ownership |
| --- | --- | --- |
| Domain/contracts | Versioned inputs, reports, findings, evidence, interfaces | `backend/app/domain/` |
| Sources | Per kind: capability discovery, query catalog, bounded collection into series | `backend/app/sources/` (`prometheus/`, `cloudflare/`, `sentry/`, `wazuh/`, `grafana/`) |
| Analysis | Baselines, detectors, episodes, correlation, daily trends | `backend/app/analysis/` |
| AI | Bounded evidence explanation, provider adapters, output validation | `backend/app/ai/` |
| Application/API | Job lifecycle and framework-independent orchestration | `backend/app/api/` and orchestration module |
| Persistence | Job status, report snapshots, schema migrations | Backend storage module |
| Web | Scope selection, job progress, findings, trends, evidence | `frontend/` |
| Packaging | Local/native and container execution, operation documentation | Root configuration and deployment docs |

Logical flow: browser → API/job runner → metrics source → deterministic analysis → optional AI explanation → saved report → browser. Future CLI/scheduled entry points invoke the same analysis service.

## Time windows and baseline policy

- Capture one immutable UTC end time `T` for a run. Latest-day analysis is `[T-24h, T)`; trend is 14 consecutive 24-hour buckets spanning `[T-14d, T)`.
- For each daily bucket, train its baseline only on preceding data, up to 14 days. Never use the analyzed bucket or later observations in its own baseline.
- Prefer 28 days of source history plus query lookback to support all 14 trend buckets with full baselines. The latest-day comparison alone needs 15 days for a full 14-day baseline.
- With shorter retention, use available preceding history and expose its length. Provisional minimum: three adequately covered baseline days. Below that, run supported absolute checks and mark relative detection unavailable.
- Start with five-minute evaluation steps and scrape-aware rate windows. Use the same detector resolution and version across trend days; downsample only chart display. Expose resolution because short spikes can be missed.
- Begin with robust median/MAD baselines, minimum effect sizes, and persistence rules. Handle zero MAD explicitly. Consider time-of-day bands only when enough independent days are available; two weeks does not establish reliable weekly seasonality.
- Separate severity from confidence. Coverage, sample volume, and baseline length affect confidence; magnitude and duration affect severity.
- Trend measures episode count, anomalous minutes, peak severity, and affected entities. Also show anomalous duration divided by observed eligible entity-time so added hosts and data gaps do not masquerade as deterioration.
- Missing/partial data is never healthy by default. Preserve coverage and exclusions in reports and charts.

## Shared contracts

| Contract | Required content |
| --- | --- |
| `AnalysisRequest` | Project scope (ID, name, label matchers), optional end time, detector configuration version |
| `MetricSeries` | Metric family, resource identity, labels, unit, timestamps/values, query, step, coverage |
| `MetricCapability` | Supported/unsupported/partial, required metrics/labels, reason, available history |
| `Finding` | Stable ID, detector/version, entity, start/end, severity, confidence/reasons, observed and expected values, evidence references |
| `DailyTrend` | Bucket bounds, episodes, anomalous minutes, affected entities, observation denominator, coverage |
| `AnalysisReport` | Scope, windows, capabilities, findings, trends, evidence/chart series, exclusions, configuration version, AI status/output, scope diagnostics, related metrics |
| `ScopeDiagnostics` | Per source (T022): selected entities with their data, sample label sets, one check per filter part (matched, matched with the part dropped, existing values), the requests sent, notes |
| `RelatedMetrics` | Per finding (T023): evaluation status and counts, up to 5 comparisons with resource association, similarity (signed coefficient or interval overlap), timing (onset difference, estimated lag) and data quality kept apart, and the chart data of both series |
| `Explanation` | Summary, hypotheses with finding IDs, investigation steps, uncertainty, provider/model metadata |

Freeze units, nullable fields, error codes, JSON examples, and ownership of evidence IDs. Define `MetricsSource`, `AnalysisService`, `ExplanationProvider`, and report repository interfaces. Use an explicit schema version for saved reports.

## Resource and HTTP semantics

Node identity starts with the project's label matchers plus `(job, instance)`. Preserve device/mountpoint for disk findings. Container identity needs discovery of actual container labels. Service identity prefers an explicit service label, falling back to `job`; preserve route/method and instance for drill-down.

The supplied node instance `paas-production` and HTTP instance `10.0.4.251:5555` are different namespaces. Never infer a service-to-host relationship from these alone. Cross-layer attribution needs an explicit mapping or shared identifying labels; temporal overlap can only support a hypothesis.

Support the supplied `node_cpu_seconds_total` and `http_server_request_duration_seconds_count` with labels `http_response_status_code`, `http_request_method`, `http_route`, and `error_type`. Calculate HTTP 5xx failures and 4xx anomalies separately. The supplied `error_type="404"` is not grounds to classify a request as a server failure.

Discover histogram buckets/native histograms before enabling p95/p99 latency. Count-only data supports traffic and status ratios, not latency. Sum/count supports mean latency only. OpenTelemetry defines HTTP duration as a histogram with route/method/status attributes in its [HTTP metrics conventions](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/).

## API and job lifecycle

Routes: project management under `/api/projects` (T011), `POST /api/analyses` with a `project_id`, `GET /api/analyses/{id}`, `GET /api/analyses/{id}/report` (with `/report/summary` and `/report/findings/{finding_id}` views, T024), and `DELETE /api/analyses/{id}` for cancellation. T001 freezes exact route/error conventions; T002 supplies contract examples.

Persist queued/running/completed/partial/failed/cancelled state and expose collection/detection/explanation progress. T001 specifies duplicate requests, queue limits, cancellation, and restart handling. Recovery must not leave abandoned jobs permanently running. AI failure does not erase numerical results.

The same frozen UTC end time, source identity, scope, detector/configuration version, and evidence IDs apply throughout a job. Cache keys must include scope and relevant query/window/version parameters.

## Persistence and operation

SQLite stores jobs and versioned report snapshots; the existing metrics backend remains the time-series source of truth. Persist sufficient evidence/chart data to reopen a report without relying on unchanged source retention. Bound saved payloads and document retention/cleanup policy without silently discarding evidence.

Use explicit migrations and persistent container storage. Startup must not erase saved reports. Verify restart behavior with real SQLite storage.

Each project's source URL is configured in the UI (`http://localhost:8428` natively for the owner's tunnel). Inside Docker, localhost refers to the container; use `host.docker.internal`. Preserve configured URL prefixes and keep credentials server-side. Package for local operation; public exposure and external deployment are separate work.

## Decisions delegated to T001

Resolved 2026-09-30 in [DECISIONS.md](DECISIONS.md) and [UI_SPEC.md](UI_SPEC.md) as implementation defaults. Originally delegated: record package managers/runtime versions, frontend routing/charting/styling, API/error conventions, report schema tooling, SQLite access/migrations, job scheduling/cancellation/recovery, query/resource budgets, default detector configuration, and UI behavior in `docs/DECISIONS.md` and `docs/UI_SPEC.md`.

Ordinary implementation choices can be resolved using these defaults and current official documentation. Do not turn proposed choices into owner-confirmed requirements. Shared contracts are frozen in T002 before dependent tasks proceed.

## Scope boundary

The first-release scope is [T001–T010](tasks/README.md). Numerical detection works without an AI provider. Infrastructure changes, remediation, arbitrary model-generated queries, CLI, and additional providers are outside this release. Scheduled analyses and their delivery by email (T025) and Telegram (T026/T027) were added later. Telemetry discovery and acceptance checks are read-only against the supplied metrics source.
