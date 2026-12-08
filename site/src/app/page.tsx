import Link from "next/link";
import Catalogue, { type CatalogueGroup } from "@/components/Catalogue";
import HeroSceneLoader from "@/components/HeroSceneLoader";
import { allSkills, categories, explainedSkills, getSkill, totals } from "@/lib/data";

const GITHUB = "https://github.com/Lelekhoa1812/Liam-SKILL.MD/blob/main/";

export default function Home() {
  const groups: CatalogueGroup[] = categories.map((c) => ({
    name: c.name,
    skills: c.skills.map((n) => {
      const s = getSkill(n)!;
      return {
        name: s.name,
        does: s.does,
        when: s.when,
        description: s.description,
        lines: s.lines,
        references: s.references.length,
        assets: s.assets.length,
        scripts: s.scripts.length,
        explained: explainedSkills().includes(s.name),
        source: s.source,
      };
    }),
  }));
  const explained = explainedSkills();

  return (
    <main id="main">
      <section className="hero">
        <div className="wrap hero-grid">
          <div className="hero-copy">
          <p className="kicker data">Agent skills · {totals.skills} skills</p>
          <h1>Skills that stop coding agents repeating the same mistakes</h1>
          <p className="lede">
            A portable library of {totals.skills} skills for Claude Code, Codex, Cursor and OpenCode. Each one is a folder
            with a short instruction file, and each one loads only when a request matches what it is for.
          </p>
          <div className="actions">
            <a className="btn primary" href="#install">
              Install the skills
            </a>
            <a className="btn" href="#catalogue">
              Browse the catalogue
            </a>
          </div>
          </div>
          <HeroSceneLoader />
        </div>
      </section>

      <section id="principles">
        <div className="wrap">
          <h2>What every skill promises</h2>
          <ul className="rows">
            <li>
              <strong>Portable</strong>
              <span>
                Plain <code>SKILL.md</code> folders with only the frontmatter every agent understands: <code>name</code>{" "}
                and <code>description</code>.
              </span>
            </li>
            <li>
              <strong>Safe by default</strong>
              <span>Read-only for operations, named staging for git, no force-push, and no secrets in output.</span>
            </li>
            <li>
              <strong>No agent attribution</strong>
              <span>No co-author trailers and no &quot;generated with&quot; footers in commits, pull requests or tags.</span>
            </li>
          </ul>
        </div>
      </section>

      <section id="anatomy">
        <div className="wrap">
          <h2>Inside a skill</h2>
          <p>
            Every skill follows the same shape, so an agent or a reviewer can find things without reading everything. Only{" "}
            <code>SKILL.md</code> is required.
          </p>
          <pre>
            <code>{`skills/<name>/
  SKILL.md        frontmatter (name, description) and the instructions
  references/     detail loaded on demand, linked from SKILL.md
  assets/         templates and files used in the output
  scripts/        optional helpers the skill names by path`}</code>
          </pre>
          <p>
            The repository&apos;s own rules make this shape checkable: the folder name must equal the <code>name</code> field,
            the description is at most 1,024 characters, <code>SKILL.md</code> stays under 500 lines, and every skill ends
            with the same attribution section.
          </p>
          <p>
            Skills with a detailed walkthrough: {explained.map((n, i) => (
              <span key={n}>
                {i > 0 ? ", " : ""}
                <Link href={`/skills/${n}`}>{n}</Link>
              </span>
            ))}
            .
          </p>
        </div>
      </section>

      <section id="catalogue">
        <div className="wrap">
          <h2>Catalogue</h2>
          <p>
            Grouped by what you are trying to do. Each entry says what the skill does, when it loads, and links to its page
            here. The repository holds {totals.references} reference files, {totals.assets} asset files and {totals.scripts}{" "}
            scripts across all skills.
          </p>
          <Catalogue groups={groups} total={allSkills().length} />
        </div>
      </section>

      <section id="install">
        <div className="wrap">
          <h2>Install</h2>
          <p>
            The installer symlinks each skill into the user folders for Claude Code and the shared agents folder, so a{" "}
            <code>git pull</code> updates them. Start a new agent session afterwards so it rescans its skills.
          </p>
          <pre>
            <code>{`git clone https://github.com/Lelekhoa1812/Liam-SKILL.MD.git
cd Liam-SKILL.MD
scripts/install.sh --dry-run     # see what would happen
scripts/install.sh               # symlink every skill`}</code>
          </pre>
          <table>
            <thead>
              <tr>
                <th scope="col">Want</th>
                <th scope="col">Command</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Only some skills</td>
                <td>
                  <code>scripts/install.sh --skill handoff --skill db-egress</code>
                </td>
              </tr>
              <tr>
                <td>Copy, not symlink, for one agent</td>
                <td>
                  <code>scripts/install.sh --agent cursor --copy</code>
                </td>
              </tr>
              <tr>
                <td>Install into the current project</td>
                <td>
                  <code>scripts/install.sh --scope project</code>
                </td>
              </tr>
              <tr>
                <td>Remove what the installer added</td>
                <td>
                  <code>scripts/install.sh --uninstall</code>
                </td>
              </tr>
            </tbody>
          </table>
          <p>
            Prefer manual control? Copy any <code>skills/&lt;name&gt;/</code> folder into your agent&apos;s skills folder.
          </p>
        </div>
      </section>

      <section id="agents">
        <div className="wrap">
          <h2>Which agents read which folders</h2>
          <p>
            The same folder format works in four agents. Some read more than one folder, so installing into two of them can
            list a skill twice. The installer&apos;s defaults avoid that.
          </p>
          <table>
            <thead>
              <tr>
                <th scope="col">Agent</th>
                <th scope="col">Project folders</th>
                <th scope="col">User folders</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Claude Code</td>
                <td>
                  <code>.claude/skills/</code>
                </td>
                <td>
                  <code>~/.claude/skills/</code>
                </td>
              </tr>
              <tr>
                <td>Codex</td>
                <td>
                  <code>.agents/skills/</code>
                </td>
                <td>See the compatibility notes</td>
              </tr>
              <tr>
                <td>Cursor</td>
                <td>
                  <code>.cursor/skills/</code>, <code>.agents/skills/</code>
                </td>
                <td>
                  <code>~/.cursor/skills/</code>, <code>~/.agents/skills/</code>
                </td>
              </tr>
              <tr>
                <td>OpenCode</td>
                <td>
                  <code>.opencode/skills/</code>, <code>.claude/skills/</code>, <code>.agents/skills/</code>
                </td>
                <td>
                  <code>~/.config/opencode/skills/</code>, <code>~/.claude/skills/</code>, <code>~/.agents/skills/</code>
                </td>
              </tr>
            </tbody>
          </table>
          <p>
            Full notes, sources and the duplicate-avoidance advice are in{" "}
            <a href={`${GITHUB}docs/compatibility.md`}>docs/compatibility.md</a>. Vendor folder lists change between
            releases, so check the current docs if a skill does not appear.
          </p>
        </div>
      </section>

      <section id="git">
        <div className="wrap">
          <h2>No agent attribution in git</h2>
          <blockquote>
            Commit as the repository&apos;s configured git identity only. Never add a co-author trailer or a &quot;generated
            with&quot; footer.
          </blockquote>
          <p>
            This rule is in every skill and in <a href={`${GITHUB}AGENTS.md`}>AGENTS.md</a>. It applies to every agent,
            including when a tool or hook adds a trailer by default. A commit-message hook rejects these lines once it is
            enabled for a clone:
          </p>
          <pre>
            <code>{`git config core.hooksPath .githooks
git log -1 --format=%B    # check the last message has no trailer or agent name`}</code>
          </pre>
        </div>
      </section>

      <section id="quality" className="quality">
        <div className="wrap">
          <h2>Quality gates</h2>
          <ul>
            <li>
              <code>scripts/validate.py</code> checks frontmatter, relative links, the required attribution section and that no
              private identifiers or secret-shaped strings are present. CI runs the same checks.
            </li>
            <li>
              A catalogue check requires every skill folder to have a row in the README, and the README skill count to match.
            </li>
            <li>
              Changes to a skill are recorded in <a href={`${GITHUB.replace("blob/main/", "blob/main/")}CHANGELOG.md`}>CHANGELOG.md</a>.
            </li>
            <li>
              Security reports go through <a href={`${GITHUB}SECURITY.md`}>SECURITY.md</a>, and contributions follow{" "}
              <a href={`${GITHUB}CONTRIBUTING.md`}>CONTRIBUTING.md</a>.
            </li>
          </ul>
        </div>
      </section>
    </main>
  );
}
