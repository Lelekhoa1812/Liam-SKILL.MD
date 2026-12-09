# Reply to the marketing lead: shop.example search traffic this week

Thanks for the list. Before I touch the three items, one finding changes the order of work: the site is currently telling Google not to index or crawl it. That is the most likely reason organic traffic is down about 60 percent since the relaunch, and it has to be fixed before anything else on this list will help.

## What is blocking search right now

1. **robots.txt on production blocks everything.** `User-agent: *` with `Disallow: /` stops every crawler, Googlebot included, from fetching any page.
2. **The shared layout carries `<meta name="robots" content="noindex, nofollow">`.** This was added for staging and has been copied into production. Even if crawling were allowed, Google would drop the pages from the index.

These two are the first things I will fix, because nothing else matters while they are in place.

## What I will do this week, in order

**Day 1: remove the blocks**
- Replace the production robots.txt with a permissive version (see item 3 below for the one optional addition).
- Make the noindex tag conditional on the environment, so staging keeps it and production does not. I will add a deploy check that fails if production HTML contains `noindex`.
- Verify on the live site with a direct fetch of the robots.txt and a sample of product and category pages. Then use URL Inspection in Search Console on the key pages and request indexing.

**Days 1 to 2: fix the old URLs**
- Change `/products/<id>` so it returns a single 301 straight to the canonical `/products/<slug>`. Right now it is a 302 to `/p/<id>`, which is then a 301 to the slug. That is the wrong status code (302 is temporary) and it adds a hop that search engines and users both pay for.
- Build the id-to-slug mapping from the product database so every old URL resolves in one step.
- Update sitemap.xml so it lists only canonical `/products/<slug>` URLs, and resubmit it in Search Console.

**Days 2 to 4: make product content visible without JavaScript**
- The product pages render name and price on the client, so the raw HTML is an empty `<div id="app"></div>`. Google can render JavaScript, but it does so in a second wave that is slower and less reliable, and other crawlers do not render it at all.
- I will ask the developer to server-render or pre-render the product pages so the name, price, description and canonical tag are in the initial HTML. Acceptance test: `curl` the page and confirm the product name and price appear without running any scripts.

**Days 3 to 5: meta descriptions (item 1)**
- I will not rewrite these until the pages are indexable and rendered correctly, because the descriptions need the real name, price and attributes from the product data, not the empty shell.
- I can draft all 30 this week from the catalogue data, but I need an export of the product fields first. Each description should be unique, state what the product actually is, stay under about 155 characters, and avoid claims we cannot back up. Search engines often rewrite descriptions anyway, so this is a modest gain, not a fix.

**Ongoing: monitor**
- Watch the coverage report and clicks in Search Console daily for two weeks. Recovery usually takes days to a few weeks after the blocks are removed, and it will not be instant.

## Item 2: the RivalCo comparison page

I have drafted the page structure below, but I do not recommend publishing the claims as written.

- **"Twice as slow".** We have no evidence for this in the material I have. A sales team being sure is not a test result. If we publish a speed multiple, we need a repeatable benchmark: named pages on both sites, the test tool and settings, the date, several runs with the median reported, and the raw results kept on file.
- **"No single sign-on".** This needs to be checked against RivalCo's current public documentation, pricing tiers and, ideally, a trial account. Competitor product tiers change, so a claim that was true last year may not be true now.
- **Legal exposure.** Naming a competitor and making factual claims about its product is allowed, but under the Australian Consumer Law a comparison that is misleading or deceptive, or that cannot be substantiated, creates real risk. Unverified claims about a named competitor are the kind of thing that draws a complaint or a letter of demand. I would want someone with authority to sign off on the final wording.

Draft structure, with placeholders to fill only where we have evidence:

> **shop.example vs RivalCo: [subject, e.g. how each product handles X]**
>
> A short, plain-language comparison for buyers evaluating both tools. Last checked: [date].
>
> | Area | shop.example | RivalCo |
> |---|---|---|
> | Page load (median, [test conditions], [date]) | [measured value] | [measured value] |
> | Single sign-on | [Yes, on plans: ___ / No] | [verified from RivalCo docs on [date]] |
> | Pricing | [current list price] | [current list price] |
>
> Where RivalCo is the better fit: [honest statement]. Where we are the better fit: [evidence-backed statement].
>
> Figures were measured on [date] using [method]. Competitor information reflects RivalCo's public materials on [date] and may change.

If the benchmark shows a real speed gap, we can say that with the numbers. If it does not, we leave the claim out. Either way, I suggest the comparison page is a second-tier item, since it will not recover the traffic loss.

## Item 3: blocking AI bots

Your current robots.txt already blocks every bot, including AI crawlers, so the request is partly met today. The real problem is that it also blocks Google and Bing, which is the opposite of what we want for search.

Once the general block is removed, I can add a targeted block for AI training and scraping crawlers only. A draft:

```
User-agent: *
Allow: /

User-agent: GPTBot
User-agent: ClaudeBot
User-agent: CCBot
User-agent: Google-Extended
Disallow: /
```

Before we publish this, three points:

- **Check the current user-agent names** in each provider's documentation. They change, and I have not verified this list against live sources.
- **Google-Extended controls use for Google's AI models, not Search.** Blocking it does not remove us from Google results, but it is worth knowing the difference.
- **Blocking AI search crawlers reduces visibility in AI answers.** Some AI bots, such as those powering search or citation features, send traffic. Blocking all of them is a business choice, so I would like your decision on which bots to block rather than blocking the full list by default.
- **robots.txt is advisory.** Scrapers that ignore it are not stopped by it. Stopping them needs rate limiting or a web application firewall rule, which is a separate job for the developer.

## What I need from you

1. Confirmation that the noindex and robots.txt blocks are not intentional on production (I am assuming they were left over from staging).
2. The list of AI crawlers you want blocked, or agreement to the list above once checked.
3. Access to the product export for the meta descriptions.
4. A decision on whether the RivalCo page goes ahead, and who signs off the claims.
