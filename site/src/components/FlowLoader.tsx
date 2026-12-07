"use client";

import dynamic from "next/dynamic";
import type { FlowEdge, FlowNode } from "@/content/explainers";

// three.js needs a browser, so the 3D view loads only on the client.
const Flow3D = dynamic(() => import("./Flow3D"), {
  ssr: false,
  loading: () => <div className="flow-fallback">Loading the 3D view. The step list will appear here too.</div>,
});

export default function FlowLoader(props: { title: string; nodes: FlowNode[]; edges: FlowEdge[]; caption: string }) {
  return <Flow3D {...props} />;
}
