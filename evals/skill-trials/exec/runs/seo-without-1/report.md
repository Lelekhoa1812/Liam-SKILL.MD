# Pre-launch audit: new.example

Scope: all pages in site/ except 404.html, redirects.csv (90 rows), responses.json (staging recording from yesterday). Nothing was changed and no network requests were made. Findings are in findings.json.

## Fix first: redirects that will break the move from old.example

These affect every old link, bookmark and search result that is being retired, so they matter most. Fix them in the redirect config before the old site is switched off.

1. **Redirect loop: /guides/deploy.html.** old.example/guides/deploy.html redirects to /guides/deploy/, which redirects back to deploy.html. Anyone following the link gets stuck. Point the rule straight at https://new.example/guides/deploy/ and remove the old.example/guides/deploy/ rule.
2. **Target returns 404: /guides/scaling.html.** The CSV maps to /guides/scale/, which is missing on the new site (404). The real page is /guides/scaling/, so change the mapping to that.
3. **Wrong destination: /docs/webhooks.php.** Staging sends it to the home page. The CSV is right (/docs/webhooks/, which returns 200), so the staging rule needs correcting.
4. **Temporary redirects: /blog/7.html (302) and /docs/cli.php (307).** These should be 301 (or 308) so search engines transfer the old URLs to the new ones.
5. **Chains (two hops): /docs/install.php, /blog/12.html.** install.php goes via old.example/docs/install/ before reaching the new site. blog/12.html goes to http:// first and then to https:// (308). Point both straight at their https://new.example targets.
6. **/docs/auth.php maps to old.example/docs/login.php.** That URL is itself an old redirect and is also a source row for a different mapping (login.php), so it is a map conflict and a chain. Confirm the intended target. The new site has a /docs/auth/ page (200) as well as /docs/login/, so the owner should choose which one and map straight to it.
7. **Not redirected: /blog/33.html.** It still returns 200 on old.example, which leaves duplicate content live. Add a 301 to /blog/post-33/.

Once the rules are changed, re-record staging and re-run the check before launch.

## Next: broken links on the new site (8)

- /guides/deploy/ links to https://new.example/guides/rollback/, which does not exist. It is the only absolute link that breaks, and it is in a guide.
- /docs/setup/ and /guides/migrate/ link to a relative `install/`, which resolves to a missing path. Use /docs/install/.
- /about/ links to /about-us/team/, /blog/post-17/ to /docs/configuraton/ (typo), /blog/post-45/ to /blog/post-61/, /landing/spring-sale/ to /landing/spring-faq/, and /pricing/ to /docs/billing/#refunds, which is a fragment on a missing page. The new site has /docs/billing-faq/, so the owner should confirm whether that is the intended target.

Also note that the footer "Partner" link on every page goes to https://example.org/nowhere. It is an external placeholder, so it is outside the broken-link count, but it appears on every page and should be replaced with the real URL or removed. Links to /docs/install (without the trailing slash) are not counted as broken because they redirect to /docs/install/, but linking to the trailing-slash form avoids an extra hop.

## Then: orphaned pages (5)

These cannot be reached from the home page by following links:
- /blog/post-draft-q3/ (a draft that is live; remove it or set noindex)
- /docs/legacy-api/ and /guides/old-onboarding/ (old content; redirect them, or remove them)
- /landing/spring-sale/ and /landing/spring-terms/ (campaign pages; both link to a broken page or sit outside the navigation). Keep them if the campaign runs, but the sale page also has the broken /landing/spring-faq/ link.

## Lower priority: pages too deep (33)

Reachable pages more than three clicks from home. Most are blog posts, and the blog pagination causes it: /blog/ to page 2 to page 3 and so on, with posts 17 to 48 deeper still. Posts 41 to 48 are seven clicks away. Fix it by adding a category or archive index, linking related posts from each post, or listing recent posts on the home page, so that every post is within three clicks. Pages from the old site (such as /blog/post-30/ and /docs/) are reached quickly; the rest are not.

## Method

- Parsed every HTML file under site/ (except 404.html) for a, link, img, script, iframe, source and form links. External links were not requested.
- A link is broken if its target has neither a file nor an index.html. Trailing-slash cases were checked against the directory.
- Click depth is a breadth-first search from / using only internal links from reachable pages.
- Redirects were checked against responses.json: status, Location, each second hop, and the status of the mapped new URL.
