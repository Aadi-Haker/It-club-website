import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const terminalScript = readFileSync(fileURLToPath(new URL("../../ghost-terminal.js", import.meta.url)), "utf8");
const homePage = readFileSync(fileURLToPath(new URL("../../index.html", import.meta.url)), "utf8");

describe("in-page GHOST Terminal", () => {
  it("keeps the terminal trigger and dialog in the homepage document", () => {
    expect(homePage).toContain('class="dev-badge mono terminal-trigger"');
    expect(homePage).toContain('id="terminalModal"');
    expect(homePage).toContain('role="dialog"');
    expect(homePage).toContain('aria-label="IT Club in-page GHOST Terminal browser app"');
    expect(homePage).toContain('id="terminalRuntimeStatus"');
    expect(homePage).toContain("the Tkinter Python file, shell commands, and host actions are not executed");
  });

  it("runs the browser-native app without a backend, Python, shell, or host execution", () => {
    expect(terminalScript).toContain('history.pushState(');
    expect(terminalScript).toContain('lineTimer = window.setInterval(addLine');
    expect(terminalScript).toContain('progressTimer = window.setInterval(updateProgress');
    expect(terminalScript).toContain('animationFrame = window.requestAnimationFrame(animate)');
    expect(terminalScript).toContain('commandForm.addEventListener("submit"');
    expect(terminalScript).toContain('command === "help"');
    expect(terminalScript).toContain('command === "panel"');
    expect(terminalScript).toContain('command === "status"');
    expect(terminalScript).toContain('command === "restart"');
    expect(terminalScript).toContain('command === "exit"');
    expect(terminalScript).toContain("Unknown or invalid built-in command. Type help.");
    expect(terminalScript).toContain("function stopSession()");
    expect(terminalScript).toContain("LOCAL BROWSER APP RUNNING · BUILT-IN COMMANDS ONLY");
    expect(terminalScript).not.toContain("new WebSocket(");
    expect(terminalScript).not.toContain("fetch(");
    expect(terminalScript).not.toContain("socket.send(");
    expect(terminalScript).not.toContain("eval(");
    expect(terminalScript).not.toContain("subprocess");
    expect(terminalScript).not.toContain("window.open(");
  });

  it("supports the browser demo controls without hijacking normal text entry", () => {
    expect(terminalScript).toContain('if (/^[0-9]$/.test(event.key))');
    expect(terminalScript).toContain('if (event.key === " ")');
    expect(terminalScript).toContain('if (event.key.toLowerCase() === "m")');
    expect(terminalScript).toContain("event.target.isContentEditable");
    expect(terminalScript).toContain("/^(INPUT|TEXTAREA|SELECT)$/");
  });

  it("closes on Escape or history back and restores focus without leaving listeners behind", () => {
    expect(terminalScript).toContain('event.key === "Escape" && !event.isComposing');
    expect(terminalScript).toContain('window.addEventListener("popstate", handlePopState)');
    expect(terminalScript).toContain('window.removeEventListener("popstate", handlePopState)');
    expect(terminalScript).toContain('window.addEventListener("beforeunload", handleBeforeUnload)');
    expect(terminalScript).toContain('window.removeEventListener("beforeunload", handleBeforeUnload)');
    expect(terminalScript).toContain("returnFocus?.focus()");
    expect(terminalScript).toContain("modal.contains(event.target)");
  });
});