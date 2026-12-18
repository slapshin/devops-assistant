# Project analysis

The app analyses a project's telemetry and presents findings from its configured sources.

## Language

**Project**:
A named analysis target, described by its label matchers, with up to one source of each kind. The label matchers belong to the project, not to any one source: any source may use them to select its telemetry.
_Avoid_: Workspace, environment

**Source**:
A project's connection to one telemetry provider, including its selection filters and optional credential reference. A source contributes data only while it is configured for the project.
_Avoid_: Integration, connector

**Label matcher**:
A condition on one label (equal, not equal, matches or does not match a pattern) that telemetry must satisfy to be selected. The same term is used wherever labels are matched; what the labels belong to qualifies it: a project's label matchers, a Grafana source's rule label matchers and instance label matchers.
_Avoid_: Label filter, selector

**Scope**:
The filters of one source that select the telemetry it contributes to an analysis. Every source has its own scope; a project has one scope per source, not one of its own. The project's label matchers are part of a source's scope only when that source uses them (the Prometheus source and its custom rules do).
_Avoid_: Query context, project scope

**Custom rule**:
A user-defined PromQL query and analysis policy attached to a project's Prometheus source.
_Avoid_: Alert rule (reserved for rules managed by Grafana)

**Connection test**:
A check of whether a source can be reached and its selected telemetry read. Its result is stale when the current connection settings or applicable scope differ from those tested; changing custom rules alone does not make it stale.
_Avoid_: Analysis, health report
