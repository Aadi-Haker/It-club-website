import { isIP } from "node:net";

const reservedHostnames = new Set([
  "example.com",
  "example.net",
  "example.org",
  "localhost",
]);

const reservedSuffixes = [
  ".localhost",
  ".local",
  ".test",
  ".invalid",
  ".example",
  ".example.com",
  ".example.net",
  ".example.org",
];

export function isValidProductionOrigin(value: string | undefined): boolean {
  if (!value?.trim()) return false;

  const input = value.trim();
  try {
    const url = new URL(input);
    if (
      url.protocol !== "https:" ||
      url.username ||
      url.password ||
      url.pathname !== "/" ||
      url.search ||
      url.hash ||
      (input !== url.origin && input !== `${url.origin}/`)
    ) {
      return false;
    }

    const hostname = url.hostname.toLowerCase().replace(/\.$/, "");
    if (
      isIP(hostname) !== 0 ||
      reservedHostnames.has(hostname) ||
      reservedSuffixes.some((suffix) => hostname.endsWith(suffix))
    ) {
      return false;
    }

    const labels = hostname.split(".");
    return (
      hostname.length <= 253 &&
      labels.length >= 2 &&
      labels.every((label) => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label))
    );
  } catch {
    return false;
  }
}