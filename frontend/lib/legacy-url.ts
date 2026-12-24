const legacySiteUrl = (process.env.NEXT_PUBLIC_LEGACY_SITE_URL ?? "http://localhost:8080").replace(/\/+$/, "");

export function legacyUrl(path: string): string {
  return `${legacySiteUrl}${path.startsWith("/") ? path : `/${path}`}`;
}