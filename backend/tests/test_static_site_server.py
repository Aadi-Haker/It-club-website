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
        assert b"Super Admin ID" in admin
        assert b'name="username"' in admin
        assert b'value="001"' not in admin
        assert b'name="password"' in admin
        assert b'type="password"' in admin
        assert b'id="loginError"' in admin
        assert b'id="accessLink"' in admin

        status, _, account_access = self.get("/admin/access.html")
        assert status == 200 and b"Users &amp; Roles" in account_access
        assert b"createAccountForm" in account_access and b"auditList" in account_access

        status, _, member_workspace = self.get("/admin/member.html")
        assert status == 200 and b"Published website items" in member_workspace
        assert self.get("/admin/rbac.js")[0] == 200
        assert self.get("/admin/access.js")[0] == 200
        assert self.get("/admin/member.js")[0] == 200

    def test_results_is_a_dedicated_page_not_the_home_fallback(self):
        status, content_type, page = self.get("/results.html")

        assert status == 200
        assert content_type == "text/html"
        assert page != (PROJECT_ROOT / "index.html").read_bytes()
        assert b"<title>Results" in page
        assert b'id="selectionCheckForm"' in page
        assert b'name="reference"' in page
        assert b'name="class_name"' not in page
        assert b'name="section"' not in page
        assert b"Check Result" in page
        assert b"Verified results" in page
        assert b"No verified results yet" in page

    def test_retired_public_page_is_absent_and_no_public_page_links_to_it(self):
        assert not (PROJECT_ROOT / "donations.html").exists()
        for page in PROJECT_ROOT.glob("*.html"):
            assert b"donations.html" not in page.read_bytes()

    def test_terminal_page_is_removed_and_not_served(self):
        assert not (PROJECT_ROOT / "terminal.html").exists()
        assert self.get("/terminal.html")[0] == 404

    def test_missing_asset_is_not_misserved_as_html(self):
        status, _, _ = self.get("/missing-styles.css")
        assert status == 404

    def test_shared_footer_assets_are_served_for_public_site_pages(self):
        for path, content_type in (("/footer.js", "application/javascript"), ("/footer.css", "text/css")):
            status, received_type, body = self.get(path)
            assert status == 200
            assert received_type == content_type
            assert body

        status, _, shared_script = self.get("/script.js")
        assert status == 200
        assert b"footer.js" in shared_script

        for page in ("index.html", "community.html", "events.html", "join.html", "programs.html", "projects.html", "results.html", "team.html"):
            status, _, body = self.get(f"/{page}")
            assert status == 200
            assert b"script.js" in body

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

    def test_repository_files_are_not_exposed_by_the_static_server(self):
        for path in ("/README.md", "/backend/app/main.py", "/test_itclub.db", "/.env"):
            assert self.get(path)[0] == 404