(() => {
  const modal = document.getElementById("terminalModal");
  const stage = modal?.querySelector(".terminal-stage");
  const screen = modal?.querySelector(".hacker-screen");
  const closeButton = modal?.querySelector("[data-close-terminal]");
  const title = modal?.querySelector(".terminal-stage-header strong");
  const liveLabel = modal?.querySelector(".terminal-live");
  const runtimeStatus = modal?.querySelector("#terminalRuntimeStatus");

  if (!modal || !stage || !screen || !closeButton || !title || !runtimeStatus) return;

  const create = (tag, className, content) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (content !== undefined) element.textContent = content;
    return element;
  };

  title.textContent = "GHOST TERMINAL // LOCAL BROWSER APP";
  if (liveLabel) liveLabel.textContent = "● LOCAL BROWSER APP";
  stage.setAttribute("aria-label", "GHOST Terminal browser app");
  screen.classList.add("ghost-screen");
  screen.replaceChildren();

  const hud = create("div", "ghost-hud");
  hud.append(
    create("span", "", "SESSION: LOCAL BROWSER"),
    create("span", "", "MODE: CLIENT-SIDE / NO HOST ACCESS"),
  );
  const notice = create(
    "p",
    "ghost-notice",
    "Browser-native port inspired by ghost_terminal_v2.py. This page runs its own local UI and built-in commands; it does not execute the Tkinter Python file, shell commands, or host actions.",
  );
  const soundButton = create("button", "ghost-sound", "SOUND: OFF");
  soundButton.type = "button";
  soundButton.setAttribute("aria-pressed", "false");
  hud.append(soundButton);

  const layout = create("div", "ghost-layout");
  const logPanel = create("section", "ghost-panel ghost-log-panel");
  const logTitle = create("div", "ghost-panel-title", "LOCAL APP LOG · BUILT-IN COMMANDS");
  const log = create("div", "ghost-log");
  log.setAttribute("role", "log");
  log.setAttribute("aria-label", "Local browser terminal app output");
  log.setAttribute("aria-live", "off");
  const commandForm = create("form", "ghost-command-form");
  const commandPrompt = create("label", "ghost-command-prompt", "guest@browser:~$");
  commandPrompt.htmlFor = "ghostCommandInput";
  const commandInput = create("input", "ghost-command-input");
  commandInput.id = "ghostCommandInput";
  commandInput.type = "text";
  commandInput.autocomplete = "off";
  commandInput.autocapitalize = "off";
  commandInput.spellcheck = false;
  commandInput.setAttribute("aria-label", "Enter a built-in terminal command");
  const commandSubmit = create("button", "ghost-command-submit", "RUN");
  commandSubmit.type = "submit";
  commandForm.append(commandPrompt, commandInput, commandSubmit);
  logPanel.append(logTitle, log, commandForm);

  const visuals = create("div", "ghost-visuals");
  const matrixPanel = create("section", "ghost-panel ghost-visual-panel");
  matrixPanel.append(create("div", "ghost-panel-title", "SYNTHETIC VISUAL STREAM"));
  const matrix = create("canvas", "ghost-canvas");
  matrix.setAttribute("aria-label", "Decorative synthetic character animation");
  matrixPanel.append(matrix);

  const radarPanel = create("section", "ghost-panel ghost-visual-panel");
  radarPanel.append(create("div", "ghost-panel-title", "LOCAL DEMO RADAR · NO TARGETS"));
  const radar = create("canvas", "ghost-canvas");
  radar.setAttribute("aria-label", "Decorative local simulation radar");
  radarPanel.append(radar);
  visuals.append(matrixPanel, radarPanel);
  layout.append(logPanel, visuals);

  const footer = create("div", "ghost-footer");
  const status = create("span", "ghost-status", "BROWSER APP READY");
  const progressTrack = create("span", "ghost-progress");
  progressTrack.setAttribute("aria-label", "Local app progress");
  const progressFill = create("span", "ghost-progress-fill");
  progressTrack.append(progressFill);
  const help = create("span", "ghost-help", "help · status · clear · restart · panel 0–9 · ESC CLOSE");
  footer.append(status, progressTrack, help);
  screen.append(hud, notice, layout, footer);

  const messages = [
    ["[BOOT]", "Starting the GHOST browser app", "cyan"],
    ["[UI]", "Initializing local canvas and command controls", "green"],
    ["[SESSION]", "Browser-only session initialized", "blue"],
    ["[POLICY]", "Built-in commands only · no host access", "purple"],
    ["[RENDER]", "Updating local visual components", "orange"],
    ["[SAFETY]", "No network targets or operating-system APIs are used", "green"],
    ["[INPUT]", "Command input is limited to the built-in app controls", "pink"],
    ["[READY]", "GHOST TERMINAL BROWSER APP READY", "cyan"],
  ];
  const steps = [
    "INITIALIZING UI",
    "RENDERING CANVASES",
    "CHECKING LOCAL CONTROLS",
    "UPDATING APP STATE",
    "REFRESHING VISUALS",
  ];
  const panels = [
    ["ESTABLISHING CONNECTION", "◉", "Fictional connection animation. No endpoint is contacted."],
    ["PERMISSION GRANTED", "🔓", "Demo state only. No authorization was performed."],
    ["ACCESS DENIED", "✖", "Fictional alert. No account or service was checked."],
    ["MALWARE LAB · BLOCKED DEMO", "☠", "No malware was downloaded, installed, or executed."],
    ["SELF-DESTRUCT SIMULATION", "599", "Countdown display only. Nothing will be deleted."],
    ["NEURAL NETWORK TRACING", "⌘", "Synthetic points and connections, drawn in this page."],
    ["COMPILING CODE · VISUAL ONLY", "</>", "Animation only. No code is compiled or executed."],
    ["LIVE TRAFFIC · SYNTHETIC", "⌁", "Illustrative graph only. No network traffic is inspected."],
    ["DOWNLOAD · DEMO ONLY", "▤", "No files or confidential data were accessed."],
    ["CLASSIFIED · FICTIONAL PROP", "TOP SECRET", "Decorative terminal screen. No restricted data is present."],
  ];

  let open = false;
  let lineIndex = 0;
  let stepIndex = 0;
  let progress = 0;
  let lineTimer = 0;
  let progressTimer = 0;
  let animationFrame = 0;
  let overlayTimer = 0;
  let overlay = null;
  let soundEnabled = false;
  let audioContext = null;
  let previousOverflow = "";
  let returnFocus = null;
  let sessionState = "closed";
  let historyToken = null;
  let historyTokenSequence = 0;
  let matrixDrops = [];
  let radarAngle = 0;
  let syntheticBlips = [];

  const TERMINAL_HISTORY_KEY = "__itclubGhostTerminal";
  const FOCUSABLE_SELECTOR = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  function stripTerminalHistoryState(state) {
    if (!state || typeof state !== "object" || !(TERMINAL_HISTORY_KEY in state)) return state;
    const cleanState = { ...state };
    delete cleanState[TERMINAL_HISTORY_KEY];
    return Object.keys(cleanState).length ? cleanState : null;
  }

  if (window.history.state && typeof window.history.state === "object" && TERMINAL_HISTORY_KEY in window.history.state) {
    window.history.replaceState(stripTerminalHistoryState(window.history.state), "", window.location.href);
  }

  function handleBeforeUnload(event) {
    if (!open) return;
    event.preventDefault();
    event.returnValue = "";
  }

  function handleFocusIn(event) {
    if (open && !modal.contains(event.target)) closeButton.focus();
  }

  function handlePopState(event) {
    if (!open) {
      if (event.state && typeof event.state === "object" && TERMINAL_HISTORY_KEY in event.state) {
        window.history.replaceState(stripTerminalHistoryState(event.state), "", window.location.href);
      }
      return;
    }
    if (!event.state || event.state[TERMINAL_HISTORY_KEY] !== historyToken) close({ fromHistory: true });
  }

  function handleSessionKeydown(event) {
    if (!open || event.isComposing) return;
    if (event.key === "Escape" && !event.isComposing) {
      event.preventDefault();
      event.stopPropagation();
      close();
      return;
    }
    if (event.target instanceof HTMLElement && (
      event.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)
    )) return;
    if (/^[0-9]$/.test(event.key)) {
      event.preventDefault();
      showPanel(Number(event.key));
      return;
    }
    if (event.key === " ") {
      event.preventDefault();
      reset();
      return;
    }
    if (event.key.toLowerCase() === "m") {
      event.preventDefault();
      toggleSound();
      return;
    }
    if (event.key !== "Tab") return;

    const focusable = [...modal.querySelectorAll(FOCUSABLE_SELECTOR)].filter((element) => element.getClientRects().length > 0);
    const first = focusable[0] || closeButton;
    const last = focusable[focusable.length - 1] || closeButton;
    if (event.shiftKey && (document.activeElement === first || !modal.contains(document.activeElement))) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || !modal.contains(document.activeElement))) {
      event.preventDefault();
      first.focus();
    }
  }

  function attachSessionListeners() {
    document.addEventListener("keydown", handleSessionKeydown, true);
    document.addEventListener("focusin", handleFocusIn, true);
    window.addEventListener("popstate", handlePopState);
    window.addEventListener("beforeunload", handleBeforeUnload);
  }

  function detachSessionListeners() {
    document.removeEventListener("keydown", handleSessionKeydown, true);
    document.removeEventListener("focusin", handleFocusIn, true);
    window.removeEventListener("popstate", handlePopState);
    window.removeEventListener("beforeunload", handleBeforeUnload);
  }

  function tone(frequency = 440) {
    if (!soundEnabled) return;
    try {
      const AudioContextType = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextType) return;
      audioContext ||= new AudioContextType();
      if (audioContext.state === "suspended") void audioContext.resume();
      const oscillator = audioContext.createOscillator();
      const gain = audioContext.createGain();
      const now = audioContext.currentTime;
      oscillator.type = "square";
      oscillator.frequency.setValueAtTime(frequency, now);
      gain.gain.setValueAtTime(0.018, now);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.045);
      oscillator.connect(gain);
      gain.connect(audioContext.destination);
      oscillator.start(now);
      oscillator.stop(now + 0.05);
    } catch {
      // Sound is optional; the visual simulation continues without it.
    }
  }

  function addLine(entry = null) {
    const [tag, message, color] = entry || messages[lineIndex % messages.length];
    const row = create("div", `ghost-line ${color}`);
    const time = create("span", "ghost-time", `[${new Date().toLocaleTimeString()}]`);
    const label = create("b", "", tag);
    const text = create("span", "", message);
    row.append(time, label, text);
    log.append(row);
    while (log.children.length > 120) log.firstElementChild?.remove();
    log.scrollTop = log.scrollHeight;
    lineIndex += 1;
    if (lineIndex % 4 === 0) tone(420 + (lineIndex % 3) * 90);
  }

  function startSession() {
    sessionState = "running";
    if (liveLabel) liveLabel.textContent = "● LOCAL BROWSER APP · RUNNING";
    status.textContent = "LOCAL BROWSER APP RUNNING · BUILT-IN COMMANDS ONLY";
    addLine();
    lineTimer = window.setInterval(addLine, 1200);
  }

  function stopSession() {
    window.clearInterval(lineTimer);
    lineTimer = 0;
    sessionState = "closed";
  }

  function writeCommandLine(tag, message, color = "green") {
    addLine([tag, message, color]);
  }

  function runCommand(rawCommand) {
    const raw = rawCommand.trim();
    if (!raw) return;
    writeCommandLine("[INPUT]", `guest@browser:~$ ${raw}`, "cyan");
    const [command, ...args] = raw.toLowerCase().split(/\s+/);

    if (command === "help" && args.length === 0) {
      writeCommandLine("[HELP]", "help · list built-in commands");
      writeCommandLine("[HELP]", "status · show local app status");
      writeCommandLine("[HELP]", "clear · clear this log · restart · reset the app");
      writeCommandLine("[HELP]", "panel 0–9 · open a local visual panel · exit · close app");
    } else if (command === "status" && args.length === 0) {
      writeCommandLine("[STATUS]", "ACTIVE · browser-only · no Python, shell, or network access", "cyan");
    } else if (command === "clear" && args.length === 0) {
      log.replaceChildren();
      writeCommandLine("[CLEAR]", "Local app log cleared.");
    } else if (command === "restart" && args.length === 0) {
      reset();
      writeCommandLine("[RESET]", "Local browser app restarted.");
    } else if (command === "panel" && args.length === 1 && /^[0-9]$/.test(args[0])) {
      showPanel(Number(args[0]));
      writeCommandLine("[PANEL]", `Local visual panel ${args[0]} opened.`);
    } else if (command === "dismiss" && args.length === 0) {
      closeOverlay();
      writeCommandLine("[PANEL]", "Local visual panel dismissed.");
    } else if (command === "sound" && args.length === 0) {
      toggleSound();
      writeCommandLine("[AUDIO]", `Browser audio ${soundEnabled ? "enabled" : "disabled"}.`);
    } else if (command === "exit" && args.length === 0) {
      close();
    } else {
      writeCommandLine("[COMMAND]", "Unknown or invalid built-in command. Type help.", "orange");
    }
  }

  function resizeCanvas(canvas, context) {
    const bounds = canvas.getBoundingClientRect();
    const scale = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.max(1, Math.floor(bounds.width * scale));
    const height = Math.max(1, Math.floor(bounds.height * scale));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    context.setTransform(scale, 0, 0, scale, 0, 0);
    return { width: bounds.width, height: bounds.height };
  }

  function drawMatrix() {
    const context = matrix.getContext("2d");
    if (!context) return;
    const { width, height } = resizeCanvas(matrix, context);
    context.fillStyle = "rgba(2, 8, 4, 0.24)";
    context.fillRect(0, 0, width, height);
    context.font = "12px ui-monospace, monospace";
    const columns = Math.max(1, Math.floor(width / 15));
    if (matrixDrops.length !== columns) {
      matrixDrops = Array.from({ length: columns }, () => Math.random() * height);
    }
    matrixDrops.forEach((y, index) => {
      context.fillStyle = index % 4 === 0 ? "#9eff8a" : "#00b949";
      context.fillText("01ABCDEF#$%&@<>*+"[Math.floor(Math.random() * 16)], index * 15, y);
      matrixDrops[index] = y > height + 12 ? -Math.random() * height * 0.4 : y + 10;
    });
  }

  function drawRadar() {
    const context = radar.getContext("2d");
    if (!context) return;
    const { width, height } = resizeCanvas(radar, context);
    context.clearRect(0, 0, width, height);
    const cx = width / 2;
    const cy = height / 2;
    const radius = Math.max(8, Math.min(width, height) * 0.42);
    context.strokeStyle = "rgba(0, 128, 58, 0.8)";
    context.lineWidth = 1;
    [1, 0.66, 0.33].forEach((scale) => {
      context.beginPath();
      context.arc(cx, cy, radius * scale, 0, Math.PI * 2);
      context.stroke();
    });
    context.beginPath();
    context.moveTo(cx - radius, cy);
    context.lineTo(cx + radius, cy);
    context.moveTo(cx, cy - radius);
    context.lineTo(cx, cy + radius);
    context.stroke();
    radarAngle = (radarAngle + 0.045) % (Math.PI * 2);
    context.strokeStyle = "#00ff66";
    context.lineWidth = 2;
    context.beginPath();
    context.moveTo(cx, cy);
    context.lineTo(cx + radius * Math.cos(radarAngle), cy + radius * Math.sin(radarAngle));
    context.stroke();
    if (Math.random() < 0.025) {
      syntheticBlips.push({ angle: Math.random() * Math.PI * 2, distance: 0.2 + Math.random() * 0.7, life: 35 });
    }
    syntheticBlips = syntheticBlips.filter((blip) => blip.life-- > 0);
    syntheticBlips.forEach((blip) => {
      context.fillStyle = "#ff3344";
      context.beginPath();
      context.arc(cx + radius * blip.distance * Math.cos(blip.angle), cy + radius * blip.distance * Math.sin(blip.angle), 3, 0, Math.PI * 2);
      context.fill();
    });
  }

  function animate() {
    if (!open) return;
    drawMatrix();
    drawRadar();
    animationFrame = window.requestAnimationFrame(animate);
  }

  function closeOverlay() {
    window.clearInterval(overlayTimer);
    overlayTimer = 0;
    overlay?.remove();
    overlay = null;
    if (open) closeButton.focus();
  }

  function showPanel(number) {
    closeOverlay();
    const [heading, symbol, explanation] = panels[number];
    const panel = create("section", "ghost-overlay");
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-label", `Simulation panel: ${heading}`);
    const card = create("div", `ghost-overlay-card${number === 2 || number === 3 || number === 4 ? " alert" : ""}`);
    const bar = create("div", "ghost-overlay-header");
    bar.append(create("strong", "", heading), create("span", "", "SIMULATION ONLY"));
    const dismiss = create("button", "ghost-overlay-close", "×");
    dismiss.type = "button";
    dismiss.setAttribute("aria-label", "Close simulation panel");
    bar.append(dismiss);
    const glyph = create("div", "ghost-overlay-glyph", symbol);
    const message = create("p", "ghost-overlay-message", explanation);
    const meter = create("div", "ghost-overlay-meter");
    const meterFill = create("span", "ghost-overlay-meter-fill");
    meter.append(meterFill);
    card.append(bar, glyph, message, meter);
    panel.append(card);
    stage.append(panel);
    overlay = panel;
    dismiss.addEventListener("click", closeOverlay);
    let value = 0;
    const panelStartedAt = Date.now();
    overlayTimer = window.setInterval(() => {
      if (!overlay) return;
      if (number === 4) {
        value = Math.max(0, 599 - Math.floor((Date.now() - panelStartedAt) / 1000));
        glyph.textContent = String(value);
        return;
      }
      value = Math.min(100, value + 5);
      meterFill.style.width = `${value}%`;
      if (value === 100) window.clearInterval(overlayTimer);
    }, number === 4 ? 1000 : 90);
    dismiss.focus();
    tone(number === 2 || number === 3 || number === 4 ? 190 : 620);
  }

  function updateProgress() {
    if (!open) return;
    progress = Math.min(100, progress + 0.6 + Math.random() * 2.4);
    progressFill.style.width = `${progress}%`;
    status.textContent = `LOCAL APP · ${steps[stepIndex]} ... ${Math.floor(progress)}%`;
    if (progress >= 100) {
      log.append(create("div", "ghost-step-complete", `===== ${steps[stepIndex]}: COMPLETE =====`));
      log.scrollTop = log.scrollHeight;
      progress = 0;
      stepIndex = (stepIndex + 1) % steps.length;
      tone(760);
    }
  }

  function reset() {
    closeOverlay();
    lineIndex = 0;
    stepIndex = 0;
    progress = 0;
    progressFill.style.width = "0%";
    log.replaceChildren();
    status.textContent = "LOCAL BROWSER APP RESTARTED";
  }

  function start(event) {
    if (open) return;
    open = true;
    returnFocus = event.currentTarget instanceof HTMLElement ? event.currentTarget : null;
    previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const token = typeof window.crypto?.randomUUID === "function"
      ? window.crypto.randomUUID()
      : `${Date.now()}-${++historyTokenSequence}`;
    historyToken = token;
    const priorHistoryState = stripTerminalHistoryState(window.history.state);
    const nextHistoryState = priorHistoryState && typeof priorHistoryState === "object"
      ? { ...priorHistoryState, [TERMINAL_HISTORY_KEY]: token }
      : { [TERMINAL_HISTORY_KEY]: token };
    try {
      window.history.pushState(nextHistoryState, "", window.location.href);
    } catch {
      historyToken = null;
    }
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    attachSessionListeners();
    commandInput.focus();
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "off");
    status.textContent = "LOCAL BROWSER APP RUNNING · BUILT-IN COMMANDS ONLY";
    runtimeStatus.textContent = "● LOCAL BROWSER APP · ACTIVE";
    lineIndex = 0;
    stepIndex = 0;
    progress = 0;
    progressFill.style.width = "0%";
    log.replaceChildren();
    startSession();
    progressTimer = window.setInterval(updateProgress, 100);
    animationFrame = window.requestAnimationFrame(animate);
  }

  function close({ fromHistory = false } = {}) {
    if (!open) return;
    open = false;
    const closingHistoryToken = historyToken;
    historyToken = null;
    detachSessionListeners();
    stopSession();
    closeOverlay();
    window.clearInterval(lineTimer);
    window.clearInterval(progressTimer);
    window.cancelAnimationFrame(animationFrame);
    lineTimer = 0;
    progressTimer = 0;
    animationFrame = 0;
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    runtimeStatus.textContent = "● LOCAL BROWSER APP · IDLE";
    document.body.style.overflow = previousOverflow;
    if (audioContext && audioContext.state !== "closed") void audioContext.suspend();
    returnFocus?.focus();
    returnFocus = null;
    if (!fromHistory && closingHistoryToken && window.history.state?.[TERMINAL_HISTORY_KEY] === closingHistoryToken) {
      window.history.back();
    }
  }

  function toggleSound() {
    soundEnabled = !soundEnabled;
    soundButton.textContent = `SOUND: ${soundEnabled ? "ON" : "OFF"}`;
    soundButton.setAttribute("aria-pressed", String(soundEnabled));
    tone(560);
  }

  commandForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const rawCommand = commandInput.value;
    commandInput.value = "";
    runCommand(rawCommand);
    if (open) commandInput.focus();
  });
  closeButton.addEventListener("click", close);
  modal.addEventListener("click", (event) => {
    if (event.target === modal) close();
  });
  document.querySelectorAll(".terminal-trigger").forEach((button) => button.addEventListener("click", start));
})();