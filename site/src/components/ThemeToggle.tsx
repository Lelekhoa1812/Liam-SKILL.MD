"use client";

import { useLayoutEffect, useState } from "react";

const KEY = "walkthrough.theme";
type Theme = "dark" | "light";

function paint(theme: Theme) {
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.style.colorScheme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "light" ? "#f3f4f0" : "#000000");
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // Private mode can block storage; the choice still applies for this visit.
  }
}

export default function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("dark");

  useLayoutEffect(() => {
    setTheme(document.documentElement.dataset.theme === "light" ? "light" : "dark");
  }, []);

  const light = theme === "light";
  return (
    <button
      type="button"
      className="theme-toggle"
      aria-pressed={light}
      aria-label={light ? "Use dark mode" : "Use light mode"}
      onClick={() => {
        const next: Theme = light ? "dark" : "light";
        setTheme(next);
        paint(next);
      }}
    >
      <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6">
        {light ? (
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
        ) : (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        )}
      </svg>
      <span className="data">{light ? "Dark" : "Light"}</span>
    </button>
  );
}
