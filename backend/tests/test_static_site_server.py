import sys
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from serve import ITClubRequestHandler, build_argument_parser


class TestStaticSiteRouting:
    def test_default_site_directory_is_independent_of_working_directory(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert Path(build_argument_parser().parse_args([]).directory) == PROJECT_ROOT
        status, content_type, body = self.get("/favicon.ico")
        assert status == 200
        assert content_type == "image/png"
        assert body == (PROJECT_ROOT / "assets" / "logo.png").read_bytes()

    @classmethod
    def setup_class(cls):
        site_directory = build_argument_parser().parse_args([]).directory
        handler = partial(ITClubRequestHandler, directory=site_directory)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def teardown_class(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get(self, path):
        try:
            with urlopen(f"{self.base_url}{path}") as response:
                return response.status, response.headers.get_content_type(), response.read()
        except HTTPError as error:
            return error.code, error.headers.get_content_type(), error.read()

    def test_root_and_unknown_routes_serve_the_canonical_home(self):
        expected = (PROJECT_ROOT / "index.html").read_bytes()
        assert b'<base href="/" />' in expected

        for path in ("/", "/index.html", "/nested/section", "/nested/section/"):
            status, content_type, body = self.get(path)
            assert status == 200
            assert content_type == "text/html"
            assert body == expected

    def test_existing_pages_assets_and_admin_entry_are_preserved(self):
        status, _, page = self.get("/events.html")
        assert status == 200
        assert page != (PROJECT_ROOT / "index.html").read_bytes()
        assert b"Events" in page

        status, content_type, logo = self.get("/assets/logo.png")
        assert status == 200
        assert content_type == "image/png"
        assert logo

        status, _, admin = self.get("/admin/")
        assert status == 200
        assert b"Admin Console" in admin

    def test_results_is_a_dedicated_page_not_the_home_fallback(self):
        status, content_type, page = self.get("/results.html")

        assert status == 200
        assert content_type == "text/html"
        assert page != (PROJECT_ROOT / "index.html").read_bytes()
        assert b"<title>Results" in page
        assert b'id="selectionCheckForm"' in page
        assert b'name="name"' in page
        assert b'name="class_name"' in page
        assert b'name="section"' in page
        assert b"Check Result" in page
        assert b"Verified results" in page
        assert b"No verified results yet" in page

    def test_retired_public_page_is_absent_and_no_public_page_links_to_it(self):
        assert not (PROJECT_ROOT / "donations.html").exists()
        for page in PROJECT_ROOT.glob("*.html"):
            assert b"donations.html" not in page.read_bytes()

    def test_missing_asset_is_not_misserved_as_html(self):
        status, _, _ = self.get("/missing-styles.css")
        assert status == 404

    def test_favicon_uses_the_existing_site_logo(self):
        status, content_type, body = self.get("/favicon.ico")
        assert status == 200
        assert content_type == "image/png"
        assert body == (PROJECT_ROOT / "assets" / "logo.png").read_bytes()

    def test_api_paths_are_not_rewritten_to_the_homepage(self):
        for path in ("/api/health", "/api/auth/me"):
            status, _, body = self.get(path)
            assert status == 404
            assert body != (PROJECT_ROOT / "index.html").read_bytes()