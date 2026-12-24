import { describe, expect, it } from "vitest";
import { getStarterCode, languageCatalog, languageCategories } from "./language-catalog";

describe("language catalog", () => {
  it("includes the requested language ecosystem with unique identifiers", () => {
    expect(languageCatalog).toHaveLength(152);
    expect(new Set(languageCatalog.map(({ id }) => id)).size).toBe(languageCatalog.length);

    for (const name of ["HTML", "C#.NET", "GraphQL SDL", "PowerShell", "Rego", "WGSL", "MDX (Multidimensional Expressions)"]) {
      expect(languageCatalog.some((language) => language.displayName === name)).toBe(true);
    }

    expect(languageCategories).toHaveLength(14);
  });

  it("describes all catalog entries as syntax-only until execution adapters exist", () => {
    for (const language of languageCatalog) {
      expect(language.id).toBeTruthy();
      expect(language.category).toBeTruthy();
      expect(Array.isArray(language.fileExtensions)).toBe(true);
      expect(language.syntaxHighlightingId).toBeTruthy();
      expect(language.executionSupported).toBe(false);
      expect(language.executionEngine).toBeNull();
      expect(language.runtimeVersion).toBeNull();
      expect(language.securityRestrictions).toContain("Execution is disabled");
      expect(() => new URL(language.documentationUrl)).not.toThrow();
    }
  });

  it("provides useful editable starters for common languages and an empty editor otherwise", () => {
    expect(getStarterCode("python")).toContain("Hello, IT Club!");
    expect(getStarterCode("html")).toContain("<!doctype html>");
    expect(getStarterCode("rust")).toBe("");
  });
});