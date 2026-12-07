import { existsSync } from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getExplainer, getSkill, skillNames } from "@/lib/data";

export const dynamicParams = false;

export function generateStaticParams() {
  return skillNames().map((name) => ({ name }));
}

type Params = Promise<{ name: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { name } = await params;
  const skill = getSkill(name);
  if (!skill) return {};
  return {
    title: `${skill.name} · Skills walkthrough`,
    description: skill.does,
  };
}

export default async function SkillPage({ params }: { params: Params }) {
  const { name } = await params;
  const skill = getSkill(name);
  if (!skill) notFound();
  const explainer = getExplainer(name);
  const figureOnDisk = explainer?.figure && existsSync(path.join(process.cwd(), "public", explainer.figure.src));

  return (
    <main id="main">
      <div className="wrap">
        <p className="crumbs">
          <Link href="/">Home</Link> / <Link href="/#catalogue">Catalogue</Link> / {skill.category}
        </p>
        <header className="detail-head">
          <p className="data" style={{ color: "var(--muted)", marginBottom: "1rem" }}>
            {explainer ? "Explained in depth" : "Outline and files"}
          </p>
          <h1>
            <code style={{ fontSize: "0.5em", border: 0, background: "none", padding: 0 }}>{skill.name}</code>
          </h1>
          <p className="lede">{skill.does}</p>
          <ul className="meta">
            <li>{skill.lines} lines in SKILL.md</li>
            <li>{skill.references.length} reference files</li>
            <li>{skill.assets.length} assets</li>
            <li>{skill.scripts.length} scripts</li>
            <li>
              <a href={skill.source}>Read SKILL.md on GitHub</a>
            </li>
          </ul>
        </header>
      </div>

      {explainer ? (
        <>
          <section>
            <div className="wrap two-col">
              <div>
                <h2>How it works</h2>
                <p>{explainer.summary}</p>
                <h3>Why it is shaped this way</h3>
                <p>{explainer.why}</p>
                <h3>What happens in practice</h3>
                <ul className="bullets">
                  {explainer.behaviour.map((b) => (
                    <li key={b}>{b}</li>
                  ))}
                </ul>
                <h3>Rules it will not bend</h3>
                <ul className="bullets">
                  {explainer.rules.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
                <h3>What it will not do</h3>
                <ul className="bullets">
                  {explainer.wontDo.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
                {explainer.caveat ? <p className="note">{explainer.caveat}</p> : null}
              </div>
              <aside>
                <h3>Use it when</h3>
                <p>{skill.when}</p>
                <h3>Trigger text the agent reads</h3>
                <p className="note">{skill.description}</p>
              </aside>
            </div>
          </section>

          {figureOnDisk && explainer.figure ? (
            <section>
              <div className="wrap">
                <h2>Figure</h2>
                <figure className="figure">
                  <iframe src={explainer.figure.src} title={`${skill.name} isometric figure`} loading="lazy" />
                  <figcaption>{explainer.figure.caption}</figcaption>
                </figure>
              </div>
            </section>
          ) : null}
        </>
      ) : (
        <section>
          <div className="wrap">
            <p className="note">
              A step-by-step walkthrough for this skill is not written yet. The outline, references and files below are
              generated from its SKILL.md, so they match the repository.
            </p>
          </div>
        </section>
      )}

      <section>
        <div className="wrap two-col">
          <div>
            <h2>Outline</h2>
            <ul className="list-plain">
              {skill.outline.map((h, i) => (
                <li key={`${i}-${h.title}`} style={{ paddingLeft: h.level === 3 ? "1.2rem" : 0 }}>
                  {h.title}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h2>Files</h2>
            <ul className="list-plain">
              <li>
                <code>SKILL.md</code>
                <span>Frontmatter and instructions, {skill.lines} lines.</span>
              </li>
              {skill.references.map((r) => (
                <li key={r.path}>
                  <code>{r.path}</code>
                  <span>{r.summary ?? r.title}</span>
                </li>
              ))}
              {skill.assets.map((a) => (
                <li key={a}>
                  <code>{a}</code>
                  <span>Asset used in the output.</span>
                </li>
              ))}
              {skill.scripts.map((s) => (
                <li key={s}>
                  <code>{s}</code>
                  <span>Helper the skill names by path.</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </main>
  );
}
