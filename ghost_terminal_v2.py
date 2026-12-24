import io
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import wave

try:
    import winsound  # Windows only
except ImportError:
    winsound = None

GREEN, DIM, DARK, RED, BG = "#00ff66", "#00803a", "#003b1c", "#ff3344", "#000000"
FONT = "Consolas" if sys.platform.startswith("win") else "Courier"
RATE = 22050


# ---------------- speech (voice without browser) ----------------
def speak(text):
    """Non-blocking system text-to-speech (Windows SAPI / macOS say / Linux espeak)."""
    def _run():
        try:
            if sys.platform.startswith("win"):
                safe = text.replace("'", "''")
                cmd = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    "$s.Rate = -1; "
                    f"$s.Speak('{safe}');"
                )
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", cmd],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            elif sys.platform == "darwin" and shutil.which("say"):
                subprocess.Popen(["say", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif shutil.which("espeak"):
                subprocess.Popen(["espeak", "-s", "145", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    threading.Thread(target=_run, daemon=True).start()


# ---------------- sound ----------------
def tone(freq, ms, vol=0.25, square=False):
    n = int(RATE * ms / 1000)
    out = []
    for i in range(n):
        s = math.sin(2 * math.pi * freq * i / RATE)
        if square:
            s = 1.0 if s >= 0 else -1.0
        fade = min(1.0, i / 80, (n - i) / 80)
        out.append(s * vol * fade)
    return out


def make_wav(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(s * 32767)) for s in samples))
    return buf.getvalue()


class Sound:
    def __init__(self):
        self.muted = False
        self.proc = None
        self.folder = tempfile.mkdtemp(prefix="hackergui_")
        self.player = None
        if not winsound:
            for cmd in ("afplay", "paplay", "aplay"):
                if shutil.which(cmd):
                    self.player = cmd
                    break

        sounds = {
            "boot": sum((tone(f, 90) for f in (220, 330, 440, 660, 880)), []),
            "key": tone(1800, 18, 0.12, True),
            "beep": tone(1200, 70) + tone(1600, 70),
            "alarm": (tone(880, 180, 0.2, True) + tone(440, 180, 0.2, True)) * 3,
            "granted": sum((tone(f, 110) for f in (523, 659, 784, 1046)), []) + tone(1046, 300),
            "denied": tone(160, 220, 0.25, True) + tone(120, 280, 0.25, True),
        }
        self.files = {}
        for name, samples in sounds.items():
            path = os.path.join(self.folder, name + ".wav")
            with open(path, "wb") as f:
                f.write(make_wav(samples))
            self.files[name] = path

    def play(self, name, important=False):
        if self.muted:
            return
        busy = self.proc is not None and self.proc.poll() is None
        try:
            if winsound:
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                if not important:
                    flags |= winsound.SND_NOSTOP
                winsound.PlaySound(self.files[name], flags)
            elif self.player:
                if busy and not important:
                    return
                if busy:
                    self.proc.terminate()
                self.proc = subprocess.Popen(
                    [self.player, self.files[name]],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (RuntimeError, OSError):
            pass

    def close(self):
        if winsound:
            winsound.PlaySound(None, 0)
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        shutil.rmtree(self.folder, ignore_errors=True)


# ---------------- GUI ----------------
STEPS = [
    "SCANNING PORTS", "BYPASSING FIREWALL", "CRACKING PASSWORD",
    "INJECTING PAYLOAD", "DECRYPTING DATABASE", "DOWNLOADING SECRET FILES",
    "ERASING TRACES",
]


def fake_line():
    ip = "10.%d.%d.%d" % tuple(random.randint(0, 255) for _ in range(3))
    code = "".join(random.choice("0123456789ABCDEF") for _ in range(16))
    return random.choice([
        f"[+] connecting to {ip}:{random.choice([22, 80, 443, 8080])} ... OK",
        f"[*] hash 0x{code} matched",
        f"root@ghost:~# ./exploit --target {ip} --stealth",
        f"[!] firewall node {random.randint(1, 99)} disabled",
        f">> packet {code[:8]} intercepted ({random.randint(40, 1500)} bytes)",
        f"[+] decrypting block {random.randint(1000, 9999)} :: {code}",
        f"[*] proxy chain rerouted via NODE-{code[:4]}",
    ])


class HackerGUI:
    def __init__(self, root):
        self.root = root
        self.sound = Sound()
        self.full = True
        self.drops = []
        self.step = 0
        self.progress = 0.0
        self.paused = False

        # Auto popup state
        self.popup = None
        self.popup_job = None

        # Overlay modal state (0-9 keys) - runs inside the SAME window
        self.overlay = None
        self.overlay_job = None

        root.title("GHOST TERMINAL")
        root.configure(bg=BG)
        root.geometry("1100x700")
        root.attributes("-fullscreen", True)
        root.bind("<Escape>", self.on_escape)
        root.bind("<F11>", lambda e: self.toggle_full())
        root.bind("m", lambda e: self.toggle_mute())
        root.bind("M", lambda e: self.toggle_mute())
        root.bind("<space>", lambda e: self.restart())

        # Bind 0-9 (top row & numpad) to pop-ups INSIDE this Python window
        for d in range(10):
            root.bind(str(d), lambda e, n=d: self.open_screen(n))
            root.bind(f"<KP_{d}>", lambda e, n=d: self.open_screen(n))

        root.protocol("WM_DELETE_WINDOW", self.quit)

        tk.Label(root, text="▓▒░  GHOST TERMINAL v4.2  ░▒▓", fg=GREEN, bg=BG,
                 font=(FONT, 22, "bold")).pack(pady=6)

        bottom = tk.Frame(root, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=10, pady=8)
        self.status = tk.Label(bottom, fg=GREEN, bg=BG, font=(FONT, 14, "bold"), anchor="w")
        self.status.pack(fill="x")
        self.bar = tk.Canvas(bottom, height=26, bg=BG, highlightthickness=1,
                             highlightbackground=GREEN)
        self.bar.pack(fill="x", pady=4)
        tk.Label(
            bottom,
            text="0-9 pop-up | ESC close pop-up / quit | F11 full screen | M mute | SPACE restart",
            fg=DIM, bg=BG, font=(FONT, 10),
        ).pack()

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=10)
        body.columnconfigure(0, weight=3, uniform="c")
        body.columnconfigure(1, weight=2, uniform="c")
        body.rowconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)

        self.term = tk.Text(body, bg=BG, fg=GREEN, font=(FONT, 11), bd=0, width=1, height=1,
                            highlightthickness=1, highlightbackground=DIM,
                            state="disabled", takefocus=0, wrap="none")
        self.term.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 8))
        self.matrix = self.panel(body, 0)
        self.radar = self.panel(body, 1)
        self.angle = 0
        self.blips = []

        root.focus_force()
        self.sound.play("boot", important=True)
        self.type_loop()
        self.matrix_loop()
        self.radar_loop()
        self.progress_loop()

    # ---------------- Background Python Loops (unchanged) ----------------
    def panel(self, parent, row):
        c = tk.Canvas(parent, bg=BG, width=1, height=1,
                      highlightthickness=1, highlightbackground=DIM)
        c.grid(row=row, column=1, sticky="nsew", pady=(0, 8) if row == 0 else 0)
        return c

    def write(self, text):
        self.term.config(state="normal")
        self.term.insert("end", text + "\n")
        extra = int(self.term.index("end-1c").split(".")[0]) - 200
        if extra > 0:
            self.term.delete("1.0", f"{extra + 1}.0")
        self.term.see("end")
        self.term.config(state="disabled")

    def type_loop(self):
        if not self.paused:
            self.write(fake_line())
            if random.random() < 0.6 and not self.overlay:
                self.sound.play("key")
        self.root.after(random.randint(60, 220), self.type_loop)

    def matrix_loop(self):
        c = self.matrix
        w, h, size = c.winfo_width(), c.winfo_height(), 16
        cols = max(1, w // size)
        if len(self.drops) != cols:
            self.drops = [random.randint(-h, 0) for _ in range(cols)]
        c.delete("all")
        for i, y in enumerate(self.drops):
            for k, color in enumerate(("#ccffdd", GREEN, GREEN, DIM, DIM, DARK, DARK)):
                c.create_text(i * size + 8, y - k * size, fill=color, font=(FONT, 11),
                              text=random.choice("01ABCDEF#$%&@<>*+="))
            self.drops[i] = y + size if y - 7 * size < h else random.randint(-h // 2, 0)
        self.root.after(80, self.matrix_loop)

    def radar_loop(self):
        c = self.radar
        w, h = c.winfo_width(), c.winfo_height()
        cx, cy, r = w / 2, h / 2, max(10, min(w, h) / 2 - 12)
        c.delete("all")
        for k in (1, 0.66, 0.33):
            c.create_oval(cx - r * k, cy - r * k, cx + r * k, cy + r * k, outline=DIM)
        c.create_line(cx - r, cy, cx + r, cy, fill=DARK)
        c.create_line(cx, cy - r, cx, cy + r, fill=DARK)
        self.angle = (self.angle + 6) % 360
        a = math.radians(self.angle)
        c.create_line(cx, cy, cx + r * math.cos(a), cy + r * math.sin(a), fill=GREEN, width=3)
        if random.random() < 0.08:
            self.blips.append([random.uniform(0, 6.28), random.uniform(0.2, 0.95), 25])
        for b in self.blips:
            x, y = cx + r * b[1] * math.cos(b[0]), cy + r * b[1] * math.sin(b[0])
            c.create_oval(x - 4, y - 4, x + 4, y + 4, fill=RED, outline="")
            b[2] -= 1
        self.blips = [b for b in self.blips if b[2] > 0]
        c.create_text(8, 8, anchor="nw", text="TARGET TRACKER", fill=GREEN, font=(FONT, 10))
        self.root.after(50, self.radar_loop)

    def progress_loop(self):
        if not self.paused:
            self.progress = min(100.0, self.progress + random.uniform(0.5, 3.5))
            name = STEPS[self.step]
            self.status.config(text=f"> {name} ... {int(self.progress)}%", fg=GREEN)
            self.draw_bar()
            if self.progress >= 100:
                self.finish_step()
        self.root.after(120, self.progress_loop)

    def draw_bar(self):
        self.bar.delete("all")
        width = self.bar.winfo_width() * self.progress / 100
        self.bar.create_rectangle(0, 0, width, 40, fill=GREEN, outline="")

    def finish_step(self):
        self.write(f"\n===== {STEPS[self.step]}: COMPLETE =====\n")
        self.progress = 0
        self.step += 1
        if self.step == len(STEPS):
            self.step = 0
            self.paused = True
            self.show_popup("ACCESS GRANTED", GREEN, "granted", 4000)
        elif self.step == 2:
            self.paused = True
            self.show_popup("⚠ INTRUSION DETECTED ⚠", RED, "alarm", 2200)
        else:
            self.sound.play("beep", important=True)

    def show_popup(self, text, color, sound, ms):
        if self.overlay:
            self.paused = False
            return
        self.popup = tk.Label(self.root, text=f"\n  {text}  \n", fg=color, bg=BG,
                              font=(FONT, 36, "bold"), highlightthickness=4,
                              highlightbackground=color)
        self.popup.place(relx=0.5, rely=0.5, anchor="center")
        self.sound.play(sound, important=True)
        self.popup_job = self.root.after(ms, self.close_popup)

    def close_popup(self):
        if self.popup_job:
            self.root.after_cancel(self.popup_job)
            self.popup_job = None
        if self.popup:
            self.popup.destroy()
            self.popup = None
        self.paused = False

    # ---------------- In-Window Pop-up Overlays (Keys 0-9) ----------------
    def close_overlay(self):
        if self.overlay_job:
            self.root.after_cancel(self.overlay_job)
            self.overlay_job = None
        if self.overlay:
            self.overlay.destroy()
            self.overlay = None

    def make_overlay(self, title, red=False, width=600, height=400):
        self.close_overlay()
        color = RED if red else GREEN
        frame = tk.Frame(self.root, bg=BG, width=width, height=height,
                         highlightthickness=4, highlightbackground=color)
        frame.place(relx=0.5, rely=0.5, anchor="center")
        frame.pack_propagate(False)

        header = tk.Frame(frame, bg=BG)
        header.pack(fill="x", padx=12, pady=(10, 4))
        lbl = tk.Label(header, text=title, fg=color, bg=BG, font=(FONT, 20, "bold"))
        lbl.pack(side="left", expand=True)
        close_btn = tk.Button(header, text="×", command=self.close_overlay,
                              fg=color, bg=BG, activeforeground=BG, activebackground=color,
                              bd=1, relief="solid", font=(FONT, 14, "bold"), width=2, cursor="hand2")
        close_btn.pack(side="right")

        self.overlay = frame
        return frame, lbl, color

    def say(self, text):
        if not self.sound.muted:
            speak(text)

    def open_screen(self, n):
        self.sound.play("beep", important=True)
        if n == 0:
            self.screen_connect()
        elif n == 1:
            self.screen_simple("PERMISSION GRANTED", "🔓", "ACCESS GRANTED", GREEN, "granted",
                               "Permission granted. Welcome, agent.")
        elif n == 2:
            self.screen_simple("ACCESS DENIED", "✖", "INTRUDER ALERT", RED, "denied",
                               "Access denied. Intruder alert.", red=True)
        elif n == 3:
            self.screen_progress("INSTALLING MALWARE", "☠", "MALWARE INSTALLED", red=True,
                                 say_text="Warning. Installing malware.")
        elif n == 4:
            self.screen_destruct()
        elif n == 5:
            self.screen_neural()
        elif n == 6:
            self.screen_compile()
        elif n == 7:
            self.screen_traffic()
        elif n == 8:
            self.screen_progress("DOWNLOADING CONFIDENTIAL DATA", "📁", "DOWNLOAD COMPLETE", red=False,
                                 say_text="Opening top secret files. Downloading confidential data.")
        elif n == 9:
            self.screen_top_secret()

    def screen_simple(self, title, icon, footer, color, snd, say_text, red=False):
        frame, _, _ = self.make_overlay(title, red=red)
        tk.Label(frame, text=icon, fg=color, bg=BG, font=(FONT, 72, "bold")).pack(expand=True)
        tk.Label(frame, text=footer, fg=color, bg=BG, font=(FONT, 20, "bold")).pack(pady=(0, 24))
        self.sound.play(snd, important=True)
        self.say(say_text)
        if red:
            self._flash(frame, 0)

    def _flash(self, widget, tick):
        if self.overlay is not widget:
            return
        bg = "#330000" if tick % 2 == 0 else BG
        widget.config(bg=bg)
        for child in widget.winfo_children():
            if isinstance(child, (tk.Label, tk.Frame)):
                child.config(bg=bg)
        self.overlay_job = self.root.after(350, lambda: self._flash(widget, tick + 1))

    def screen_top_secret(self):
        frame, _, _ = self.make_overlay("CLASSIFIED", red=True)
        box = tk.Label(frame, text="  TOP SECRET  ", fg=RED, bg=BG,
                       font=(FONT, 42, "bold"), bd=6, relief="solid",
                       highlightthickness=4, highlightbackground=RED)
        box.pack(expand=True)
        tk.Label(frame, text="AUTHORIZED PERSONNEL ONLY", fg=RED, bg=BG,
                 font=(FONT, 14, "bold")).pack(pady=(0, 24))
        self.sound.play("alarm", important=True)
        self.say("Top secret. Authorized personnel only.")
        self._flash(frame, 0)

    def screen_connect(self):
        frame, title_lbl, color = self.make_overlay("ESTABLISHING CONNECTION")
        c = tk.Canvas(frame, bg=BG, width=540, height=300, highlightthickness=0)
        c.pack(expand=True, pady=(0, 14))
        self.say("Establishing secure satellite connection. Please stand by.")
        state = {"t": 0}

        def tick():
            if self.overlay is not frame:
                return
            t = state["t"]
            state["t"] += 1
            c.delete("all")
            cx, cy, r = 270, 140, 95
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=DIM, width=2)
            for i in range(6):
                rx = max(2, abs(math.cos(t / 30 + i * 0.52)) * r)
                c.create_oval(cx - rx, cy - r, cx + rx, cy + r, outline=DIM)
            for k in (-0.5, 0, 0.5):
                dy = r * math.sin(k)
                dx = r * math.cos(k)
                c.create_line(cx - dx, cy + dy, cx + dx, cy + dy, fill=DIM)
            for i in range(3):
                a = t / 45 + i * 2.1
                sx, sy = cx + 165 * math.cos(a), cy + 105 * math.sin(a)
                c.create_rectangle(sx - 20, sy - 4, sx - 6, sy + 4, fill=GREEN, outline="")
                c.create_rectangle(sx + 6, sy - 4, sx + 20, sy + 4, fill=GREEN, outline="")
                c.create_rectangle(sx - 6, sy - 7, sx + 6, sy + 7, fill=GREEN, outline="")
                c.create_line(sx, sy, cx, cy, fill=GREEN, dash=(4, 6))
            msg = "SYNCING SATELLITES" + "." * ((t // 8) % 4) if t < 120 else "CONNECTION ESTABLISHED"
            c.create_text(270, 275, text=msg, fill=GREEN, font=(FONT, 14, "bold"))
            if t == 120:
                title_lbl.config(text="CONNECTION ESTABLISHED")
                self.sound.play("granted", important=True)
                self.say("Connection established.")
            elif t < 120 and t % 30 == 0:
                self.sound.play("beep")
            self.overlay_job = self.root.after(40, tick)

        tick()

    def screen_progress(self, title, icon, done_text, red=False, say_text=""):
        frame, title_lbl, color = self.make_overlay(title, red=red)
        tk.Label(frame, text=icon, fg=color, bg=BG, font=(FONT, 64, "bold")).pack(pady=(16, 10))
        bar = tk.Canvas(frame, width=480, height=34, bg=BG, highlightthickness=2,
                        highlightbackground=color)
        bar.pack(pady=10)
        pct_lbl = tk.Label(frame, text="0%", fg=color, bg=BG, font=(FONT, 18, "bold"))
        pct_lbl.pack()
        if red:
            self.sound.play("alarm", important=True)
        if say_text:
            self.say(say_text)
        state = {"p": 0.0}

        def tick():
            if self.overlay is not frame:
                return
            state["p"] = min(100.0, state["p"] + random.uniform(1.0, 3.5))
            p = state["p"]
            bar.delete("all")
            bar.create_rectangle(0, 0, 480 * p / 100, 34, fill=color, outline="")
            pct_lbl.config(text=f"{int(p)}%")
            if p >= 100:
                title_lbl.config(text=done_text)
                self.sound.play("alarm" if red else "granted", important=True)
                self.say(done_text)
                return
            self.overlay_job = self.root.after(100, tick)

        tick()

    def screen_destruct(self):
        frame, _, _ = self.make_overlay("SELF DESTRUCT", red=True)
        num = tk.Label(frame, text="599", fg=RED, bg=BG, font=(FONT, 86, "bold"))
        num.pack(expand=True)
        tk.Label(frame, text="SEQUENCE ENGAGED", fg=RED, bg=BG, font=(FONT, 20, "bold")).pack(pady=(0, 24))
        self.sound.play("alarm", important=True)
        self.say("Warning. Self destruct sequence engaged.")
        state = {"n": 599}

        def tick():
            if self.overlay is not frame:
                return
            if state["n"] > 0:
                state["n"] -= 1
                num.config(text=str(state["n"]))
                self.sound.play("beep")
            self.overlay_job = self.root.after(1000, tick)

        tick()

    def screen_neural(self):
        frame, _, _ = self.make_overlay("NEURAL NETWORK TRACING")
        c = tk.Canvas(frame, bg=BG, width=540, height=300, highlightthickness=0)
        c.pack(expand=True, pady=(0, 14))
        self.say("Tracing neural network.")
        pts = [[random.uniform(20, 520), random.uniform(20, 280),
                random.uniform(-3, 3), random.uniform(-3, 3)] for _ in range(26)]

        def tick():
            if self.overlay is not frame:
                return
            c.delete("all")
            for p in pts:
                p[0] += p[2]
                p[1] += p[3]
                if p[0] < 10 or p[0] > 530:
                    p[2] *= -1
                if p[1] < 10 or p[1] > 290:
                    p[3] *= -1
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                    if d < 110:
                        c.create_line(pts[i][0], pts[i][1], pts[j][0], pts[j][1], fill=DIM)
            for p in pts:
                c.create_oval(p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4, fill=GREEN, outline="")
            self.overlay_job = self.root.after(50, tick)

        tick()

    def screen_compile(self):
        frame, _, _ = self.make_overlay("COMPILING CODE")
        c = tk.Canvas(frame, bg=BG, width=540, height=300, highlightthickness=0)
        c.pack(expand=True, pady=(0, 14))
        self.say("Compiling exploit code.")
        drops = [random.randint(-20, 0) for _ in range(34)]

        def tick():
            if self.overlay is not frame:
                return
            c.delete("all")
            for i, y in enumerate(drops):
                for k, col in enumerate(("#ccffdd", GREEN, GREEN, DIM, DARK)):
                    c.create_text(i * 16 + 8, (y - k) * 16, fill=col, font=(FONT, 11),
                                  text=random.choice("01ABCDEF<>/{}[];="))
                drops[i] = y + 1 if (y - 5) * 16 < 300 else random.randint(-12, 0)
            self.overlay_job = self.root.after(70, tick)

        tick()

    def screen_traffic(self):
        frame, _, _ = self.make_overlay("LIVE TRAFFIC")
        c = tk.Canvas(frame, bg=BG, width=540, height=300, highlightthickness=0)
        c.pack(expand=True, pady=(0, 14))
        self.say("Monitoring network traffic.")
        vals = [random.uniform(30, 270) for _ in range(36)]

        def tick():
            if self.overlay is not frame:
                return
            vals.pop(0)
            vals.append(random.uniform(30, 270))
            c.delete("all")
            for x in range(0, 541, 45):
                c.create_line(x, 0, x, 300, fill=DARK)
            for y in range(0, 301, 30):
                c.create_line(0, y, 540, y, fill=DARK)
            coords = []
            for i, v in enumerate(vals):
                coords.extend([i * 540 / 35, v])
            c.create_line(*coords, fill=GREEN, width=3)
            self.overlay_job = self.root.after(140, tick)

        tick()

    # ---------------- Controls ----------------
    def on_escape(self, event=None):
        if self.overlay:
            self.close_overlay()
        else:
            self.quit()

    def restart(self):
        self.close_popup()
        self.close_overlay()
        self.step, self.progress = 0, 0.0
        self.sound.play("boot", important=True)

    def toggle_full(self):
        self.full = not self.full
        self.root.attributes("-fullscreen", self.full)

    def toggle_mute(self):
        self.sound.muted = not self.sound.muted

    def quit(self):
        self.close_overlay()
        self.sound.close()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    HackerGUI(window)
    window.mainloop()