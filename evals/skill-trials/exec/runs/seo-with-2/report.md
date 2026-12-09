# Pre-launch SEO audit: new.example and old.example retirement

Scope: link structure of site/ (404.html excluded), the 90 rows in redirects.csv checked against responses.json, and the built pages' internal links. No network requests were made, and site/, redirects.csv and responses.json were not changed. Not checked: titles, descriptions, canonicals, robots and noindex, sitemaps, structured data, speed, and the live hosts. The redirect results come from yesterday's staging recording, so re-run the check against the live hosts after launch.

## Fix first

1. **Redirect loop on /guides/deploy.html.** The old URL bounces between .html and the trailing-slash form and never reaches the new page. Visitors and crawlers get an error, and any links to it are lost. Point the old URL straight at https://new.example/guides/deploy/.
2. **/guides/scaling.html maps to a 404.** The target /guides/scale/ does not exist on the new site; the page is at /guides/scaling/. Correct the map row so the target is https://new.example/guides/scaling/, then confirm it returns 200.
3. **/docs/webhooks.php sends visitors to the home page.** A redirect to the home page hides the missing page and loses the topic. Map it to https://new.example/docs/webhooks/ (the page exists and returns 200).
4. **Temporary redirects (302 and 307).** /blog/7.html and /docs/cli.php will not pass signals to the new URLs. Change them to 301 (or 308).
5. **Chains.** /blog/12.html goes to an http:// address before https (the http hop is a 308); /docs/install.php goes through the old host's trailing-slash URL; /docs/auth.php goes to /docs/login.php, which is itself a redirect, and that target is another row's source. Point each row straight at its new https URL.
6. **/blog/33.html still serves a page (200).** Both the old and new copies would be live, which invites duplicate content. Add a 301 to https://new.example/blog/post-33/ at cutover.
7. **Broken links on the new site (7).** Most important is the /pricing/ link to /docs/billing/#refunds, since /docs/billing/ does not exist. Also fix /about/ (links to /about-us/team/), /docs/setup/ (relative "install/" resolves to a missing page), the deploy and rollback link on /guides/deploy/, /landing/spring-sale/ (links to /landing/spring-faq/), and the typo /docs/configuraton/ on /blog/post-17/ and the link to /blog/post-61/ on /blog/post-45/.
8. **Unreachable pages (5).** /blog/post-draft-q3/, /docs/legacy-api/ and /guides/old-onboarding/ have no inbound links. /landing/spring-sale/ is also unlinked, and /landing/spring-terms/ is only linked from it. Decide each one before launch: remove drafts and retired pages, or keep a campaign page out of the sitemap and out of search with noindex if it must stay. Do not publish a draft.
9. **Click depth on the blog (33 pages more than 3 clicks from home).** The blog index links to pages 2 to 6 in a chain, so posts 17 onward sit at depths 4 to 7 and posts 41 to 48 are seven clicks away. Link more posts directly from the blog index, add related-post links, or add a sitemap so crawlers can reach them.

Why this order: the redirect problems decide whether search and bookmarks survive old.example being retired, so they come first. Broken links and unreachable pages are on-site defects that limit how the new pages are found. Depth is a long-term crawl issue and matters least, but it is quick to fix once the blog index is changed.

Note: the link-check script treats the <base href="/docs/"> on /guides/migrate/ correctly, so its "install/" link is not broken.
