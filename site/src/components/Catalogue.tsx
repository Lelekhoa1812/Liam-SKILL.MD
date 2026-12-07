"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

export type CatalogueSkill = {
  name: string;
  does: string;
  when: string;
  description: string;
  lines: number;
  references: number;
  assets: number;
  scripts: number;
  explained: boolean;
  source: string;
};

export type CatalogueGroup = { name: string; skills: CatalogueSkill[] };

function facts(s: CatalogueSkill): string {
  const parts: string[] = [];
  if (s.references) parts.push(`${s.references} reference file${s.references === 1 ? "" : "s"}`);
  if (s.assets) parts.push(`${s.assets} asset file${s.assets === 1 ? "" : "s"}`);
  if (s.scripts) parts.push(`${s.scripts} script${s.scripts === 1 ? "" : "s"}`);
  return `${parts.length ? parts.join(", ") : "SKILL.md only"} · SKILL.md is ${s.lines} lines`;
}

export default function Catalogue({ groups, total }: { groups: CatalogueGroup[]; total: number }) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();

  const visible = useMemo(
    () =>
      groups
        .map((g) => ({
          ...g,
          skills: g.skills.filter(
            (s) => !q || `${s.name} ${s.does} ${s.when} ${s.description}`.toLowerCase().includes(q),
          ),
        }))
        .filter((g) => g.skills.length > 0),
    [groups, q],
  );

  const shown = visible.reduce((n, g) => n + g.skills.length, 0);
  const status = q
    ? shown === 0
      ? `No skill matches "${query.trim()}".`
      : `Showing ${shown} of ${total} skills.`
    : `Showing all ${total} skills in ${groups.length} groups.`;

  return (
    <>
      <div className="filter">
        <label htmlFor="q">Filter skills by name or purpose</label>
        <input
          id="q"
          type="search"
          autoComplete="off"
          aria-describedby="count"
          placeholder="For example: database, release, security"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      <p id="count" className="count" role="status" aria-live="polite">
        {status}
      </p>

      {visible.map((g) => (
        <div className="group" key={g.name}>
          <h3 id={`g-${g.name.toLowerCase().replace(/\s+/g, "-")}`}>{g.name}</h3>
          <ul className="cards">
            {g.skills.map((s) => (
              <li className="card" key={s.name}>
                <h4>
                  <Link href={`/skills/${s.name}`}>{s.name}</Link>
                </h4>
                <p className="does">{s.does}</p>
                <p className="when">
                  <strong>Use it when:</strong> {s.when}
                </p>
                <p className="facts">{facts(s)}</p>
                <p className="source">
                  <a href={s.source}>Read SKILL.md on GitHub</a>
                </p>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </>
  );
}
