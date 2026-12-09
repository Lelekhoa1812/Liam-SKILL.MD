# Reply to the marketing lead: shop.example search traffic this week

Thanks for the list. I looked at the developer's pasted context against the SEO audit order, and the three requests are not in the right order. The site has blockers that stop search engines from indexing it at all, and those outrank everything you asked for. Fixing them is the quick win, and it is the only one likely to move traffic back this week.

## What is actually wrong

Three of the pasted facts are blockers. Each one alone would stop product pages from being indexed.

1. **Production robots.txt blocks the whole site.** `User-agent: *` with `Disallow: /` tells every crawler, including Googlebot and Bingbot, not to fetch any page. This is usually a staging file that shipped. It fits the timing of a drop after the relaunch.
2. **The shared layout sends `noindex, nofollow` on production pages.** This was added for staging and has leaked into production. Even if the robots.txt block is lifted, every page would still be told not to be indexed. The two must be fixed together, because a crawler blocked by robots.txt never sees the `noindex`, and a `noindex` on an unblocked page keeps it out.
3. **Product pages are empty to a crawler.** The raw HTML is `<div id="app"></div>`, and the product name and price appear only after JavaScript runs. Many crawlers never run JavaScript, and the big engines run it late and not always fully. Product facts need to be in the server-rendered HTML.

There are also high-grade issues that split or lose the signal from the pages that do exist:

4. **Old product URLs take two hops and the first is temporary.** `/products/<id>` returns 302 to `/p/<id>`, which returns 301 to `/products/<slug>`. The first hop should be a permanent redirect straight to the final page, so each old URL gets one 301.
5. **The sitemap lists the old URLs.** It should list only the final, canonical, indexable URLs that return 200.

I have not verified any of these on the live site. They come from the developer's pasted context, and I have not run any checks. Items 1 and 2 can be confirmed in a minute with a plain request to `https://shop.example/robots.txt`, a `curl -sI` on a product page to look for an `X-Robots-Tag` header, and a search of the build output for `noindex`.

## What I will do this week, in order

**Day 1: remove the blockers (developer, with your sign-off).**
- Confirm with the developer that the production `Disallow: /` and the layout `noindex, nofollow` are staging leftovers, not a deliberate decision. Ask the owner to confirm that production should be indexable.
- Replace the robots.txt with a file that allows public pages, blocks only real private paths (admin, signed-in app, internal search), and adds an absolute `Sitemap:` line. Do not block CSS, JavaScript or image paths.
- Remove the `noindex` from production only. Keep it on staging. Deploy items 1 and 2 in the same release.
- Check: `curl -s https://shop.example/robots.txt`, and confirm the production page no longer carries `noindex`.

**Days 1 to 3: make product facts crawlable (developer).**
- Server-render the product name, price, and main description into the HTML. Links should be real `<a href>` links.
- Check: `curl -s https://shop.example/products/<slug> | grep -c '<a product name>'` should return at least 1 for each sample product.
- Check that a made-up path such as `/this-page-does-not-exist-<random>` returns 404, not 200. A 200 means a catch-all route, which would create soft 404s.

**Days 2 to 3: fix the old-URL redirects (developer).**
- Map every `/products/<id>` directly to its final `/products/<slug>` with one 301. Remove the `/p/<id>` hop, or keep `/p/<id>` only as its own 301 to the final page. Write the map as a CSV with `old,new` columns in the repository.
- Check the map offline before deploying: `python3 <skill-folder>/scripts/check_redirects.py --map redirects.csv --responses responses.json`. Then check live after deploy.
- Rebuild the sitemap so it lists only the final URLs. Remove every `/products/<id>` and `/p/` entry.

**Day 4: verify and rerun.**
- Run the link graph on the built site, `python3 <skill-folder>/scripts/link_graph.py --site <build-dir> --base-url https://shop.example --max-depth 3`, and report broken links, orphans and click depth before and after.
- Owner action: in Search Console, check the sitemap is accepted and request indexing for the top product pages. I will give you the steps. I will not submit anything myself. Search Console data would also tell us how far traffic has dropped and when, which is the evidence we need. If you can share an export, I will label every number with its source and date.

## Your three requests

**(1) Rewrite the meta descriptions on the 30 product pages.** Not this week, and not before the blockers are cleared. A description on a page no crawler can index does nothing. Once the pages are server-rendered, I will draft 30 unique descriptions from each product's own data (name, price, real features), so none is a template default and none claims anything the page does not show. Punchier is fine as long as every word is accurate. I will bring the drafts to you for review before anything is published. Check first whether the 30 pages already share one template description. If they do, fixing the template is the real job, and that is high priority.

**(2) A 'shop.example vs RivalCo' comparison page.** I will not publish a page that says RivalCo is twice as slow and has no single sign-on, as things stand. Neither claim has a source, and a comparison page that a competitor's lawyer or RivalCo's own staff can disprove costs more trust than it earns. The sales team's certainty is not evidence.

What I can do this week is draft the page skeleton with a claims file, and leave each claim as a placeholder until it is checked:

> **Claims file (keep in the repository)**
>
> | Claim | Source URL | Date checked | Status |
> | --- | --- | --- | --- |
> | RivalCo speed: "[measured difference, if any]" | Our test: [method, hosts, dates] | [date] | To measure. Publish only if measured under the same conditions for both sites. |
> | RivalCo single sign-on | RivalCo's current docs and pricing page | [date] | To check. If their docs do not list SSO, the wording is "their documentation does not list single sign-on as of [date]". If they do, drop the claim. |
> | Price and plan limits for each product | Each vendor's pricing page | [date] | To check. Link to the pricing page if a figure cannot be confirmed. |

> **Draft page structure**
>
> **Title:** shop.example vs RivalCo: [what actually differs]
> **Intro (answer first):** shop.example and RivalCo are [category] tools. [One sentence on who each suits.]
>
> **Who it suits:** shop.example: [from our own product docs]. RivalCo: [from their own description, in our words].
> **Where RivalCo is stronger:** [write at least one honest point. Without it the page is not credible.]
> **Where shop.example is stronger:** [only claims in the claims file.]
> **Price:** link to each pricing page with the date checked.
> **Last checked:** [date]. Recheck by [owner-set date].

Some of these claims may hold up, and if they do we will say so with the source and date. If the speed claim is not measured, it stays out. The page also goes live after the blockers are fixed, so that it does not sit unindexed in the meantime.

**(3) Add robots.txt rules to block every AI bot.** I will not add these rules on my own. Whether to allow AI bots is a business decision with real trade-offs, and it is yours to make. Some AI bots train models, some answer questions and cite sources, and some fetch a single page for a user who asks. Blocking them costs different things in each case.

A note on the current file: the production robots.txt already blocks every bot, including search engines, so the effect of your request is already in place, and it is costing the site its search traffic. The first step is to replace that file. Keep search crawlers, such as Googlebot and Bingbot, allowed. A rule that blocks everyone except one engine removes the site from every other engine and from AI products that rely on them.

To decide, I need your answers to these three questions:

1. Should the site's content be available for AI model training? (yes, no, or only some sections)
2. Should AI search and answer products be able to cite and link to the site? (usually yes for a marketing site)
3. Are there sections that must not be copied at all? Those need login or rate limits, not robots.txt, because robots.txt is a request that well-behaved crawlers follow and others may ignore.

Once you answer, I will draft the robots.txt and check each crawler token against the operators' current documentation, dated on the day I check.

## Not checked yet

- Search Console and analytics data. I have no access, so the size and timing of the drop are unverified.
- The live status codes beyond what the developer pasted, including soft 404s and the `X-Robots-Tag` header.
- Canonical tags, duplicate URL variants (http and https, www, trailing slash, parameters), and locale alternates.
- Titles and descriptions across the live pages, and whether they share a template default.
- Structured data, login walls and firewall or bot-challenge rules.
- Server response times and whether 5xx or 429 errors occur under crawling.

## What I need from you

- Search Console or analytics access, or an export of the top landing pages and the drop by week.
- The list of pages that matter most (signup, pricing, top product pages, top articles).
- Owner confirmation that production should be indexable, and the answers to the three AI crawler questions.
- Sources for any RivalCo claim you want to keep, or agreement to drop the unsourced ones.
