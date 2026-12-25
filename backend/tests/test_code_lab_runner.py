from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RUNNER_SOURCE = (PROJECT_ROOT / "script.js").read_text(encoding="utf-8")
EDITOR_STYLES = (PROJECT_ROOT / "styles.css").read_text(encoding="utf-8")


def test_legacy_code_lab_has_line_gutter_and_run_controls():
    assert '"code-line-numbers"' in RUNNER_SOURCE
    assert '"codeRunCancel"' in RUNNER_SOURCE
    assert '"codeOutputClear"' in RUNNER_SOURCE
    assert 'addEventListener("scroll"' in RUNNER_SOURCE
    assert 'addEventListener("input"' in RUNNER_SOURCE


def test_line_gutter_and_editor_share_typography_and_padding():
    editor_rule = next(line for line in EDITOR_STYLES.splitlines() if ".code-editor-shell #codeEditor" in line)
    gutter_rule = next(line for line in EDITOR_STYLES.splitlines() if line.startswith(".code-line-numbers "))
    assert "font:.98rem/1.75" in editor_rule
    assert "font:.98rem/1.75" in gutter_rule
    assert "padding:16px 14px" in editor_rule
    assert "padding:0 8px" in gutter_rule
    assert "topPadding + ((index - 1) * lineHeight) - editor.scrollTop" in RUNNER_SOURCE
    assert "function countLines(value, end)" in RUNNER_SOURCE
    assert "visibleLineCount" in RUNNER_SOURCE
    assert "new ResizeObserver(scheduleLineNumberUpdate)" in RUNNER_SOURCE
    assert "gutter.style.flexBasis" in RUNNER_SOURCE


def test_runner_bounds_long_payloads_and_marks_truncated_output():
    assert "MAX_SOURCE_BYTES = 1_000_000" in RUNNER_SOURCE
    assert "MAX_OUTPUT_CHARACTERS = 10_000_000" in RUNNER_SOURCE
    assert "MAX_OUTPUT_MESSAGE_CHARACTERS = 16_384" in RUNNER_SOURCE
    assert "MAX_STDIN_BYTES = 1_000_000" in RUNNER_SOURCE
    assert "MAX_COMPILER_RESPONSE_BYTES = 2_000_000" in RUNNER_SOURCE
    assert "readJsonLimited" in RUNNER_SOURCE
    assert "OUTPUT_TRUNCATION_NOTICE" in RUNNER_SOURCE


def test_python_runner_supports_batch_input_and_clear_cancels_the_active_worker():
    assert 'pyodide.setStdin({stdin:makeStdin(String(data.stdin??"")),isatty:true})' in RUNNER_SOURCE
    assert 'inputLabel.textContent = "Program input (one line per input() call)"' in RUNNER_SOURCE
    assert 'if (currentRun) cancelCurrentRun("Run cancelled because output was cleared.", "CANCELLED");' in RUNNER_SOURCE


def test_runner_abort_and_run_identity_prevent_stale_results():
    assert "new AbortController()" in RUNNER_SOURCE
    assert "currentRunId" in RUNNER_SOURCE
    assert "signal.addEventListener(\"abort\"" in RUNNER_SOURCE
    assert "error.stack || String(error)" in RUNNER_SOURCE