"use strict";

const channel = new URL(window.location.href).searchParams.get("channel");
let worker = null;
let started = false;

function send(message) {
  parent.postMessage({ channel, ...message }, "*");
}

function stopWorker() {
  worker?.terminate();
  worker = null;
}

window.addEventListener("message", (event) => {
  if (event.source !== parent || !channel || event.data?.channel !== channel) return;
  if (event.data.kind === "cancel") {
    stopWorker();
    return;
  }
  if (event.data.kind !== "run" || started || typeof event.data.workerSource !== "string") return;

  started = true;
  try {
    worker = new Worker(`data:text/javascript;charset=utf-8,${encodeURIComponent(event.data.workerSource)}`);
    worker.addEventListener("message", ({ data }) => {
      send(data);
      if (["complete", "error", "output-limit"].includes(data?.kind)) stopWorker();
    });
    worker.addEventListener("error", (error) => {
      send({ kind: "error", text: error.message || "Execution worker failed." });
      stopWorker();
    });
    worker.postMessage({
      kind: "run",
      code: String(event.data.code ?? ""),
      stdin: String(event.data.stdin ?? ""),
    });
  } catch (error) {
    send({ kind: "error", text: error instanceof Error ? error.message : "Execution worker could not start." });
  }
});

window.addEventListener("pagehide", stopWorker);
send({ kind: "ready" });