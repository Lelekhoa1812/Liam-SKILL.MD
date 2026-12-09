# Logs: structure, correlation, secrets, levels, retention and the log_scan rules

Read this when you review logging code or config, interpret a log_scan.py finding, or
review log retention and cost.

## Contents
1. Structured entries with correlation
2. What must not be logged
3. Security events to log
4. Timestamps
5. Log injection
6. Levels
7. Retention and cost
8. The log_scan.py rules
9. What log_scan.py cannot see

## 1. Structured entries with correlation

Each log entry should record when, where, who and what. Severity, event type and
confidence should follow one documented classification. Use a structured format such as
JSON where possible. [S9]

Give every entry an identifier that links all events from one user interaction, such as a
request or form submission, so they can be correlated without reconstruction. The OWASP
sheet calls this an interaction identifier. In a traced system, the trace ID serves this
purpose. [S9][S7]

Check: do entries carry a trace or request ID? Do they use key-value fields rather than
concatenated sentences? A log line that says "order failed for user alice" cannot be
joined to anything; `{"event":"order_failed","trace_id":"...","reason":"card_declined"}` can.

## 2. What must not be logged

The OWASP sheet lists data that must not be logged, or must be removed, masked, hashed or
encrypted first: [S9]
- session IDs (or a hashed value, if tracking needs it);
- access tokens and authentication passwords;
- sensitive personal data, including health data and government identifiers;
- URL userinfo and sensitive query parameter values;
- sensitive form fields;
- database connection strings;
- encryption keys and other primary secrets;
- bank account and payment card data;
- commercially sensitive information;
- data a user opted out of sharing.

Some items need handling rather than exclusion: file paths, internal network names and
addresses, and non-sensitive personal data such as names and email addresses. [S9]

Never print the value when reporting a leak. Report the file, the line and the rule. A
reviewer who needs the value reads it from the source, not from the audit output.

## 3. Security events to log

The sheet recommends logging: input and output validation failures; authentication and
authorisation failures; session failures; application errors; start-up and shutdown;
changes to privileged functions; access to sensitive data; imports and exports; file
uploads; and suspicious business-logic activity. [S9]

Check: for each of these in the service, is there an entry, and does it avoid the
forbidden data above?

## 4. Timestamps

Record the log time in international format and the event time as well, because they can
differ. Synchronise clocks across servers. Where that is impossible, such as on a customer
device, record the measured offset or a confidence level. [S9]

## 5. Log injection

Sanitise event data before writing it, to prevent log injection, for example a newline
in user input that forges a second log line. Structured formats reduce the risk. [S9]

## 6. Levels

The sources do not set a level policy. Check the team's own standard. A reviewable
baseline: errors are actionable, warnings need attention, info records significant state
changes, debug is off by default in production. Mark any level policy as team practice,
not a sourced rule, in the report.

## 7. Retention and cost

The fetched sources do not give retention periods or cost figures. Read the retention
setting of each log sink and record it as read or verified. Check that high-volume debug
logs are not kept at production volume by default, and that the retention matches the
needs stated in the SLO and in any audit requirement. Any specific number is UNVERIFIED:
check the platform's documentation and the organisation's retention policy before use.

## 8. The log_scan.py rules

Run the scan with the path to the repository or service folder:

    python3 <skill-folder>/scripts/log_scan.py <path> --json --exclude 'fixtures/*'

The exit codes are 0 for no findings, 1 for findings and 2 for a usage error.

| Rule | Means | Typical false positive |
| --- | --- | --- |
| `SENSITIVE_IN_LOG` | a logging or print call names a secret or personal-data identifier (password, token, cookie, email, phone, dob and similar) in its arguments | a variable named `tokenizer` or `emailSubject` that holds no secret; a parameter that is hashed before logging |
| `UNSTRUCTURED_PRINT` | ad-hoc output (print, console.log, System.out, fmt.Print, puts, Console.Write) in non-test source | a CLI tool whose job is to print results |
| `WHOLE_OBJECT` | a logging call passes a request or response object, or its headers, body or cookies | a log of a deliberately chosen field that happens to share the object's name |

Languages and call patterns are listed in the script's docstring and the `LOG_CALLS` and
`ADHOC_OUTPUT` tables. Supported extensions: .py .js .ts .go .java .rb .cs. Skipped
directories: node_modules, vendor, .git, dist, build. Test files are skipped only for
`UNSTRUCTURED_PRINT`: directories named test, tests or __tests__, and files matching
`*_test.*`, `*.test.*`, `*.spec.*` or `test_*`.

Every finding is a lead. Trace it to the code path, decide whether real data reaches the
log, and then report it. A snippet shows the line with secret-looking literals masked and is
cut at 160 characters.

## 9. What log_scan.py cannot see

- It reads one line per call. A call that spans lines is checked on its first line only.
- It cannot see log sinks, retention, access controls on the log store, or what a logging
  library does with a field at runtime. Read those configurations by hand.
- It does not see a logger configured to redact fields. A redactor can make a lead safe;
  confirm it in the logging library's configuration.
- It does not match languages beyond the seven extensions, or logging frameworks whose
  call names are not in the tables. Add a pattern to the script, with a test, before relying on it.
