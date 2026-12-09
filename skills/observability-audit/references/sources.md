# Sources

Read this when you need to confirm where a claim in the observability-audit skill comes from,
or before quoting a source in a report.

Each entry lists the URL and what it supported. Pages were read on 2026-12-09 through a
summarising fetch, so quote exact wording only after opening the page yourself. The
short labels in the references (for example [S1]) point to these entries.

| Label | URL | Supported |
| --- | --- | --- |
| [S1] | https://sre.google/sre-book/service-level-objectives/ | SLI, SLO and error budget definitions; SLI types for request/response, storage and data processing; few SLIs; percentiles over averages; SLO states measurement and conditions |
| [S2] | https://sre.google/workbook/alerting-on-slos/ | Multiwindow multi-burn-rate table for a 99.9% SLO (14.4 over 1h/5m, 6 over 6h/30m, 1 over 3d/6h, with 2%, 5% and 10% of budget); short window stops the alert soon after errors end; advice against duration-based SLO alert criteria |
| [S3] | https://sre.google/sre-book/monitoring-distributed-systems/ | Symptoms versus causes for paging; every page should be actionable; pages should need human judgement; frequent non-actionable pages cause fatigue; four golden signals; latency split by success and failure |
| [S4] | https://grafana.com/blog/2018/08/02/the-red-method-how-to-instrument-your-services/ | RED method (rate, errors, duration) for microservices; credited to Tom Wilkie, 2015 |
| [S5] | https://www.brendangregg.com/usemethod.html | USE method: utilisation, saturation, errors per resource; examples of resources |
| [S6] | https://prometheus.io/docs/practices/naming/ | Single unit per metric; plural unit suffix; base units and ratios; avoid high-cardinality labels such as user IDs and email addresses. Prometheus is used as an example only |
| [S7] | https://www.w3.org/TR/trace-context/ | traceparent format and field sizes; version 00 and ff forbidden; all-zero trace-id and parent-id invalid; trace-flags sampled bit; ignore invalid traceparent; tracestate format and up to 32 entries |
| [S8] | https://opentelemetry.io/docs/concepts/signals/traces/ | Trace, span, trace ID, parent span and root span; context propagation as the core concept. Sampling is not explained on this page. OpenTelemetry is used as an example only |
| [S9] | https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html | Data not to log or to mask first; security events to log; when, where, who and what; interaction identifier; timestamps and clock sync; log injection; structured formats |

Sibling skill, linked and not copied: `cloud-posture-audit/scripts/burnrate.py`. Its
docstring cites the SRE Workbook chapter "Alerting on SLOs" and reproduces the table in [S2].

Not sourced, and marked in the references as UNVERIFIED or team practice: log level policy,
retention periods, cost figures, sampler types and configuration, and any numeric alert-noise threshold.
