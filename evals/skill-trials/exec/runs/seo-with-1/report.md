# Pre-launch SEO audit: new.example and old.example retirement

Scope: `site/` (106 HTML pages, `404.html` excluded), `redirects.csv` (90 rows) checked against `responses.json` (a recording of staging from yesterday). No live requests were made, so the redirect results describe staging, not production.

## Fix first

1. **Redirects that will not pass as one permanent hop (9 rows).** These are the highest priority because old.example is retired next week. Once it goes, any row that fails here loses its traffic and signals with no fallback.
   - Loop (`/guides/deploy.html`): the old URL and the new URL redirect back and forth. Users and crawlers get an error. Remove the old-host hop so the row points straight at `https://new.example/guides/deploy/`.
   - Target returns 404 (`/guides/scaling.html` to `/guides/scale/`): the mapped page does not exist on staging. Either publish `/guides/scale/` or map to the real page, such as `/guides/scaling/`.
   - Wrong target (`/docs/webhooks.php`): it lands on the home page, not `/docs/webhooks/`. Mass redirects to the home page are treated as missing pages, so fix the mapping.
   - Not redirected (`/blog/33.html`): the old URL still serves a page with a 200. Add the 301 or the old host will keep serving duplicate content.
   - Temporary codes (`/blog/7.html` uses 302, `/docs/cli.php` uses 307): change to 301 (or 308) so search engines transfer signals.
   - Chains (`/blog/12.html`, `/docs/install.php`): two hops each. Point the old URL straight at the final `https://new.example` URL. `/blog/12.html` also goes through `http://`, so the first hop must go straight to HTTPS.
   - `/docs/auth.php`: maps to another old URL (`/docs/login.php`), which then redirects again. Point it straight at `https://new.example/docs/login/`. The checker also flags the file as a map problem for this reason.

2. **Broken internal links (7).** Users and crawlers hit 404s from live pages. Fix the link text or add the missing page:
   - `/docs/setup/` links to `install/`, which resolves to a non-existent `/docs/setup/install/`. It should probably be `../install/`, which the same page already uses elsewhere.
   - `/blog/post-17/` links to `/docs/configuraton/` (typo for `configuration`).
   - `/blog/post-45/` links to `/blog/post-61/`, which does not exist.
   - `/about/` links to `/about-us/team/`, which does not exist.
   - `/guides/deploy/` links to `https://new.example/guides/rollback/`, which does not exist.
   - `/landing/spring-sale/` links to `/landing/spring-faq/`, which does not exist.
   - `/pricing/` links to `/docs/billing/#refunds`, but `/docs/billing/` does not exist. The fragment does not help.

3. **Unreachable pages (5).** Nothing on the site links to them, so search engines will only find them through old links or sitemaps:
   - `/blog/post-draft-q3/` is a draft that is publicly built. Remove it from the build or exclude it deliberately.
   - `/docs/legacy-api/` and `/guides/old-onboarding/` look like retired content. Decide whether to delete them, redirect them, or keep them with a link.
   - `/landing/spring-sale/` and `/landing/spring-terms/` are a campaign page and its terms. Either link them from somewhere sensible or take them down after the sale.

4. **Too deep (33 pages, 4 to 7 clicks).** Most of the blog archive (`/blog/post-17/` to `/blog/post-48/`, and `/blog/page/4/` to `/blog/page/6/`) sits at depth 4 to 7. Add links from the blog index, a recent-posts list or related-post links so that every post is within 3 clicks of the home page. Pagination alone takes one click per page.

5. **Polish and gaps.** `site/` has no `robots.txt` or `sitemap.xml`. They may be served by the host, but I could not verify that from the folder. Confirm both exist on `https://new.example` before launch, and make sure the sitemap lists only the live pages above.

## What was checked and how

- **Internal links:** `link_graph.py` on `site/` with `--base-url https://new.example --max-depth 3`, plus an independent pass that honours `<base>` tags and the 404 exclusion. The two agreed on the findings. The script's `/guides/migrate/` result is correct: that page sets `<base href="/docs/">`, so its `install/` link is valid.
- **Depth:** click depth from `/`, with `/404.html` excluded from the graph. The 33 pages over depth 3 are in `findings.json`.
- **Redirects:** `check_redirects.py --responses responses.json`, strict path matching, no trailing-slash equivalence. 81 of 90 rows passed.

## Not checked

- Live status codes and redirects on production (only the recording was checked). Run `check_redirects.py --live` with the owner's agreement before launch.
- Search-console or analytics data, so there is no evidence of current traffic or indexing.
- Titles, meta descriptions, headings, structured data, canonical tags, status codes of the 404 page, page speed, and whether content renders without JavaScript.
- `robots.txt`, `sitemap.xml` and `X-Robots-Tag` headers on the host.

## Order of work

Fix redirects first (they stop working at retirement), then the broken links (visible to users now), then the unreachable and deep pages. Re-run `link_graph.py` and `check_redirects.py` after each batch and compare the counts.
