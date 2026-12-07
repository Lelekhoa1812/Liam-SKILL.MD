import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import Link from "next/link";
import type { ReactNode } from "react";
import PlannerChat from "@/components/PlannerChat";
import ThemeToggle from "@/components/ThemeToggle";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], weight: ["300", "400", "500"], variable: "--font-inter", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], weight: ["400"], variable: "--font-jetbrains", display: "swap" });

import { PROFILE_URL, REPO } from "@/lib/site";

export const metadata: Metadata = {
  title: "Skills walkthrough · Liam Le",
  description:
    "A visual walkthrough of a portable library of agent skills: how each one loads, what it does, and how the steps fit together. Built and owned by Liam Le.",
  icons: { icon: "/icon.svg" },
  authors: [{ name: "Liam Le", url: PROFILE_URL }],
};

export const viewport: Viewport = {
  themeColor: "#000000",
  colorScheme: "normal",
};

// Runs before first paint so the chosen theme never flashes. Dark is the default, as on the portfolio.
const themeScript = `(function(){try{var t=localStorage.getItem("walkthrough.theme");if(t!=="light"&&t!=="dark")t="dark";var root=document.documentElement;root.dataset.theme=t;root.style.colorScheme=t;var meta=document.querySelector('meta[name="theme-color"]');if(meta)meta.setAttribute("content",t==="light"?"#f3f4f0":"#000000");}catch(e){}})();`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-AU" className={`${inter.variable} ${mono.variable}`} suppressHydrationWarning>
      <body>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        <a className="skip" href="#main">
          Skip to content
        </a>
        <header className="site-header">
          <div className="wrap site-header-inner">
            <Link href="/" className="brand">
              <span className="brand-name">Liam Le</span>
              <span className="brand-sub data">Skills walkthrough</span>
            </Link>
            <nav aria-label="Primary">
              <ul className="data">
                <li>
                  <Link href="/#principles">Principles</Link>
                </li>
                <li>
                  <Link href="/#catalogue">Catalogue</Link>
                </li>
                <li>
                  <Link href="/#install">Install</Link>
                </li>
                <li>
                  <a href={REPO}>Source</a>
                </li>
              </ul>
            </nav>
            <ThemeToggle />
          </div>
        </header>
        {children}
        <PlannerChat />
        <footer className="site-footer">
          <div className="wrap site-footer-inner">
            <p>
              Built and owned by <a href={PROFILE_URL}>Liam Le</a>. Questions about these skills, or about hiring or
              collaboration, go through the portfolio&apos;s contact section.
            </p>
            <p className="data">
              <a href={`${PROFILE_URL}/#contact`}>Contact</a> · <a href={REPO}>Source</a> · MIT licensed
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
