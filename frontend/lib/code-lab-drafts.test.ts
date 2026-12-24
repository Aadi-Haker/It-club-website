import { describe, expect, it } from "vitest";
import { getCodeDraft, updateCodeDraft } from "./code-lab-drafts";

describe("Code Lab language drafts", () => {
  it("preserves each language draft when the user switches between languages", () => {
    const pythonDraft = 'print("My Python work")';
    const javascriptDraft = 'console.log("My JavaScript work");';
    const drafts = updateCodeDraft(updateCodeDraft({}, "python", pythonDraft), "javascript", javascriptDraft);

    expect(getCodeDraft(drafts, "python", "python starter")).toBe(pythonDraft);
    expect(getCodeDraft(drafts, "javascript", "JavaScript starter")).toBe(javascriptDraft);
  });

  it("uses the starter only when a language has no draft and preserves an intentionally empty draft", () => {
    const drafts = updateCodeDraft({}, "python", "");

    expect(getCodeDraft(drafts, "python", "python starter")).toBe("");
    expect(getCodeDraft(drafts, "javascript", "JavaScript starter")).toBe("JavaScript starter");
  });
});