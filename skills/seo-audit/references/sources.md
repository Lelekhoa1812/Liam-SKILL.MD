# Sources

Read this to check which official documentation backs a rule or a number before quoting it to an owner. Rules were written in the skill's own words. Search engines change their documentation often; re-read the page before quoting a limit in a client report.

| Source | Backs |
| --- | --- |
| [RFC 9309: Robots Exclusion Protocol](https://www.rfc-editor.org/rfc/rfc9309) | robots.txt location per host, scheme and port; rules are requests, not access control; handling of unreachable robots.txt |
| [RFC 9110: HTTP Semantics, section 15.4](https://www.rfc-editor.org/rfc/rfc9110#section-15.4) | Meaning of 301, 302, 303, 307 and 308; permanent versus temporary redirects |
| [Google Search Central: robots.txt introduction](https://developers.google.com/search/docs/crawling-indexing/robots/intro) | robots.txt controls crawling, not indexing; a blocked URL can still be indexed without its content |
| [Google Search Central: block indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing) | Robots meta tag and `X-Robots-Tag` header; `noindex` is only seen if the page can be crawled |
| [Google Search Central: HTTP status codes and network errors](https://developers.google.com/search/docs/crawling-indexing/http-network-errors) | Soft 404s; 5xx and 429 slow crawling; redirect hops followed (up to ten) |
| [Google Search Central: redirects](https://developers.google.com/search/docs/crawling-indexing/301-redirects) | Permanent server-side redirects as the strongest signal; temporary redirects keep the old URL |
| [Google Search Central: site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) | Mapping every old URL; updating internal links, canonicals and sitemaps; keeping redirects for at least a year |
| [Google Search Central: consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) | Canonicals are hints; agreement between canonicals, links, sitemaps and redirects |
| [Google Search Central: build a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) | 50,000 URLs or 50 MB uncompressed per file; absolute canonical URLs; accurate `lastmod` |
| [sitemaps.org protocol](https://www.sitemaps.org/protocol.html) | Sitemap and sitemap index format |
| [Google Search Central: JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics) | Rendering is deferred; server-rendered content is safer |
| [Google Search Central: crawlable links](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) | Only `<a href>` links with resolvable URLs are followed; anchor text guidance |
| [Google Search Central: localised versions](https://developers.google.com/search/docs/specialty/international/localized-versions) | `hreflang` self-reference, return links and `x-default` |
| [Google Search Central: title links](https://developers.google.com/search/docs/appearance/title-link) and [snippets](https://developers.google.com/search/docs/appearance/snippet) | Unique descriptive titles; descriptions are suggestions that may be replaced |
| [Google Search Central: structured data general guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) | Markup must match visible content; no misleading markup; self-serving review limits |
| [schema.org validator](https://validator.schema.org/) | Validating structured data independent of one engine |
| [Google Search Central: spam policies](https://developers.google.com/search/docs/essentials/spam-policies) | Cloaking, doorway pages, link spam, hidden text, keyword stuffing, scaled content abuse, sneaky redirects |
| [Google Search Central: crawl budget for large sites](https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget) | Server speed and errors change crawl rate; crawl budget matters mainly for large sites |
| [Google Search Central: verifying crawlers](https://developers.google.com/search/docs/crawling-indexing/verifying-googlebot) | Reverse and forward DNS checks and published IP ranges |
| [Google Search Central: common crawlers](https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers) | `Google-Extended` as a usage token rather than a separate crawler |
| [OpenAI: crawlers and user agents](https://platform.openai.com/docs/bots) | Separate tokens for training, search and user-triggered fetches |

## Known gaps

- The other AI crawler tokens in `crawler-policy.md` are listed as examples from operators' published documentation; their pages were not re-fetched while writing. Confirm each before writing rules.
- "About three clicks" for money pages, the 50 to 60 character title guide, and the grading table are the skill's practical defaults, not limits set by any source.
