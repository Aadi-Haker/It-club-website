"use client";

import { indentWithTab } from "@codemirror/commands";
import { css } from "@codemirror/lang-css";
import { html } from "@codemirror/lang-html";
import { javascript } from "@codemirror/lang-javascript";
import { json } from "@codemirror/lang-json";
import { python } from "@codemirror/lang-python";
import { sql } from "@codemirror/lang-sql";
import type { Extension } from "@codemirror/state";
import { EditorView, keymap } from "@codemirror/view";
import CodeMirror from "@uiw/react-codemirror";
import { oneDark } from "@codemirror/theme-one-dark";
import { useMemo, useState } from "react";
import { getStarterCode, languageCatalog, languageCategories } from "@/lib/language-catalog";
import { getCodeDraft, updateCodeDraft, type CodeDrafts } from "@/lib/code-lab-drafts";
import { getCodeLabTasks } from "@/lib/code-lab-tasks";

const savedSnippetKey = "itclub-code-lab-snippet-v1";
const maxSavedCodeLength = 500_000;

function editorExtensions(languageId: string, nonce: string): Extension[] {
  const editorMode = languageCatalog.find((language) => language.id === languageId)?.editorMode;
  const extensions: Extension[] = [
    EditorView.lineWrapping,
    EditorView.cspNonce.of(nonce),
    EditorView.contentAttributes.of({ "aria-label": "Code editor" }),
    keymap.of([indentWithTab]),
  ];

  switch (editorMode) {
    case "javascript":
      extensions.push(
        javascript({
          typescript: languageId === "typescript" || languageId === "tsx",
          jsx: languageId === "jsx" || languageId === "tsx",
        }),
      );
      break;
    case "html":
      extensions.push(html());
      break;
    case "css":
      extensions.push(css());
      break;
    case "python":
      extensions.push(python());
      break;
    case "sql":
      extensions.push(sql());
      break;
    case "json":
      extensions.push(json());
      break;
  }

  return extensions;
}

export function CodeLabWorkspace({ nonce }: { nonce: string }) {
  const [selectedLanguageId, setSelectedLanguageId] = useState("python");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All categories");
  const [code, setCode] = useState(() => getStarterCode("python"));
  const [codeDrafts, setCodeDrafts] = useState<CodeDrafts>(() => ({ python: getStarterCode("python") }));
  const [status, setStatus] = useState("Ready. Code execution is disabled.");
  const [snippetSaved, setSnippetSaved] = useState(false);
  const [visibleHintId, setVisibleHintId] = useState<string | null>(null);

  const selectedLanguage = languageCatalog.find(({ id }) => id === selectedLanguageId) ?? languageCatalog[0];
  const extensions = useMemo(() => editorExtensions(selectedLanguage.id, nonce), [selectedLanguage.id, nonce]);
  const tasks = useMemo(() => getCodeLabTasks(code, snippetSaved), [code, snippetSaved]);
  const completedTasks = tasks.filter(({ status: taskStatus }) => taskStatus === "completed").length;
  const visibleLanguages = useMemo(() => {
    const query = search.trim().toLowerCase();
    return languageCatalog.filter((language) => {
      const matchesCategory = category === "All categories" || language.category === category;
      const matchesQuery =
        !query ||
        language.displayName.toLowerCase().includes(query) ||
        language.id.includes(query) ||
        language.category.toLowerCase().includes(query);
      return matchesCategory && matchesQuery;
    });
  }, [category, search]);


  function selectLanguage(languageId: string) {
    setSelectedLanguageId(languageId);
    setCode(getCodeDraft(codeDrafts, languageId, getStarterCode(languageId)));
    setSnippetSaved(false);
    setVisibleHintId(null);
    setStatus("Starter loaded. Code execution is disabled.");
  }

  function updateCode(value: string) {
    setCode(value);
    setSnippetSaved(false);
    setCodeDrafts((drafts) => updateCodeDraft(drafts, selectedLanguageId, value));
  }

  function resetStarter() {
    const starterCode = getStarterCode(selectedLanguage.id);
    setCode(starterCode);
    setCodeDrafts((drafts) => updateCodeDraft(drafts, selectedLanguage.id, starterCode));
    setSnippetSaved(false);
    setStatus("Starter restored. Your task progress has been recalculated.");
  }

  function checkTasks() {
    setStatus(`${completedTasks} of ${tasks.length} steps complete. Checks inspect source text only; they do not run code.`);
  }

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(code);
      setStatus("Code copied to the clipboard.");
    } catch {
      setStatus("Clipboard access is unavailable in this browser.");
    }
  }

  function saveSnippet() {
    if (code.length > maxSavedCodeLength) {
      setStatus("This snippet is too large to save in browser storage.");
      return;
    }

    try {
      window.localStorage.setItem(savedSnippetKey, JSON.stringify({ languageId: selectedLanguage.id, code }));
      setSnippetSaved(true);
      setStatus("Snippet saved in this browser only.");
    } catch {
      setStatus("Browser storage is unavailable or full; download the source instead.");
    }
  }

  function loadSnippet() {
    try {
      const stored = window.localStorage.getItem(savedSnippetKey);
      if (!stored) {
        setStatus("No locally saved snippet was found.");
        return;
      }

      const parsed: unknown = JSON.parse(stored);
      if (
        !parsed ||
        typeof parsed !== "object" ||
        !("languageId" in parsed) ||
        !("code" in parsed) ||
        typeof parsed.languageId !== "string" ||
        typeof parsed.code !== "string" ||
        parsed.code.length > maxSavedCodeLength ||
        !languageCatalog.some(({ id }) => id === parsed.languageId)
      ) {
        setStatus("The locally saved snippet is invalid and was not loaded.");
        return;
      }

      const languageId = parsed.languageId;
      const savedCode = parsed.code;
      setSelectedLanguageId(languageId);
      setCode(savedCode);
      setCodeDrafts((drafts) => updateCodeDraft(drafts, languageId, savedCode));
      setSnippetSaved(true);
      setStatus("Snippet loaded from this browser.");
    } catch {
      setStatus("The locally saved snippet could not be read.");
    }
  }

  function downloadCode() {
    const extension = selectedLanguage.fileExtensions[0] ?? ".txt";
    const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${selectedLanguage.id}${extension}`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    setSnippetSaved(true);
    setStatus(`Downloaded ${link.download}.`);
  }

  return (
    <main className="code-lab-page" id="main-content">
      <section aria-labelledby="code-lab-title" className="container code-lab-intro">
        <p className="eyebrow">IT Club developer tools</p>
        <h1 id="code-lab-title">Code Lab</h1>
        <p className="hero-copy">
          Explore the language catalog, edit a snippet, and keep your work on your own device. This workspace does not
          execute or upload code.
        </p>
        <div className="code-lab-notice" role="note">
          <strong>Safe by design:</strong> execution is disabled until an isolated, tested sandbox is available. Every
          catalog entry is syntax-only.
        </div>
      </section>

      <section aria-label="Code editing workspace" className="container code-lab-layout">
        <aside aria-label="Language catalog" className="language-catalog-panel">
          <div className="catalog-heading">
            <div>
              <p className="eyebrow">Browse</p>
              <h2>Languages</h2>
            </div>
            <span className="catalog-count">{languageCatalog.length}</span>
          </div>

          <label className="field-label" htmlFor="language-search">Search languages</label>
          <input
            autoComplete="off"
            className="code-lab-input"
            id="language-search"
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Try Python or SQL"
            type="search"
            value={search}
          />

          <label className="field-label" htmlFor="language-category">Category</label>
          <select
            className="code-lab-input"
            id="language-category"
            onChange={(event) => setCategory(event.target.value)}
            value={category}
          >
            <option>All categories</option>
            {languageCategories.map((languageCategory) => (
              <option key={languageCategory}>{languageCategory}</option>
            ))}
          </select>

          <p className="catalog-result-count" aria-live="polite">
            {visibleLanguages.length} of {languageCatalog.length} languages
          </p>
          {visibleLanguages.length === 0 ? (
            <p className="catalog-empty">No languages match those filters.</p>
          ) : (
            <ul className="language-list">
              {visibleLanguages.map((language) => (
                <li key={language.id}>
                  <button
                    aria-current={language.id === selectedLanguage.id ? "true" : undefined}
                    className={`language-option${language.id === selectedLanguage.id ? " is-selected" : ""}`}
                    onClick={() => selectLanguage(language.id)}
                    type="button"
                  >
                    <span>{language.displayName}</span>
                    <span className="language-option-tag">Syntax only</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section aria-label={`${selectedLanguage.displayName} editor`} className="editor-panel">
          <div className="editor-panel-heading">
            <div>
              <p className="eyebrow">Edit-only workspace</p>
              <h2>{selectedLanguage.displayName}</h2>
            </div>
            <span className="execution-badge">Execution disabled</span>
          </div>

          <div aria-label="Snippet actions" className="editor-toolbar">
            <button className="editor-button" onClick={() => void copyCode()} type="button">Copy</button>
            <button className="editor-button" onClick={saveSnippet} type="button">Save locally</button>
            <button className="editor-button" onClick={loadSnippet} type="button">
              Load saved
            </button>
            <button className="editor-button" disabled={code === getStarterCode(selectedLanguage.id)} onClick={resetStarter} type="button">
              Reset starter
            </button>
            <button className="editor-button editor-button-primary" onClick={downloadCode} type="button">
              Download source
            </button>
          </div>

          <section aria-labelledby="task-list-title" className="code-lab-tasks">
            <div className="task-panel-heading">
              <div>
                <p className="eyebrow">Guided practice</p>
                <h3 id="task-list-title">Your steps</h3>
              </div>
              <span className="task-progress">{completedTasks} / {tasks.length} complete</span>
            </div>
            <p className="task-panel-copy">
              Line numbers track source lines and stay aligned when a long line wraps. Task checks are static and never run your code.
            </p>
            <ol className="task-list">
              {tasks.map((task, index) => (
                <li aria-current={task.status === "active" ? "step" : undefined} className={`task-step is-${task.status}`} key={task.id}>
                  <div className="task-step-topline">
                    <span className="task-step-number">Step {index + 1}</span>
                    <span className={`task-step-status is-${task.status}`}>
                      {task.status === "completed" ? "Completed" : task.status === "active" ? "Active" : "Locked"}
                    </span>
                  </div>
                  <p>{task.title}</p>
                  <button
                    aria-expanded={visibleHintId === task.id}
                    className="task-hint-button"
                    onClick={() => setVisibleHintId(visibleHintId === task.id ? null : task.id)}
                    type="button"
                  >
                    {visibleHintId === task.id ? "Hide hint" : "Show hint"}
                  </button>
                  {visibleHintId === task.id ? <p className="task-hint">{task.hint}</p> : null}
                </li>
              ))}
            </ol>
            <button className="editor-button" onClick={checkTasks} type="button">Check steps</button>
          </section>

          <div className="code-editor-frame">
            <CodeMirror
              aria-label="Code editor with synchronized line numbers"
              basicSetup={{ foldGutter: true, highlightActiveLine: true, lineNumbers: true }}
              extensions={extensions}
              height="440px"
              onChange={updateCode}
              theme={oneDark}
              value={code}
            />
          </div>

          <p className="code-lab-status" aria-live="polite">{status}</p>
          <div className="language-metadata">
            <h3>Language details</h3>
            <dl>
              <div><dt>Category</dt><dd>{selectedLanguage.category}</dd></div>
              <div>
                <dt>File extensions</dt>
                <dd>{selectedLanguage.fileExtensions.length ? selectedLanguage.fileExtensions.join(", ") : "Not listed"}</dd>
              </div>
              <div><dt>Highlighting identifier</dt><dd>{selectedLanguage.syntaxHighlightingId}</dd></div>
              <div><dt>Runtime</dt><dd>Not configured</dd></div>
              <div><dt>Execution</dt><dd>Not supported</dd></div>
            </dl>
            <a href={selectedLanguage.documentationUrl} rel="noopener noreferrer" target="_blank">
              Documentation for {selectedLanguage.displayName} <span aria-hidden="true">↗</span>
            </a>
          </div>
          <p className="local-storage-note">
            Saving stores one snippet in this browser&apos;s local storage. It is not synced to an account or sent to the
            IT Club API.
          </p>
        </section>
      </section>
    </main>
  );
}