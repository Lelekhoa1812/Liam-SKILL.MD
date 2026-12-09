# Metrics, label cardinality, tracing and dashboards

Read this when you review metric names, labels, RED or USE coverage, trace propagation,
sampling or dashboards.

## Contents
1. Which method for which resource
2. RED for request-driven services
3. USE for resources
4. Metric names and units
5. Label cardinality
6. Trace context propagation (W3C traceparent)
7. Trace structure and sampling
8. Dashboards for a user journey

## 1. Which method for which resource

Use RED for request-driven services and USE for resources such as CPUs, memory, network
interfaces, storage devices and interconnects. The two methods are complementary: RED
tells you what users feel, USE tells you which resource is short. [S4][S5]

## 2. RED for request-driven services

RED has three metrics per service: Rate (requests per second), Errors (how many of those
fail) and Duration (how long they take). The method was described by Tom Wilkie in 2015
for microservices, and it is a good proxy for user experience. [S4]

The SRE book's four golden signals are latency, traffic, errors and saturation. For
latency, track successful and failed requests separately, so a fast error does not hide
a slow success. [S3]

Check: does each request-driven service emit a rate, an error count and a duration
histogram or equivalent? Name the metric that backs each journey's SLI, and check that
the SLI uses the same successful-request definition as the SLO.

## 3. USE for resources

For every resource, check utilisation (how busy it is), saturation (work queued that it
cannot yet service; any non-zero level can signal a problem) and errors. Apply it per
resource, not per service. [S5]

Use USE to explain a RED symptom. A latency rise with a saturated connection pool points
at the pool. A latency rise with healthy resources points back at the code path.

## 4. Metric names and units

Prometheus practice, used here as an example of a metrics convention: [S6]
- A metric name refers to a single unit. Do not mix seconds and milliseconds.
- Name the unit as a plural suffix, for example `http_request_duration_seconds`.
- Use base units: seconds for time, bytes for size, and ratios from 0 to 1 rather than percentages.

Prometheus does not hard-code units, so the convention matters for compatibility. [S6]

Check: any metric in milliseconds, percentages or unitless names that a dashboard
divides by another metric is a likely unit error. Confirm with a query, if read access
exists; otherwise mark as read only.

## 5. Label cardinality

Do not use labels to store high-cardinality dimensions, meaning many different values.
The Prometheus guidance names user IDs and email addresses as examples of unbounded
values to avoid. [S6]

Request IDs and trace IDs fall under the same concern. That is an inference from the
principle; the source does not name them. [S6]

Check: label names such as `user_id`, `email`, `request_id`, `session`, `path` with raw
URLs, or any label built from an unbounded input. Fix: move per-user detail into logs or
traces, and keep labels to bounded sets such as route template, status class and region.

## 6. Trace context propagation (W3C traceparent)

The W3C Trace Context specification defines the `traceparent` header: [S7]

    traceparent: version-trace-id-parent-id-trace-flags
    example:     00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

- `version`: 2 hex characters. This version of the spec uses `00`; `ff` is forbidden.
- `trace-id`: 32 hex characters. All zeros is invalid.
- `parent-id`: 16 hex characters. All zeros is invalid.
- `trace-flags`: 2 hex characters. Only the rightmost bit is defined: the sampled flag.
  Other bits are reserved and must be zero.
- If a trace-id or parent-id is invalid, the receiver must ignore the `traceparent`.
- `tracestate` carries vendor-specific trace state as up to 32 comma-separated key=value
  entries. The most recently updated entry goes on the left. [S7]

Check each service boundary: HTTP client and server, message producers and consumers,
background jobs, and any gateway that rewrites headers. A hop that drops or regenerates
the trace ID splits one user request into unrelated traces. Confirm in code where the
header is written and where it is read. Queue hops are a common gap when the producer does
not copy the header into message headers; check the producer, not only the HTTP layer.

## 7. Trace structure and sampling

OpenTelemetry is one example of a tracing SDK. Its trace concepts, used here as an example: [S8]
- A trace is the path of one request, made of spans that share a trace ID.
- A span is a unit of work with a name, start and end times, attributes, events and status.
- A span can reference a parent span. A span with no parent is the root.
- Context propagation is the core concept that lets spans from different services join one trace. [S8]

Sampling: the fetched OpenTelemetry page does not explain sampling. The W3C sampled flag
records the caller's decision and passes it downstream. [S7][S8] Which sampler to use, and
how it is configured, is UNVERIFIED here: check with the SDK documentation before
recommending a value. Check that sampling is a deliberate, documented choice, that the
sampled flag is respected by downstream services, and that errors are not sampled away
without a stated reason.

## 8. Dashboards for a user journey

Build one dashboard per journey, not one per host. It should show, in this order:
the SLI against its SLO, the burn rate for the page and ticket windows, the RED signals
for each service the journey touches, and USE for the resources that back them. Link each
panel to its runbook. [S1][S3][S4]

Check: a dashboard that shows only CPU and memory cannot say whether users are affected.
A dashboard with no link to a runbook or owner gives responders nothing to act on.
