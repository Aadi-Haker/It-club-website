import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const legacyScript = readFileSync(fileURLToPath(new URL("../../script.js", import.meta.url)), "utf8");

describe("legacy Code Lab worker isolation", () => {
  it("runs Pyodide in a sandboxed iframe worker, not in the host page", () => {
    expect(legacyScript).toMatch(/frame\.sandbox\s*=\s*["']allow-scripts["']/);
    expect(legacyScript).toMatch(/new Worker\(/);
    expect(legacyScript).not.toMatch(/py\.runPythonAsync\(code\)/);
    expect(legacyScript).not.toContain("allow-same-origin");
    expect(legacyScript).toContain("worker-src data:; connect-src https://cdn.jsdelivr.net;");
    expect(legacyScript).toContain("</script>`;");
    expect(legacyScript).toContain("let pyodide,outputLength=0;");
  });

  it("runs JavaScript in the worker instead of the page's main thread", () => {
    expect(legacyScript).toMatch(/const javascriptWorkerSource=/);
    expect(legacyScript).toMatch(/function runInSandbox\(/);
    expect(legacyScript).toMatch(/runInSandbox\(code,javascriptWorkerSource,'javascript'\)/);
    expect(legacyScript).toContain("const javascriptWorkerSource=`let outputLength=0;");
  });
});