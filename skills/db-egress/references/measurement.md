# Measuring egress without changing anything

Contents

1. Ground rules
2. Take the baseline
3. Take the second reading
4. Arithmetic
5. Compute, using the same method
6. Worked example (illustrative numbers)
7. Report format
8. Limits to state honestly

## 1. Ground rules

- Read only. Do not change database settings, plans, data, code, branches or alerts while measuring.
- Never enter credentials, passwords, tokens or codes. If the usage page, console or command line asks you to sign in, stop and report that a sign-in is needed. Ask the user to sign in themselves, or to paste the figures.
- Use the right project. Providers often have several projects or organisations (staging, production, other teams). Record which one each figure comes from and do not mix them.
- Use the user's own already-open session or their CLI that is already authenticated. Do not hunt for secrets in environment files to log in.
- Record units exactly as shown (GB or GiB, MB, CU-hours or hours). Do not convert silently.

If the user has not supplied a baseline, say so and take one now. A single reading cannot give a rate.

## 2. Take the baseline

Record, with the date, time and time zone of the reading:

- Cumulative transfer (egress) for the billing period to date, per project.
- Cumulative compute, if the provider reports it (for example compute-hours).
- The billing period start date and the included allowance for transfer, if shown.
- The change that is being measured, and when it was deployed.

Keep these in the task notes or the user's own tracking file, not in the repository's source code.

## 3. Take the second reading

Wait long enough to see a difference above rounding. Consoles often round to 0.01 GB or 0.1 GB, and may refresh with a lag, so a window of less than a couple of hours is rarely useful and a full day is better. Record the same fields with a new timestamp.

## 4. Arithmetic

```
hours_elapsed = second_timestamp - baseline_timestamp          (in hours)
daily_rate    = (new_total - baseline_total) / hours_elapsed * 24
month_avg     = baseline_total / days_elapsed_in_period_at_baseline
```

Compare `daily_rate` with `month_avg`. A new rate well below the average suggests the change helped. A similar rate suggests it did not, or that the cause is elsewhere.

Projection of when the included allowance is used up, at the new rate:

```
remaining      = allowance - new_total
days_to_limit  = remaining / daily_rate
limit_date     = second_timestamp + days_to_limit
```

- If `limit_date` is after the end of the billing period, say that the allowance will not be reached this period at the new rate. Do not print a date past the period end as if it were a prediction.
- If `new_total` is already above the allowance, say so and quote the current overage instead of a date. Multiply the overage by the provider's per-GB price only if the price was read from the provider, and label it an estimate.
- If `daily_rate` is zero or negative (rounding, a period rollover, a reset counter), say the window is too small or the counter reset, and do not divide.

Also compute the old rate for contrast: `baseline_total / days_elapsed` is the month-to-date average, which is what the console implies you were paying before the change.

## 5. Compute, using the same method

If the provider reports compute as a cumulative quantity (for example compute-hours), repeat the same formulas:

```
compute_daily_rate = (new_compute - baseline_compute) / hours_elapsed * 24
```

Report it beside the transfer rate. Compute and transfer are independent: a change can cut one and not the other. If compute dropped and transfer did not, the change did not address egress.

Do the same for every project you were asked to measure (for example both a staging project and a production project), one at a time, each against its own baseline.

## 6. Worked example (illustrative numbers only)

These numbers are made up to show the arithmetic. They are not real measurements.

- Baseline: day 10.0 of a 30-day period, cumulative transfer 120 GB. Month average: 120 / 10 = 12 GB/day.
- Second reading 24 hours later: 126 GB. Rate: (126 - 120) / 24 * 24 = 6 GB/day. That is half the month average.
- Allowance 500 GB. Remaining: 500 - 126 = 374 GB. Days to limit: 374 / 6 = about 62 days. Only 19 days of the period remain, so the allowance will not be reached this period at this rate.

A contrasting example. A second reading 6 hours after the baseline shows 132 GB:

- Rate: (132 - 120) / 6 * 24 = 48 GB/day.
- Remaining: 368 GB. Days to limit: 368 / 48 = about 7.7 days, so it would be exhausted about 8 days after the second reading, well within the period. Say so, and say a 6-hour window is short.

## 7. Report format

Keep it short. Include, for each project:

- The new figures with the time of each reading, and the baseline figures.
- The daily rate versus the month-to-date average.
- The projected date the allowance is reached, or a statement that it will not be reached this period.
- The compute rate change.
- One sentence on whether the change appears to have helped.
- The limits in the next section.

## 8. Limits to state honestly

- One day is a short window. Traffic varies by weekday, by job schedule and by who is working, so one day can mislead in either direction.
- Consoles usually show only month-to-date totals, not per-hour history, so the rate is an average over the window and cannot show a spike inside it. A provider metrics API or an hourly graph, if available, is better.
- Rounding and display lag affect small differences. A change below the rounding step is not a measurement.
- A projection assumes the rate stays constant. It will not.
- A billing-period rollover or counter reset between readings breaks the arithmetic.
- This measures symptoms. The cause comes from the statement-level evidence in `incident-playbook.md`.
