// Removes debug files that the Workflow build writes next to its route output. They embed the absolute path of the
// machine that built the app, so they must not sit in the working tree where the repository checks would find them.
import { readdirSync, rmSync, statSync } from "node:fs";
import { join } from "node:path";

const roots = [join(import.meta.dirname, "..", "app", ".well-known", "workflow")];

function walk(dir) {
  let removed = 0;
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) removed += walk(full);
    else if (entry.endsWith(".debug.json")) {
      rmSync(full);
      removed += 1;
    }
  }
  return removed;
}

let total = 0;
for (const dir of roots) {
  try {
    total += walk(dir);
  } catch {
    // The directory only exists after a build that uses the Workflow runtime.
  }
}
console.log(`clean-build-debug: removed ${total} debug file(s)`);
