# Naming the problem in the field's terms

Read this when the user asks what their problem is called, when their description is vague enough that two readers would plan different things, or when earlier plans for the same idea kept missing the point. This step is optional. Skip it when the problem is already named in terms the team shares.

Most problems a team meets have been met before under a standard name. Knowing the name lets the team search for the known solutions, the known failure modes and the libraries that already exist, instead of describing the problem from scratch to every new reader. The output is planning input: it goes into `brief.md` and changes no other file.

## When the description fits more than one problem

Note the two or three distinct problems the words could describe. Give each its standard name, plus the one fact that separates it from the others. For example, "keep two copies of a record in step" could be cache invalidation (one copy is the source of truth) or replication (either copy can accept writes), and the deciding fact is which copies accept writes. Pick the most likely reading, say why, and continue. Ask the user only when the readings would lead to plans that are expensive to switch between later.

## What to produce

Add a `## Problem in standard terms` section to `brief.md` with:

1. **Terms, most important first.** Usually five to ten; fewer for a narrow problem. For each term:
   - the term and a one-sentence plain meaning;
   - which part of the user's description it names;
   - one citation that uses the term in that sense: a standard, a paper, official documentation or a well-known project, with a link;
   - what the term lets the team ask for or search for.
2. **What the description left out.** Concerns the standard framing raises that the user did not mention, such as ordering, limits, failure and retry behaviour, or who operates the system. Each one that matters becomes an `[open]` entry in `questions.md`.
3. **The description rewritten** in the new terms, short enough to paste into a story or a search.

## Every citation is checked

Open each link and confirm that it uses the term with the meaning you gave. Drop any citation you cannot confirm. A term whose citation was dropped may stay only if it is the field's standard name, and then it is labelled `no confirmed citation`. When you have no network access, say that the links are unchecked rather than writing links from memory. Reason: a plan that cites a source the source does not support passes a false claim to every later reader, and nobody re-checks a citation that already looks finished.

## Worked example

The user writes: "When two people press Pay at once on a shared order, we sometimes charge twice." The standard terms include idempotency (a repeated request has the same effect as one), an idempotency key (a client-supplied identifier the server uses to recognise a repeat) and optimistic concurrency control (reject a write when the record changed since it was read). Each gets a citation to documentation or a paper that was opened and checked. Left out of the description: how long a repeat must be recognised, and what the second person sees. Both become open questions. The rewritten description: "Make order payment idempotent per order, so concurrent or repeated Pay requests produce at most one charge, and define the response the second requester receives."
