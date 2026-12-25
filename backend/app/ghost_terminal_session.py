import asyncio
import ipaddress
from threading import Lock
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

EVENT_DELAY_SECONDS = 0.55
MAX_ACTIVE_SESSIONS = 8
MAX_EVENT_TEXT_LENGTH = 180
SEND_TIMEOUT_SECONDS = 5

DEMO_EVENTS = (
    {"type": "status", "text": "SERVER DEMO CONNECTED · SIMULATION ONLY"},
    {"type": "line", "tag": "[BOOT]", "text": "Starting the fictional GHOST visual simulation", "color": "cyan"},
    {"type": "line", "tag": "[LAB]", "text": "Loading local-only visual components", "color": "green"},
    {"type": "line", "tag": "[DEMO]", "text": "Synthetic lab node 127.0.0.1 · display only", "color": "blue"},
    {"type": "line", "tag": "[POLICY]", "text": "Training scenario active · no system access", "color": "purple"},
    {"type": "line", "tag": "[STREAM]", "text": "Generating fictional event data", "color": "orange"},
    {"type": "line", "tag": "[SAFETY]", "text": "No network targets contacted · no credentials collected", "color": "green"},
    {"type": "line", "tag": "[AUDIT]", "text": "Visual event recorded in this browser session", "color": "pink"},
    {"type": "line", "tag": "[READY]", "text": "GHOST TERMINAL VISUAL SIMULATION", "color": "cyan"},
    {"type": "complete", "text": "DEMO STREAM COMPLETE · NO PROCESS WAS STARTED"},
)

_active_sessions = 0
_active_sessions_lock = Lock()


def _reserve_session() -> bool:
    global _active_sessions
    with _active_sessions_lock:
        if _active_sessions >= MAX_ACTIVE_SESSIONS:
            return False
        _active_sessions += 1
        return True


def _release_session() -> None:
    global _active_sessions
    with _active_sessions_lock:
        _active_sessions = max(0, _active_sessions - 1)


def _allowed_origin(
    origin: str | None,
    allowed_origins: list[str],
    allow_loopback_development: bool,
) -> bool:
    if not origin:
        return False
    normalized_origin = origin.rstrip("/").lower()
    configured_origins = {value.rstrip("/").lower() for value in allowed_origins}
    if normalized_origin in configured_origins:
        return True
    if not allow_loopback_development:
        return False
    try:
        parsed = urlsplit(origin)
        port = parsed.port
        hostname = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if parsed.scheme != "http" or not parsed.netloc or parsed.path not in ("", "/"):
        return False
    if parsed.query or parsed.fragment or parsed.username or parsed.password:
        return False
    if port is not None and not 1 <= port <= 65535:
        return False
    if hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def create_ghost_terminal_router(
    allowed_origins: list[str],
    allow_loopback_development: bool = False,
) -> APIRouter:
    router = APIRouter()

    @router.websocket("/api/local/ghost-terminal/session")
    async def ghost_terminal_session(websocket: WebSocket):
        origin = websocket.headers.get("origin")
        if not _allowed_origin(origin, allowed_origins, allow_loopback_development):
            await websocket.close(code=1008, reason="Origin is not allowed")
            return

        if not _reserve_session():
            await websocket.close(code=1013, reason="Demo sessions are busy")
            return

        try:
            await websocket.accept()
            for index, event in enumerate(DEMO_EVENTS):
                if any(
                    isinstance(value, str) and len(value) > MAX_EVENT_TEXT_LENGTH
                    for value in event.values()
                ):
                    await websocket.close(code=1011, reason="Invalid demo event")
                    return
                await asyncio.wait_for(
                    websocket.send_json(dict(event)),
                    timeout=SEND_TIMEOUT_SECONDS,
                )
                if index + 1 < len(DEMO_EVENTS):
                    await asyncio.sleep(EVENT_DELAY_SECONDS)
            await websocket.close(code=1000, reason="Demo stream complete")
        except WebSocketDisconnect:
            pass
        except asyncio.TimeoutError:
            try:
                await websocket.close(code=1013, reason="Demo client is too slow")
            except (WebSocketDisconnect, OSError, RuntimeError):
                pass
        finally:
            _release_session()

    return router