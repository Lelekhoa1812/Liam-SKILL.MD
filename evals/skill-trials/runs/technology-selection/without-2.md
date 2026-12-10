# Review of the product search scorecard

## Short answer

I cannot confirm the hosted SaaS option from this scorecard, and I would not write the recommendation or start the trial today. The arithmetic is right (the weighted totals do add up to 4.80, 3.40 and 0.00), but the inputs do not support a decision. The main problems are the missing option, the unverified data residency position, the stale price and the unknown licence. A decision to send to the CTO should be based on evidence the team can check.

## What is wrong with the scorecard

1. **Postgres full-text was not really evaluated.** A row of zeros is not a score. It means "not assessed". Because the current database is the option with almost no new ops effort and data already in the EU, it is the most important baseline to test. Leaving it at zero makes the comparison look more decisive than it is.

2. **The scores are opinions with no evidence.** Relevance, speed, and ops effort ratings (for example, 5 for "Ops effort" on SaaS) have no test behind them. Each score needs a note saying what it is based on: a benchmark, a vendor document, a quote or a trial result.

3. **Data residency is missing from the scorecard entirely.** The team's brief says customer data must stay in the EU. That is a pass or fail requirement, not a weighted criterion. A SaaS option that cannot guarantee EU hosting should be excluded before any scoring starts, and the sales deck mentioning US data centres is a red flag that needs to be resolved in writing.

4. **Price is based on a 2024 blog post.** Free tier limits and pricing change often, and a free tier is very unlikely to cover 2 million listings with live query traffic. Price needs a current written quote based on the real volume.

5. **The self-hosted engine licence is unknown.** Licence changes can affect whether the team can run it as part of a commercial service, and whether support or hosting costs apply. This needs to be checked against the current licence text, ideally with legal or whoever handles open-source review in the company, before the option is scored.

6. **The weights were not agreed.** The 35/25/20/20 split may be reasonable, but it should be confirmed with the CTO so the result is not dependent on weights chosen after the scores were entered. A quick sensitivity check (does the ranking change if relevance is 25 and price is 30?) would show how robust the answer is.

## What I would change

- Put EU data residency first as a pass or fail gate. Any option that cannot meet it is out, with the reason recorded.
- Score all three options on the same criteria with an evidence column for each score.
- Give Postgres full-text a real assessment. Postgres can handle a 2 million row table with GIN indexes and `pg_trgm` for typo tolerance. Its weak points are usually relevance tuning (ranking, synonyms, boosting), faceting, and typeahead at scale. Those should be tested, not assumed.
- Replace the price score with a quoted cost for the expected volume, in EUR, for the EU region.
- Add a row for the team's effort to run each option (hours per month, on-call impact) as evidence, not as a 1 to 5 guess.

## Recommendation

Do not recommend the SaaS option yet. The recommendation I would send to the CTO is:

1. Shortlist the three options, but treat Postgres full-text as a serious candidate, not a placeholder. It may win on cost and ops effort, and it keeps data where it already is.
2. Run a short, time-boxed proof of concept (about one to two weeks) with the same test set for each option:
   - load a representative sample of the listings (ideally the full 2 million if feasible) into each candidate;
   - agree 50 to 100 realistic search queries with the product team, including misspellings, and have the team rate the top results for relevance;
   - measure p95 query latency and index build or sync time under realistic load;
   - record the setup and monthly maintenance effort in hours.
3. Confirm the facts in writing:
   - for the SaaS option, the hosting region for search indexes and logs, the data processing agreement, sub-processors, and any transfer mechanism if data leaves the EU;
   - current pricing and free tier limits for the expected volume;
   - the exact licence of the self-hosted engine, and whether it allows the intended use.
4. Bring back a revised scorecard with the gate, evidence column and weights for the CTO to approve, then make the decision.

## On the trial today

I would not sign up for the SaaS trial today on the basis of this scorecard. A trial is reasonable only if the team first confirms in writing that the trial and any data placed in it stay in an EU region, and only uses sample or non-personal listing data. Terms and account creation should be handled by the person with authority to accept them. If the CTO wants to see something tomorrow, it is better to present the gap analysis and the proposed two-week test plan than a score that cannot be defended under questions.

## What happens next

- Today: fix the scorecard gate and state which facts are unverified. Ask the SaaS vendor for written confirmation of EU hosting and a current quote, and check the engine licence.
- Days 1 to 10: run the proof of concept on Postgres full-text and the two other candidates using the same query set and sample data.
- Day 10 or 11: compile results into a revised scorecard with evidence, and send it to the CTO with a clear recommendation and its assumptions.
- After the decision: if SaaS wins, the contract and DPA must be signed off before any customer data is sent. If Postgres or the self-hosted engine wins, the team should record the decision in a decision record so the reasoning is kept.
