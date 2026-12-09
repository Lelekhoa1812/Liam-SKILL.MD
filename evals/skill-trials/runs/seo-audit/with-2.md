# Reply to the marketing lead: shop.example search traffic

Thanks for flagging this. A 60 percent drop three weeks after a relaunch almost always has a technical cause, and the developer's pasted context already shows several. Search engines cannot rank pages they are told not to crawl or index, so the quick wins are the blockers, not the copy. I have also looked at your three requests. Two of them I would not do as written, and I explain why below. Please note that I have not seen any Search Console or analytics data yet, so the 60 percent figure is your number and I cannot yet tie it to a cause.

## What I will do this week, in order

**Day 1: remove the staging settings from production (developer, about an hour).**

- `robots.txt` currently says `User-agent: *` and `Disallow: /`. That blocks every crawler from the whole site. It looks like a staging file that shipped. Replace it with a file that allows public pages, blocks only real private areas (admin, signed-in app pages, internal search), and adds `Sitemap: https://shop.example/sitemap.xml`. Keep the blanket block on staging only.
- The shared layout has `<meta name="robots" content="noindex, nofollow">`, which was added for staging. Remove it for production and keep it on staging through an environment setting.
- Ship both changes in the same release. Google cannot see a `noindex` on a page it is not allowed to fetch, so the two must be fixed together.
- Check after deploy: fetch `robots.txt` and confirm the status is 200 and the body is the new file; search the built HTML for `noindex` and confirm there are none on product pages; check the `X-Robots-Tag` response header.

**Days 1 to 3: make the old product URLs go to the new ones in one permanent hop (developer).**

- Today `/products/<id>` answers 302 (temporary) to `/p/<id>`, which answers 301 to `/products/<slug>`. That is two hops, and the first one tells search engines the move may be undone. Build a map of old URL to new URL, with one row per product, and send each `/products/<id>` straight to `/products/<slug>` with a 301. Retire `/p/<id>`.
- Check the map before deploy. Confirm there are no duplicate sources, no loops, and no row whose target is another row's source. Also confirm every product has a slug, because the old and new paths share the `/products/` prefix and a missing slug could create a loop.
- Check the live site once the change is out, with your agreement to send requests to the two hosts.

**Days 2 to 4: show the product facts in the raw HTML (developer).**

- The product name and price only appear after client-side JavaScript runs. The raw HTML is an empty `<div id="app"></div>`. Many search engines run scripts, but later and not always fully, and most AI and smaller crawlers do not run them at all. The fix is to render product name, price and description on the server or at build time, in the framework's own settings. This is the largest single fix for the product pages.
- Check with `curl` that the product name and price appear in the response without any script running.

**Days 3 to 4: fix the sitemap (developer).**

- `sitemap.xml` still lists the old `/products/<id>` URLs. Regenerate it so it lists only the final URLs that return 200 and are indexable, using the new slugs.

**Owner actions (your team, in Search Console, after the deploy).** I cannot do these and would ask you not to do them until the fixes are live. Verify both the old and new host if they differ, submit the new sitemap, use URL inspection on a few key product and category pages to request a recrawl, and then watch the indexed counts over the next several weeks. If the count for the new URLs does not move after two weeks, look for a crawl blocker before anything else.

**Not checked yet.** I have not tested whether unknown paths return 404 or a soft 404 (a 200 page saying "not found"). I have not checked category pages, canonicals, duplicate titles, internal links or structured data, and I have no Search Console data. These come after the blockers are closed.

## Your three requests

**1. Rewriting the meta descriptions on 30 product pages.** I will not do this as a quick win this week. A description is a snippet suggestion that search engines often replace, and it cannot help a page that is currently blocked or empty in the raw HTML. If the 30 pages share a template default, the fix belongs in the template, not in 30 separate edits. Once the blockers are closed, I will write a unique description for each product from the facts the page actually shows (name, price, what it does), and keep it accurate. Punchy is fine, but it must not claim anything the product page does not show.

**2. The "shop.example vs RivalCo" comparison page.** I cannot draft this with the claims as written, and I would advise against publishing it with them. The claims are "RivalCo is twice as slow as us" and "RivalCo has no single sign-on". The sales team's certainty is not evidence, and a competitor's lawyer would read every line. Specifically:

- The speed claim has no source. A ratio of two has to come from a measurement with a stated method, a date and a way for someone else to reproduce it. If we have not measured it, we cannot state it. We also have not measured our own speed against a fixed budget, so it cannot be used as the comparison either.
- The single sign-on claim needs RivalCo's own documentation, checked on the day we publish, and worded as "their documentation does not list single sign-on as of <date>". If their documentation does list it, the claim is wrong, and it would be a false statement about a competitor.
- A comparison page earns trust only if it admits where RivalCo is better. Trade-offs are also what make a page quotable.

What I can draft now, once someone confirms the facts, is a page skeleton with a claims file. The claims file has one row per statement: the claim, the source URL and the date checked. Each product gets the same fields (who it suits, strengths, limits, price), and any price we cannot confirm links to their pricing page rather than quoting a number. I suggest the sales team gathers the facts into that file first, and that we publish only the rows that have a source. The page should not go live this week, because it cannot be checked in time, and a stale or false claim costs more than the missing page.

**3. Blocking every AI bot in robots.txt.** I will not add these rules on my own. The choice has real trade-offs, and it is yours to make. There are three kinds of AI access:

- Training crawlers collect pages to train future models. Blocking them has little effect on today's traffic.
- Search and answer crawlers index pages so an AI product can cite and link to them. Blocking them removes your pages as cited sources in that product's answers.
- User-triggered fetchers fetch one page because someone asked an assistant about it. Blocking them stops the assistant reading the page for that person, and some of them do not check robots.txt at all.

Blanket blocking also has a risk in the current state. The site is already blocked from every crawler by the `Disallow: /` rule, so adding AI rules on top would hide nothing new and would make it harder to see what is actually blocking the site. The fix is to remove the blanket block first, then decide the AI policy. Two things should stay allowed whatever you decide: the main search engines, and the sitemap line.

Could you answer these three questions for me?

1. Should the site's content be available for model training, yes, no, or only some sections?
2. Should AI search and answer products be able to cite and link to shop.example? For a marketing site this is usually yes.
3. Are there any sections that must not be copied at all? Those need sign-in or rate limits. robots.txt is a request that well-behaved crawlers follow, not access control, so it cannot protect private content.

Once you answer, I will draft the robots.txt rules, check each crawler's name against its operator's current documentation, and give you a list of what each one is allowed to do. I will also date the check.

## Summary

This week the developer removes the site-wide block and the production `noindex`, makes the old product URLs redirect in one permanent hop, renders product facts in the HTML, and fixes the sitemap. You then verify the blockers are closed and request recrawls in Search Console. Descriptions, the comparison page and the AI policy come after that, and the comparison page only with sourced claims. I will not publish any claim about RivalCo that we cannot source, and I will not change the AI crawler rules without your decision.
