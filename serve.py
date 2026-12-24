import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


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
    ".map",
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


class ITClubRequestHandler(SimpleHTTPRequestHandler):
    def send_head(self):
        request_path = urlsplit(self.path).path
        requested_file = Path(self.translate_path(request_path))
        missing_document = not requested_file.exists()
        directory_without_index = requested_file.is_dir() and not (requested_file / "index.html").is_file()
        is_static_asset = Path(request_path).suffix.lower() in STATIC_ASSET_SUFFIXES
        is_api_request = request_path == "/api" or request_path.startswith("/api/")

        if request_path == "/favicon.ico" and not requested_file.is_file():
            self.path = "/assets/logo.png"
        elif (missing_document or directory_without_index) and not is_static_asset and not is_api_request:
            self.path = "/index.html"

        return super().send_head()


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