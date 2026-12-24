import { redirect } from "next/navigation";
import { legacyUrl } from "@/lib/legacy-url";

export default function HomePage(): never {
  redirect(legacyUrl("/"));
}