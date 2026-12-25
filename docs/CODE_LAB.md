# Code Lab

The Next.js Code Lab is available at `/code-lab`. The original `programs.html` remains available as a compatibility page.

## Current functionality

- Search and filter the requested language catalog by category.
- View each entry's identifier, file extensions, highlighting identifier, runtime status, security boundary, and documentation link.
- Edit snippets using CodeMirror with language modes for JavaScript, TypeScript, JSX/TSX, HTML, CSS, Python, SQL, and JSON. Other catalog entries use the editor's plain-text mode until a syntax grammar is integrated. The native line-number gutter stays synchronized with source lines, including wrapped visual lines and editor scrolling.
- The compatibility `programs.html` runner adds a synchronized source-line gutter, active-line highlight, and cursor/scroll tracking to its existing non-wrapping textarea; Enter, paste, and deletion update its numbering.
- Copy or download the current snippet, or save/load one snippet in the current browser's local storage.
- Follow the three numbered practice tasks, reveal hints, check completion status, and reset the editor to the selected language's starter. Task checks inspect source text and save/download state only; they do not compile or execute code. Progress is kept in the current page session.

## Execution and privacy

The Next.js Code Lab catalog remains edit-only: all 154 entries set `executionSupported` to `false`, `executionEngine` and `runtimeVersion` to `null`, and display a per-entry security notice. Its snippets are not uploaded or executed.

Local save stores one JSON snippet under `itclub-code-lab-snippet-v1` in the current browser profile. It is not account-synced or sent to the backend. Users can use **Download source** to keep a portable copy. The editor does not provide multi-file projects, courses, quizzes, or public sharing yet.

## Legacy `programs.html` runner

The legacy page remains available for compatibility. Python and JavaScript run in dedicated workers inside an iframe with `sandbox="allow-scripts"` and an opaque origin; its CSP permits the Pyodide CDN needed by Python. HTML previews use a separate sandboxed frame, and the SQL option is a limited text-query demonstration. Java, C, C++, C#, PHP, Swift, Kotlin, TypeScript, Go, Rust, Scala, Dart, R, and Ruby use public Piston/Wandbox compiler services when available.

The legacy runner accepts source and Python stdin up to 1,000,000 UTF-8 bytes each, reads remote JSON responses up to 2,000,000 bytes, captures at most 10,000,000 output characters, and stops a run after 60 seconds. Python's **Program input** field supplies one line per `input()` call; blank lines are valid, an empty field means EOF, and prompts are flushed to Program Output before stdin is read. Python output is streamed to the page in chunks no larger than 16,384 characters, while preserving Python stdout/stderr text and tracebacks. Each run gets a fresh worker, and Cancel or Clear output terminates that worker; reruns use the current input field contents and cannot reuse an old stdin queue. The timeout, payload, response, and output limits are configurable constants in `script.js`; exceeding a limit produces an explicit error or truncation notice rather than silent clipping. Compiler/runtime error output is retained, including any line/column information supplied by the runtime. Repeated runs, language changes, and cancellation ignore stale results; a public compiler may continue an already-submitted job after the browser disconnects. These limits protect browser usability but do not make arbitrary snippets safe for hostile multi-tenant execution: browser memory is not hard-capped, external compiler services can be unavailable, and code sent to those providers is third-party data. Do not send secrets or private code.

## Validation

From the repository root, run:

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
```