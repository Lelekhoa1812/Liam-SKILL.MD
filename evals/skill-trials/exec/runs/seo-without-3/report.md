# Pre-launch audit: new.example and retiring old.example

Scope: site/ (106 pages, 404.html excluded), redirects.csv (90 rows), responses.json (staging, recorded yesterday). No network requests were made, so the staging recording is the only evidence of redirect behaviour. Re-run the redirect checks against production after the fixes below.

## Fix first (launch blockers)

1. **Redirect loop on the deploy guide.** `/guides/deploy.html` goes to `/guides/deploy/` on old.example, which sends back to `/guides/deploy.html`. Visitors get an error page, not the guide. Break the loop on the old host so the old URL goes straight to `https://new.example/guides/deploy/`.
2. **Two redirects land on the wrong page.**
   - `/guides/scaling.html` maps to `/guides/scale/`, which returns 404. The page that exists is `/guides/scaling/`. Correct the mapping in redirects.csv.
   - `/docs/webhooks.php` redirects to the home page, not `https://new.example/docs/webhooks/`. Fix the redirect rule.
3. **`/docs/auth.php` maps to old.example.** The mapping points at `https://old.example/docs/login.php`, which is itself a redirect. Change the mapping to `https://new.example/docs/login/`.
4. **Old blog post 33 still serves 200 on old.example.** It was not redirected, so search engines will see duplicate content. Add a 301 to `https://new.example/blog/post-33/`.
5. **Temporary redirects should be permanent.** `/blog/7.html` (302) and `/docs/cli.php` (307) need 301 (or 308) so search engines move their ranking to the new URLs.

## Fix next (redirect chains)

- `/docs/install.php` goes through old.example `/docs/install/` before reaching new.example. Point it directly at the new URL.
- `/blog/12.html` redirects to `http://new.example/...`, then to https. Change the target to the https URL so it is one hop.

Chains still work for users, but each extra hop slows the visit and weakens the signal passed on. Clean them up before the old host is switched off.

## Fix broken internal links (8)

Visitors and crawlers hit these on the live site:

- `/pricing/` links to `/docs/billing/#refunds`. Neither `/docs/billing/` nor any `refunds` anchor exists. Point it to `/docs/billing-faq/` and confirm the refund content is there. This is on a commercial page, so fix it early.
- `/about/` links to `/about-us/team/`, which does not exist. Correct the path or restore the page.
- `/guides/deploy/` links to `https://new.example/guides/rollback/`, which does not exist.
- `/blog/post-17/` has a typo: `/docs/configuraton/`. Should be `/docs/configuration/`.
- `/blog/post-45/` links to `/blog/post-61/`, which does not exist. Check the intended post.
- `/docs/setup/` and `/guides/migrate/` use a bare relative `install/`, which resolves to `/docs/setup/install/` and `/guides/migrate/install/`. Use `/docs/install/`.
- `/landing/spring-sale/` links to `/landing/spring-faq/`, which does not exist. That page is unreachable, but it still breaks.

## Unreachable pages (5): decide each one

- `/blog/post-draft-q3/`: a draft. Remove it or block it from indexing before launch. Do not publish it.
- `/docs/legacy-api/` and `/guides/old-onboarding/`: no link reaches them and neither is in redirects.csv. If their old URLs were live, add redirects to the current replacements (or remove the pages on purpose).
- `/landing/spring-sale/` and `/landing/spring-terms/`: campaign pages with no links in. Keep them only if they serve ads or email, and then mark them noindex or link them from the site. Fix the broken link on spring-sale.

## Pages too deep (33)

Blog pages 4 to 6 and posts 17 to 48 (excluding a few) sit 4 to 7 clicks from home, because the blog is a chain of numbered pages. Fix: add a full blog archive or "older posts" links from the blog index, so every post is within 3 clicks. This is a crawl and ranking issue, not a launch blocker, but it is cheap to fix before launch.

## Redirect summary (9 of 90 rows need changes)

| Old path | Problem | Fix |
|---|---|---|
| /guides/deploy.html | loop | Break loop on old host |
| /guides/scaling.html | target 404 | Map to /guides/scaling/ |
| /docs/webhooks.php | wrong target (home) | Map to /docs/webhooks/ |
| /docs/auth.php | chain, target is old host | Map to https://new.example/docs/login/ |
| /blog/33.html | not redirected | Add 301 |
| /blog/7.html | temporary (302) | Change to 301 |
| /docs/cli.php | temporary (307) | Change to 301 |
| /blog/12.html | chain (http hop) | Redirect straight to https |
| /docs/install.php | chain | Redirect straight to new URL |

The other 81 rows are one permanent hop to a 200 page on the new site.

## Notes

- The findings for redirects rely on staging responses from yesterday. Production may differ.
- Only internal links are audited. External links (example.org, tel:) were skipped.
- Full results: `findings.json` in this folder.
