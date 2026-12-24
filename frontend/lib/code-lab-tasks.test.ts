import { describe, expect, it } from "vitest";
import { getCodeLabTasks } from "./code-lab-tasks";

describe("Code Lab task progress", () => {
  it("marks the first unmet task active and later unmet tasks locked", () => {
    const tasks = getCodeLabTasks('print("Hello, IT Club!")', false);

    expect(tasks.map(({ status }) => status)).toEqual(["active", "locked", "locked"]);
  });

  it("completes greeting and physical-line tasks without executing code", () => {
    const tasks = getCodeLabTasks('print("Hello, builders!")\nprint("Welcome!")', false);

    expect(tasks.map(({ status }) => status)).toEqual(["completed", "completed", "active"]);
  });

  it("does not count visual wrapping or blank lines as additional source lines", () => {
    const tasks = getCodeLabTasks(`${"x".repeat(500)}\n\n`, false);

    expect(tasks[1]?.status).toBe("locked");
  });

  it("keeps later requirements locked until earlier steps are completed", () => {
    const tasks = getCodeLabTasks('print("Hello, IT Club!")\nprint("Another line")', false);

    expect(tasks.map(({ status }) => status)).toEqual(["active", "locked", "locked"]);
  });

  it("completes the final step only after the current snippet is saved or downloaded", () => {
    const code = 'print("Hello, builders!")\nprint("Welcome!")';

    expect(getCodeLabTasks(code, false)[2]?.status).toBe("active");
    expect(getCodeLabTasks(code, true)[2]?.status).toBe("completed");
  });
});