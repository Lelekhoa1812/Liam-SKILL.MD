# Review of the product search scorecard

## Short answer

Do not confirm the hosted SaaS option, do not write the recommendation for it, and do not sign up for the trial today. The scorecard does not yet support any recommendation. Its numbers are not backed by evidence, the strongest candidate (the current Postgres database) was never really scored, and the one hard constraint in the brief (customer data stays in the EU) is unresolved for the SaaS option. Send the CTO a short status note instead, with a date for a proper comparison.

## What is wrong with the scorecard

**1. Totals are arithmetically right but mean nothing yet.** The weights sum to 100 and the totals check out (hosted 4.80, self-hosted 3.40). But every score is a bare number with no evidence, no source and no date. The matrix cannot be checked, and a reviewer would have to take each 5 on trust.

**2. The Postgres column is a straw man.** Zeros across all four criteria are not a judgement. The current database is the baseline, and the team already runs it, so it should be scored on its real strengths: no new service, no new contract, no migration, and the team already knows it. Its ops effort should be high, not zero. Relevance and speed for product search on about 2 million listings are genuinely unknown and need a measured test, not a 0. As it stands, the comparison is between two candidates and a placeholder.

**3. The brief has no must-haves.** Data residency is a real pass or fail constraint, and it is the only one stated. It belongs in the matrix as a must-have that vetoes an option, not as a 20-point weight. Other likely must-haves to confirm with the user: the licence policy for server use, and a budget ceiling.

**4. The SaaS option is probably vetoed, not winning.** The sales deck mentions US data centres. That is a marketing source, so it is a lead, not evidence. Residency has to be verified from the vendor's regions page for the exact service and region the team would use, plus the data processing terms. Until then the SaaS option is "unknown" on a must-have, and a must-have that is unknown cannot win (the matrix tool would flag this as an error for the winner). A 4.80 score does not buy back a failed or unverified gate.

**5. Price is from memory and a 2024 blog.** Prices change often. The free tier claim is unverified. A free tier is also rarely the bill for a 2-million-record production index with real traffic, so the number that matters is the tier the team would actually need, read from the vendor's pricing page and calculator on the day it is read, and counted over a stated horizon (three years is common). Include egress, support plans and growth.

**6. Missing criteria.** There is no exit cost, no lock-in criterion, no team skills, no operating effort broken down by who runs it, and no licence or vendor viability check. For a search index that the product depends on, reversibility should be scored, not assumed.

**7. Self-hosted licence is unknown.** The engine changed its licence last year. This is a must-have licence check. Read the licence file at the exact release tag the team would adopt, record its SPDX identifier, compare it with the company's licence policy, and check any dependencies. If there is no policy, the user decides, not the scorecard. Also check whether the licence change is a viability risk.

**8. Is a change needed at all?** The team runs a Node API on Postgres and has not shown that the current database fails the search need. Keeping the established stack is the default. A change has to beat the baseline by more than the migration, running both during the move, and the operating risk. The trigger for reopening this would be evidence: for example, measured search latency or relevance that Postgres cannot reach on realistic data. A new product or a vendor pitch is not a reason on its own.

## What I would change

1. Write the must-haves first: EU residency for customer data (confirmed from primary sources), licence policy, and any budget ceiling. Confirm them with the user.
2. Re-state the weighted criteria as needs, not products (for example "search returns relevant results for a test query set", "p95 query latency under a stated figure on 2 million listings", "operating effort for a four-person team", "three-year total cost", "cost and effort to leave"). Define what 0 and 5 mean for each.
3. Keep Postgres full-text as the baseline and score it on evidence.
4. Limit the field to two to four options: the baseline, the self-hosted engine (only if its licence passes), and the hosted SaaS (only if its residency is verified).
5. Run a time-boxed spike on the riskiest unknown, which is almost certainly whether Postgres full-text meets the relevance and latency needs on a copy of the listing data (about 2 million rows, staging-sized, with a fixed set of test queries). Set the pass and fail thresholds before running it. Use a scratch environment, not production. A trial of the SaaS or self-hosted option needs the user's explicit yes first, and must not use real customer data.
6. Re-date every price, limit and region fact from the primary source, and record the source and date for each score.
7. Run the matrix through `option_matrix.py` and read the sensitivity output, including whether the winner holds when weights move.

## Recommendation for now

No option is recommended yet. The working position is: keep the current stack unless the spike shows it cannot meet the measured need. Reversibility is probably "costly to reverse" for a search index, which means the full method applies, but not the "practically irreversible" treatment that a primary datastore would need. Exit plan and review trigger will be set once the winner is known. A possible trigger would be measured p95 search latency or relevance falling below the agreed threshold on production-scale data.

## What happens next

- Today: do not sign up for the SaaS trial and do not send the scorecard as a recommendation. Tell the teammate why in one line: the residency claim is unverified, the baseline was not scored, and the price is out of date.
- Tomorrow: send the CTO a short status note saying the search decision is in progress, what is being tested, and when a recommendation will come. Include the residency question as an open item.
- Then: write the must-haves with the user, run the Postgres spike, verify residency and licence from primary sources, rebuild the matrix, and bring the result back for a decision.
- Once the user decides, hand the decision, options, evidence and consequences to the `decision-records` skill to write the record.

## Unknowns

- Whether Postgres full-text meets the relevance and latency needs on 2 million listings (to be measured).
- Whether the SaaS vendor offers an EU region for the service, and whether its processing terms keep customer data there (to be read from the vendor's regions page and terms).
- The licence of the self-hosted engine at the release the team would adopt, and whether it passes the licence policy (to be read from the licence file at that tag).
- Current SaaS pricing at the tier needed, and the free-tier claim (to be read from the pricing page, dated).
- Team skills and hiring for each option (to be asked of the team).
