import { redirect } from "next/navigation";
import { legacyUrl } from "@/lib/legacy-url";

type PageProps = {
  params: Promise<{ path: string[] }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export default async function LegacyRoute({ params, searchParams }: PageProps): Promise<never> {
  const [{ path }, query] = await Promise.all([params, searchParams]);
  const destination = new URL(legacyUrl(`/${path.map((segment) => encodeURIComponent(segment)).join("/")}`));

  for (const [key, value] of Object.entries(query)) {
    if (Array.isArray(value)) {
      value.forEach((entry) => destination.searchParams.append(key, entry));
    } else if (value !== undefined) {
      destination.searchParams.set(key, value);
    }
  }

  redirect(destination.toString());
}