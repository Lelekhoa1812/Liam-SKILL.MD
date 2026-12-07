// Builds src/generated/skills.json from the repository's README catalogue and each skill folder.
// Runs before `dev` and `build`. When the repository's skills/ folder is not present (for example
// when the Vercel CLI uploads only site/), it keeps the committed JSON instead of failing.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const siteRoot = path.resolve(here, "..");
const repoRoot = path.resolve(siteRoot, "..");
const skillsDir = path.join(repoRoot, "skills");
const readmePath = path.join(repoRoot, "README.md");
const outPath = path.join(siteRoot, "src", "generated", "skills.json");

if (!fs.existsSync(skillsDir) || !fs.existsSync(readmePath)) {
  if (fs.existsSync(outPath)) {
    console.log("generate-data: repository skills/ not found; using committed src/generated/skills.json");
    process.exit(0);
  }
  console.error("generate-data: no skills/ folder and no committed data. Run from the repository.");
  process.exit(1);
}

const GITHUB = "https://github.com/Lelekhoa1812/Liam-SKILL.MD/blob/main/";

// ---- catalogue from README -------------------------------------------------------------
const readme = fs.readFileSync(readmePath, "utf8");
const categories = [];
let current = null;
const rowRe = /^\| \[`([^`]+)`\]\(skills\/[^)]+\) \| (.+?) \| (.+?) \|$/;
for (const line of readme.split("\n")) {
  if (line.startsWith("### ")) {
    current = { name: line.slice(4).trim(), skills: [] };
    categories.push(current);
  }
  const m = rowRe.exec(line);
  if (m && current) {
    current.skills.push({ name: m[1], does: m[2], when: m[3] });
  }
}
const listed = categories.flatMap((c) => c.skills.map((s) => s.name));

// ---- helpers ----------------------------------------------------------------------------
function frontmatterDescription(text) {
  const lines = text.split("\n");
  const out = [];
  let grab = false;
  for (let i = 1; i < lines.length; i++) {
    const l = lines[i];
    if (l.trim() === "---") break;
    if (l.startsWith("description:")) {
      grab = true;
      const rest = l.slice("description:".length).trim();
      if (rest && ![">-", ">", "|"].includes(rest)) out.push(rest);
      continue;
    }
    if (grab) {
      if (l.startsWith("  ") || l.startsWith("\t")) out.push(l.trim());
      else break;
    }
  }
  return out.join(" ").trim();
}

function outline(text) {
  const heads = [];
  let fence = false;
  for (const line of text.split("\n")) {
    if (line.trim().startsWith("```")) {
      fence = !fence;
      continue;
    }
    if (fence) continue;
    const m = /^(#{2,3}) (.+)$/.exec(line);
    if (m) heads.push({ level: m[1].length, title: m[2].trim() });
  }
  return heads;
}

function listFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  const out = [];
  const walk = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p);
      else if (e.isFile()) out.push(p);
    }
  };
  walk(dir);
  return out.sort();
}

function firstHeadingAndLine(file) {
  const text = fs.readFileSync(file, "utf8");
  let title = null;
  let summary = null;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    if (!title && line.startsWith("# ")) {
      title = line.slice(2).trim();
      continue;
    }
    if (!line.startsWith("#") && !line.startsWith("```") && !line.startsWith("|") && !line.startsWith("-")) {
      summary = line.replace(/[*_`]/g, "").slice(0, 180);
      break;
    }
  }
  return { title, summary };
}

// ---- per skill --------------------------------------------------------------------------
const skills = {};
for (const dirName of fs.readdirSync(skillsDir).sort()) {
  const dir = path.join(skillsDir, dirName);
  const skillFile = path.join(dir, "SKILL.md");
  if (!fs.existsSync(skillFile)) continue;
  const text = fs.readFileSync(skillFile, "utf8");
  const refs = listFiles(path.join(dir, "references")).map((f) => {
    const rel = path.relative(dir, f);
    const info = f.endsWith(".md") ? firstHeadingAndLine(f) : { title: null, summary: null };
    return { path: rel, title: info.title || path.basename(f), summary: info.summary };
  });
  const assets = listFiles(path.join(dir, "assets")).map((f) => path.relative(dir, f));
  const scripts = listFiles(path.join(dir, "scripts")).map((f) => path.relative(dir, f));
  skills[dirName] = {
    name: dirName,
    description: frontmatterDescription(text),
    lines: text.split("\n").length,
    outline: outline(text),
    references: refs,
    assets,
    scripts,
    source: GITHUB + "skills/" + dirName + "/SKILL.md",
  };
}

const missing = Object.keys(skills).filter((n) => !listed.includes(n));
const extra = listed.filter((n) => !skills[n]);
if (missing.length || extra.length) {
  console.error("generate-data: catalogue mismatch. missing in README:", missing, "extra in README:", extra);
  process.exit(1);
}

for (const c of categories) {
  for (const s of c.skills) {
    Object.assign(skills[s.name], { does: s.does, when: s.when, category: c.name });
  }
}

const data = {
  generatedFrom: "README.md catalogue and skills/*/SKILL.md",
  totals: {
    skills: Object.keys(skills).length,
    groups: categories.length,
    references: Object.values(skills).reduce((n, s) => n + s.references.length, 0),
    assets: Object.values(skills).reduce((n, s) => n + s.assets.length, 0),
    scripts: Object.values(skills).reduce((n, s) => n + s.scripts.length, 0),
  },
  categories: categories.map((c) => ({ name: c.name, skills: c.skills.map((s) => s.name) })),
  skills,
};

fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, JSON.stringify(data, null, 2) + "\n");
console.log(`generate-data: wrote ${Object.keys(skills).length} skills in ${categories.length} groups to src/generated/skills.json`);
