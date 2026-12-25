import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const legacyScript = readFileSync(fileURLToPath(new URL("../../script.js", import.meta.url)), "utf8");
const legacyPage = readFileSync(fileURLToPath(new URL("../../programs.html", import.meta.url)), "utf8");
const sandboxRunnerScript = readFileSync(fileURLToPath(new URL("../../code-runner.js", import.meta.url)), "utf8");
const remoteRunnerSource = legacyScript.match(/async function runRemoteCompiler\(code, lang, signal, stdinText = ""\) \{[\s\S]*?\n  \}\n\n  function boundedResultText/)?.[0]
  .split("\n\n  function boundedResultText")[0];
const pythonWorkerTemplate = legacyScript.match(/const pythonWorkerSource\s*=\s*`([\s\S]*?)`;/)?.[1] || "";
const executionErrorFormatter = legacyScript.match(/function formatExecutionError\(error, runnerLanguage\) \{[\s\S]*?\n  \}/)?.[0] || "";
const runErrorFormatter = legacyScript.match(/function formatRunError\(error\) \{[\s\S]*?\n  \}/)?.[0] || "";

function createRemoteRunner(fetchMock: unknown, runWandbox: unknown) {
  return new Function(
    "piston",
    "fetch",
    "formatPistonResult",
    "readJsonLimited",
    "runWandbox",
    "COMPILER_TIMEOUT_MS",
    `return (${remoteRunnerSource});`,
  )({ Java: ["java", "1.0"] }, fetchMock, vi.fn(), vi.fn(), runWandbox, 30_000) as (
    code: string,
    language: string,
    signal: AbortSignal,
    stdinText?: string,
  ) => Promise<unknown>;
}

function createPythonWorker(onRun: (context: {
  stdin: { stdin: () => string | null; isatty: boolean } | undefined;
  globals: Map<string, (text?: string) => number | void>;
}) => void | Promise<void>) {
  const messages: Array<{ kind: string; text?: string }> = [];
  let stdin: { stdin: () => string | null; isatty: boolean } | undefined;
  const globals = new Map<string, (text?: string) => number | void>();
  const pyodide = {
    setStdin: vi.fn((options: typeof stdin) => { stdin = options; }),
    globals: { set: vi.fn((name: string, value: (text?: string) => number | void) => globals.set(name, value)) },
    runPython: vi.fn(),
    runPythonAsync: vi.fn(async () => onRun({ stdin, globals })),
  };
  const self = { postMessage: (message: { kind: string; text?: string }) => messages.push(message) };
  const source = new Function("MAX_OUTPUT_CHARACTERS", "MAX_OUTPUT_MESSAGE_CHARACTERS", `return \`${pythonWorkerTemplate}\`;`)(1_000_000, 16_384) as string;
  new Function("self", "importScripts", "loadPyodide", source)(self, vi.fn(), vi.fn(async () => pyodide));
  return { self: self as typeof self & { onmessage: (event: { data: { kind: string; code: string; stdin: string } }) => Promise<void> }, messages, pyodide };
}

describe("legacy Code Lab worker isolation", () => {
  it("runs Pyodide in a sandboxed iframe worker, not in the host page", () => {
    expect(legacyScript).toMatch(/frame\.sandbox\s*=\s*["']allow-scripts["']/);
    expect(sandboxRunnerScript).toMatch(/new Worker\(/);
    expect(legacyScript).not.toMatch(/py\.runPythonAsync\(code\)/);
    expect(legacyScript).not.toContain("allow-same-origin");
    expect(legacyScript).toContain("frame.src = `/code-runner.html?channel=");
    expect(legacyScript).not.toContain("frame.srcdoc = srcdoc");
    expect(sandboxRunnerScript).toContain("event.source !== parent");
    expect(sandboxRunnerScript).toContain("new Worker(");
    expect(legacyScript).toContain('let pyodide,outputLength=0,pendingOutput="",outputLimitSent=false;');
  });

  it("runs JavaScript in the worker instead of the page's main thread", () => {
    const workerSource = legacyScript.match(/const javascriptWorkerSource\s*=\s*`([\s\S]*?)`;/)?.[1];
    expect(workerSource).toContain('new Function("console",data.code');
    expect(workerSource).toContain("Number(line)-2");
    expect(legacyScript).toMatch(/function runInSandbox\(code, workerSource, runnerLanguage, signal, runId, stdinText = ""\)/);
    expect(sandboxRunnerScript).toContain('worker.postMessage({');
    expect(legacyScript).toMatch(/runInSandbox\([\s\S]*?language === "Python" \? pythonWorkerSource : javascriptWorkerSource/);
  });

  it("falls back when Piston is unavailable", async () => {
    const remoteRunner = legacyScript.match(/async function runRemoteCompiler\(code, lang, signal, stdinText = ""\) \{([\s\S]*?)\n  \}\n\n  function boundedResultText/)?.[1];
    const fetchMock = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    const fallbackResult = { text: "Wandbox output", error: false };
    const runWandbox = vi.fn().mockResolvedValue(fallbackResult);
    const run = createRemoteRunner(fetchMock, runWandbox);

    expect(remoteRunner).toContain("catch (error)");
    expect(remoteRunner).toContain('if (signal.aborted || error?.name === "AbortError") throw error;');
    expect(remoteRunner).toContain('if (signal.aborted) throw signal.reason || new Error("Run cancelled.");');
    expect(remoteRunner).toContain("return runWandbox(code, lang, signal, stdinText);");
    await expect(run("source", "Java", new AbortController().signal)).resolves.toEqual(fallbackResult);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(runWandbox).toHaveBeenCalledWith("source", "Java", expect.any(AbortSignal), "");
  });

  it("does not start the fallback compiler after cancellation", async () => {
    const controller = new AbortController();
    const cancellation = new Error("Run cancelled.");
    controller.abort(cancellation);
    const runWandbox = vi.fn();
    const run = createRemoteRunner(vi.fn().mockRejectedValue(cancellation), runWandbox);

    await expect(run("source", "Java", controller.signal)).rejects.toBe(cancellation);
    expect(runWandbox).not.toHaveBeenCalled();
  });

  it("passes the program input to Piston and Wandbox", async () => {
    const stdinText = "12.5\n42";
    const controller = new AbortController();
    const pistonFetch = vi.fn().mockResolvedValue({ ok: true });
    const pistonRun = createRemoteRunner(pistonFetch, vi.fn());

    await pistonRun("source", "Java", controller.signal, stdinText);

    expect(JSON.parse(pistonFetch.mock.calls[0][1].body).stdin).toBe(stdinText);

    const wandboxFetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    const runWandbox = vi.fn().mockResolvedValue({ text: "", error: false });
    const wandboxRun = createRemoteRunner(wandboxFetch, runWandbox);

    await wandboxRun("source", "Java", controller.signal, stdinText);

    expect(runWandbox).toHaveBeenCalledWith("source", "Java", controller.signal, stdinText);
  });

  it("routes batch stdin to Pyodide and posts flushed prompts before reading input", async () => {
    let promptWasPostedBeforeRead = false;
    let receivedInput = "";
    const worker = createPythonWorker(({ stdin, globals }) => {
      globals.get("__itclub_write_stdout")?.("Enter first number: ");
      globals.get("__itclub_flush_stdout")?.();
      promptWasPostedBeforeRead = worker.messages.some(({ kind, text }) => kind === "output" && text?.includes("Enter first number:"));
      receivedInput = stdin?.stdin() ?? "";
    });

    await worker.self.onmessage({ data: { kind: "run", code: "num = float(input('Enter first number: '))", stdin: "12.5\n" } });

    expect(worker.pyodide.setStdin).toHaveBeenCalledWith(expect.objectContaining({ isatty: true, stdin: expect.any(Function) }));
    expect(worker.pyodide.runPython).toHaveBeenCalledWith(expect.stringContaining("sys.stdout = _ITClubTextStream"));
    expect(worker.pyodide.runPython).toHaveBeenCalledWith(expect.stringContaining("sys.stderr = _ITClubTextStream"));
    expect(promptWasPostedBeforeRead).toBe(true);
    expect(receivedInput).toBe("12.5");
    expect(worker.messages.at(-1)?.kind).toBe("complete");
  });

  it("preserves blank lines, CRLF input, and EOF in the stdin queue", async () => {
    let received: Array<string | null> = [];
    const worker = createPythonWorker(({ stdin }) => {
      received = [stdin?.stdin() ?? null, stdin?.stdin() ?? null, stdin?.stdin() ?? null, stdin?.stdin() ?? null];
    });

    await worker.self.onmessage({ data: { kind: "run", code: "pass", stdin: "first\r\n\nthird" } });

    expect(received).toEqual(["first", "", "third", null]);
  });

  it("starts each worker run with a fresh stdin queue", async () => {
    const received: Array<Array<string | null>> = [];
    const worker = createPythonWorker(({ stdin }) => {
      received.push([stdin?.stdin() ?? null, stdin?.stdin() ?? null]);
    });

    await worker.self.onmessage({ data: { kind: "run", code: "pass", stdin: "first\nsecond" } });
    await worker.self.onmessage({ data: { kind: "run", code: "pass", stdin: "new value" } });

    expect(received).toEqual([["first", "second"], ["new value", null]]);
  });

  it("explains when a Python input call reaches EOF without hiding other errors", () => {
    const formatExecutionError = new Function(`${executionErrorFormatter}; return formatExecutionError;`)() as (
      error: unknown,
      runnerLanguage: string,
    ) => string;
    const eofError = formatExecutionError(
      "PythonError: Traceback (most recent call last):\nEOFError: EOF when reading a line",
      "python",
    );

    expect(eofError).toBe("This program needs more input. Add one value per line in the input box and run again.");
    expect(eofError).not.toContain("Traceback");
    expect(formatExecutionError("ValueError: invalid value", "python")).toBe("ValueError: invalid value");
    expect(formatExecutionError("EOFError: EOF when reading a line", "javascript")).toContain("EOFError");
  });

  it("shows a Python traceback without adding the JavaScript message-handler stack", () => {
    const formatRunError = new Function(
      "formatError",
      `${runErrorFormatter}; return formatRunError;`,
    )(() => "ValueError: bad value\n    at onMessage (script.js:1:1)") as (error: unknown) => string;
    const traceback = "PythonError: Traceback (most recent call last):\nValueError: bad value";

    expect(formatRunError({ executionOutput: traceback })).toBe(traceback);
    expect(formatRunError({ executionOutput: traceback })).not.toContain("at onMessage");
  });

  it("chunks large worker output without losing characters or changing Python tracebacks", async () => {
    const largeText = "x".repeat(40_000);
    const worker = createPythonWorker(({ globals }) => {
      globals.get("__itclub_write_stdout")?.(largeText);
      globals.get("__itclub_flush_stdout")?.();
    });
    await worker.self.onmessage({ data: { kind: "run", code: "print('large')", stdin: "" } });
    const chunks = worker.messages.filter(({ kind }) => kind === "output").map(({ text }) => text || "");
    expect(chunks.length).toBeGreaterThan(1);
    expect(Math.max(...chunks.map((chunk) => chunk.length))).toBeLessThanOrEqual(16_384);
    expect(chunks.join("")).toBe(largeText);

    const traceback = "Traceback (most recent call last):\n  File \"<exec>\", line 2\nValueError: invalid value";
    const failingWorker = createPythonWorker(() => { throw new Error(traceback); });
    await failingWorker.self.onmessage({ data: { kind: "run", code: "raise ValueError()", stdin: "" } });
    expect(failingWorker.messages.at(-1)?.kind).toBe("error");
    expect(failingWorker.messages.at(-1)?.text).toContain(traceback);
    expect(failingWorker.messages.at(-1)?.text).toContain("line 2");
  });

  it("provides a batch-input field without changing the browser-execution notice", () => {
    expect(legacyScript).toContain('inputLabel.textContent = "Program input (one line per Python input() call; grey examples are placeholders)"');
    expect(legacyScript).toContain('stdinInput.placeholder = "Enter values, one per line\\nExample only: 12.5\\n42"');
    expect(legacyScript).toContain('stdinPanel.hidden = language !== "Python" && !piston[language]');
    expect(legacyScript).toContain("const stdinText = stdinInput.value;");
    expect(legacyScript).toContain('stdin: stdinText');
    expect(legacyScript).toContain('if (currentRun) cancelCurrentRun("Run cancelled because output was cleared.", "CANCELLED");');
    expect(legacyPage).toContain("Python and JavaScript run in your browser.");
  });
});