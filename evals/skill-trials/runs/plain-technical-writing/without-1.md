Here is the rewritten message, ready to paste (39 words):

> Quick update: backfill processed 2.34M invoices in 47 min, well ahead of the 3-hour estimate! Heads-up: migration 0057 can't be rolled back in prod, so let's finish scripts/snapshot_billing.sh before the prod deploy. AUD/NZD rounding is still untested (BILL-882). Thanks!

What I kept and what I dropped:

- Kept the two things people must act on: the migration is irreversible in prod, and the snapshot job has to finish before the prod deploy.
- Kept the open risk (AUD/NZD rounding) with its ticket, so nobody assumes multi-currency is verified.
- Dropped the run log link, the "super excited" and "make everyone's lives easier" lines, and the invitation for questions. If people need the log, add the link as a reply in the thread, which keeps the main post under 40 words.
- Kept the good news, but trimmed it to the numbers that matter.
