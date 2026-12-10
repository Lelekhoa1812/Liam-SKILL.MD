# Review of the product search scorecard

## Short answer

I cannot confirm the SaaS option, and I would not send this scorecard to the CTO or sign up for the trial today. The scorecard has a method problem, two of the key facts are unverified and one is probably a deal-breaker until the vendor proves otherwise. The likely outcome is a short, structured evaluation with clear pass/fail gates, not a recommendation yet.

## What is wrong with the scorecard

1. **Postgres full-text was scored as zero, not evaluated.** A zero on every criterion means "not considered", so the 0.00 total is meaningless. Any comparison that includes an option nobody assessed will look biased, and the CTO will likely ask about it first. The current database is also the option with the lowest operational cost for a four-person team that already runs it.

2. **The scores have no evidence behind them.** Relevance, speed and ops effort were given 4 or 5 without any test on the team's own data. Relevance in particular depends on the listings, the query mix and tuning effort, and none of that was measured.

3. **Data residency is treated as a weighted criterion when it should be a gate.** Customer data must stay in the EU. An option that fails this cannot win on relevance or price, so it should be a pass/fail check applied before scoring. As drafted, a strong SaaS score could outweigh a residency failure.

4. **The arithmetic is internally consistent but the inputs are not.** I checked the weighted totals: 4.80 and 3.40 follow correctly from the scores and weights. The problem is what goes into them, not the sums.

5. **Price rests on stale and possibly wrong data.** A comparison post from early 2024 is not a current price. Free tiers for search services usually cap record counts, query volume or both, and 2 million listings with production traffic is unlikely to fit one. "I remember the free tier covers us" is not a basis for a decision.

## What the notes tell us about each option

**Hosted search SaaS.** The US data centre mention is a serious issue. Product listings may not be personal data, but search logs, query history, user identifiers and any seller or customer details that get indexed usually are. Moving that to a US region would need a lawful transfer mechanism and a data processing agreement, and the CTO would need to sign off on it. The first question to the vendor is whether an EU region is available for the plan the team would use. Get the answer in writing, along with the list of sub-processors. Until then, treat this option as not eligible.

**Self-hosted search engine.** The licence is unknown, and that matters more than it sounds. Several search and data engines changed their licence terms in recent years, and some of the changes restrict offering the software as a service or require particular terms for commercial use. The team should check the current licence file for the exact version it would deploy, and get a legal read on whether its intended use is allowed. For internal use within a product, the answer is often yes, but I cannot confirm that for this engine from memory, and my knowledge may be out of date for 2026.

**Postgres full-text search.** This is a serious candidate that was left out. At about 2 million rows, Postgres handles keyword search well with a GIN index on a `tsvector` column, and `pg_trgm` adds typo tolerance and fuzzy matching. It stays inside the current EU region and the current database, adds no new vendor, and has the lowest ops cost. Its weaknesses are relevance tuning beyond basic ranking, faceting at scale, synonym handling and advanced typo recovery. These are real gaps, but they are testable, and they are not zero.

## Recommendation

Do not pick a vendor yet. Recommend a time-boxed bake-off of two options, with residency as a gate:

1. **Gate 1, residency.** Any option must be hosted in the EU for all customer-linked data, backed by a written confirmation from the vendor or a self-hosted deployment in the existing region. Options that fail are dropped.
2. **Gate 2, licence.** The self-hosted engine's licence must be confirmed as compatible with the intended use by someone who can sign off on it.
3. **Benchmark, Postgres full-text versus the best remaining option.** Load a representative sample of the 2 million listings, run a set of about 50 real search queries with expected results judged by the product team, and measure relevance (for example, precision at 10), p95 latency, index build time and the operational steps needed to run it. Use only non-customer data.
4. **Price on current published rates.** Model the cost at 2 million records and the team's expected query volume, using the vendor's current pricing page and written quotes, not the 2024 blog.
5. **Score after the evidence is in.** Use the same criteria and weights, but score each option from the benchmark and the quotes, and show the rationale beside each score. Test how sensitive the ranking is to the weights. If Postgres is within reach on relevance, its ops and cost advantages may make it the winner.

## What happens next

- **Today:** Do not sign up for a SaaS trial with customer data. A trial with public or synthetic listing data is fine if the vendor offers an EU region, but it should not be used to make the decision.
- **Tomorrow, to the CTO:** Send a short note, not the scorecard. It should say the team has a candidate list of three options, that data residency will be a pass/fail gate, that Postgres full-text will be evaluated rather than dismissed, and that a one to two week bake-off is needed before a recommendation. Ask for approval of that bake-off and for a named person to confirm the licence and data-residency questions.
- **Week one:** Vendor questions (EU region, sub-processors, pricing at scale), licence check, Postgres prototype on the sample dataset.
- **Week two:** Relevance and latency results, price model, scored comparison, and a short decision record that the CTO can approve.

I would not present the current scorecard as a recommendation, because the CTO would reasonably reject it for the reasons above. The bake-off gives a decision that can be defended in the room.

## Caveats

I have not checked current vendor prices, regions or licence terms, and my knowledge may be out of date for the time of this review. Those facts must be verified against the vendors' current documentation before any decision.
