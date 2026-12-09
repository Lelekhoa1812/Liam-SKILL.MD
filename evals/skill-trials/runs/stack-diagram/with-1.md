# Platform architecture diagram for Monday's engineering onboarding

I can make this for the wiki, but not in the form you asked for. Three parts of the brief conflict with the stack-diagram rules, and one conflicts with how the builder works. Here is what I would do instead.

## What I can't do as asked

**One big picture of everything.** You listed 23 components. The builder refuses more than 15 nodes by default, and the guidance is to keep one view to about 12. Past that, the reader starts hunting for connections rather than understanding them. The fix is an overview plus a few detail views, not one crowded picture. The overview still gives new hires the whole platform at a glance.

**The official cloud provider icon set.** The skill uses generic shapes (service, store, queue, actor, external) rather than vendor logos or trademarked icon sets. Logos carry licence terms, go stale with rebrands and add nothing the label does not already say. If the product matters, name it in the label, for example "Postgres (orders)" or "Kafka", and the shape will carry the role.

**Google Fonts.** The file has to load nothing when opened: no web fonts, scripts, stylesheets or images from a CDN. A remote load also tells the host who opened the page, and the wiki copy may be read offline or in a locked-down viewer. The builder uses a system font stack. That is deliberately plain, and it reads well in both light and dark themes.

Everything else you asked for works: a single self-contained HTML file per view, ready to drop into the wiki.

## Proposed set of views

**1. Overview (about 7 nodes).** One node per group, so the whole platform fits on one screen:

- Clients (web app, mobile app)
- Edge (CDN, load balancer, API gateway)
- Services (auth, user, orders, payments, notification, search, inventory, recommendation)
- Data (Postgres for users, Postgres for orders, Redis, Elasticsearch, S3)
- Kafka
- External providers (email, payment)
- Delivery and operations (CI/CD, monitoring)

Main edges, with kinds:

- Clients to Edge: flow, "HTTPS requests"
- Edge to Services: flow, "API calls"
- Services to Data: flow, "reads and writes"
- Services to Kafka: async, "order events"
- Kafka to Services: async, "order events" (consumers)
- Services to External providers: flow, "payments and emails"
- Delivery to Services: dependency, "deploys"
- Delivery and operations to Services: dependency, "scrapes metrics" (monitoring)

Because the overview is one node per group, the CI/CD and monitoring edges go to the Services group as one line each, not 16 separate lines.

**2. Request path (about 13 nodes).** Web app, mobile app, CDN, load balancer, API gateway, auth, user service, search service, inventory service, Postgres (users), Redis, Elasticsearch, and the orders service shown as an external node at the edge of the view. Flow edges go left to right: clients to CDN to load balancer to gateway, then out to the services.

**3. Orders and events (about 10 nodes).** Gateway (external), orders service, payments service, payment provider (external), Postgres (orders), Kafka, notification service, email provider (external), inventory service, recommendation service. Flow edges run the checkout path: orders to payments to the payment provider, and orders to Postgres (orders). Orders publishes to Kafka (async), and Kafka feeds notification, inventory and recommendation (async). Notification sends through the email provider.

Use the same names for the same things in every view, and link the views from the overview's description.

## Things I have had to assume or need you to confirm

- **S3 bucket for images.** You did not say what reads or writes it. As it stands it would be an unconnected node, which the checker fails. I have not invented a connection. Who uses it, and how?
- **Redis.** You said services "use their own databases and Redis", but not which services use Redis. I have left it unattached until you confirm.
- **Recommendation service.** It consumes order events, but you did not say how its output reaches users. I have shown only the consume edge.
- **Edge labels.** Labels such as "HTTPS requests", "API calls" and "order events" describe what moves, but I have not specified protocols or payload contents. Please check them against the real system before the Monday session.
- **Monitoring and CI/CD.** I have assumed monitoring scrapes services (arrow from monitoring to services) and CI/CD deploys them. If you want those drawn per service, that belongs in a separate operations view.

## Delivery steps

1. Write one spec JSON per view, with the same node and group names across them.
2. Build each to a self-contained HTML file and check it with the checker against its spec. The checker lists any external reference, unlabelled or unconnected node, and stale label.
3. Open each one in light and dark themes, and read the picture as a newcomer would. Reorder nodes or split the view if labels crowd or lines tangle.
4. Hand over the HTML files and their specs, so later changes are rebuilds rather than redraws.

I have not built anything yet. Once you confirm the S3, Redis and recommendation points, I can write the specs and run the builds.
