import atexit
import importlib.util
import ipaddress
import os
import re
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
_session_ids = set()
_SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,80}$")


def validate_local_ghost_terminal_request(request: Request, app_env: str, allowed_origins: list[str]) -> None:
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


def _validate_session_id(session_id: str) -> None:
    if not isinstance(session_id, str) or not _SESSION_ID_PATTERN.fullmatch(session_id):
        raise HTTPException(status_code=422, detail="Invalid terminal session.")


def _clear_finished_process() -> None:
    global _process
    if _process is not None and _process.poll() is not None:
        _process = None
        _session_ids.clear()


def launch_local_ghost_terminal(
    request: Request,
    app_env: str,
    allowed_origins: list[str],
    session_id: str,
) -> dict[str, str]:
    global _process

    validate_local_ghost_terminal_request(request, app_env, allowed_origins)
    _validate_session_id(session_id)

    if not IS_WINDOWS:
        raise HTTPException(status_code=501, detail="The native Tkinter launcher is currently supported on Windows.")
    if not HAS_TKINTER:
        raise HTTPException(status_code=503, detail="Tkinter is unavailable in the active Python installation.")
    if not GHOST_TERMINAL_SCRIPT.is_file():
        raise HTTPException(status_code=503, detail="The local GHOST Terminal script is missing.")

    with _launch_lock:
        _clear_finished_process()
        if _process is not None and _process.poll() is None:
            _session_ids.add(session_id)
            return {"status": "already_running"}

        try:
            _process = subprocess.Popen(
                [sys.executable, "-I", "-B", str(GHOST_TERMINAL_SCRIPT)],
                cwd=str(PROJECT_ROOT),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
        except OSError:
            _process = None
            raise HTTPException(status_code=503, detail="The native GHOST Terminal could not be started.")
        _session_ids.clear()
        _session_ids.add(session_id)

    return {"status": "started"}


def _terminate_process_tree(process) -> bool:
    if process.poll() is not None:
        return True

    if IS_WINDOWS:
        try:
            subprocess.run(
                ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            pass

    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            process.terminate()
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
                process.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                return False
        except OSError:
            return False
    except OSError:
        return False

    return process.poll() is not None


def stop_local_ghost_terminal(
    request: Request,
    app_env: str,
    allowed_origins: list[str],
    session_id: str,
) -> dict[str, str]:
    global _process

    validate_local_ghost_terminal_request(request, app_env, allowed_origins)
    _validate_session_id(session_id)

    with _launch_lock:
        _clear_finished_process()
        if _process is None:
            return {"status": "not_running"}
        if session_id not in _session_ids:
            return {"status": "not_owned"}

        _session_ids.remove(session_id)
        if _session_ids:
            return {"status": "still_in_use"}

        process = _process
        if not _terminate_process_tree(process):
            _session_ids.add(session_id)
            raise HTTPException(status_code=503, detail="The local GHOST Terminal could not be stopped.")
        _process = None
        _session_ids.clear()

    return {"status": "stopped"}


def _stop_process_at_exit() -> None:
    global _process
    with _launch_lock:
        process = _process
        if process is not None and process.poll() is None:
            _terminate_process_tree(process)
        _process = None
        _session_ids.clear()


atexit.register(_stop_process_at_exit)