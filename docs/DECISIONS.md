# Technical decisions (T001)

Status: recorded 2026-09-30 by T001; frontend framework changed to Vue.js by owner decision the same day. Everything here, except items marked **owner decision**, is an **implementation default** chosen by the implementing agent under the [architecture](ARCHITECTURE.md) version policy — not an owner-confirmed requirement. Confirmed requirements remain those in the [product plan](PRODUCT_PLAN.md#confirmed-requirements). Later tasks may revise a default by editing this file with a reason; T002 pins what is recorded here.

Companion document: [UI specification](UI_SPEC.md).

## 1. Runtimes, tooling, and versions

Lookup date for every version below: **2026-09-30**. Sources: PyPI JSON API (`https://pypi.org/pypi/<pkg>/json`), npm registry (`https://registry.npmjs.org/<pkg>/latest`), Node.js release index (`https://nodejs.org/dist/index.json`), Python release cycles (`https://endoflife.date/api/python.json`, cross-checked with python.org), Docker Hub official image tags. T002 re-checks these when pinning; a newer patch release may replace a listed one without a new decision.

### Backend

| Component | Version | Rationale |
| --- | --- | --- |
| Python | 3.14.7 | Latest stable release line (EOL 2030-10); all selected packages publish 3.14 support/wheels (numpy has cp314 manylinux wheels). `uuid.uuid7()` in the standard library gives time-ordered IDs. |
| uv | 0.12.x (local 0.12.19) | Project/venv manager; `uv.lock` committed; `uv sync --locked` in CI and Docker. |
| FastAPI | 0.142.1 | Proposed default stack; OpenAPI generation feeds frontend types. |
| Uvicorn | 0.54.0 | ASGI server for native and container runs. |
| Pydantic | 2.13.5 | Contract models, validation, JSON Schema export. |
| pydantic-settings | 2.15.0 | Environment configuration with actionable validation errors. |
| httpx | 0.28.1 | Async metrics API client with timeouts and cancellation. |
| numpy | 2.5.3 | Vectorised median/MAD and window statistics. No pandas; the data volumes are bounded. |
| SQLAlchemy (Core only) | 2.1.1 | Explicit SQL for jobs/reports without an ORM layer; required by Alembic. |
| Alembic | 1.20.0 | Explicit, versioned SQLite migrations run at startup (upgrade only, never drop). |
| openai | 3.22.1 | Only imported inside `backend/app/ai/openai_adapter.py`. Uses the Responses API with `client.responses.parse(..., text_format=<Pydantic model>)` for structured output (OpenAI Python SDK docs, `helpers.md`). |
| pytest | 9.1.1 | Tests; plus pytest-asyncio 1.4.0, jsonschema 4.26.0 (fixture validation), and types-jsonschema (pinned by T002). |
| ruff | 0.16.9 | Lint + format. |
| mypy | 2.3.1 | Strict type checking of `backend/app`. |
| basedpyright | 1.40.2 | Complements mypy: pyright `standard` checks plus `reportDeprecated` (newer typeshed). |

### Frontend

| Component | Version | Rationale |
| --- | --- | --- |
| Node.js | 24.21.0 LTS ("Krypton") | Newest LTS line. Node 26.x is the Current line and not LTS until its scheduled promotion, so it is not chosen for a self-hosted build. Meets engines of Vite 8, Vitest 5, @vitejs/plugin-vue 6, ESLint 10. |
| npm | bundled with Node 24 | `package-lock.json` committed; `npm ci`. pnpm is not installed locally and adds nothing needed here. |
| Vue | 3.5.43 | **Owner decision (2026-09-30): Vue.js instead of React.** Latest stable line; 3.6 is still in pre-release (`rc`), so it is not used. Composition API with `<script setup lang="ts">` single-file components. |
| TypeScript / vue-tsc | **6.0.3** / 3.3.11 | Compatibility exception: TypeScript 7.0.2 is `latest`, but `typescript-eslint` 8.71.0 (used by `@vue/eslint-config-typescript` 14.9.0) declares `typescript >=4.8.4 <6.1.0`. Use 6.0.x until typescript-eslint supports 7. `vue-tsc` (peer `typescript >=5.0.0`) type-checks `.vue` files. `@vue/tsconfig` 0.9.1 is the base config. |
| Vite / @vitejs/plugin-vue | 8.3.1 / 6.0.9 | Dev server with `/api` proxy to the backend; static production build. |
| Vue Router | 5.3.1 | URL-addressable reports, views, and findings (HTML5 history mode, no SSR). The optional Pinia/Colada peers are not used. |
| TanStack Query (`@tanstack/vue-query`) | 5.104.0 | Server state, job polling, retry/cancel. No Pinia store: there is no client state beyond URL and query cache. It pulls `vue-demi` 0.14.10, whose npm postinstall is blocked by npm 11's install-script policy; the published default build already targets Vue 3 (`isVue3 = true`, checked 2026-09-30), so no script approval is needed. |
| Apache ECharts / vue-echarts | 6.1.0 / 8.3.1 | Time-series with gaps (`null`), expected-range bands (stacked area / `markArea`), `dataZoom`, SVG renderer, and built-in `aria` descriptions. Chosen over uPlot (no a11y layer) and Recharts (weaker large time-series handling). |
| Styling | Plain CSS with custom properties; component styles in SFC `<style scoped>` | No CSS framework; tokens defined once in `frontend/src/styles/tokens.css`. Shared dashboard classes (panels, 24-column grid, chips, grid table) live in `frontend/src/styles/base.css`; the visual design is the Claude Design "DevOps Assistant UI" canvas (2026-10-05). |
| IBM Plex Sans / Mono (`@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono`) | 5.3.0 / 5.3.0 | Typeface of the UI design. Self-hosted from the bundle (Latin subset, weights 400–600 / 400–500) so the local app makes no third-party font requests and works offline. |
| openapi-typescript | 7.13.0 | Generates `frontend/src/api/schema.d.ts` from the backend OpenAPI document; committed and drift-checked in CI. Compatibility exception (T002): its peer range is `typescript ^5.x` with no release supporting 6.x, so `package.json` `overrides` points it at the pinned TypeScript 6.0.3; generation is verified by `npm run check:api`. |
| Vitest / Testing Library | 5.0.2 / @testing-library/vue 8.1.0 (+ @vue/test-utils, jest-dom 7.0.1) | Unit/component tests using accessible role/text queries. |
| Playwright | 1.63.0 | Desktop + narrow-viewport workflow and keyboard checks (T008/T010). |
| ESLint / eslint-plugin-vue / @vue/eslint-config-typescript | 10.11.0 / 10.11.1 / 14.9.0 | Lint with `flat/recommended` and zero warnings allowed. Two layout-only rules (`max-attributes-per-line`, `singleline-html-element-content-newline`) are off. |

### Containers and storage

- Runtime image `python:3.14.7-slim-trixie` (tag exists on Docker Hub). The frontend build stage uses `node:24.21.0-trixie-slim`: T002 verified `npm ci && npm run check` in that image. Local development on Node 26 also passes, but Node 24 is the reference. Single runtime container: FastAPI serves the built frontend as static files.
- SQLite via the Python standard library driver (local sqlite3 3.54 observed; the image's bundled version is recorded by T009). WAL mode, `foreign_keys=ON`, `busy_timeout=5000`. Database path `DATA_DIR/assistant.sqlite3`; `DATA_DIR` is a persistent volume in Docker.

### Schema tooling

Pydantic models in `backend/app/domain/` are the single source of truth. T002 exports:

1. `docs/contracts/*.schema.json` — JSON Schema for each shared contract (used to validate fixtures).
2. `/api/openapi.json` — FastAPI OpenAPI, from which frontend TypeScript types are generated.

CI fails if generated schema/types differ from committed files. Saved reports carry `schema_version` (see §4).

## 2. Configuration

All settings come from environment (optionally the repository-root `config.env`, never committed; template `config.env.template`). Invalid settings fail startup with the variable name, the bad value (secrets masked), and the expected form.

| Variable | Default | Notes |
| --- | --- | --- |
| `METRICS_URL`, `METRICS_BEARER_TOKEN` / `METRICS_BASIC_AUTH_USER` + `METRICS_BASIC_AUTH_PASSWORD`, `METRICS_TLS_VERIFY` | unset | **Deprecated (T012).** Metrics sources are configured per project. Read once after migration 0003, to give projects created from pre-project reports the source they came from; ignored afterwards. Validation is unchanged (no credentials in the URL; auth methods exclusive). |
| `DEMO_PROJECTS` | `false` | Seed one `synthetic://<scenario>` project per scenario when no project exists (`make demo`). |
| `AI_PROVIDER` | `openai` | `openai`, `none`, or `fake`. `none` produces numerical reports with explanation status `disabled`. `fake` is a deterministic template provider for tests and offline demos; it makes no network calls. |
| `OPENAI_API_KEY` | unset | If `AI_PROVIDER=openai` and the key is missing, the app starts and reports explanation status `not_configured` (numerical analysis must still work). |
| `OPENAI_MODEL` | unset | Required for explanations; no model name is hard-coded in code. It must support Structured Outputs on the Responses API. No key was available during T006, so choose the model per account and check it with `uv run python -m scripts.check_openai [--structured]`. |
| `OPENAI_BASE_URL` | unset | Optional, for compatible gateways. |
| `DATA_DIR` | `./data` | SQLite database and the generated `secret.key`. |
| `SECRET_KEY` | unset | Fernet key (32 url-safe base64 bytes) encrypting stored project secrets. Unset: generated once into `DATA_DIR/secret.key` (mode 0600). A lost or changed key makes stored secrets unreadable (projects report `credentials_readable: false`) but never stops startup (T011). |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `8000` | Local-only binding by default (no auth in this release). |
| `DETECTOR_CONFIG_FILE` | unset | Optional path to a **JSON** override of §5 defaults (T009: JSON only, to avoid a YAML dependency). A changed config yields a new `config_hash` in reports. |
| `UI_STATIC_DIR` | `../frontend/dist` if built | Built UI served at `/` with an SPA fallback (T009). |
| `LOG_LEVEL` | `INFO` | Structured JSON logs; query strings logged, credentials never. |
| `EMAIL_PROVIDER` | `smtp` | `smtp`, `fake` (writes each message as `.eml` to `DATA_DIR/outbox`; tests and demos), or `none`. With `smtp`, email is off until `SMTP_HOST` and `SMTP_FROM` are set (T025). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_TLS_VERIFY` | unset, `587`, `starttls`, `true` | SMTP relay for scheduled-report emails. `SMTP_SECURITY` is `starttls`, `tls` (implicit, usually port 465) or `none` (trusted relay only). Stdlib `smtplib`, 20 s socket timeout, no retries. |
| `SMTP_USERNAME` + `SMTP_PASSWORD` | unset | Optional SMTP login; set both or neither. The password is masked in configuration errors. |
| `SMTP_FROM` | unset | Sender address (a plain address, no display name). |
| `APP_PUBLIC_URL` | unset | Base URL users open the app at (http/https); notifications link to `<APP_PUBLIC_URL>/reports/<analysis_id>`. Without it they carry no link. |
| `TELEGRAM_PROVIDER` | `bot_api` | `bot_api`, `fake` (writes each message as JSON to `DATA_DIR/outbox/telegram`; tests and demos), or `none` (T027). Bot tokens belong to Telegram notification channels (encrypted), not to settings. |
| `TELEGRAM_API_URL` | `https://api.telegram.org` | Bot API base URL (a self-hosted Bot API server works too). Requests honour `HTTPS_PROXY`; 10 s connect / 15 s total timeout. |
| `UPDATE_CHECK` | `true` | Compare the build commit with `UPDATE_CHECK_BRANCH` (`main`) of `UPDATE_CHECK_REPOSITORY` through the GitHub compare API (`GITHUB_API_URL`); 3 s connect / 5 s total timeout, cached 6 h, 15 min after a failure. Failure is the state `unknown`, never an error. |
| `APP_COMMIT`, `APP_BUILD_DATE` | unset | Build identity, baked into the image as build arguments; natively the commit is read from git. |

## 3. API conventions

- Prefix `/api`; JSON bodies; `snake_case` fields; timestamps are RFC 3339 UTC with `Z` (`2026-09-30T10:05:00Z`); durations in seconds (integers) unless a field name says otherwise; IDs are UUIDv7 strings.
- Errors use RFC 9457 `application/problem+json`: `{type, title, status, detail, code, errors?}` where `code` is a stable machine value.

| Route | Result |
| --- | --- |
| `GET /api/health` | `{status, version, database}`. Source reachability is per project (`GET /api/projects/{id}/health`). |
| `GET /api/version` | `{version, commit, built_at, repository_url, update}`; `update.state` is `latest` (build = branch head), `outdated` (with `commits_behind`, `compare_url`), `ahead` (unpublished commits), `unknown` (with `reason`) or `disabled`. |
| `GET /api/config` | Public runtime facts only: AI provider/status, model name, detector version, config hash, limits. No secrets. |
| `GET /api/projects` | `{items: [ProjectSummary]}` sorted by name: the project plus `latest_analysis` (newest finished job) and `active_analysis` (queued/running job). Sources hold no secrets: each source's `auth` is `{type: none}` or `{type: credential, credential_id, name}`. |
| `POST /api/projects` | Body `ProjectInput {name, description?, matchers: [{name, op, value}] (1–10; `op` is `=` (default), `!=`, `=~` or `!~`, regexes fully anchored RE2; at least one `=`/`=~` matcher that does not match an empty value), sources: [{kind: "prometheus", url, tls_verify, auth}]}` → `201 Project`. Name is unique case-insensitively → `409 project_name_taken`. |
| `GET / PUT / DELETE /api/projects/{id}` | Read, full replace, hard delete (`204`; also deletes the project's analyses and reports; `409 project_busy` while one is queued or running). A clone is a plain create with the original's settings, so it uses the same credentials. |
| `GET / POST /api/credentials`, `GET / PUT / DELETE /api/credentials/{id}` | Credentials (T021), the only place secrets are stored: `{name, description?, kind, auth}` where `auth` is one of the kind's secret mechanisms (Prometheus `bearer`/`basic`, Wazuh `basic`, Cloudflare/Sentry/Grafana `token`). Reads return `token_set`/`password_set`, `readable` and `used_by` (projects). On PUT an omitted secret keeps the stored one when the type is unchanged. A credential in use cannot be deleted or change kind (`409 credential_in_use`). Sources use one with `auth: {type: "credential", credential_id}`. A missing credential, one of another kind, or none for a Cloudflare, Sentry or Grafana source with a real URL gives a 422 on `auth.credential_id`. |
| `POST /api/projects/test-connection` | Body `{project_id?, matchers, source}` → `ConnectionTest {reachable, auth_ok, matched_series, history_days, families, message, checked_at}`. Bounded end to end (30 s: opening, probing and closing the source; then `reachable: false`, "No answer within 30 s."), read-only; Credentials in the draft are resolved from the store. |
| `POST /api/projects/custom-rules/preview` | Body `{project_id?, matchers, source, rule}` (Prometheus source) → `CustomRulePreview {ok, query, start, step_seconds, series_count, series[≤ 20], message}`: the rule over the last 24 h. Read-only, bounded end to end (30 s); query errors and a timeout are `ok: false` with the message, not a problem response. |
| `GET /api/projects/{id}/health` | Cached (60 s, reset on update) connection test of each stored source, probed concurrently (so bounded by one connection test, 30 s); `null` without a metrics source. |
| `POST /api/analyses` | Body `{project_id, end_time?}` → `202 {analysis}`; duplicate active job → `200 {analysis, duplicate_of_active: true}`. `409 source_not_configured` / `credentials_unreadable` when the project cannot be analysed. Jobs carry `daily_episodes` (14 values, oldest first) once a report is saved. |
| `GET /api/analyses?project_id=&limit=&cursor=` | Saved/recent analyses, newest first (reopening reports). Default limit 20, max 100. |
| `GET /api/analyses/{id}` | Job status and progress (polled by the UI every 2 s while active). |
| `GET /api/analyses/{id}/report` | Report snapshot; `409 report_not_ready` while active; `404 report_unavailable` for failed/cancelled jobs without a report. |
| `GET /api/analyses/{id}/report/summary` | The snapshot without `evidence` and `related_metrics` (`ReportSummary`, T024): what the report views load first. Same errors as the report. |
| `GET /api/analyses/{id}/report/findings/{finding_id}` | One finding's chart data (`FindingDetail`, T024): its evidence in `evidence_ids` order and its related metrics (evaluation, comparisons by rank, the charts they reference; `related: null` before schema 2.9). Same errors as the report, plus `404 finding_not_found`. |
| `DELETE /api/analyses/{id}` | Cancels an active job → `202`; terminal job → `409 analysis_not_active`. Does not delete saved reports (deletion is out of scope; see §6 retention). |

Error codes: `validation_error` (422), `project_not_found` (404), `project_name_taken` (409), `project_busy` (409), `source_not_configured` (409; also a job error code), `credentials_unreadable` (409: stored secrets cannot be decrypted; re-enter them; also a job error code), `credential_not_found` (404), `credential_name_taken` (409), `credential_in_use` (409), `analysis_not_found` (404), `report_not_ready` (409), `report_unavailable` (404), `finding_not_found` (404), `analysis_not_active` (409), `queue_full` (429, `Retry-After`), `metrics_source_unavailable` (job error code), `end_time_invalid` (422: future, older than 90 days, or not aligned — it is floored to the step), `internal_error` (500, with log correlation ID).

## 4. Jobs, persistence, and lifecycle

**States:** `queued → running → completed | partial | failed | cancelled`.

- `completed`: all *supported* signal families were collected and analysed. Unsupported/insufficient signals do not make a job partial — they are expected coverage facts.
- `partial`: a report was saved but some supported families hit source errors, timeouts, or budget truncation. The report lists each omission.
- `failed`: no usable report (e.g. source unreachable at collection start, internal error, restart interruption).
- `cancelled`: user cancellation; no report is saved (`error` is null). T007 cancels a running job by cancelling its task, which aborts in-flight source/provider requests immediately; the token is also checked between stages.
- Explanation state is **separate**: `disabled | not_configured | pending | succeeded | failed | skipped_no_findings`. AI failure never changes a numerical `completed` to `failed` or `partial`.
- Notification delivery (T025, generalised to app-level notification channels in T026) is **separate** too: after a *scheduled* job finishes (`completed`, `partial` or `failed`), every enabled notification of the project's schedule (a channel plus its policy) is delivered concurrently, each bounded by 20 s, and one outcome per channel is stored on the job as `notifications: [{channel_id, name, kind, status: sent | skipped | failed | not_configured, destinations, reason, at}]` (empty for manual runs, schedules without notifications, cancelled jobs, and jobs interrupted by a restart). Delivery never changes the job state, and one channel's failure never affects another; the worker waits for delivery (at most 60 s) before starting the next job. No retries, except one Telegram retry when it asks to wait at most 5 s. Channels hold *where* (and their own secret, like a Grafana contact point); schedules hold *when*, so one channel serves many projects with different rules.

**Stages and progress** (stored on the job, exposed by `GET /api/analyses/{id}`): `discovery → collection → detection → trends → explanation → saving`, each `{stage, status, started_at, finished_at, done, total, message}`.

**Runner:** one in-process asyncio worker; **1 running job**, **up to 4 queued** (configurable). Beyond that → `429 queue_full`. Hard job timeout 10 minutes → `failed` with `job_timeout` (or `partial` if detection already produced a saveable report).

**End time:** `T = floor(end_time or now, 5 min)`, frozen at submission and used for every query, window, trend bucket, and evidence ID in the job.

**Duplicate submissions:** a submission whose `(project, env, T, config_hash)` equals a queued/running job returns that job (200). Completed reports are not deduplicated — a new explicit run creates a new report.

**Cancellation:** cooperative. The worker checks a cancel flag between queries and stages and cancels in-flight HTTP requests (task cancellation). State becomes `cancelled` within ≈ one query timeout. Queued jobs cancel immediately.

**Restart handling:** at startup, any `queued` or `running` job is marked `failed` with `code=interrupted_by_restart` and an explanatory message. Jobs are not auto-resumed (the frozen `T` would still be valid, but silently re-querying after restart surprises users). The UI offers "Run again".

**Tables (Alembic-managed):** `analysis_jobs` (id, project, env, end_time, config_hash, detector_version, state, stages JSON, error, created/started/finished timestamps), `reports` (analysis_id PK/FK, schema_version, created_at, size_bytes, report JSON compressed with zlib), `schema_meta`. Report snapshots are immutable after save; the explanation is written in the same transaction as the report (explanation runs before `saving`).

**Report schema version:** `schema_version: "1.0"`. Minor bumps add optional fields; major bumps require a reader migration. Readers must open every saved major version they claim to support, or return `report_unavailable` with `code=schema_unsupported` — never a crash.

## 5. Numerical policy (detector config `detectors-2026.12.18`)

All thresholds are **provisional diagnostic heuristics**, configurable through `DETECTOR_CONFIG_FILE`, and labelled in the UI as heuristics — never SLOs or SLO violations. Every report records `detector_version` and `config_hash`.

### Windows and resolution

- Latest day `[T-24h, T)`; trend buckets `B_i = [T-(i+1)·24h, T-i·24h)`, `i = 0..13` (`B_0` is the latest day, so the latest-day findings and trend day 14 use identical calculations).
- Collection range `[T-28d-lookback, T)` at **step 300 s**. Rate window `max(300s, 4 × scrape_interval)`. T003 verified a 10 s scrape interval for every paas/production job, so the window is 300 s. The source's 4-week retention puts `T-28d-5m` at the edge of the data: the oldest trend bucket's first baseline day may be partially covered, and the coverage rules below account for that rather than a longer range.
- Baseline for a bucket: preceding days only, up to 14 days `[start-14d, start)`. Never the bucket itself or later data.

### Coverage

- A step is *observed* for a series if a sample exists at that step.
- A baseline day is *adequate* if its coverage ≥ 70 %.
- Relative detection requires **≥ 3 adequate baseline days** (provisional minimum). Otherwise that series/bucket is `insufficient_baseline`: absolute checks still run, and relative detection is reported as unavailable (not healthy).
- An analysed bucket with coverage < 50 % for a series is `insufficient_data` for that series; episodes found in its observed part still count but carry low confidence.

### Baseline and scoring

- Robust scale `s = max(1.4826 · MAD, abs_floor[signal], 0.05 · |median|)`. The floors handle zero MAD (flat series) explicitly; a flat baseline with `abs_floor` prevents division by zero and infinite scores.
- Score `z = (x − median) / s`, direction per signal (below).
- Time-of-day bands: used only when **≥ 7 adequate baseline days**; median/MAD pooled from the same hour-of-day ±1 h across baseline days. Otherwise whole-baseline statistics. The report records which mode applied. No weekly seasonality.
- Anomalous step: `z ≥ 4` in the signal's direction **and** the minimum effect in the table below.
- Episode: ≥ **3 consecutive** anomalous steps (15 min); episodes separated by ≤ 2 non-anomalous steps are merged. An episode crossing a bucket boundary is split for trend counting and kept whole for evidence.

### Signals

| Category | Signal (entity) | Direction | Min effect (relative detector) | Absolute check (no baseline needed) |
| --- | --- | --- | --- | --- |
| CPU | non-idle utilisation from `node_cpu_seconds_total` (`1 - idle` rate per instance; iowait and steal reported separately) | up | +10 pp | ≥ 90 % for ≥ 15 min |
| CPU | iowait share | up | +5 pp | ≥ 20 % for ≥ 15 min |
| Memory | `1 - MemAvailable/MemTotal` | up | +10 pp | available < 10 % for ≥ 15 min |
| Filesystem | used ratio / inode used ratio (device, mountpoint; excluding fstypes tmpfs/overlay/nfs4 by default; T003) | up | +5 pp | free < 10 % (high) / < 5 % (critical) |
| Disk I/O | device busy time ratio, read/write bytes (excluding `sr*` optical devices) | up | +20 pp busy | busy ≥ 90 % for ≥ 15 min |
| Network | rx/tx bytes, errors, drops per device (excluding `lo`) | both (bytes), up (errors/drops) | ×2 or ÷2 bytes; errors/drops > 0 when baseline ≈ 0 | — |
| Container | CPU usage, memory working set per swarm task/container (`name`), restarts (swarm task changes, `container_start_time_seconds` changes), OOM (`container_oom_events_total`) | up | +25 % | any restart/OOM increase. Memory ≥ 90 % of limit and throttling ≥ 25 % apply only when limits/CFS metrics exist. T003 found neither for paas/production, so those are `unsupported` there. |
| HTTP/RPC traffic | request rate (service, route, method) | both | ×2 or ÷2 and ≥ 0.2 req/s change | — |
| HTTP/RPC failure | 5xx ratio (`http_response_status_code=~"5.."` / all); RPC failure ratio (`rpc_response_status_code!="OK"` / all). Baselines are ≈ 0 in practice (T003), so the absolute check is the main detector. | up | +2 pp | ≥ 5 % over a step window with ≥ 30 requests |
| HTTP client errors | 404 rate and other-4xx rate (4xx − 404), each ×2 and ≥ +0.1 req/s (T005: rates replace the 4xx ratio to avoid double counting) | up | ×2 | — (never a failure) |
| Reverse proxies | nginx (stub_status exporter), Angie (`prometheus_all.conf`), Caddy, Traefik (per server zone / server+handler / service): request rate, 5xx ratio, 404 and other-4xx rates, and p95/p99 where the proxy exports histograms (Caddy, Traefik). These reuse the HTTP rules above. | as HTTP | as HTTP | as HTTP |
| Proxy health | open connections (nginx, Angie, Traefik entrypoints); dropped connections (nginx accepted − handled, Angie `dropped`) | up | open: ×2 and ≥ +20; dropped: ≥ +0.1/s | — |
| Proxy health | upstream unavailable (Angie peer state unavailable/unhealthy, Caddy upstream unhealthy, Traefik server down); nginx status unreadable (`nginx_up = 0`) | up | — | value ≥ 1 for ≥ 15 min (shortfall rule, 3 points) |
| PostgreSQL server | unreachable (`pg_up = 0`) | up | — | value ≥ 1 for ≥ 15 min (shortfall rule, 3 points) |
| PostgreSQL server | connections (`Σ numbackends / max_connections`) | up | +10 pp | ≥ 80 % high, ≥ 95 % critical, for ≥ 5 min |
| PostgreSQL server | replication lag (`pg_replication_lag_seconds`, 0 on a primary) | up | ×2 and ≥ +30 s | ≥ 300 s for ≥ 15 min |
| PostgreSQL database | transaction rate (commit + rollback; severity ≤ medium) | both | ×2 or ÷2 and ≥ 1 tx/s change | — |
| PostgreSQL database | rollback share (rollback / all transactions, volume-guarded at ≥ 30 transactions per step). ORMs roll back routinely, so there is no absolute check. | up | ×2 and ≥ +5 pp | — |
| PostgreSQL database | deadlocks | up | — | any deadlock in a step (event rule, 2 points) |
| PostgreSQL database | temporary file bytes (work_mem spills; severity ≤ medium); longest open transaction, incl. idle in transaction | up | temp: ×2 and ≥ +1 MiB/s; longest: ×2 and ≥ +60 s | — |
| MySQL server | unreachable (`mysql_up = 0`); connections (`Threads_connected / max_connections`); replication lag (`Seconds_Behind_Master`/`_Source`) | up | as PostgreSQL | as PostgreSQL |
| MySQL server | refused connections (`Connection_errors_max_connections`) | up | — | any refusal in a step (event rule, 2 points) |
| MySQL server | replication stopped (SQL or I/O thread not running, incl. Connecting) | up | — | value ≥ 1 for ≥ 15 min (shortfall rule, 3 points) |
| MySQL server | query rate (`Questions`; severity ≤ medium) | both | ×2 or ÷2 and ≥ 5 q/s change | — |
| MySQL server | slow-query share (`Slow_queries / Questions`, volume-guarded at ≥ 30 queries per step) | up | ×2 and ≥ +1 pp | — |
| MySQL server | InnoDB row lock waits; on-disk temporary tables (severity ≤ medium) | up | ×2 and ≥ +1/s | — |
| Redis server | unreachable (`redis_up = 0`); clients (`connected_clients / maxclients`) | up | as PostgreSQL | as PostgreSQL |
| Redis server | rejected connections (`rejected_connections`, maxclients reached) | up | — | any rejection in a step (event rule, 2 points) |
| Redis server | replica link to master down; persistence failing (last RDB bgsave or AOF write not `ok`) | up | — | value ≥ 1 for ≥ 15 min (shortfall rule, 3 points) |
| Redis server | memory vs `maxmemory` (only where set). No absolute check: an LRU cache sits at maxmemory by design. | up | +10 pp | — |
| Redis server | command rate (severity ≤ medium) | both | ×2 or ÷2 and ≥ 5 cmd/s change | — |
| Redis server | evicted keys (severity ≤ medium) | up | ×2 and ≥ +1/s | — |
| Redis server | keyspace miss share (`misses / (hits + misses)`, volume-guarded at ≥ 30 lookups per step; severity ≤ medium) | up | ×1.5 and ≥ +10 pp | — |
| Redis server | mean command latency (commandstats `usec / calls`, volume-guarded at ≥ 30 commands per step) | up | ×2 and ≥ +0.5 ms | — |
| MongoDB server | unreachable (`mongodb_up = 0`); connections (`current / (current + available)`) | up | as PostgreSQL | as PostgreSQL |
| MongoDB server | rejected connections (`connections.rejected`, MongoDB 8+) | up | — | any rejection in a step (event rule, 2 points) |
| MongoDB server | operation rate (opcounters; severity ≤ medium) | both | ×2 or ÷2 and ≥ 5 ops/s change | — |
| MongoDB server | mean operation latency (opLatencies of reads, writes and commands, `Σ latency / Σ ops`; volume-guarded at ≥ 30 operations per step). A mean, not a percentile: there is no histogram. | up | ×2 and ≥ +1 ms | — |
| MongoDB server | WiredTiger cache fill (bytes in cache / configured size). Eviction keeps it near 80 % by design; at 95 % application threads evict. | up | +10 pp | ≥ 95 % for ≥ 5 min |
| MongoDB server | WiredTiger dirty cache (tracked dirty bytes / configured size; eviction targets 5 %, application threads write at 20 %) | up | ×2 and ≥ +2 pp | ≥ 10 % high, ≥ 20 % critical, for ≥ 5 min |
| MongoDB server | operations queued for locks (`globalLock.currentQueue.total`, peak per step; severity ≤ medium) | up | ×3 and ≥ +5 | — |
| MongoDB server | collection-scan share (non-tailable collection scans / queries, volume-guarded at ≥ 30 queries per step; severity ≤ medium) | up | ×1.5 and ≥ +5 pp | — |
| MongoDB server | write conflicts (severity ≤ medium) | up | ×3 and ≥ +1/s | — |
| MongoDB server | server assertions (regular, warning, msg, tripwire; user asserts are client errors and excluded) | up | — | any assertion in a step (event rule, 2 points) |
| MongoDB server | cursors closed by the idle timeout (severity ≤ medium) | up | — | any timeout in a step (event rule, 1 point) |
| Node.js process | event loop lag p99 (worst per-scrape p99 in the step) | up | ×2 and ≥ +50 ms | ≥ 500 ms for ≥ 15 min |
| Node.js process | heap in use (step average; severity ≤ medium) | up | ×1.25 and ≥ +50 MiB | — |
| Node.js process | time in garbage collection (`rate(nodejs_gc_duration_seconds_sum)`) | up | +5 pp | ≥ 25 % for ≥ 15 min |
| Node.js process | active handles (severity ≤ medium) | up | ×2 and ≥ +50 | — |
| Node.js process | CPU cores (`process_cpu_seconds_total`) | up | ×1.25 and ≥ +0.1 core | — |
| Node.js process | open file descriptors vs `process_max_fds` | up | +10 pp | ≥ 80 % high, ≥ 95 % critical, for ≥ 5 min |
| Go process | goroutines (step maximum; severity ≤ medium) | up | ×2 and ≥ +100 | — |
| Go process | OS threads (step maximum; severity ≤ medium) | up | ×2 and ≥ +20 | — |
| Go process | heap in use (`go_memstats_heap_alloc_bytes`, step average; severity ≤ medium) | up | ×1.25 and ≥ +50 MiB | — |
| Go process | time in GC stop-the-world pauses (`rate(go_gc_duration_seconds_sum)`) | up | ×2 and ≥ +0.5 pp | ≥ 5 % for ≥ 15 min |
| Go process | CPU cores (`process_cpu_seconds_total`) | up | ×1.25 and ≥ +0.1 core | — |
| Go process | open file descriptors vs `process_max_fds` | up | +10 pp | ≥ 80 % high, ≥ 95 % critical, for ≥ 5 min |
| SeaweedFS API | S3, filer, volume server and filer store APIs (per job and API): request rate, 5xx ratio, 404 and other-4xx rates (not for the filer store), p95/p99. These reuse the HTTP rules above. | as HTTP | as HTTP | as HTTP |
| SeaweedFS volume server | disk used by the data directory (`resource` used vs all) | up | as Filesystem | as Filesystem |
| SeaweedFS volume server | volumes vs `max_volumes` | up | +5 pp | ≥ 90 % high, ≥ 98 % critical, for ≥ 5 min |
| SeaweedFS volume server | read-only volumes (severity ≤ medium) | up | ≥ +1 volume | — |
| SeaweedFS volume server | volumes read-only on low disk space (`isDiskSpaceLow`) | up | — | value ≥ 1 for ≥ 15 min (shortfall rule, 3 points) |
| SeaweedFS cluster | no master is the Raft leader | up | — | value ≥ 1 for ≥ 15 min (shortfall rule, 3 points) |
| SeaweedFS cluster | failed volume assignments on the master (`pick_for_write_error`); failed filer chunk assignments, uploads and downloads | up | ×2 and ≥ +0.05/s | — |
| Meilisearch API | search (`/indexes/:index/search`, `facet-search`, `similar`, `/multi-search`) and document APIs (per server and API): request rate, 5xx ratio, 404 and other-4xx rates, p95/p99. These reuse the HTTP rules above. | as HTTP | as HTTP | as HTTP |
| Meilisearch search | degraded searches (hit `searchCutoffMs`) as a share of searches, volume-guarded at ≥ 30 searches per step | up | +1 pp | ≥ 5 % for ≥ 10 min |
| Meilisearch server | searches waiting vs `search_queue_size` (peak per step) | up | +10 pp | ≥ 50 % high, ≥ 90 % critical, for ≥ 5 min |
| Meilisearch server | task queue latency (age of the oldest unfinished task, peak per step) | up | ×2 and ≥ +120 s | ≥ 30 min for ≥ 15 min |
| Meilisearch server | enqueued tasks | up | ×2 and ≥ +100 tasks | — |
| Meilisearch server | new failed tasks (per-step increase of the cumulative count; severity ≤ medium) | up | — | any increase (event rule, 2 points) |
| Meilisearch server | task database used vs the size where new tasks are refused (`used / (used + size_until_stop_registering)`) | up | +5 pp | ≥ 80 % high, ≥ 95 % critical, for ≥ 5 min |
| Meilisearch index | documents in the index | down | ÷1.1 and ≥ −100 documents | — |
| Cloudflare edge (zone) | request rate | both | ×2 or ÷2 and ≥ 0.2 req/s change | — |
| Cloudflare edge (zone) | 5xx share (edge status 500–599, volume-guarded at ≥ 30 requests per step) | up | +2 pp | ≥ 5 % for ≥ 5 min |
| Cloudflare edge (zone) | origin error share (520–530: origin down, timed out, TLS failure; volume-guarded) | up | +1 pp | ≥ 2 % for ≥ 5 min |
| Cloudflare edge (zone) | 404 rate; other 4xx rate (severity ≤ medium; WAF blocks answer 403, so they also count here) | up | ×2 and ≥ +0.1/s | — |
| Cloudflare edge (zone) | cache hit share (hit, stale, updating, revalidated / all requests; volume-guarded; severity ≤ medium) | down | −15 pp | — |
| Cloudflare edge (zone) | edge TTFB p95 (p99 as evidence); origin response time p95 (volume-guarded; Pro plan and up) | up | ×1.5 and ≥ +50 ms | — |
| Cloudflare security (zone) | blocked requests (block, connection close); challenges issued (challenge, JS, managed). Mitigated traffic is not an outage: severity ≤ high | up | ×3 and ≥ +0.1/s | — |
| Sentry errors (application) | error events; unhandled errors (`error.unhandled:true`) | up | ×3 and ≥ +0.02/s (unhandled: ≥ +0.01/s) | — |
| Sentry errors (application) | users hitting errors per 5 min (`count_unique(user)`) | up | ×2 and ≥ +5 users | — |
| Sentry transactions (application) | throughput (`is_transaction:true` spans, extrapolated from sampled traces) | both | ×2 or ÷2 and ≥ 0.2/s change | — |
| Sentry transactions (application) | failed share (`failure_rate()`: every non-ok status, including client-side ones such as `not_found`; volume-guarded at ≥ 30 transactions per step) | up | +3 pp | ≥ 10 % for ≥ 10 min |
| Sentry transactions (application) | duration p95 (p99 as evidence; volume-guarded) | up | ×1.5 and ≥ +50 ms | — |
| Wazuh host security (agent) | all alerts; authentication failures (`rule.groups`: `authentication_failed`, `authentication_failures`, `invalid_login`). An alert surge calls for investigation, not an outage: severity ≤ high | up | ×3 and ≥ +0.03/s (9 per 5 min) | — |
| Wazuh host security (agent) | high-level alerts (`rule.level` ≥ 12; severity ≤ high) | up | ×3 and ≥ +0.005/s | — |
| Wazuh file integrity (agent) | FIM changes (`rule.groups: syscheck`). Routine updates also change files: severity ≤ medium | up | ×3 and ≥ +0.05/s (15 per 5 min) | — |
| Grafana alerting (alert rule) | firing instances of the team's own Grafana-managed rules; the rule already encodes a threshold, so there is no baseline. Severity from the rule's `severity` label: `critical`/`high`/`page`/`p1` → high (3 points), `info`/`low`/`none` → low (1 point), anything else or none → medium (2 points) | up | — | any firing instance in a step (event rule) |
| Grafana alerting (alert rule) | instances in NoData or Error (the rule cannot evaluate; severity low) | up | — | any such instance in a step (event rule, 1 point) |
| Latency | p95/p99 from verified classic histograms (HTTP and RPC buckets 0.005–10 s; values at the top bucket are reported as "≥ 10 s"); mean from sum/count only | up | ×1.5 and ≥ +50 ms | — |

- Rates are computed before aggregation; ratio numerator and denominator use the same selector scope (project, env, and entity labels).
- A ratio step is evaluated only when the denominator has ≥ 30 requests in the step window; otherwise the step is not observed for that ratio (reduces coverage, not healthy).
- `error_type` is reported as an attribute; it never classifies a request as a server failure on its own (e.g. `error_type="404"`).
- Latency without histogram buckets or native histograms is `unsupported` with the reason; count-only data never yields latency.
- Route-level analysis for the top 20 routes by 14-day volume per service; remaining routes aggregated as `(other routes)`.
- Cloudflare data comes from adaptive (sampled) datasets. Counts are Cloudflare's estimates. A mean sampling interval of ≥ 10 lowers a finding's confidence (`sampled`), and ≥ 100 makes it low (`sampled_low`); sampling never changes severity. Inside a fetched chunk a bucket without rows means zero events, while periods outside retention or of failed queries stay unknown.
- Sentry transaction counts are extrapolated by Sentry from the client's trace sample rate; a changed sample rate shows up as a throughput change. Error events are counted as stored (after inbound filters and rate limits). Before the project's creation date values are unknown, never zero; a project without transactions in the last 24 h has its transaction signals `unsupported` ("tracing not set up").
- Wazuh alerts are counted as indexed (level ≥ 3 by default, the manager's `log_alert_level`). An agent's values are unknown before its first alert in the 28-day window, never zero, so a new or long-quiet agent gets a short baseline instead of a fake quiet one. A search that timed out or failed on some shards is a failed chunk, never a partial count. Agents are never matched to Prometheus nodes by name.
- Grafana alert state comes from the annotations state-history backend, replayed per instance: before an instance's first state change its state is that change's previous state, and an instance without changes keeps its current state (rules API) for the whole window. Per bucket a rule counts the matching instances that fired at any time in it. Paused intervals, and the time before the oldest retained change of a history that was truncated or not retained, are unknown, never quiet. Recurrence marks rules that fire every day. Instance labels (e.g. `project=shop`) are read from the annotation text, which keeps values exactly; annotation tags are lossy (`:` becomes `_`, long values are dropped) and only fill in labels when the text has none. Alert rules are never matched to Prometheus entities.
- Scope diagnostics (T022) run after collection on every analysis and never feed detection, AI or the job state; a failed check becomes a `diagnostic_failed` note. For Prometheus, each scope matcher is dropped in turn: `count({__name__=~"<catalog metrics>", <other matchers>})` at `T` and the label's values over the latest 24 h. These are the only queries that may leave the Prometheus source's scope (a single-matcher project counts the whole catalog without it); they go through `assert_leave_one_out` (every other scope matcher present), only count series or list label values, and never return series data. Sentry counts errors of the latest 24 h with the environment or a tag dropped; Wazuh finds agents with a label dropped; Grafana and Cloudflare check against rules and hostnames they already list.
- Custom rules (T020) are the project's own PromQL with the project's matchers injected into every selector. Their thresholds are the user's, not heuristics: findings say "(threshold)" and the evidence line is labelled as the rule's threshold. A threshold-only rule has no baseline, like a Grafana alert rule. Findings never depend on the rule's description; it only goes to the AI explanation as untrusted text.

### Severity (magnitude and duration only)

Points = magnitude points + duration points; severity from points.

| Magnitude | Points | Duration | Points |
| --- | --- | --- | --- |
| peak z 4–6 | 1 | 15–30 min | 0 |
| peak z 6–10 | 2 | 30–120 min | 1 |
| peak z ≥ 10 | 3 | ≥ 120 min | 2 |
| absolute check "high" | 3 | | |
| absolute check "critical" | 4 | | |

`≤ 1` low · `2` medium · `3–4` high · `≥ 5` critical. HTTP 4xx-only findings are capped at **medium**. T005 adds two more caps: network throughput at medium, and disk throughput at low. Throughput alone is informational; saturation is judged by busy time and PSI. Events have fixed points: OOM kills 3, new failed Swarm tasks 2, replica shortfall ≥ 15 min 3. The implemented policy is in [detection.md](detection.md).

### Confidence (data quality only)

Confidence = the minimum of these factors; every lowering factor is listed in `confidence_reasons`:

| Factor | High | Medium | Low |
| --- | --- | --- | --- |
| Adequate baseline days | ≥ 7 | 3–6 | absolute check only |
| Coverage in episode ± 1 h | ≥ 90 % | 70–90 % | < 70 % |
| Request volume (ratios) | ≥ 300 per step | 30–300 | — |
| Episode length | ≥ 6 steps | 3–5 steps | — |

### Correlation

Findings are grouped only when they share identity labels (same `(job, instance)`, same device, or an explicit mapping). Overlapping time windows across unrelated entities may be mentioned only as a hypothesis ("coincides with"), never as attribution. The node instance `paas-production` and HTTP instance `10.0.4.251:5555` are not related by name. T003 verified a label mapping, applied per time step: `target_info.service_instance_id` → cAdvisor `id` → cAdvisor `instance` = node `instance`. Swarm `docker_swarm_task_info.node_hostname` gives a second one. This is how service findings may be attributed to a host ([telemetry inventory §5](telemetry-inventory.md#5-identity-and-cross-layer-mappings)).

### Related metrics (T023)

For each latest-day finding (the *anchor*), `app/analysis/correlation.py` compares other analysed series of the project (*candidates*) after per-series detection, before the report budget and AI. Defaults are `DetectorConfig.related` (part of `config_hash`):

- **Window:** the anchor's episode ± 2 h (`window_pad_minutes=120`), clipped to the trend range and disclosed (`window_clipped`); an episode longer than 24 h (`max_window_minutes=1440`) keeps its latest 24 h (`window_truncated`). Every candidate of a finding uses the same window.
- **Eligibility:** a candidate needs an unusual step (event, flagged step, or |robust z| ≥ 3, `change_z`) during the episode widened by the lag range and the 30-min relation slack. Series with a known shared input are excluded and counted (`shared_input`): a ratio and its request count, 4xx and the 404s subtracted from it, a Sentry project's error counts and its error kinds. At most 40 candidates per finding (`max_candidates_per_finding`, verified associations and the largest deviations first) and 4,000 comparisons per run (`max_evaluations`, findings in report order, most severe first); the rest are counted as `not_evaluated` or the finding is `skipped_budget`.
- **Statistic (level series with an adequate baseline on both sides):** Pearson correlation of baseline deviations — the detector's robust z, `(value − median) / scale`, clipped to ±10 (`deviation_clip`) — over jointly observed steps only (no filling), at shifts of −30…+30 min (`max_lag_minutes`, in 5-min steps). Unavailable with fewer than 24 paired steps or below 50 % paired coverage (`insufficient_pairs`), or without variation (`constant`). Deviations from the time-of-day baseline remove ordinary daily cycles; they do not remove dependence between successive samples, so the coefficient is never presented as a probability or a significance.
- **Lag sign convention:** a positive lag means the candidate's changes come *earlier* (`candidate_leads`): the anchor at *t* is compared with the candidate at *t − lag*. A lead or lag is claimed only when every shift within 0.05 of the best |r| (`lag_tolerance`) lies on the same side of zero and the best is not at the edge of the range; if the unshifted comparison is within that tolerance the timing is `simultaneous`; otherwise `inconclusive`, and the reported coefficient is the unshifted one. The observed **onset difference** (start of the candidate's first unusual run reaching the episode vs the episode start, positive = candidate earlier) is reported separately from the estimated lag. Both are approximate at 5-min resolution.
- **Kept when:** |r| ≥ 0.6 (`min_coefficient`) **and** the candidate's mean deviation during the episode (at the chosen shift) is ≥ 1 in the direction the sign of r implies (`min_episode_deviation`), so agreement built only from the surrounding steps (one series high before the episode, the other after) is not evidence. The sign is kept (`same` / `opposite`).
- **Events and series without an adequate baseline:** interval overlap instead of a coefficient: the candidate's unusual steps within the slack of the anchor's unusual steps; kept when at least half of the candidate's unusual steps in the window coincide (`min_overlap_share`), so a chronically firing alert is no evidence. All-zero event series never qualify.
- **Shared inputs that remain possible:** a Grafana alert rule, or a custom rule against a Prometheus metric, may be computed from the same data; raw values that also agree outside the window (|r| ≥ 0.98, `duplicate_coefficient`) may be the same measurement; a candidate sharing data with a better-ranked candidate is not independent of it. These are kept with `shared_input=possible` and ranked after independent ones.
- **Resource association** comes from identity labels and verified mappings only (`relations.py`, the same rules as `related_finding_ids`, plus a Sentry project and its error kinds); anything else is `unknown`, including every cross-source pair. **Ranking:** verified association first, then independent before `possible`, then |r| (or the overlap share), then signal and entity names. At most 5 are kept per finding (`max_per_finding`); further qualifying comparisons are counted as `omitted`.
- Nothing here changes a finding's severity, confidence or relations; T022 diagnostics never feed it; AI does not influence it.

**Validation (synthetic, 2026-10-22):** with 20 unrelated AR(1) candidates per run (φ = 0.9 and 0.97, with and without a shared daily cycle, 5 seeds each, 400 pairs), Pearson at |r| ≥ 0.6 kept 3 of 400 (at 0.5: 6); a weak related change of 1.3 noise standard deviations, simultaneous or 10 min early, was kept in 8 of 24 cases, 2.2 sd in 9–11 of 24 and 4.3 sd in 24 of 24. Spearman rank correlation on the same deviations kept 0–1 of 400 unrelated pairs but only 2–10 of 24 even for the clear 4.3 sd changes, because block-shaped episodes saturate ranks; Pearson on clipped deviations was selected.

### Trends

Per bucket: `episode_count`, `anomalous_minutes`, `peak_severity`, `affected_entities`, `observed_entity_minutes` (eligible denominator), `anomalous_share = anomalous_minutes / observed_entity_minutes`, `baseline_days_used`, and coverage status. Buckets without enough baseline are marked `insufficient_baseline`, not zero; a bucket whose observed series are all event rules (e.g. only Grafana alerts) needs no baseline.

## 6. Query, resource, and storage budgets

| Budget | Default |
| --- | --- |
| Per-query timeout | 30 s (equals the source's `search.maxQueryDuration=30s`) |
| Connection test, project health, custom-rule preview | 30 s end to end each (open, query, close); health probes its sources concurrently. A timeout is a failed test or an `ok: false` preview |
| Range chunking | Split every range query into ≤ 7-day chunks, merged client-side. T003 measured 22.6 s for one 28-day CPU query on paas-gpu/production. |
| Concurrent queries per job | 4 |
| Max series per query | 500 → stop, mark family `truncated`, job `partial` |
| Max series per job | 5,000 |
| Counter collision probes | one instant query per distinct rated counter selector and identity (about 60 for the full catalog), over the latest 24 h, cached per collection |
| Max points per series | 30 days × 288 = 8,640 (source limit `search.maxPointsPerTimeseries=30000`, verified) |
| Discovery lookback | 28 days, results cached 5 min per scope |
| Label value cardinality guard | max 200 projects / 50 envs per project shown; excess reported |
| Evidence per finding | up to 3 series; window = episode ± 6 h at 300 s step, with baseline median and expected band |
| Trend data | daily aggregates plus per-episode summaries (entity, category, span, severity, peak observed/expected) for all 14 buckets; raw evidence series only for latest-day findings |
| Report size | 20 MB uncompressed max; if exceeded, drop evidence of lowest-severity findings first **and list each dropped item in `exclusions`** (never silently) |
| Related metrics | per finding: ≤ 40 candidates compared, ≤ 5 kept; ≤ 4,000 comparisons per run; one chart per (series, window), only for kept comparisons. Over the report budget they are dropped first (`related_dropped`, findings marked `dropped_budget`), before any finding evidence |
| AI input | top 20 findings by severity, ≤ 40,000 characters of evidence summaries; no raw series, no credentials, no URLs with secrets |
| AI call | timeout 60 s, 1 retry on transient errors |
| Channel test message, Telegram chat discovery | each driver call 20 s (the scheduled-delivery bound), then `502 delivery_failed` "Exceeded 20 s." |

Retention: saved reports are **not deleted automatically** in this release. `GET /api/config` exposes report count and database size. T009 added `python -m app.maintenance prune --older-than N` (a dry run unless `--yes`) and `backup <file>` (SQLite online backup); see [OPERATIONS.md](OPERATIONS.md).

All queries are read-only (`/api/v1/query`, `/query_range`, `/series`, `/labels`, `/label/<name>/values`, `/metadata`, `/status/buildinfo`). Every selector includes `project="<p>", env="<e>"`; the query builder rejects a selector without both (enforced by tests in T004).

## 7. AI explanations

Implemented in T006 (`backend/app/ai/`):
- `OpenAIExplanationProvider` calls `responses.parse` with a strict JSON Schema, `store=False`, at most 2,000 output tokens, a 60 s timeout, and 1 SDK retry. The SDK's own `httpx2` stack is used; it is the only module importing `openai`.
- `FakeExplanationProvider` is used for tests and demos.
- `Explainer.explain` (`app/ai/providers.py`) never raises. Every failure becomes `status=failed` with a reason: `timeout`, `rate_limited`, `authentication_failed`, `permission_denied`, `model_not_found`, `unavailable`, `refusal`, `incomplete: <reason>`, `invalid_output`, or `provider_error_<status>`. An overall 150 s guard applies.
- Label and title text is cleaned (control characters removed, URL credentials redacted, 200 characters per label). The instructions declare it untrusted data.

- `ExplanationProvider` interface in the domain; `OpenAIExplanationProvider` is the only file importing `openai`.
- Input: scope, windows, coverage summary, and finding digests (ID, entity, category, severity, confidence, observed/expected values, time span). Output model (Pydantic, strict): `summary`, `hypotheses[{text, finding_ids[], likelihood: plausible|possible|speculative}]`, `investigation_steps[{text, finding_ids[]}]`, `uncertainty`, `provider`, `model`.
- Validation: any hypothesis/step referencing an unknown finding ID is dropped and counted in `explanation.validation_notes`; if nothing valid remains, status `failed` with reason `invalid_output`. The UI always labels hypotheses as unverified hypotheses.
- With no findings, the provider is not called (`skipped_no_findings`); the report states that no anomalies were detected within coverage.

## 8. Code layout (for T002)

```
backend/app/{domain,metrics,analysis,ai,api,storage,settings.py,main.py}
backend/migrations/        (Alembic)
backend/tests/
frontend/src/{api,routes,components,charts,styles}
fixtures/                  (synthetic, sanitised telemetry and reports)
docs/contracts/            (generated JSON Schema)
```

## 9. Revisit triggers

- Applied from T003 (2026-09-30): 10 s scrape interval, 4-week retention, container/RPC metric names, classic histograms, range chunking. Revisit if another scope differs (runtime discovery must not assume paas/production capabilities).
- typescript-eslint supports TypeScript 7 → drop the TypeScript 6.0 exception.
- openapi-typescript declares TypeScript 6+ support → remove the npm `overrides` entry.
- Node 26 becomes LTS (scheduled October 2026) → consider moving from 24.
- Access beyond localhost requested → separate access-control decision before binding to `0.0.0.0` outside Docker.
