import importlib.util
import ipaddress
import os
import subprocess
import sys
from pathlib import Path
from threading import Lock

from fastapi import HTTPException, Request

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GHOST_TERMINAL_SCRIPT = PROJECT_ROOT / "ghost_terminal_v2.py"
IS_WINDOWS = os.name == "nt"
HAS_TKINTER = importlib.util.find_spec("tkinter") is not None
_launch_lock = Lock()
_process = None


def launch_local_ghost_terminal(request: Request, app_env: str, allowed_origins: list[str]) -> dict[str, str]:
    global _process

    if app_env != "development":
        raise HTTPException(status_code=404, detail="Local desktop launcher is disabled.")

    origin = request.headers.get("origin")
    if not origin or origin not in allowed_origins:
        raise HTTPException(status_code=403, detail="Request origin is not allowed.")

    client = request.client
    try:
        client_address = ipaddress.ip_address(client.host) if client else None
    except ValueError:
        client_address = None
    if client_address is None or not client_address.is_loopback:
        raise HTTPException(status_code=403, detail="The desktop launcher is restricted to this computer.")

    if not IS_WINDOWS:
        raise HTTPException(status_code=501, detail="The native Tkinter launcher is currently supported on Windows.")
    if not HAS_TKINTER:
        raise HTTPException(status_code=503, detail="Tkinter is unavailable in the active Python installation.")
    if not GHOST_TERMINAL_SCRIPT.is_file():
        raise HTTPException(status_code=503, detail="The local GHOST Terminal script is missing.")

    with _launch_lock:
        if _process is not None and _process.poll() is None:
            return {"status": "already_running"}

        try:
            _process = subprocess.Popen(
                [sys.executable, "-I", "-B", str(GHOST_TERMINAL_SCRIPT)],
                cwd=str(PROJECT_ROOT),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            _process = None
            raise HTTPException(status_code=503, detail="The native GHOST Terminal could not be started.")

    return {"status": "started"}