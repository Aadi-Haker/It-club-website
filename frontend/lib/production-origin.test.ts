import { describe, expect, it } from "vitest";
import { isValidProductionOrigin } from "./production-origin";

describe("production public URL validation", () => {
  it("accepts public HTTPS origins, with or without a trailing slash", () => {
    expect(isValidProductionOrigin("https://club.example.edu")).toBe(true);
    expect(isValidProductionOrigin("https://api.club.example.edu/")).toBe(true);
  });

  it.each([
    undefined,
    "",
    "http://club.example.edu",
    "https://localhost",
    "https://app.localhost",
    "https://example.com",
    "https://192.168.1.10",
    "https://user:secret@club.example.edu",
    "https://club.example.edu/path",
    "https://club.example.edu?token=secret",
    "https://club.example.edu#fragment",
    "https://club..example.edu",
  ])("rejects unsafe or non-origin URL %s", (value) => {
    expect(isValidProductionOrigin(value)).toBe(false);
  });
});