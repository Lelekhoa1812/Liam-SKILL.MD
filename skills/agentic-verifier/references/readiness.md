# Readiness checks

The readiness check asks whether an AI agent can find a site or API, read it without running scripts, and use it without guessing. It makes read-only GET requests to one base URL, and one JSON-RPC `initialize` request only with `--probe-mcp`. It sends no credentials and tries no logins.

## Scoring

Each check gets one result:

| Result | Credit |
| --- | --- |
| pass | full |
| partial | half |
| fail | none |
| na | left out of the calculation |

Essential checks are worth 60 points, recommended checks 30, and bonus checks add up to 10. Each tier is the earned share of its available checks, so a missing check lowers the score only if it applies. The total is rounded half up and capped at 100.

## Checks

| Check | Tier | Passes when | Fix when it fails |
| --- | --- | --- | --- |
| `https` | essential | the site is served over HTTPS | serve every page over HTTPS and redirect HTTP |
| `reachable-home` | essential | the home page returns 200 | make the home page answer a plain GET |
| `content-in-html` | essential | the first HTML response holds at least 400 characters of visible text | server-render the main content, so readers without script support can read it |
| `honest-404` | essential | an unknown path returns 404 | stop serving the app shell for every path |
| `structured-errors` | essential | errors come back as JSON or problem JSON | return RFC 9457 problem JSON with a stable `code` and a `resolution` hint |
| `robots-txt` | recommended | robots.txt is served as text | publish robots.txt and state the crawling and agent policy |
| `sitemap` | recommended | sitemap.xml is a real sitemap, or robots.txt names one | publish a sitemap and list it in robots.txt |
| `llms-txt` | recommended | /llms.txt is served as text | publish a short plain-text map of the site and its most useful pages |
| `markdown-negotiation` | recommended | the home page returns text/markdown when asked | serve a markdown version of content pages for `Accept: text/markdown` |
| `canonical-url` | recommended | the home page declares a canonical link | add `<link rel="canonical">` |
| `mcp-endpoint` | recommended, only with `--probe-mcp` | /mcp answers initialize, or rejects it with WWW-Authenticate | answer MCP initialize, or refuse unauthenticated requests with a challenge |
| `structured-data` | bonus | the home page has JSON-LD | add schema.org JSON-LD for the organisation, product or articles |
| `agent-card` | bonus | /.well-known/agent-card.json is served as JSON | publish an A2A agent card if the site offers an agent |
| `oauth-metadata` | bonus | /.well-known/oauth-protected-resource is served as JSON | publish protected-resource metadata if the API uses OAuth |
| `openapi` | bonus | /openapi.json is served as JSON | publish an OpenAPI description of the public API |

## Reading a result

- A JSON check passes only when the response is JSON and not an HTML page. An app shell that answers every path with HTML does not count as an agent card or an OpenAPI file.
- A text check passes only for text. An app shell served as HTML does not count as robots.txt or llms.txt.
- `content-in-html` measures what arrives before any script runs. A single-page app that renders everything in the browser will fail it even when it works for people.
- The HTTPS check is partial for plain-HTTP targets. Tests on a local server therefore score 1 point lower than the same site on HTTPS.

## What the check cannot see

- Pages behind a login, a paywall or a bot challenge. The check sends no credentials, so it reports what an anonymous agent sees.
- Content that appears only after scripts run beyond the first response, or only after user interaction.
- Pages other than the home page, except the few paths listed above. The request budget is sixteen, and the check never crawls.
- Authorisation quality. A passing `structured-errors` check says the error format is right, not that access rules are right.

Treat the score as one signal about an agent's first contact with a site. It is not a security audit and not a ranking.
