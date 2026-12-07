// Builds src/generated/knowledge.json: the full skill knowledge the planner reasons over.
//
// Source of truth: ../../skills/<name>/SKILL.md and its references/ folder in this repository.
// When that folder is absent (for example when this app is deployed on its own), the committed
// knowledge.json is kept as is, so the build never fails for lack of the repo.

import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parse as parseYaml } from "yaml";

const here = dirname(fileURLToPath(import.meta.url));
const appRoot = resolve(here, "..");
const skillsDir = resolve(appRoot, "..", "..", "skills");
const outFile = join(appRoot, "src", "generated", "knowledge.json");

// Keep the bundle a sane size: the planner never needs binary or very large assets.
const MAX_REFERENCE_CHARS = 60_000;

function parseFrontmatter(text) {
  // A real YAML parser: descriptions may be block scalars (">-", "|") spanning several lines.
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text);
  if (!match) return {};
  const data = parseYaml(match[1]);
  return data && typeof data === "object" ? data : {};
}

function listFiles(dir, base = dir) {
  const out = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...listFiles(full, base));
    else out.push(full);
  }
  return out;
}

function buildFromRepo() {
  const names = readdirSync(skillsDir).filter((name) => {
    const dir = join(skillsDir, name);
    return statSync(dir).isDirectory() && existsSync(join(dir, "SKILL.md"));
  });
  names.sort();
  const skills = names.map((name) => {
    const dir = join(skillsDir, name);
    const skillMd = readFileSync(join(dir, "SKILL.md"), "utf8");
    const fm = parseFrontmatter(skillMd);
    const refDir = join(dir, "references");
    const references = existsSync(refDir)
      ? listFiles(refDir)
          .filter((file) => file.endsWith(".md"))
          .sort()
          .map((file) => {
            const text = readFileSync(file, "utf8");
            return {
              path: relative(dir, file),
              chars: text.length,
              text: text.length > MAX_REFERENCE_CHARS ? text.slice(0, MAX_REFERENCE_CHARS) + "\n[truncated]" : text,
            };
          })
      : [];
    const scripts = existsSync(join(dir, "scripts"))
      ? listFiles(join(dir, "scripts")).map((file) => relative(dir, file))
      : [];
    return {
      name: fm.name || name,
      description: fm.description || "",
      lines: skillMd.split(/\r?\n/).length,
      skillMd,
      references,
      scripts,
    };
  });
  const digest = createHash("sha256");
  for (const skill of skills) {
    digest.update(skill.name);
    digest.update(skill.skillMd);
    for (const ref of skill.references) digest.update(ref.path + ref.text);
  }
  return {
    version: digest.digest("hex").slice(0, 16),
    source: "skills/ in Liam-SKILL.MD",
    skillCount: skills.length,
    skills,
  };
}

if (existsSync(skillsDir)) {
  const knowledge = buildFromRepo();
  mkdirSync(dirname(outFile), { recursive: true });
  writeFileSync(outFile, JSON.stringify(knowledge));
  console.log(`knowledge: ${knowledge.skillCount} skills, version ${knowledge.version}`);
} else if (existsSync(outFile)) {
  const committed = JSON.parse(readFileSync(outFile, "utf8"));
  console.log(`knowledge: skills/ not found, keeping committed bundle (${committed.skillCount} skills, version ${committed.version})`);
} else {
  console.error("knowledge: neither skills/ nor a committed bundle exists");
  process.exit(1);
}
