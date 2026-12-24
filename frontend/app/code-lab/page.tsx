import type { Metadata } from "next";
import { CodeLabWorkspace } from "@/components/code-lab-workspace";

export const metadata: Metadata = {
  title: "Code Lab",
  description: "Browse programming language metadata and safely edit code snippets in your browser.",
};

export default function CodeLabPage() {
  return <CodeLabWorkspace />;
}