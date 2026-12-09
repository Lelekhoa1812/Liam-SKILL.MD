# Platform architecture diagram for Monday

I can make a clear architecture diagram for the new engineering hires, but not in the form you asked for. Three parts of the request conflict with the stack-diagram rules (vendor icons, a Google Fonts load, and one picture of everything), and the single picture is over the limit for a readable diagram. I have not built anything yet. Below is what I would produce and the few questions I need answered first.

## What I would change, and why

**Cloud provider icon set.** I would use generic shapes (rounded boxes for services, a curved top line for data stores, parallel bars for queues, a dashed outline for external parties) and put the product name in each label, such as "Postgres (orders)", "Kafka" or "S3 bucket (images)". Official vendor icons carry licence terms, go stale after rebrands and add little beyond the label. If the audience needs to know the cloud provider, I would say so in the subtitle rather than on each box.

**Google Fonts.** The HTML will use a system font stack and load nothing. A font fetched from Google when the page is opened makes the file depend on a remote server, breaks offline and locked-down viewers, and tells a third party who opened it. A wiki page should be self-contained.

**One big picture.** There are 22 components. Past about 15 nodes a reader starts hunting for connections, and the builder refuses more than 15 by default. I would make one overview and three detail views, each linked from the overview, with the same names used everywhere.

## Proposed structure

I would group by layer, because that answers the onboarding question ("what sits where") best for new hires.

**Overview (about 7 boxes).** Clients (web app, mobile app), Edge (CDN, load balancer, API gateway), Services (the eight services), Data stores (both Postgres databases, Redis, Elasticsearch, S3), Messaging (Kafka), External providers (payment provider, email provider), and Platform tooling (CI/CD and monitoring). The edges between these are:

- Clients to Edge: "HTTPS requests" (request flow)
- Edge to Services: "API requests" (request flow)
- Services to Data stores: "reads and writes" (request flow)
- Services to Messaging: "order and user events" (async, both directions)
- Services to External providers: "payments, email" (request flow)
- Platform tooling to Services: "deploys" (dependency)
- Monitoring to Services: "scrapes metrics" (dependency)

CI/CD and monitoring apply to every service, so I would show them as single edges to the Services group rather than drawing a fan of 16 lines in a detail view.

**View 1: Request path (10 boxes).** Web app, mobile app, CDN, load balancer, API gateway, auth, user, orders, search, inventory. Request-flow edges: web app to CDN and mobile app to CDN ("HTTPS requests"), CDN to load balancer, load balancer to gateway, and gateway to each of auth ("token checks"), user ("user requests"), orders ("order requests"), search ("search queries") and inventory ("stock requests").

**View 2: Orders, payments and events (8 boxes).** Orders, payments, payment provider, Kafka, notification, inventory, recommendation, email provider. Edges: orders to payments ("payment requests"), payments to payment provider ("card charges"), orders to Kafka ("order events", async), Kafka to notification, inventory and recommendation ("order events", async), and notification to email provider ("order emails"). Inventory and recommendation are shown here as consumers, and the same boxes appear in View 1 with the same names.

**View 3: Data ownership (about 6 boxes).** User service, orders service, search service, Postgres (users), Postgres (orders), Elasticsearch, with edges "user records", "order records" and "search index" (request flow). Redis and S3 are held back until the questions below are answered (see point 1 and point 2).

Every label says what moves, and the legend explains the three edge kinds (solid for request flow, dashed for async events, dotted for dependency) and the generic shapes used.

## Questions to settle before building

These are the ones where a wrong guess would make the picture misleading, so I have not assumed answers.

1. **Redis.** Your brief says the services use their own databases and Redis, but not which ones. I will not draw Redis edges until you confirm which services use it. A guess would show connections that may not exist.
2. **S3 bucket for images.** Nothing says which service reads or writes it, or whether the CDN serves images from it. As it stands the node would have no connections, which the checker rejects. I need the service name, and whether the CDN or the clients read it directly.
3. **Mobile traffic.** As written, the mobile app reaches the gateway through the CDN and load balancer. That is unusual for API calls, so please confirm it is intended, because the request-path view depends on it.
4. **Monitoring scope.** I have drawn "scrapes metrics" to the services only. Confirm whether the gateway, Kafka and the databases are scraped too; if so I would add them to the overview.
5. **Auth data.** The auth service has no database or Redis listed. Confirm whether it has one, since the other services do.

## Delivery and checks

Once the questions are answered I would write one spec per view and build four HTML files (overview plus three views), each with a light and dark theme, then run the checker on each. The checker catches external references, unlabelled or unconnected nodes and stale labels, and does not prove the picture is clear, so I would also read each view in both themes before Monday. The wiki can host the four linked files. If you specifically need a single file, I would have to merge the four SVGs by hand following the drawing rules, which is more work and easier to get wrong, so I would suggest the linked set instead.

I have not run the builder or any command yet. Once you reply to the questions above, I can build the specs and the HTML files.
