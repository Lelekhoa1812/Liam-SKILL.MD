"use client";

import dynamic from "next/dynamic";

// three.js needs a browser, so the hero scene loads only on the client. The fixed-height
// container in the CSS holds the space, so the layout does not shift when the scene arrives.
const HeroScene = dynamic(() => import("./HeroScene"), {
  ssr: false,
  loading: () => <div className="hero-scene" aria-hidden="true" />,
});

export default function HeroSceneLoader() {
  return <HeroScene />;
}
