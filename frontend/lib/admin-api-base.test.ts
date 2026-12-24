import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it, vi } from "vitest";

const adminScript = readFileSync(new URL("../../admin/admin.js", import.meta.url), "utf8");

async function initialRequestUrl(
  hostname: string,
  configuredApiBase?: string,
): Promise<string> {
  const requestedUrls: string[] = [];
  const elements: Record<string, { addEventListener?: () => void }> = {
    "#loginForm": { addEventListener: vi.fn() },
    "#refresh": {},
    "#logout": {},
  };
  const document = {
    cookie: "",
    querySelector: (selector: string) => elements[selector] ?? null,
    querySelectorAll: () => [],
    addEventListener: vi.fn(),
  };
  const window = configuredApiBase === undefined ? {} : { ITCLUB_API_BASE: configuredApiBase };

  runInNewContext(adminScript, {
    document,
    fetch: vi.fn(async (url: string) => {
      requestedUrls.push(url);
      return { ok: false, status: 401, json: async () => ({ detail: "Authentication required" }) };
    }),
    location: { hostname, protocol: "http:" },
    window,
  });

  await new Promise((resolve) => setTimeout(resolve, 0));
  return requestedUrls[0];
}

describe("admin API base URL", () => {
  it("uses the local FastAPI port for loopback development", async () => {
    await expect(initialRequestUrl("127.0.0.1")).resolves.toBe(
      "http://127.0.0.1:18000/api/auth/me",
    );
  });

  it("keeps production requests same-origin unless an API origin is configured", async () => {
    await expect(initialRequestUrl("club.example.org")).resolves.toBe("/api/auth/me");
    await expect(initialRequestUrl("club.example.org", "https://api.example.org/")).resolves.toBe(
      "https://api.example.org/api/auth/me",
    );
  });
});