# Platform architecture diagram for the engineering hires

I can build this as one self-contained HTML file for the wiki, but three things need settling first, because two of them change what the diagram shows, not just how it looks.

## Decisions needed before I build it

**Which cloud provider?** The component list does not name one. The official icon sets are provider-specific (AWS Architecture Icons, Azure architecture icons, Google Cloud icons), and the managed services map to different icons on each. "S3" suggests AWS, but I would confirm rather than assume. It also matters whether Kafka, Redis and Elasticsearch are self-hosted or bought as managed services, since that changes the icon and the ownership story for new hires.

**Will the wiki load external assets?** Google Fonts and an icon set pulled from a CDN need the wiki to allow external stylesheets, fonts and outbound requests. Many wikis strip `<script>` and `<style>` blocks or sandbox embedded HTML, and the page can look broken with no error. I would inline the icons as SVG and embed the font (or use a system font stack with a sensible fallback), so the file works in a locked-down wiki and offline. I would also check the current licence terms for the icon set before publishing it to the whole company.

**Is one picture the right format?** Around 25 components and 25 or so arrows on one canvas is hard to read on a screen, and new hires will struggle to follow the order flow. I would suggest one overview laid out in tiers (clients and edge, gateway and services, data, async messaging, external providers, platform), with the request path and the event flow shown distinctly, and a short caption per tier. If you want literally one picture, I can do that, but I would recommend the tiered layout so it stays legible.

## Gaps the diagram will expose

Working only from the description, I found several points that would leave a new engineer guessing:

- **Data stores.** Only two Postgres databases are named (users and orders), yet the brief says each service uses its own databases. Auth, payments, notification, search, inventory and recommendation have no stated store. Auth presumably keeps credentials or sessions, inventory needs stock levels, and payments needs transaction records. Are these in the existing databases, in Redis, or missing from the list?
- **Redis.** Which services use it, and for what (sessions, catalogue caching, rate limiting)? As written, it would float without connections.
- **Elasticsearch.** Nothing says what populates the index. It is probably fed from Kafka events or from a catalogue service, which is not in the list. The indexing path needs to be shown or the search box will look like it fills itself.
- **S3 and images.** Which service writes and reads the images? If the CDN serves images from S3, that is a common pattern and worth drawing explicitly.
- **Auth in the request path.** Does the gateway call the auth service on every request, or does it validate tokens locally? This changes the arrows and is a frequent question from new hires.
- **Payments callbacks.** Payment providers normally send webhooks back to the platform. If that exists, it needs an arrow into payments or orders. If it does not, the flow is one-way and that is worth knowing too.
- **Inventory and recommendation.** Inventory is called synchronously by the gateway and also consumes order events. That is valid, but it should be labelled so people do not read it as a single pattern.
- **Platform components.** CI/CD and monitoring each touch every service. Drawing one line per service would turn them into a mesh, so I would show them as a platform band with a single arrow each, and state in the caption what monitoring scrapes (services only, or also Kafka, Postgres and Redis).
- **CDN for the mobile app.** The brief routes mobile traffic through the CDN as well. That is fine for static assets, but API responses are usually not cached, so the caption should say so to avoid implying the CDN accelerates the API.

## Suggested next step

Once you confirm the cloud provider and answer the data-store and Redis questions, I will build the page as a single HTML file with inline SVG icons, one font with a fallback, the request path and event flow drawn in different styles, a legend, and a caption per tier. I will keep the file small enough to paste into the wiki and avoid internal hostnames or IP addresses in it.

I have not built the file or checked the icon licence terms. This answer is based only on the scenario text, so the questions above are the places where I would otherwise have to assume.
