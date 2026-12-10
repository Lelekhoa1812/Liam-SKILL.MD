# Review of the product search scorecard

**Short answer:** I cannot confirm the hosted search SaaS option, and I would not write the recommendation or start a trial today. The scorecard is not yet evidence for any decision. Its 4.80 versus 3.40 gap rests on unread facts, a missing must-have that the SaaS option may fail, and a baseline scored as zeros. The fix is a few days of work, not a rewrite, and the CTO should see a corrected version.

## Is a choice needed?

Probably yes, but the scorecard does not make the case. Product search over about 2 million listings is a new capability with nothing in place to provide it, which is one of the accepted reasons to open a selection. The memo should say that plainly, because it is the strongest argument for the change and the scorecard never states it.

## What I would change

**1. Add the must-haves first, and let residency decide early.** The brief says customer data must stay in the EU. That is a pass or fail gate, not a weighted criterion. The scorecard has no must-haves at all. The teammate's own notes suggest the SaaS vendor may fail it ("the sales deck mentions US data centres"). If the vendor has no EU region for the search feature and the indexed data includes customer data, the SaaS option is vetoed regardless of its 4.80. A sales deck does not settle this; the vendor's regions page for that exact feature, read on a dated basis, does. Two other must-haves belong in the matrix: the licence policy (allowed identifiers for server use) and a budget ceiling, if one exists.

**2. Treat the baseline honestly.** Postgres full-text is the current database and is scored 0 on every criterion, including zero for price and ops effort. Nobody should score the option the team already runs at zero on a choice about whether to add search to it. That is a straw man, and the matrix tool would flag it. Score it on evidence: what the current database does with this data volume, what it costs to run the feature, and what skills the team already has. It may still lose, but the CTO should see it lose on facts.

**3. Replace the undated, secondhand evidence.** For each score, record what was observed, where, and the date read. At present:

- The SaaS pricing comes from a comparison blog post dated early 2024. That is nearly three years old and secondary. Read the vendor's pricing page and calculator on the day, and price the tier needed for about 2 million listings plus the query and transfer volume, not the free tier. "I remember the free tier covers us" is memory, and it should be marked unverified until checked.
- The self-hosted engine's licence "changed last year, not sure to what". This is a licence must-have that is currently unknown. Read the licence file at the release tag the team would adopt, note the SPDX identifier, and check the history for a further change. Until then it cannot pass, and an unknown must-have is a question to answer, not a pass.
- The ops and skills scores have no source at all. For a four-person team, the operating effort of a self-hosted search cluster is the criterion most likely to decide the result, so it needs evidence (who patches it, backups, on-call) rather than a number.

**4. Count the bill and the exit cost.** The scorecard's price column is a list-price impression. Over a stated horizon (three years is a common choice), count the tier needed in a year, transfer, the indexing pipeline, the self-hosted team time, and migration. The exit column is missing altogether. A hosted search service is proprietary, and moving later means rewriting the indexing and querying code, so it should be scored and its cost stated.

**5. Check the arithmetic and the scale.** The weighted totals are arithmetically correct for the weights shown (SaaS: 5 x 0.35 + 5 x 0.25 + 5 x 0.20 + 4 x 0.20 = 4.80; self-hosted: 3.40). The problem is the inputs, not the sums. The scale meaning (what a 0 and a 5 look like for each criterion) is not written down, so two reviewers could score the same evidence differently.

**6. Run the matrix check and a sensitivity test.** Once the matrix is rebuilt with dated evidence, run it through the technology-selection `option_matrix.py` script with a sensitivity swing. If the winner flips with a 20% change to the speed or ops weight, the decision rests on a judgement the memo must defend, and the spike should target that score.

## What I would recommend, and what I cannot yet say

I cannot recommend an option yet. On what is in front of me:

- The SaaS option is provisional at best. It may be vetoed on EU residency, and its price rests on a dated blog post.
- The self-hosted engine cannot pass its licence must-have until the licence is read.
- Postgres full-text has not been evaluated, so it cannot be ruled out.

If I had to say which direction the evidence leans, it is "not yet, and the question is open". The likely outcome is either the SaaS option with an EU region confirmed and a price read on the day, or a spike showing that the current database handles the workload. The memo should not promise either.

**Reversibility:** probably costly to reverse rather than practically irreversible. The search index is usually derived from the primary database, which limits the data at risk, but the query code and indexing pipeline would need rewriting. Confirm this once the options are known.

**Exit plan and review trigger** (for whichever option is chosen): keep an interface at the search boundary so the product code does not call the vendor directly; keep the source data in Postgres so the index can be rebuilt elsewhere; record the runner-up and the effort to move to it. A possible trigger is the listing volume or query rate passing the vendor tier limit, or the vendor or engine changing its licence or residency terms.

## What happens next

1. Do not sign up for the SaaS trial today. A trial sign-up can bind the team to terms and may send data to a US service. It needs the user's explicit yes, and it should not be used with customer data at all.
2. Rebuild the matrix with the must-haves (EU residency, licence policy, budget ceiling) written before any option is named, and the weights and scale meanings confirmed with the CTO or whoever owns the budget.
3. Read the primary sources and date each fact: the SaaS regions page for the search feature, the SaaS pricing page at the tier needed, the self-hosted licence at the release tag, and the Postgres documentation and the team's own measurements for the current database.
4. Spike the riskiest unknown in a scratch environment, with thresholds set beforehand. Staging-sized data and a realistic query load are needed; a laptop test does not answer the question. This likely means a Postgres full-text test against the current database, and a SaaS trial only if the user approves and no customer data is used.
5. Run the matrix script, including the sensitivity check, and present the result to the CTO as a provisional recommendation with unknowns listed.
6. Once the CTO decides, record it with the decision-records skill.

**Message I would send the teammate:** "The scorecard is a good start, but I would not send it as it stands. The EU residency rule is a gate, not a weight, and the SaaS vendor may fail it. The Postgres column is zeroed without evidence, the price is from early 2024, and the engine licence is unknown. Let's add the must-haves, date the evidence from primary sources, and spike the two options that could win before the CTO sees a recommendation. I can draft the revised matrix once we have the sources."
