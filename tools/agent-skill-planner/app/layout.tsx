import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agent Skill Planner · A2A",
  description: "An A2A agent that plans how an AI agent should use a skill library: which skills to load, when, and in what order.",
  icons: { icon: "/icon.svg" },
  authors: [{ name: "Liam Le" }],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-AU">
      <body>{children}</body>
    </html>
  );
}
