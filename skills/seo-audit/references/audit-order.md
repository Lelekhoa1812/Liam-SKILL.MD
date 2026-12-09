# Audit order

Work through the sections in order. Record each check as fail, pass or not checked, with the evidence that shows it. Test a local or preview build first, then the owner's live domain with plain requests. Do not move to a later section while a blocker in an earlier one is open; fix it or report it as the headline finding.

## Contents

1. Crawl access
2. Content a crawler can read
3. Status codes
4. Indexability and canonicals
5. Sitemaps and locale alternates
6. Internal links
7. Titles, descriptions and headings
8. Structured data
9. Speed as it affects crawling
10. Grading and the report

## 1. Crawl access (blocker)

- **robots.txt** lives at the root of each host, scheme and port (`https://<host>/robots.txt`). Fetch it. `User-agent: *` followed by `Disallow: /` blocks the whole site; it is usually a staging file that shipped. Disallow only paths that really are private (admin, signed-in app, internal search results). Do not disallow the CSS, JavaScript, image or API paths a public page needs to render.
- Add an absolute `Sitemap: https://<host>/sitemap.xml` line.
- A robots.txt that returns 5xx can make a crawler pause the whole site; one that returns 404 means "no rules". Check the status, not only the body.
- **Robots meta and header.** Look for `<meta name="robots" content="noindex">` (or a crawler-specific name) in the rendered HTML and for an `X-Robots-Tag: noindex` response header. Production must not inherit the preview setting; previews and staging should keep it.
- **Walls.** A login, cookie wall, geo-block, bot challenge or firewall rule in front of public pages hides them. Fetch with a plain client and compare with what a browser sees. Do not change firewall rules; report them to the owner, because loosening them can also let abusive traffic in.

How to test: `curl -sI https://<host>/<path>` for status and headers, `curl -s https://<host>/robots.txt`, and a search of the build output for `noindex`.

## 2. Content a crawler can read (blocker)

- Fetch the raw HTML without running JavaScript. The main text, prices, plan limits and product facts should be there as text. The big search engines execute scripts, though later and not always fully; most AI crawlers and many smaller bots never execute them.
- Links must be `<a href="...">` with a real URL. Click handlers, `href="#"` and buttons that change routes in script are not followed.
- A fact shown only as an icon or image ("clock icon, 24") reads as nothing; write it out ("support 24 hours a day").
- Content that loads only after scrolling, clicking a tab or a consent banner may never be seen.

How to test: `curl -s https://<host>/<path> | grep -c '<the key phrase>'`, or view the server-rendered output in the build folder.

## 3. Status codes (blocker for money pages, high otherwise)

- Real pages return 200. A missing page returns 404 or 410, never 200 with a "not found" message (a soft 404). Request a made-up path such as `/this-page-does-not-exist-<random>` and check the code; a 200 means a catch-all route.
- Moved pages return 301 or 308 to the new URL, in one hop. 302, 303 and 307 say "temporary" and keep the old URL as the canonical one.
- 5xx and 429 responses tell crawlers to slow down. A run of them shrinks the crawl and can drop pages.
- Search engines follow only a limited number of hops (ten is a common ceiling) and lose time on each one; aim for one.

## 4. Indexability and canonicals (high)

- Each indexable page has one `<link rel="canonical">` with an absolute URL, usually pointing to itself. Two canonicals on one page, or one in the HTML and a different one in a `Link:` header, cancel each other.
- A canonical must point to a page that returns 200, is indexable and is not itself redirected. Canonicals to a noindexed or redirected page send mixed signals.
- Canonicals are a hint. Internal links, the sitemap and redirects should all agree with them, or the engine may choose a different URL.
- Collapse duplicate variants: `http` and `https`, `www` and bare host, trailing slash or not, upper and lower case, tracking parameters. Pick one form, redirect the rest, and link to that form everywhere.
- Filter, sort, session and search-result parameters can create endless URLs (a crawl trap). Keep them out of links where possible, out of the sitemap, and canonical to the unfiltered page.
- Thin or empty generated pages (a tag with one post, a search with no results) get `noindex` and leave the sitemap.

## 5. Sitemaps and locale alternates (high)

- The sitemap lists only canonical, indexable URLs that return 200, as absolute URLs on the right host.
- One file holds at most 50,000 URLs and 50 MB uncompressed; larger sites use a sitemap index.
- `lastmod` is the date the content last changed, not the build time. A `lastmod` that changes on every build teaches engines to ignore it.
- Check the sitemap against the build: every money page is in it, and nothing in it is redirected, noindexed or missing.
- For translated sites, each page lists every language version including itself with `hreflang`, each version links back, and an `x-default` points to the fallback. Keep only locales that are fully translated; a half-translated locale competes with the original.
- The `<html lang>` attribute matches the page language.

## 6. Internal links (high for orphans and broken links, medium for depth)

Run the link graph on the built output:

```sh
python3 <skill-folder>/scripts/link_graph.py --site <build-dir> --base-url https://<production-host> --max-depth 3
```

- **Broken internal links** first. Each one wastes a crawl and a reader's click.
- **Orphans** (no page links to them) and **unreachable pages** (no path from the home page) are found only through the sitemap, if at all.
- **Click depth.** Money pages within about three clicks of the home page; deeper pages are crawled less often.
- **Anchor text** says what the destination is ("pricing for teams"), not "click here". Vary it naturally.
- Internal links stay followable. `rel="nofollow"` on links to your own pages discards the signal you want to send.
- Add links only where the linking page really covers the target's topic, and early in the body rather than only in a footer.

After fixes, rerun and report the before and after counts.

## 7. Titles, descriptions and headings (medium; duplicates high)

- Every page has a unique `<title>` that says what the page is, with the words people search for near the start. Results pages cut titles by display width, so keep the important part in roughly the first 50 to 60 characters. "Home" or a bare category name says nothing.
- `<meta name="description">` is a snippet suggestion, unique per page, plain text, a sentence or two that matches the page. Engines may replace it.
- One visible main heading (`h1`) that matches the title's topic, then headings in order without skipped levels.
- Duplicate titles or descriptions across many pages usually come from a template default. Fix the template, not each page.
- Title, main heading, description and URL slug should all point to one topic.
- Social cards (`og:title`, `og:description`, `og:image`, `og:url` equal to the canonical) do not affect ranking but do affect clicks when shared.

## 8. Structured data (medium)

- Prefer JSON-LD. Mark up only what the page visibly shows: the same price, the same rating, the same author.
- Validate every type you use with a structured-data validator (for example a search engine's rich results test, or the schema.org validator). Report errors and warnings separately.
- Never add ratings, reviews, prices or organisation facts that the page does not show or that are not true. Self-written reviews of your own business are not eligible for review stars.
- Markup is a hint for rich results; it does not make a page rank or guarantee a rich result.

## 9. Speed as it affects crawling (medium)

- Slow server responses (time to first byte in seconds rather than hundreds of milliseconds), timeouts and 5xx errors reduce how much a crawler fetches. For large sites this decides which pages are crawled at all.
- Very heavy pages, or pages that need many script requests to show content, cost the crawler more and are rendered later.
- Record what you saw and hand budget-driven tuning (LCP, INP, CLS, bundle size) to performance-investigation. Do not quote Core Web Vitals as a ranking cause without field data.

## 10. Grading and the report

| Grade | Meaning | Examples |
| --- | --- | --- |
| Blocker | Pages cannot be crawled or indexed | Site-wide disallow, production noindex, content only in client script, money page 404 |
| High | Indexed but signals are split or lost | Redirect chains, conflicting canonicals, orphans, broken links, sitemap full of redirects |
| Medium | Works but weak | Deep money pages, duplicate titles, invalid structured data, slow responses |
| Polish | Fine-tuning | Title length, description wording, anchor variety |

Each finding: grade, page or pattern, evidence (command and output, or file and line), fix, and status. End with a "not checked" list (for example "indexation counts: no search-console access").
