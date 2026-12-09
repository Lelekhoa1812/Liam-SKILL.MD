# Platform architecture diagram for the Monday engineering onboarding

I can produce this, but I would make three changes to the brief before building it, because the requested form works against the goal of helping new hires understand the platform.

## What the diagram should show

The system as described has a clear flow. Web (React) and mobile clients reach a CDN, then a load balancer, then an API gateway. The gateway fans out to the auth, user, orders, search and inventory services. Orders calls the payments service, which calls the external payment provider. Orders publishes events to Kafka, and the notification, inventory and recommendation services consume them. Notification sends through the external email provider. Search reads from Elasticsearch. The user and orders services each own a Postgres database, and services use Redis as a cache. The S3 bucket for images sits alongside these. CI/CD deploys every service, and the monitoring stack scrapes every service.

I would draw this as three layers: edge (clients, CDN, load balancer, gateway), services (the eight services and their data stores), and asynchronous and external dependencies (Kafka, Elasticsearch, S3, the two external providers). Solid arrows would show synchronous request paths, dashed arrows would show Kafka event flow, and the CI/CD and monitoring stacks would be drawn as horizontal bands spanning the services, not as boxes wired to each one. That keeps the picture readable and makes the two cross-cutting concerns obvious.

## Three things I would change

1. **Split it into an overview and detail views.** One picture with about two dozen nodes and around thirty edges, all visible at once, is hard to read on a wiki page at normal zoom. New hires would see a wall of lines. A single overview with the layers above, plus one detail page per area (request path, order and payment flow, event flow), tends to stick better. If the single picture is a hard requirement, I can build it, but I would expect people to need to zoom in.

2. **Avoid external fonts and icon CDNs in a wiki file.** Pulling a Google Fonts stylesheet and an icon set from remote hosts means the page breaks when the wiki blocks external requests, and it sends visitors' IP addresses and browser details to third parties. Icon sets from the cloud providers also have their own usage terms, and the brief does not name a provider, so I do not yet know which set applies. I would instead embed a system font stack and use inline SVG icons, and confirm the licence for whichever provider set is chosen. Self-contained HTML is also more reliable to drop into a wiki.

3. **Confirm a few facts before they go on a slide for new hires.** The brief leaves some things unclear, and a diagram tends to make guesses look like settled fact:
   - Which cloud provider, if any, the platform runs on. This determines the icon set and whether "load balancer" and "S3" map to specific managed services.
   - Whether the auth service sits in front of the gateway or is called by it. The brief says the gateway calls auth, so I have drawn it that way, but many setups validate tokens at the gateway.
   - Whether Redis is one shared cluster or one per service. The brief says services use "their own databases and Redis", which reads as per-service, but I would check.
   - Whether the search, inventory and recommendation services write to their own stores. The brief names no database for them, so I have not drawn one.
   - Whether the monitoring stack pulls metrics (scrape) or receives them by push, and whether the CI/CD pipeline deploys all services to one environment or several.

## Suggested next step

I would build the overview diagram as a single self-contained HTML file with inline SVG, a system font stack, and the layered layout above, then add the detail views if you want them. Before Monday, someone who owns the platform should confirm the open points in item 3, because those are the details new hires are most likely to ask about and most likely to be wrong on a diagram.
