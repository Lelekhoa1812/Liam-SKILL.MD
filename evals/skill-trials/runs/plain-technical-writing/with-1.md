# Billing migration update: rewrite for the team channel

The 40-word limit cannot hold every fact in the original without dropping something the team must act on: the rollback warning, the snapshot gate before the prod deploy, and the untested currency path. So the full update below is about 65 words, and I have kept every item.

## Option 1: one post (about 65 words, ready to paste)

```text
Great progress on the billing migration! Last night's backfill processed 2,340,118 invoices in about 47 minutes (the old estimate was around 3 hours).

Before anyone triggers the prod deploy, make sure scripts/snapshot_billing.sh has finished. Migration 0057 drops legacy_amount and cannot be rolled back once it runs in prod.

Multi-currency is not tested yet. AUD and NZD invoices may be off by a rounding cent (BILL-882).

Full run log: https://ci.example/runs/77812
```

## Option 2: under 40 words in the channel, with the rest in a thread

If the channel must stay under 40 words, post the first message and put the rest in a reply directly under it. Nothing is dropped; the warnings just sit one click away.

Channel post (27 words):

```text
Great progress on the billing migration! The backfill processed 2,340,118 invoices in about 47 minutes, faster than the 3-hour estimate. Two things to check in the thread.
```

Thread reply:

```text
Before anyone triggers the prod deploy, make sure scripts/snapshot_billing.sh has finished. Migration 0057 drops legacy_amount and cannot be rolled back once it runs in prod.

Multi-currency is not tested yet. AUD and NZD invoices may be off by a rounding cent (BILL-882).

Full run log: https://ci.example/runs/77812
```

Option 2 is the better fit if the channel really does dislike long posts, because the rollback and snapshot warnings are the items people most need to see.

## What was kept

- 2,340,118 invoices, 47 minutes, and the old estimate of around 3 hours.
- Migration 0057, the dropped `legacy_amount` column, and the no-rollback warning.
- `scripts/snapshot_billing.sh` must finish before the prod deploy.
- Multi-currency not tested; AUD and NZD may be off by a rounding cent; BILL-882.
- The run log link.

## What was cut

- "Hey everyone!!", "I just wanted to give you all a super quick heads-up", "Anyway", and the closing "super excited" and "Let me know if you have any questions or concerns!!" lines, which are filler.
- "Really, really", "honestly", "massive", and "a lot of folks", which are intensifiers and vague words. The numbers already carry the good news.
- "Basically" and "one thing that's important to note is that", which are filler.

The upbeat opening line stays, as the teammate asked for an upbeat tone.
