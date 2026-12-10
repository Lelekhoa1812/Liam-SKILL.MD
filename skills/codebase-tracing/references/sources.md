# Sources

Read this to see which documentation backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [Program Slicing (Weiser, IEEE Transactions on Software Engineering, 1984)](https://doi.org/10.1109/TSE.1984.5010248) | Following the statements that affect one value at one point, rather than reading the whole program, is enough to explain that value. The basis for tracing one request end to end. |
| [Git documentation: git rev-parse](https://git-scm.com/docs/git-rev-parse) | Naming the exact commit that notes and anchors refer to. |
| [Git documentation: git grep](https://git-scm.com/docs/git-grep) | Searching tracked files at a revision; the search named in an absence claim. |
| [Git documentation: git log, the -L option](https://git-scm.com/docs/git-log) and [git blame](https://git-scm.com/docs/git-blame) | Following a range of lines through history when an anchor has gone stale. |
| [Language Server Protocol specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) | Go-to-definition, find-references and go-to-implementation resolve names statically; they do not see string dispatch, injection bindings or runtime registration. |
| [Python documentation: trace](https://docs.python.org/3/library/trace.html) and [pdb](https://docs.python.org/3/library/pdb.html) | Observing which lines run and inspecting the stack at a breakpoint, to turn a read claim into a run claim. |
| [Python documentation: importlib.import_module](https://docs.python.org/3/library/importlib.html#importlib.import_module) | A module chosen by a string at runtime, one of the edges static reading cannot follow. |
| [Node.js documentation: debugging](https://nodejs.org/en/learn/getting-started/debugging) | Attaching a debugger to a local run to confirm a path. |
| [Go command documentation: generate](https://pkg.go.dev/cmd/go#hdr-Generate_Go_files_by_processing_source) | The `Code generated ... DO NOT EDIT.` header convention that marks generated files, and that generated output is rebuilt from a source. |
| [W3C Trace Context](https://www.w3.org/TR/trace-context/) | Propagating one trace identifier across services so a request can be followed through queues and remote calls. |
