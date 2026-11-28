---
name: jeff-release-observability-skill
description: Use when Jeff asks to add observability, health checks, structured logs, metrics, tracing, dashboards, alerts, post-release smoke tests, release evidence, or rollback verification for an application or infrastructure deployment.
---

# Jeff Release and Observability Skill

Add observable release behavior and verify application health before and after deployment.

## Scope

- health and readiness endpoints
- startup and shutdown logs
- structured application logs
- request/correlation IDs
- metrics
- distributed tracing
- dashboards
- alerts
- smoke tests
- release evidence
- rollback criteria

Use only explicitly selected stacks. Examples include OpenTelemetry, Prometheus, Grafana, Loki, CloudWatch, or application-platform native monitoring.

## Workflow

1. Identify service boundaries and critical transactions.
2. Define health and readiness semantics.
3. Define SLI and alert candidates:
   - availability
   - latency
   - error rate
   - saturation
4. Implement or configure telemetry.
5. Define dashboard panels.
6. Define alert thresholds and routes.
7. Define smoke tests.
8. Define rollback triggers.
9. Verify locally or in the target environment.

## Baseline

For the Todo API:

- `/health` or `/healthz`
- process start and shutdown logs
- JSON or structured request logs
- correlation/request ID
- HTTP request count
- HTTP error count
- latency
- CRUD operation failures

Do not expose internal secrets or PII in logs.

## Smoke tests

- health returns success
- create Todo
- list Todos
- get Todo
- update Todo
- delete Todo
- missing Todo returns 404
- invalid Todo returns 422

## Release report

```markdown
# Release and Observability Report

## Target
## Telemetry Added
## Dashboards
## Alerts
## Smoke Tests
## Health
## Metrics
## Logs
## Tracing
## Rollback Triggers
## Evidence
## Residual Risks
```

## Guardrails

- do not infer production values or thresholds without evidence
- do not create public dashboards or alert routes without approval
- do not deploy monitoring resources unless approved
- do not claim rollout healthy without smoke and health evidence
- redact credentials, PII, and sensitive payload fields
