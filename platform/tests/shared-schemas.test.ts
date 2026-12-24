import { describe, expect, it } from "vitest";
import {
  ApiHealthResponseSchema,
  parseWebServerEnvironment,
  WebServerEnvironmentSchema,
} from "@itclub/shared";

describe("shared Zod contracts", () => {
  it("accepts a valid health response and rejects an invalid status", () => {
    expect(
      ApiHealthResponseSchema.safeParse({ status: "ok", service: "itclub-platform-web" }).success,
    ).toBe(true);
    expect(ApiHealthResponseSchema.safeParse({ status: "down", service: "web" }).success).toBe(
      false,
    );
  });

  it("applies local environment defaults", () => {
    expect(parseWebServerEnvironment({})).toEqual({
      NODE_ENV: "development",
      SITE_ORIGIN: "http://127.0.0.1:13000",
      API_INTERNAL_ORIGIN: "http://127.0.0.1:18080",
    });
  });

  it("rejects malformed configured origins", () => {
    expect(
      WebServerEnvironmentSchema.safeParse({ SITE_ORIGIN: "not-a-url" }).success,
    ).toBe(false);
  });
});