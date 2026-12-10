# Where static reading breaks

Read this when a trace reaches a call, lookup or registration you cannot follow by reading, or before you claim that something has no callers. Static reading follows names. Each mechanism below connects code by something other than a name the caller writes, so go-to-definition, find-references and text search miss the edge or find the wrong one.

The rule in every case: find the place where the connection is made, cite it, and confirm the connection with a run when the answer matters. If you cannot, write the edge down as `[inferred]` or `[open]`; never fill the gap with the most plausible function name.

## Contents

- Mechanisms and how to resolve them
- Confirming an edge by running
- Writing it down

## Mechanisms and how to resolve them

| Mechanism | Why reading misses it | Find it by reading | Confirm it by running |
| --- | --- | --- | --- |
| Routing tables, route decorators, file-based routes | The URL-to-handler link lives in a decorator, a table or a folder layout; the handler has no caller in the code | Where the router is built and mounted; the prefix each mount adds; middleware applied per mount | Print or dump the route table at startup; send one request and watch the handler log |
| Dependency injection containers | The caller names an interface; the container picks the class | Container bindings, module or provider registrations, profile or environment conditions on bindings | Log the concrete type at the call site; ask the container for the binding in a test |
| Interfaces, virtual methods, callbacks | Several implementations; the one used depends on the object built earlier | Every implementation (find-implementations), then where the object is constructed on this path | Breakpoint at the call site; print the runtime type |
| Reflection, string dispatch, dynamic import | The target is a string: a lookup by attribute name, a class loaded by name, a module imported from a variable | The table, config file or database column that supplies the string; every value it can hold | Log the resolved name; query the data that supplies it (read-only) |
| Plugin and extension registries | Plugins register themselves at import or install time | Package manifest entry points, registry `register` calls, plugin folders scanned at startup | List the registry contents at startup |
| Generated code | The source of truth is a schema or template; the output may be stale, absent from the repo, or rebuilt in CI | The generator command (build file, package script, `go generate` line), its input schema, and whether output is committed | Regenerate in a scratch copy and diff with what is committed |
| Feature flags | Both branches exist in code; the value comes from a flag service, a file per environment or a database | The flag's default in code, then each environment's override, then who can change it at runtime | Read the flag value from the running environment (with permission), or force it in a local run |
| Environment and configuration | Defaults in code differ from what deployment sets; several config files merge in an order | The load order (defaults, file, environment variables, command-line flags) and each environment's values | Print the effective config at startup in a local run |
| Middleware, interceptors, decorators, aspects | Code runs before and after the handler without being called from it | The pipeline or chain registration and its order; decorators stacked on the function | Breakpoint in the handler and read the stack |
| ORM hooks, signals, database triggers | A save fires code nobody calls by name; a trigger runs inside the database | Model lifecycle hooks, signal receivers, migration files that create triggers | Enable statement logging in a local database; watch what one save does |
| Queues, events, pub/sub | The producer names a topic, not a consumer; consumers may live in another repository | Topic or queue names in producer and consumer config; retry and dead-letter settings; who owns the result | Publish one message locally and watch which consumer picks it up |
| Scheduled jobs | The trigger is a cron line in deploy config, a scheduler table or the platform | Cron files, scheduler registrations, CI or platform schedule config | The scheduler's own list of jobs; a manual run of the job locally |
| Background workers and retries | Work runs later, maybe twice, maybe on another version of the code | Where the job is persisted, who claims it, retry limits, what happens on final failure | Run the worker locally against one enqueued job |
| Metaprogramming, macros, monkeypatching | The code that runs is built or replaced at load time | Macro definitions, `method_missing` or `__getattr__` style hooks, patching in startup or test setup | Inspect the object at runtime; print the resolved method |
| Build-time conditionals | Code is compiled in or out by build tags, preprocessor flags or bundler conditions | Build tags, `#if` blocks, bundler define and alias settings for the target you care about | Build the target and check what was included |
| Several binaries or services in one repository | The same module is linked into different processes with different config | Each build target, container command and Procfile line (`scripts/entry_points.py` lists them) | Start the process you care about and read its startup log |

`scripts/entry_points.py` lists the dynamic markers it can recognise under `dynamic` and generated files under `generated`. Treat that list as a set of places to look, not as a complete inventory: reflection can be spelled many ways.

## Confirming an edge by running

Prefer the cheapest observation that settles the question:

1. An existing test that goes through the edge, run with logging turned up.
2. A breakpoint or a temporary log line in a local run, removed afterwards.
3. A trace or profile of one request in a local or disposable environment, for example the language's own tracer or a debugger.
4. Startup output that lists routes, bindings, registries or effective config.

Running code against shared or production systems, reading production data, or changing a flag in a shared environment needs the user's yes first: ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat and wait. Reason: a trace is research, and research should not change what other people are relying on.

## Writing it down

Every dynamic edge gets a line in the notes under "Where static reading breaks", with the anchor to where the connection is made:

- `[read]` when you found where the connection is made and it has one possible target.
- `[run]` when you watched it resolve.
- `[inferred]` when you chose the likely target by reasoning, with the check that would confirm it.
- `[open]` when the value that decides it lives somewhere you cannot see (a production database, another repository, a secret store).
