import type { Metadata } from "next";
import { headers } from "next/headers";
import { CodeLabWorkspace } from "@/components/code-lab-workspace";

export const metadata: Metadata = {
  title: "Code Lab",
  description: "Browse programming language metadata and safely edit code snippets in your browser.",
};

export default async function CodeLabPage() {
  const nonce = (await headers()).get("x-nonce") ?? "";
  return <CodeLabWorkspace nonce={nonce} />;
}