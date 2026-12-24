# Code Lab

The Next.js Code Lab is available at `/code-lab`. The original `programs.html` remains available as a compatibility page.

## Current functionality

- Search and filter the requested language catalog by category.
- View each entry's identifier, file extensions, highlighting identifier, runtime status, security boundary, and documentation link.
- Edit snippets using CodeMirror with language modes for JavaScript, TypeScript, JSX/TSX, HTML, CSS, Python, SQL, and JSON. Other catalog entries use the editor's plain-text mode until a syntax grammar is integrated. The native line-number gutter stays synchronized with source lines, including wrapped visual lines and editor scrolling.
- Copy or download the current snippet, or save/load one snippet in the current browser's local storage.
- Follow the three numbered practice tasks, reveal hints, check completion status, and reset the editor to the selected language's starter. Task checks inspect source text and save/download state only; they do not compile or execute code. Progress is kept in the current page session.

## Execution and privacy

No language is marked executable. There is no code execution action, remote compiler integration, or API upload. The catalog sets `executionSupported` to `false`, `executionEngine` and `runtimeVersion` to `null`, and provides a per-entry security notice. This is intentional: public snippets must not run until a separately isolated, resource-limited execution service has been implemented and tested.

Local save stores one JSON snippet under `itclub-code-lab-snippet-v1` in the current browser profile. It is not account-synced or sent to the backend. Users can use **Download source** to keep a portable copy. The editor does not provide multi-file projects, courses, quizzes, or public sharing yet.

## Legacy `programs.html` runner

The legacy page remains available for compatibility. Python and JavaScript execute in dedicated workers created inside an iframe with `sandbox="allow-scripts"` and an opaque origin; the iframe CSP only permits the Pyodide CDN for runtime downloads. User code is not given the host page's DOM or cookies. Source size is capped at 100 KB, the runner cancels after 20 seconds, and displayed output is capped at 20 KB. Browser memory has no hard limit, so this is not suitable as a hostile-code or production server sandbox. HTML previews use a separate sandboxed frame. Other supported languages send source code to public Piston/Wandbox services; users should not submit secrets or private data.

## Validation

From the repository root, run:

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
```