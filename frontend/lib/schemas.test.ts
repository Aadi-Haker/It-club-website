import { describe, expect, it } from "vitest";
import { homeContentSchema, publicEventSchema, publicEventsSchema } from "./schemas";

describe("homeContentSchema", () => {
  it("accepts published text and preserves content metadata", () => {
    const result = homeContentSchema.safeParse({
      title: "Club update",
      summary: "A published announcement.",
      slug: "home",
    });

    expect(result.success).toBe(true);
    expect(result.data).toMatchObject({ title: "Club update", summary: "A published announcement.", slug: "home" });
  });

  it("rejects content fields that exceed the display limit", () => {
    const result = homeContentSchema.safeParse({ summary: "x".repeat(2001) });

    expect(result.success).toBe(false);
  });

  it("rejects non-object API responses", () => {
    expect(homeContentSchema.safeParse(null).success).toBe(false);
    expect(homeContentSchema.safeParse("untrusted response").success).toBe(false);
  });

  it("validates public events and strips fields outside the public contract", () => {
    const result = publicEventSchema.safeParse({
      id: "PUBLIC123",
      title: "Club workshop",
      description: "A published event.",
      date: "2027-01-18",
      location: "Campus lab",
      status: "published",
      registration_open: true,
      email: "private@example.com",
    });

    expect(result.success).toBe(true);
    expect(result.data).not.toHaveProperty("email");
  });

  it("rejects malformed or oversized event lists", () => {
    expect(publicEventsSchema.safeParse([{ title: "Missing required fields" }]).success).toBe(false);
    expect(publicEventsSchema.safeParse(Array.from({ length: 51 }, () => ({
      id: "PUBLIC123",
      title: "Club workshop",
      description: "",
      date: "",
      location: "",
      status: "published",
      registration_open: true,
    }))).success).toBe(false);
  });
});