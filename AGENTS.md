# Agent harness — Mainstage Live Sync

## Context

This repository implements the Mainstage Live Sync challenge scenario. It is a Flask
HTTP API, uses a deterministic local music-catalog fixture, exports OpenTelemetry
traces/metrics/logs to `grafana/otel-lgtm`, and provisions a Grafana RED dashboard
and latency SLO alert. The Grafana MCP server is exposed only on localhost and
uses a Viewer service account with write tools disabled.

## Conventions

- Keep changes limited to the selected music/festival scenario.
- Use typed, bounded-cardinality telemetry attributes; never put artist, title,
  user input, or secrets in metric labels.
- Keep error responses JSON and distinguish invalid input (4xx) from an unavailable
  upstream (503).
- Preserve trace and span identifiers in structured logs. Do not log credentials.
- Add focused tests for behavior changes. Keep generated credentials and `.env`
  out of version control.
- Do not claim load-test, MCP, or SLO results without running the corresponding
  query against the local stack and recording the evidence.

## Commands

- Unit tests: `python -m pytest -q`
- Dashboard JSON syntax: `python -m json.tool grafana/dashboards/mainstage-red.json`
- Start the full stack: `docker compose up --build`
- Stop the stack: `docker compose down`
- Start a fresh Grafana data volume: `docker compose down -v` (destructive to local
  Grafana state; ask before using).

## Agent limits

- Never read, print, commit, or transmit `.env` values or generated service-account
  tokens. Use `.env.example` for configuration shape only.
- Do not make external network calls from the API implementation. The catalog is
  an explicitly simulated local dependency.
- Do not broaden load tests beyond the local Compose network or remove the
  localhost-only MCP port binding.
- Do not grant the MCP service-account permissions beyond Viewer or re-enable
  MCP write tools without explicit user approval.
- Do not fabricate personal observability experience, model identifiers, MCP
  tool-call results, or performance measurements.
