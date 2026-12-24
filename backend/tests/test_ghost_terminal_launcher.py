import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app import ghost_terminal_launcher as launcher


def make_request(origin="http://127.0.0.1:8080", client_host="127.0.0.1"):
    headers = [] if origin is None else [(b"origin", origin.encode("ascii"))]
    return Request({
        "type": "http",
        "method": "POST",
        "path": "/api/local/ghost-terminal",
        "headers": headers,
        "client": (client_host, 12345),
        "server": ("127.0.0.1", 18000),
    })


def expect_http_error(status_code, request, app_env="development", origins=None):
    with pytest.raises(HTTPException) as error:
        launcher.launch_local_ghost_terminal(
            request,
            app_env,
            origins or ["http://127.0.0.1:8080"],
        )
    assert error.value.status_code == status_code


def test_launcher_is_disabled_outside_development():
    expect_http_error(404, make_request(), app_env="production")
    expect_http_error(404, make_request(), app_env="test")


@pytest.mark.parametrize("origin", [None, "https://attacker.example"])
def test_launcher_requires_an_allowlisted_origin(origin):
    expect_http_error(403, make_request(origin=origin))


def test_launcher_rejects_non_loopback_clients():
    expect_http_error(403, make_request(client_host="192.0.2.10"))


def test_launcher_rejects_non_windows_hosts(monkeypatch):
    monkeypatch.setattr(launcher, "IS_WINDOWS", False)
    expect_http_error(501, make_request())


def test_launcher_requires_tkinter(monkeypatch):
    monkeypatch.setattr(launcher, "IS_WINDOWS", True)
    monkeypatch.setattr(launcher, "HAS_TKINTER", False)
    expect_http_error(503, make_request())


def test_launcher_starts_only_the_bundled_script_once(monkeypatch):
    monkeypatch.setattr(launcher, "IS_WINDOWS", True)
    monkeypatch.setattr(launcher, "HAS_TKINTER", True)
    monkeypatch.setattr(launcher, "_process", None)
    assert launcher.GHOST_TERMINAL_SCRIPT.is_file()
    spawned = []

    class RunningProcess:
        def poll(self):
            return None

    def fake_popen(args, **kwargs):
        spawned.append((args, kwargs))
        return RunningProcess()

    monkeypatch.setattr(launcher.subprocess, "Popen", fake_popen)
    first = launcher.launch_local_ghost_terminal(
        make_request(), "development", ["http://127.0.0.1:8080"]
    )
    second = launcher.launch_local_ghost_terminal(
        make_request(), "development", ["http://127.0.0.1:8080"]
    )

    assert first == {"status": "started"}
    assert second == {"status": "already_running"}
    assert len(spawned) == 1
    args, kwargs = spawned[0]
    assert args == [str(launcher.sys.executable), "-I", "-B", str(launcher.GHOST_TERMINAL_SCRIPT)]
    assert kwargs["shell"] is False
    assert kwargs["cwd"] == str(launcher.PROJECT_ROOT)