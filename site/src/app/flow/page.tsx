import { notFound } from "next/navigation";

// The 3D flow pages are hidden. The components stay in the repository so they can be restored.
export default function FlowPage(): never {
  notFound();
}
