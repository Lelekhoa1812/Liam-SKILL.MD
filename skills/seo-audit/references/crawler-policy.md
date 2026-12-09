# Crawler policy, including AI crawlers

Which bots may read the site is a business decision with real costs either way. Lay out the options and the trade-offs, then let the owner choose and record the choice. Do not block or allow AI crawlers on your own initiative.

## The three kinds of AI access

| Kind | What it does | Cost of blocking |
| --- | --- | --- |
| Training crawlers | Collect pages to train future models | Content is not used for training; little effect on today's traffic |
| Search or answer crawlers | Index pages so an AI product can cite and link them | Pages stop appearing as cited sources in that product's answers |
| User-triggered fetchers | Fetch one page because a person asked an assistant about it | The assistant cannot read the page for that person; some of these do not consult robots.txt at all |

Several operators publish separate user-agent tokens for each kind, so a site can refuse training and still allow answer crawling. Some tokens are robots.txt switches only: no crawler sends them, and they control how already-crawled content is used. Tokens and their meaning change, so read each operator's current crawler documentation before writing rules, and date the check in the report.

Examples of published tokens, to confirm against current documentation: `GPTBot`, `OAI-SearchBot` and `ChatGPT-User`; `ClaudeBot`, `Claude-SearchBot` and `Claude-User`; `PerplexityBot` and `Perplexity-User`; `Google-Extended` and `Applebot-Extended` (usage controls, not separate crawlers); `CCBot` (an open web archive used by many training sets).

## Questions for the owner

Ask in one message, using your agent's structured question tool if it has one (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); otherwise ask in chat:

1. Should the site's content be available for model training? (yes, no, only some sections)
2. Should AI search and answer products be able to cite and link the site? (usually yes for marketing and documentation sites)
3. Are there sections that must not be copied at all? Those need authentication or rate limits, not robots.txt.

## Rules

- **Keep search crawlers allowed.** A default-deny robots.txt that allows one engine removes the site from every other engine and from AI products that draw on them.
- **robots.txt is a request, not access control.** Well-behaved crawlers follow it; others do not. Content that must stay private needs authentication.
- **Verify a crawler before trusting its user agent.** Use reverse DNS with a forward lookup, or the operator's published IP ranges. Anyone can send a crawler's user-agent string.
- **Never cloak.** Crawlers and people get the same content. No hidden text aimed at AI systems, no different page by user agent, no fake gate page for bots.
- **Firewall and bot-challenge rules belong to the owner.** A challenge page served to a search crawler hides the site as surely as a disallow. Report what you see; do not change the rules.

## Example robots.txt for "allow search and answers, refuse training"

```text
User-agent: *
Allow: /
Disallow: /admin/

User-agent: GPTBot
Disallow: /

User-agent: ClaudeBot
Disallow: /

User-agent: CCBot
Disallow: /

User-agent: Google-Extended
Disallow: /

Sitemap: https://<production-host>/sitemap.xml
```

This is a shape to adapt, not a recommendation. Confirm every token against current documentation and the owner's answers before shipping it. Report the final file and, for each crawler, whether it is allowed.
