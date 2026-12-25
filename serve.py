import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from backend.app.security_headers import api_content_security_policy, legacy_content_security_policy, websocket_sources_for_origin


STATIC_ASSET_SUFFIXES = {
    ".avif",
    ".cjs",
    ".css",
    ".csv",
    ".eot",
    ".gif",
    ".ico",
    ".jpeg",
    ".jpg",
    ".js",
    ".json",
    ".mjs",
    ".mp3",
    ".mp4",
    ".otf",
    ".pdf",
    ".png",
    ".svg",
    ".ttf",
    ".txt",
    ".wasm",
    ".webm",
    ".webmanifest",
    ".webp",
    ".woff",
    ".woff2",
    ".xml",
}
PUBLIC_SITE_FILES = {
    "community.html", "code-runner.html", "code-runner.js", "events.html", "ghost-terminal.js",
    "footer.css", "footer.js", "index.html", "join.html", "programs.html", "projects.html", "results.html", "script.js",
    "styles.css", "team.html",
}
PUBLIC_SITE_DIRECTORIES = {"admin", "assets"}
PRIVATE_SITE_ROOTS = {"backend", "docs", "frontend", "node_modules", "platform", ".git"}


class ITClubRequestHandler(SimpleHTTPRequestHandler):
    def _is_private_request(self, request_path):
        if request_path == "/favicon.ico":
            return False
        decoded_path = unquote(request_path)
        if "\\" in decoded_path:
            return True
        relative = PurePosixPath(decoded_path.lstrip("/"))
        if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
            return True
        parts = relative.parts
        if not parts:
            return False
        if parts[0].startswith(".") or parts[0] in PRIVATE_SITE_ROOTS or parts[0] in {"api", "docs", "openapi.json", "redoc"}:
            return True
        if parts[0] in PUBLIC_SITE_DIRECTORIES:
            return relative.suffix.lower() == ".map" or any(part.startswith(".") for part in parts)
        if len(parts) == 1 and parts[0] in PUBLIC_SITE_FILES:
            return False
        return bool(relative.suffix)

    def send_head(self):
        request_path = urlsplit(self.path).path
        requested_file = Path(self.translate_path(request_path))
        missing_document = not requested_file.exists()
        directory_without_index = requested_file.is_dir() and not (requested_file / "index.html").is_file()
        is_static_asset = Path(request_path).suffix.lower() in STATIC_ASSET_SUFFIXES
        is_api_request = request_path == "/api" or request_path.startswith("/api/")

        if self._is_private_request(request_path):
            self.send_error(404, "File not found")
            return None
        if request_path == "/favicon.ico" and not requested_file.is_file():
            self.path = "/assets/logo.png"
        elif (missing_document or directory_without_index) and not is_static_asset and not is_api_request:
            self.path = "/index.html"

        return super().send_head()

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        request_path = urlsplit(self.path).path
        page_path = Path(self.translate_path(request_path))
        if page_path.is_dir() and (page_path / "index.html").is_file():
            page_path = page_path / "index.html"
            request_path = f"{request_path.rstrip('/')}/index.html" if request_path != "/" else "/index.html"
        if page_path.is_file() and page_path.suffix.lower() == ".html":
            sandbox_runner = request_path == "/code-runner.html"
            websocket_sources = () if sandbox_runner else websocket_sources_for_origin(f"http://{self.headers.get('Host', '127.0.0.1')}", True)
            self.send_header("Content-Security-Policy", legacy_content_security_policy(page_path.read_bytes(), sandbox_runner, websocket_sources))
            self.send_header("X-Frame-Options", "SAMEORIGIN" if sandbox_runner else "DENY")
        else:
            self.send_header("Content-Security-Policy", api_content_security_policy())
            self.send_header("X-Frame-Options", "DENY")
        super().end_headers()


def build_argument_parser():
    parser = argparse.ArgumentParser(description="Serve the IT Club site with an index.html route fallback.")
    parser.add_argument("--bind", default="127.0.0.1", help="interface to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="port to serve on (default: 8080)")
    parser.add_argument(
        "--directory",
        default=str(Path(__file__).resolve().parent),
        help="site directory (default: directory containing serve.py)",
    )
    return parser


def main():
    args = build_argument_parser().parse_args()

    handler = partial(ITClubRequestHandler, directory=args.directory)
    server = ThreadingHTTPServer((args.bind, args.port), handler)
    print(f"Serving IT Club site at http://{args.bind}:{args.port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()