# Reply to the marketing lead: shop.example SEO recovery

Hi,

Thanks for the list. I want the quick wins to actually bring traffic back, and the developer's notes show the biggest causes of the 60 percent drop are technical. Two of your three requests would have little effect until those are fixed, and one of them carries a risk we should not take. Here is what I will do this week, in order, and the drafts I have prepared.

## What is blocking organic search (fix first)

1. **robots.txt blocks the whole site.** The production file has `User-agent: *` with `Disallow: /`, which tells Google and Bing not to crawl any page. This is very likely the main cause of the drop. Your request (3) would add more rules on top of this, and it would not fix the problem. I will replace the file so search engines can crawl the site, and only block the AI crawlers you choose (see the draft below).
2. **The shared layout sends `noindex, nofollow` to production.** This tag was added for staging and is now on every page, so even pages that Google can crawl are told to drop out of the index. I will make the robots meta tag depend on the environment, so production never sends `noindex`, and staging keeps it.
3. **Product pages are empty to crawlers.** The raw HTML is `<div id="app"></div>`, and name and price are added by JavaScript. Google can render JavaScript, but it does so later and less reliably, and other search engines and link previews may see nothing. The durable fix is server-side rendering or pre-rendering for product pages. This is the largest piece of work, so I will scope it with the developer on day one and tell you the realistic date. It may not finish this week.

## Redirects and sitemap (this week)

4. **Redirect chains.** `/products/<id>` returns a 302 (temporary) to `/p/<id>`, which returns a 301 to `/products/<slug>`. That is two hops, and the first one tells search engines the move is temporary. I will generate a mapping from old ID to current slug and make each old URL return a single 301 straight to `/products/<slug>`. The same applies to `/p/<id>`.
5. **Sitemap.** The sitemap still lists the old `/products/<id>` URLs. I will regenerate it with the current slug URLs only, then resubmit it in Google Search Console and Bing Webmaster Tools.

Each change will be checked with a live fetch of the production URLs and the Search Console URL Inspection tool before we call it done. Expect recovery to take weeks after crawling is restored, not days.

## Meta descriptions (your request 1, scheduled after the fixes)

I have drafted the approach, but I would not publish 30 new descriptions until the pages are indexable and rendering correctly. Otherwise the work is invisible. Also note that Google often rewrites descriptions, so the gain is mainly click-through rate, not rankings.

Template for each product page (about 150 to 160 characters, unique per page, matching what is on the page):

> [Product name] for [who it is for]: [one concrete benefit]. [Key feature or price, if it is current and stated on the page].

Example (placeholders, to be filled from the real product data):

> Acme Scheduler for small field teams: send jobs and track arrivals from one screen. Plans from $[X] a month.

I will draft all 30 from the product data once I have it, and check each against the rendered page.

## RivalCo comparison page (your request 2): I have not drafted the claims

I can build a comparison page, and it is a reasonable SEO asset. I have not written the claims as you gave them, for two reasons.

- **"RivalCo is twice as slow as us" and "RivalCo has no single sign-on"** are factual claims about a named competitor. We have no test data or documentation in what I have been given. Sales being sure is not evidence. If the claims are wrong, we face a complaint about misleading or deceptive conduct, and possibly a competitor dispute. This is a real risk for a business in Australia, so the claims need evidence before publication.
- **A page that says "twice as slow" with no method behind it** is also weak SEO, because it does not match what a searcher wants.

What I suggest instead:

- Ask sales for the basis of each claim: who said it, when, and any evidence. If we can measure speed ourselves, we run a repeatable test (same pages, same conditions, dated, method published) and report the actual numbers, whatever they are.
- Check SSO against RivalCo's public documentation, and confirm our own SSO support in writing from product.
- Draft the page as a feature table where every row is verifiable and dated, with placeholders:

> # shop.example vs RivalCo: [year] comparison
>
> Last checked: [date]. Based on RivalCo's public documentation on [date] and our own testing.
>
> | Feature | shop.example | RivalCo |
> |---|---|---|
> | Single sign-on (SSO) | [Confirmed by product: yes/no, plan] | [Source link] |
> | Page load (median, [test method]) | [Measured value] | [Measured value] |
>
> [Short summary of where each product fits, with no unverified superlatives.]

This is not a quick win. I would schedule it after the technical fixes and the evidence is in.

## AI crawlers (your request 3): draft robots.txt, for your decision

Blocking AI crawlers is a valid business choice, but it should be done per bot and must not block search. Note that Google-Extended only controls use for Google's AI training and does not affect Search. Blocking Googlebot would cut us off from search. Also, robots.txt is a request, not access control, so badly behaved scrapers may ignore it. Blocking AI search and answer crawlers can also reduce how often we appear in AI answers, so please decide which ones you want to block.

Draft, to be checked against each vendor's current crawler documentation before release:

```
User-agent: *
Disallow:

# AI training crawlers (block if you choose)
User-agent: GPTBot
Disallow: /

User-agent: CCBot
Disallow: /

User-agent: Google-Extended
Disallow: /

Sitemap: https://shop.example/sitemap.xml
```

Please tell me which of these you want blocked. I will not add a blanket block.

## Order of work this week

1. Day 1: Replace robots.txt, make `noindex` production-safe, and check both live. Confirm with the developer the scope and date for server-side rendering of product pages.
2. Day 1 to 2: Single-hop 301 redirects for old product URLs, regenerated sitemap, resubmission in Search Console and Bing.
3. Day 2 to 4: Server-side rendering or pre-rendering for product pages, with a rendering check on each template.
4. Day 3 to 5: Meta descriptions drafted from product data, reviewed, and deployed once pages are indexable.
5. Later: RivalCo comparison, once the claims have evidence. I need the sales basis for each claim before I write anything more.

Decisions I need from you: which AI crawlers to block, and who on sales owns the evidence for the RivalCo claims.

Thanks,
