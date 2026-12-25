const legacySiteUrl = (process.env.NEXT_PUBLIC_LEGACY_SITE_URL ?? "http://127.0.0.1:18000").replace(/\/+$/, "");

export function legacyUrl(path: string): string {
  return `${legacySiteUrl}${path.startsWith("/") ? path : `/${path}`}`;
}