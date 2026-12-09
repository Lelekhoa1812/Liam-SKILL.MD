---
name: seo-audit
description: "Audits and fixes how findable a website is in search engines and AI answer engines, in blocker-first order: crawlability (robots.txt, noindex, login walls, JavaScript-only content), indexability and canonicals, status codes, sitemaps, internal links (orphans, broken links, click depth), titles, descriptions, headings, structured data, crawl-relevant speed, then answer-ready content, honest comparison pages and an owner-decided AI crawler policy. Plans and verifies URL migrations with one-hop 301/308 redirects. Ships scripts/link_graph.py and scripts/check_redirects.py. Use when the user says SEO audit, pages not indexed, traffic dropped after a relaunch, why is this page not on Google, sitemap, canonical, redirects for a domain move, get cited by AI answers, or block AI bots. Not for agent-readiness scoring (agentic-verifier), Core Web Vitals tuning (performance-investigation), page design or copy (frontend-skill), or WCAG checks (accessibility-audit)."
---

# SEO audit

A page that search engines cannot crawl or index gains nothing from a better title, so this skill works in a fixed order: blockers first, polish last. Each finding carries evidence (a URL, a command and its output, a file and line) so the owner can check it, and each fix is something the site controls. Rankings and AI citations are decided by others over weeks; the audit reports the state of the site, never a ranking it has not observed.

## When to use

- "Do an SEO audit", "why is this page not indexed", "traffic fell after the relaunch", "check our sitemap and canonicals".
- A domain move, a slug clean-up, merging two sites, or any change that retires URLs.
- "How do we get quoted by AI answers", "write a comparison page", "should we block AI bots".
- Before a launch: checking that staging settings (noindex, a blanket disallow) did not ship.

## When not to use

- Scoring how ready a site or API is for AI agents (discovery files, markdown endpoints, MCP): use [agentic-verifier](../agentic-verifier/SKILL.md).
- Making pages faster against a numeric budget (LCP, INP, bundle size): use [performance-investigation](../performance-investigation/SKILL.md). This skill only flags speed where it slows crawling.
- Redesigning a page or rewriting interface copy: use [frontend-skill](../frontend-skill/SKILL.md).
- Proving WCAG conformance: use [accessibility-audit](../accessibility-audit/SKILL.md). Alt text and heading order overlap; conformance is theirs.
- Tightening prose that is not about search: use [plain-technical-writing](../plain-technical-writing/SKILL.md).

## Boundaries

- Audit read-only. Change files in the repository only when the user asks for fixes.
- Read the live site only for domains the user names as theirs, with plain GET or HEAD requests at a modest rate. The scripts make no network request unless given `--allow-network` (link graph) or `--live` (redirects); ask before passing either.
- Never change DNS, hosting, CDN or firewall rules, or search-console settings, and never submit sitemaps or removal requests. These are the owner's actions; give them the exact steps.
- Never recommend buying links, link exchanges, cloaking (crawlers and people see different content), doorway pages, hidden text, keyword stuffing or mass-generated thin pages. They break search engine spam policies and can remove the whole site from results.
- Never invent ratings, reviews, prices, customer counts or claims about a competitor, in copy or in structured data.

## Workflow

1. **Scope.** Ask which pages matter most (signup, pricing, product, top articles) and what question each one answers. Ask whether search-console or analytics data is available; label every number from it with its source and date. Without it, work from the site's own evidence and say so.
2. **Crawl and index blockers.** Check robots.txt, robots meta and `X-Robots-Tag`, login or firewall walls, and whether the main content is in the raw HTML or only appears after JavaScript runs. A blocker here outranks everything below. Detail: [references/audit-order.md](references/audit-order.md), sections 1 and 2.
3. **Indexability.** Canonicals, status codes (including soft 404s), duplicate URL variants, sitemaps, locale alternates. Same reference, sections 3 to 5.
4. **Internal links.** Build the site and run the link graph on the output (below). Fix broken links and orphans, then pages buried too deep. Same reference, section 6.
5. **Page tags.** Titles, descriptions, headings and duplicates across pages, then structured data validity. Same reference, sections 7 and 8.
6. **Speed as it affects crawling.** Slow server responses, 5xx and 429 errors and timeouts reduce how much gets crawled. Report them; hand tuning to performance-investigation. Same reference, section 9.
7. **Answer-ready content.** Question headings, a direct answer first, facts as text, honest comparison pages. Read [references/answer-content.md](references/answer-content.md).
8. **AI crawler policy.** Lay out the trade-offs and let the owner decide. Read [references/crawler-policy.md](references/crawler-policy.md).
9. **Migrations.** When URLs change, follow [references/migration.md](references/migration.md) and run the redirect check before and after launch.
10. **Report and verify.** Order findings blocker, high, medium, polish. Each gets status (fail, pass, not checked), evidence and fix. After fixes, rebuild and rerun the same checks; report before and after numbers.

## Scripts

Both are Python 3 standard library only. Exit 0 means no findings, 1 means findings, 2 means bad input or a refused request. Run each with `--help` for every option.

```sh
# Orphans, broken internal links and click depth over a built site folder (no network)
python3 <skill-folder>/scripts/link_graph.py --site <build-dir> --base-url https://<production-host> --max-depth 3

# The same over a list of live URLs, only after the user agrees to network access
python3 <skill-folder>/scripts/link_graph.py --urls urls.txt --allow-network

# Redirect map checked against a recorded response map (offline)
python3 <skill-folder>/scripts/check_redirects.py --map redirects.csv --responses responses.json

# The same map against the live site, only after the user agrees and names the hosts
python3 <skill-folder>/scripts/check_redirects.py --map redirects.csv --base https://<old-host> --live --allow-host <old-host> --allow-host <new-host>
```

`link_graph.py` treats `/a`, `/a/`, `/a.html` and `/a/index.html` as one page, ignores external links, and lists internal `nofollow` links separately because they waste the site's own signal. `check_redirects.py` reports chains, loops, temporary or other non-301/308 codes, wrong targets, targets that do not return 200, old URLs that do not redirect, redirects to hosts not on the allowed list, and problems inside the map itself (duplicates, self-redirects, rows whose target is another row's source). `<skill-folder>` is the folder this SKILL.md is in.

## Worked example

An online shop's category pages lose search traffic after a framework upgrade. The audit finds, in order: product names and prices now appear only after client-side script runs, so the raw HTML is an empty shell (blocker); a catch-all route answers 200 for any made-up path, so typos become thousands of soft 404s (blocker); filter URLs such as `?colour=red&sort=price` are linked from every category and listed in the sitemap, splitting signals across near-duplicates (high); and 40 colour variants share one meta description (polish). The fix list keeps that order: server-render the product facts, answer 404 for unknown slugs, point filter URLs' canonicals at the base category and drop them from the sitemap. `link_graph.py` runs before and after to show the change in page count and depth. The description work waits until the blockers are closed.

## Rules

- **Blockers before polish.** Reason: a noindexed or unreachable page cannot benefit from any on-page change, so polish first wastes the owner's time and hides the real cause.
- **Evidence with every finding, and "not checked" when you could not check.** Reason: an audit that guesses is worse than one that admits a gap.
- **robots.txt controls crawling, not indexing.** To remove a page, let crawlers fetch it with `noindex`; block it only after it has dropped out. Reason: a blocked page is never fetched, so its `noindex` is never seen.
- **One permanent hop per moved URL, to its closest equivalent.** Reason: chains lose crawl effort and some signal at each hop, and mass redirects to the home page are treated as missing pages.
- **The AI crawler policy is the owner's decision.** Reason: blocking training crawlers, answer crawlers and search crawlers have different costs, and only the owner can weigh content licensing against visibility.
- **Comparison claims need a dated source and must survive the competitor reading them.** Reason: false or stale claims carry legal risk and destroy the page's credibility.

## References

- [references/audit-order.md](references/audit-order.md): read for the full ordered checklist, what each check looks for and how to test it.
- [references/answer-content.md](references/answer-content.md): read when structuring pages to be quoted by answer engines or writing comparison and alternative pages.
- [references/crawler-policy.md](references/crawler-policy.md): read when the user asks about AI bots, robots.txt rules per crawler, or scraping.
- [references/migration.md](references/migration.md): read before any domain move, slug change or site merge.
- [references/sources.md](references/sources.md): read to check which official documentation backs a rule or a number.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
