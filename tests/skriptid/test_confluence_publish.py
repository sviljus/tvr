import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from skriptid_lib import confluence_publish as cp

SUMMARY = """- [Sissejuhatus](intro.md)

# Kasutusjuhend

- [Sisselogimine](login.md)
  - [Parooli taastamine](reset.md)

# Töödokumendid

- [Märkmed](notes.md)
"""


class Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return json.dumps(self.payload).encode() if self.payload is not None else b""


class FakeOpener:
    """Answers by (method, path fragment); records every request. A list value is consumed in order."""

    def __init__(self, routes=None):
        self.routes, self.requests = routes or {}, []

    def __call__(self, request, timeout=0):
        self.requests.append(request)
        key = (request.get_method(), request.full_url)
        for (method, fragment), answer in self.routes.items():
            if method == key[0] and fragment in key[1]:
                if isinstance(answer, list):
                    answer = answer.pop(0)
                if isinstance(answer, Exception):
                    raise answer
                return Response(answer)
        return Response({})

    def methods(self):
        return [(r.get_method(), r.full_url) for r in self.requests]


def http_error(code):
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))


def wiki(opener, dry_run=False):
    return cp.Wiki("https://w.example/", "SP", "tok", dry_run, opener=opener, sleep=lambda s: None)


class ParseTest(unittest.TestCase):
    def test_tree_and_sections_filter(self):
        tree = cp.parse_summary(SUMMARY)
        self.assertEqual([n["title"] for n in tree], ["Sissejuhatus", "Kasutusjuhend", "Töödokumendid"])
        self.assertEqual(tree[1]["children"][0]["children"][0]["title"], "Parooli taastamine")
        only = cp.parse_summary(SUMMARY, sections=["Kasutusjuhend"])
        self.assertEqual([n["title"] for n in only], ["Sissejuhatus", "Kasutusjuhend"])
        self.assertEqual([n["title"] for n in cp.parse_summary(SUMMARY, sections=["Puudub"])], ["Sissejuhatus"])

    def test_a_sibling_after_a_nested_item_goes_back_to_the_parent_level(self):
        tree = cp.parse_summary("- [A](a.md)\n  - [B](b.md)\n- [C](c.md)\n")
        self.assertEqual([n["title"] for n in tree], ["A", "C"])
        self.assertEqual([n["title"] for n in tree[0]["children"]], ["B"])
        self.assertEqual(tree[1]["children"], [])

    def test_flatten_numbers_in_reading_order(self):
        pages, titles = cp.flatten(cp.parse_summary(SUMMARY, ["Kasutusjuhend"]), "PRJ")
        self.assertEqual([p["title"] for p in pages], ["PRJ 01 · Sissejuhatus", "PRJ 02 · Kasutusjuhend", "PRJ 03 · Sisselogimine", "PRJ 04 · Parooli taastamine"])
        self.assertEqual(pages[3]["parent_num"], 3)
        self.assertEqual(titles["reset.md"], "PRJ 04 · Parooli taastamine")


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "a.png").write_bytes(b"png")

    def convert(self, html, renderer=None):
        return cp.to_storage(html, self.tmp, self.tmp, {"login.md": "PRJ 02 · Sisselogimine"}, renderer)

    def test_h1_dropped_and_code_macro(self):
        body, _ = self.convert('<h1 id="x">Title</h1><pre class="sh"><code>a &lt; b &amp;&amp; c</code></pre><pre><code>plain</code></pre>')
        self.assertNotIn("<h1", body)
        self.assertIn('<ac:parameter ac:name="language">bash</ac:parameter>', body)
        self.assertIn("a < b && c", body)
        self.assertIn('<ac:parameter ac:name="language">text</ac:parameter>', body)

    def test_images_local_missing_and_remote(self):
        body, atts = self.convert('<p><img src="images/a.png" alt="Pilt" /></p><img src="images/none.png"><img src="https://x/y.png">')
        self.assertEqual([a[0] for a in atts], ["a.png"])
        self.assertIn('ri:filename="a.png"', body)
        self.assertIn('ac:alt="Pilt"', body)
        self.assertIn("https://x/y.png", body)
        self.assertNotIn("<p><ac:image", body)

    def test_links(self):
        body, _ = self.convert('<a href="login.md#x">Logi</a> <a href="https://e.org">E</a> <a href="gone.md">Kadunud</a> <a href="../x/login.md">Teine</a>')
        self.assertIn('ri:content-title="PRJ 02 · Sisselogimine"', body)
        self.assertIn("https://e.org", body)
        self.assertIn(" Kadunud ", body)
        self.assertEqual(body.count("<ri:page"), 2)

    def test_mermaid_rendered_or_fallback(self):
        html = '<pre class="mermaid"><code>graph TD; A--&gt;B</code></pre>'
        svg = self.tmp / "d.svg"
        body, atts = self.convert(html, lambda code, name: svg)
        self.assertEqual(atts[0][1], svg)
        self.assertIn("<ac:image", body)
        body, atts = self.convert(html, lambda code, name: None)
        self.assertEqual(atts, [])
        self.assertIn("A-->B", body)
        body, _ = self.convert(html, None)
        self.assertIn("ac:plain-text-body", body)

    def test_nav_footer(self):
        first = {"title": "T1", "name": "N1"}
        self.assertIn("Järgmine", cp.nav_footer(None, first))
        self.assertNotIn("Eelmine", cp.nav_footer(None, first))
        self.assertIn("Eelmine", cp.nav_footer(first, None))


class WikiTest(unittest.TestCase):
    def test_retries_then_succeeds(self):
        opener = FakeOpener({("GET", "/x"): [http_error(503), {"ok": 1}]})
        self.assertEqual(wiki(opener).api("GET", "/x"), {"ok": 1})
        self.assertEqual(len(opener.requests), 2)

    def test_gives_up_and_non_retry_codes(self):
        with self.assertRaises(cp.PublishError):
            wiki(FakeOpener({("GET", "/x"): http_error(404)})).api("GET", "/x")
        with self.assertRaises(cp.PublishError):
            wiki(FakeOpener({("GET", "/x"): http_error(503)})).api("GET", "/x", tries=2)
        with self.assertRaises(cp.PublishError):
            wiki(FakeOpener({("GET", "/x"): urllib.error.URLError("down")})).api("GET", "/x", tries=2)

    def test_zero_tries_fails_closed_instead_of_returning_nothing(self):
        opener = FakeOpener({})
        with self.assertRaisesRegex(cp.PublishError, "no attempts"):
            wiki(opener).api("GET", "/x", tries=0)
        self.assertEqual(opener.requests, [])

    def test_network_error_is_retried(self):
        opener = FakeOpener({("GET", "/x"): [urllib.error.URLError("blip"), {"ok": 1}]})
        self.assertEqual(wiki(opener).api("GET", "/x"), {"ok": 1})

    def test_upsert_create_update_and_dry_run(self):
        found = {"results": [{"id": "9", "version": {"number": 3}}]}
        opener = FakeOpener({("GET", "title=T"): found})
        self.assertEqual(wiki(opener).upsert("T", "b", "1"), "9")
        put = [r for r in opener.requests if r.get_method() == "PUT"][0]
        self.assertEqual(json.loads(put.data)["version"]["number"], 4)
        opener = FakeOpener({("GET", "title=N"): {"results": []}, ("POST", "/rest/api/content"): {"id": "5"}})
        self.assertEqual(wiki(opener).upsert("N", "b", None), "5")
        dry = FakeOpener({("GET", "title=N"): {"results": []}})
        self.assertTrue(wiki(dry, dry_run=True).upsert("N", "b", "1").startswith("DRY-"))
        dry = FakeOpener({("GET", "title=T"): found})
        wiki(dry, dry_run=True).upsert("T", "b", "1")
        self.assertEqual([m for m, _ in dry.methods()], ["GET"])

    def test_attachments_upload_delete_descendants(self):
        opener = FakeOpener({("GET", "child/attachment"): {"results": [{"title": "a.png", "id": "7"}]},
                             ("GET", "descendant/page"): {"results": [{"id": "1", "title": "t"}]}})
        w = wiki(opener)
        self.assertEqual(w.attachments("9"), {"a.png": "7"})
        self.assertEqual(w.descendants("9"), [{"id": "1", "title": "t"}])
        file = Path(tempfile.mkdtemp()) / "a.svg"
        file.write_bytes(b"x")
        w.upload("9", file, "a.svg")
        w.delete("7")
        self.assertIn(("DELETE", "https://w.example/rest/api/content/7"), opener.methods())
        dry = wiki(FakeOpener(), dry_run=True)
        self.assertEqual(dry.attachments("9"), {})
        dry.upload("9", file, "a.svg")
        dry.delete("7")
        self.assertEqual(dry.opener.requests, [])


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "SUMMARY.md").write_text(SUMMARY, encoding="utf-8")
        for name in ("intro.md", "login.md", "reset.md"):
            (self.tmp / name).write_text("# T\n", encoding="utf-8")
        self.out = []

    def args(self, *extra):
        base = ["--base", "https://w.example", "--space", "SP", "--root-id", "100", "--title-prefix", "PRJ",
                "--docs-dir", str(self.tmp), "--sections", "Kasutusjuhend", *extra]
        return cp.build_parser().parse_args(base)

    def routes(self, over=None):
        routes = {
            ("GET", "/rest/api/content/100?"): {"title": "Juhend", "space": {"key": "SP"}},
            ("GET", "title="): {"results": []},
            ("POST", "/rest/api/content"): {"id": "11"},
            ("GET", "child/attachment"): {"results": []},
            ("GET", "descendant/page"): {"results": [{"id": "55", "title": "PRJ 09 · Vana"}, {"id": "56", "title": "Muu leht"}]},
        }
        routes.update(over or {})
        return routes

    def run_publish(self, args, opener, convert=lambda path: "<p>x</p>"):
        return cp.publish(args, wiki(opener, dry_run=not args.publish), convert=convert, out=self.out.append)

    def test_dry_run_writes_nothing(self):
        opener = FakeOpener(self.routes())
        self.assertEqual(self.run_publish(self.args(), opener), 0)
        self.assertTrue(all(m == "GET" for m, _ in opener.methods()))
        self.assertIn("kuivjooks", self.out[-1])

    def test_publish_creates_pages_uploads_and_prunes_only_with_flag(self):
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "a.png").write_bytes(b"p")
        html = '<img src="images/a.png" alt="">'
        opener = FakeOpener(self.routes())
        self.run_publish(self.args("--publish"), opener, convert=lambda p: html)
        self.assertNotIn(("DELETE", "https://w.example/rest/api/content/55"), opener.methods())
        self.assertTrue(any(m == "POST" and "child/attachment" in u for m, u in opener.methods()))
        opener = FakeOpener(self.routes())
        self.run_publish(self.args("--publish", "--prune"), opener)
        deleted = [u for m, u in opener.methods() if m == "DELETE"]
        self.assertEqual(deleted, ["https://w.example/rest/api/content/55"])

    def test_existing_attachment_kept_or_replaced(self):
        (self.tmp / "images").mkdir()
        (self.tmp / "images" / "a.png").write_bytes(b"p")
        routes = self.routes({("GET", "child/attachment"): {"results": [{"title": "a.png", "id": "7"}]}})
        keep = FakeOpener(routes)
        self.run_publish(self.args("--publish"), keep, convert=lambda p: '<img src="images/a.png">')
        self.assertFalse(any(m == "DELETE" for m, _ in keep.methods()))
        replace = FakeOpener(routes)
        self.run_publish(self.args("--publish", "--force-images"), replace, convert=lambda p: '<img src="images/a.png">')
        self.assertTrue(any(m == "DELETE" and u.endswith("/7") for m, u in replace.methods()))

    def test_fail_closed_inputs(self):
        for missing in ("--base", "--space", "--root-id", "--title-prefix"):
            argv = ["--base", "b", "--space", "s", "--root-id", "1", "--title-prefix", "p"]
            argv[argv.index(missing) + 1] = ""
            with self.assertRaises(cp.PublishError, msg=missing):
                cp.publish(cp.build_parser().parse_args(argv), wiki(FakeOpener()))
        with self.assertRaises(cp.PublishError):
            self.run_publish(self.args("--summary", "none.md"), FakeOpener())
        (self.tmp / "EMPTY.md").write_text("# Ainult pealkiri\n", encoding="utf-8")
        with self.assertRaises(cp.PublishError):
            self.run_publish(self.args("--summary", "EMPTY.md"), FakeOpener(self.routes()))
        with self.assertRaises(cp.PublishError):
            self.run_publish(self.args(), FakeOpener(self.routes({("GET", "/rest/api/content/100?"): {"title": "J", "space": {"key": "X"}}})))


class MainTest(unittest.TestCase):
    def test_missing_token_fails_closed(self):
        with mock.patch("sys.stderr", new=io.StringIO()):
            self.assertEqual(cp.main([], env={}), 1)

    def test_error_becomes_exit_code_one(self):
        def factory(*a):
            return wiki(FakeOpener())
        with mock.patch("sys.stderr", new=io.StringIO()):
            self.assertEqual(cp.main(["--no-mermaid"], env={"CONFLUENCE_TOKEN": "t"}, wiki_factory=factory), 1)

    def test_success_path_uses_dry_run_by_default(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "SUMMARY.md").write_text("- [A](a.md)\n", encoding="utf-8")
        (tmp / "a.md").write_text("# A\n", encoding="utf-8")
        seen = {}

        def factory(base, space, token, dry_run):
            seen["dry"] = dry_run
            return wiki(FakeOpener({("GET", "/rest/api/content/1?"): {"title": "J", "space": {"key": "S"}},
                                    ("GET", "title="): {"results": []}}), dry_run)
        argv = ["--base", "https://w", "--space", "S", "--root-id", "1", "--title-prefix", "P", "--docs-dir", str(tmp)]
        with mock.patch.object(cp, "pandoc", return_value="<p>a</p>"):
            self.assertEqual(cp.main(argv, env={"CONFLUENCE_TOKEN": "t"}, wiki_factory=factory, out=lambda s: None), 0)
        self.assertTrue(seen["dry"])


class ToolsTest(unittest.TestCase):
    def test_pandoc_success_and_failure(self):
        ok = mock.Mock(returncode=0, stdout="<p>x</p>", stderr="")
        with mock.patch("subprocess.run", return_value=ok):
            self.assertEqual(cp.pandoc(Path("a.md")), "<p>x</p>")
        bad = mock.Mock(returncode=1, stdout="", stderr="boom")
        with mock.patch("subprocess.run", return_value=bad), self.assertRaises(cp.PublishError):
            cp.pandoc(Path("a.md"))

    def test_mermaid_renderer(self):
        media = Path(tempfile.mkdtemp()) / "m"
        messages = []
        render = cp.mermaid_renderer(media, messages.append)
        ok = mock.Mock(returncode=0, stderr="")
        with mock.patch("subprocess.run", return_value=ok):
            self.assertEqual(render("graph", "d.svg"), media / "d.svg")
        (media / "cached.svg").write_text("x")
        self.assertEqual(render("graph", "cached.svg"), media / "cached.svg")
        bad = mock.Mock(returncode=1, stderr="no chrome")
        with mock.patch("subprocess.run", return_value=bad):
            self.assertIsNone(render("graph", "e.svg"))
        self.assertIn("mermaid", messages[0])

    def test_env_default(self):
        with mock.patch.dict(os.environ, {"CONFLUENCE_SPACE": "ZZ"}):
            self.assertEqual(cp.build_parser().parse_args([]).space, "ZZ")


if __name__ == "__main__":
    unittest.main()
