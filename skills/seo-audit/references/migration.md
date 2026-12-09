# URL migrations

Covers a domain change, http to https, a subdomain moved into a folder, slug or folder restructures, and merging two sites. Links from other sites, bookmarks and old emails keep using the old URLs for years, so the redirects are permanent infrastructure, not a launch-week task.

## What goes wrong

- **Unmapped URLs.** The map was built from today's sitemap only, so old pages that still have inbound links return 404.
- **Everything to the home page.** Many unrelated pages redirected to one URL are treated as missing pages, and their signals are lost.
- **Temporary codes.** 302 or 307 tells engines the move may be undone, so they keep the old URL.
- **Chains.** http to https, then bare host to www, then old slug to new slug: three hops where one would do.
- **Loops.** Two rules that send URLs back and forth.
- **Staging settings at launch.** The new site launches still carrying the preview's `noindex` or a disallow-everything robots.txt.
- **Removed too soon.** Redirects deleted after a few months, or the old domain allowed to lapse, break every old link at once.

## Steps

1. **Inventory every old URL.** Combine the sitemap, the route tree or build output, analytics landing pages and search-console exports the owner provides, and URLs that other sites link to. Deduplicate.
2. **Map one to one.** Send each old URL to the new page that serves the same purpose. When nothing matches, use the closest broader category page; when the content is retired for good, answer 410 instead. Keep the map as a CSV with `old,new` columns in the repository.
3. **Check the map offline.** Record the expected responses (or a preview environment's real ones) in a JSON response map and run:

   ```sh
   python3 <skill-folder>/scripts/check_redirects.py --map redirects.csv --responses responses.json
   ```

   It also checks the map itself: duplicate sources, rows that redirect to themselves, and rows whose target is another row's source (a chain built into the map).
4. **Implement** in the host's own configuration (framework redirects, server or edge rules) with 301 or 308. Collapse protocol, host and path changes into one rule per URL.
5. **Cut over everything that writes absolute URLs:** canonicals, sitemap, internal links, structured data, social cards and locale alternates all use the new URLs. Internal links should point at final URLs, not at redirects.
6. **Check live after deploy**, with the owner's agreement and the hosts they name:

   ```sh
   python3 <skill-folder>/scripts/check_redirects.py --map redirects.csv --base https://<old-host> --live --allow-host <old-host> --allow-host <new-host>
   ```

   It sends HEAD requests (GET when HEAD is refused), follows each redirect by hand, and never contacts a host that is not on the allowed list.
7. **Owner actions.** For a domain change, the owner verifies both domains in their search console and uses its change-of-address tool, and submits the new sitemap. Give them the steps; do not do it for them.
8. **Watch.** Indexed counts for the new URLs should rise as the old ones fall over several weeks. If the new count does not move after two weeks, look for a crawl blocker before anything else.
9. **Keep the redirects** for at least a year, and keep the old domain registered for as long as anyone may link to it.

## Response map format

```json
{
  "https://old.example/blog/1": {"status": 301, "location": "https://new.example/articles/first-post"},
  "https://new.example/articles/first-post": {"status": 200}
}
```

Keys are absolute URLs, or paths resolved against `--base`. `location` may be relative; it is resolved against the request URL, as a browser would. A URL with no entry is reported as unknown rather than guessed.
