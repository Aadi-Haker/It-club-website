(() => {
  const modal = document.getElementById("terminalModal");
  const stage = modal?.querySelector(".terminal-stage");
  const screen = modal?.querySelector(".hacker-screen");
  const closeButton = modal?.querySelector("[data-close-terminal]");
  const title = modal?.querySelector(".terminal-stage-header strong");
  const liveLabel = modal?.querySelector(".terminal-live");

  if (!modal || !stage || !screen || !closeButton || !title) return;

  const create = (tag, className, content) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (content !== undefined) element.textContent = content;
    return element;
  };

  title.textContent = "GHOST TERMINAL v4.2 // LOCAL PYTHON APP";
  if (liveLabel) liveLabel.textContent = "● LOCAL DESKTOP APP";
  stage.setAttribute("aria-label", "GHOST Terminal local Python launcher");
  screen.classList.add("ghost-screen");
  screen.classList.add("ghost-launch-screen");
  screen.replaceChildren();

  const hud = create("div", "ghost-hud");
  hud.append(
    create("span", "", "SESSION: GHOST-DEMO"),
    create("span", "", "MODE: FICTIONAL / OFFLINE"),
  );
  const soundButton = create("button", "ghost-sound", "SOUND: OFF");
  soundButton.type = "button";
  soundButton.setAttribute("aria-pressed", "false");
  hud.append(soundButton);

  const layout = create("div", "ghost-layout");
  const logPanel = create("section", "ghost-panel ghost-log-panel");
  const logTitle = create("div", "ghost-panel-title", "SIMULATION LOG · DISPLAY ONLY");
  const log = create("div", "ghost-log");
  log.setAttribute("role", "log");
  log.setAttribute("aria-label", "Fictional terminal simulation output");
  log.setAttribute("aria-live", "off");
  logPanel.append(logTitle, log);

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
  const status = create("span", "ghost-status", "SIMULATION READY");
  const progressTrack = create("span", "ghost-progress");
  progressTrack.setAttribute("aria-label", "Simulation progress");
  const progressFill = create("span", "ghost-progress-fill");
  progressTrack.append(progressFill);
  const help = create("span", "ghost-help", "0–9 PANELS · SPACE RESTART · M SOUND · ESC CLOSE");
  footer.append(status, progressTrack, help);
  screen.append(hud, layout, footer);

  const messages = [
    ["[BOOT]", "Starting the fictional GHOST desktop simulation", "cyan"],
    ["[LAB]", "Loading local-only visual components", "green"],
    ["[DEMO]", "Synthetic lab node 127.0.0.1 · display only", "blue"],
    ["[POLICY]", "Training scenario active · no system access", "purple"],
    ["[STREAM]", "Generating fictional event data", "orange"],
    ["[SAFETY]", "No network targets contacted · no credentials collected", "green"],
    ["[AUDIT]", "Visual event recorded in this browser session", "pink"],
    ["[READY]", "GHOST TERMINAL VISUAL SIMULATION", "cyan"],
  ];
  const steps = [
    "INITIALIZING VISUALS",
    "SYNTHETIC SCAN DEMO",
    "POLICY CHECK DEMO",
    "LOCAL EVENT STREAM",
    "SIMULATION AUDIT",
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
  let matrixDrops = [];
  let radarAngle = 0;
  let syntheticBlips = [];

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

  function addLine() {
    const [tag, message, color] = messages[lineIndex % messages.length];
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
    status.textContent = `> ${steps[stepIndex]} ... ${Math.floor(progress)}%`;
    if (progress >= 100) {
      log.append(create("div", "ghost-step-complete", `===== ${steps[stepIndex]}: DEMO COMPLETE =====`));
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
    addLine();
    status.textContent = "SIMULATION RESTARTED · OFFLINE VISUALS ONLY";
  }

  function showLaunchStatus(message, state = "") {
    const card = create("section", "ghost-launch-card");
    card.setAttribute("aria-live", "polite");
    card.append(
      create("h2", "", "Run the original Python program"),
      create("p", "ghost-launch-note", "The unchanged Tkinter script opens in a separate desktop window. Its terminal activity is fictional display text; it does not scan networks, download files, or run attacks."),
    );
    const statusMessage = create("p", `ghost-launch-status${state ? ` ${state}` : ""}`, message);
    card.append(statusMessage);
    screen.replaceChildren(card);
    return statusMessage;
  }

  function start(event) {
    if (open) return;
    open = true;
    returnFocus = event.currentTarget instanceof HTMLElement ? event.currentTarget : null;
    previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    closeButton.focus();

    const statusMessage = showLaunchStatus("Checking local Python launcher…", "pending");
    const localHosts = new Set(["localhost", "127.0.0.1", "::1", "[::1]"]);
    if (location.protocol !== "http:" || !localHosts.has(location.hostname.toLowerCase())) {
      statusMessage.textContent = "This desktop launcher is available only when the website and API are running on this computer.";
      statusMessage.classList.add("error");
      return;
    }

    const apiOrigin = new URL(location.origin);
    apiOrigin.port = "18000";
    void fetch(`${apiOrigin.origin}/api/local/ghost-terminal`, {
      method: "POST",
      headers: { Accept: "application/json" },
      credentials: "omit",
    }).then(async (response) => {
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        const messages = {
          403: "Launch denied: the request must come from this computer and an allowed local website origin.",
          404: "The native launcher is disabled outside local development.",
          501: "The native Tkinter launcher is currently supported on Windows.",
          503: "The local Python/Tkinter launcher is unavailable. Check the API terminal and Python installation.",
        };
        throw new Error(messages[response.status] || "The local launcher could not be started.");
      }
      statusMessage.textContent = result.status === "already_running"
        ? "GHOST Terminal is already running in its desktop window."
        : "GHOST Terminal started in a separate desktop window. Close it with Escape or its window controls.";
      statusMessage.classList.remove("pending", "error");
      statusMessage.classList.add("success");
    }).catch((error) => {
      statusMessage.textContent = error instanceof TypeError
        ? "Could not reach FastAPI on 127.0.0.1:18000. Start the local API, then try again."
        : error.message;
      statusMessage.classList.remove("pending");
      statusMessage.classList.add("error");
    });
  }

  function close() {
    if (!open) return;
    open = false;
    closeOverlay();
    window.clearInterval(lineTimer);
    window.clearInterval(progressTimer);
    window.cancelAnimationFrame(animationFrame);
    lineTimer = 0;
    progressTimer = 0;
    animationFrame = 0;
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = previousOverflow;
    if (audioContext && audioContext.state !== "closed") void audioContext.suspend();
    returnFocus?.focus();
    returnFocus = null;
  }

  function toggleSound() {
    soundEnabled = !soundEnabled;
    soundButton.textContent = `SOUND: ${soundEnabled ? "ON" : "OFF"}`;
    soundButton.setAttribute("aria-pressed", String(soundEnabled));
    tone(560);
  }

  closeButton.addEventListener("click", close);
  modal.addEventListener("click", (event) => {
    if (event.target === modal) close();
  });
  document.querySelectorAll(".terminal-trigger").forEach((button) => button.addEventListener("click", start));
  document.addEventListener("keydown", (event) => {
    if (!open) return;
    if (event.key === "Escape") {
      event.preventDefault();
      close();
    }
  });
})();