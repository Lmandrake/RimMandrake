#!/usr/bin/env python3
"""selftest_design_triage.py: a click reaches the answers file and survives a build; a faulty entry changes nothing.

    python3 src/RimMandrake/Utils/selftest_design_triage.py
"""
import contextlib
import http.server
import io
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_triage as T  # noqa: E402

QS = [{"id": "a.q", "text": "Q?", "options": ["Yes", "No"], "pick": 0, "group": "yours"}]


def entry(i="a", **k):
    qs = [dict(QS[0], id=f"{i}.q")]
    return dict({"id": i, "name": "A", "folder": "plan-a", "picture": "p.png", "idea": "i", "play": "p", "risk": "r",
                 "questions": qs}, **k)


class Triage(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.art = pathlib.Path(t.name).resolve()
        for f in ("plan-a", "private"):
            (self.art / f).mkdir()
            Image.new("RGB", (40, 20)).save(self.art / f / "p.png")
            (self.art / f / "look.html").write_text("<p>full</p>")
        self.page, self.data = self.art / "page", self.art / "designs.json"
        self.data.write_text(json.dumps({"title": "T", "designs": [entry()], "collisions": []}))
        self.run_tool("build")
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), T.make_handler(self.page))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.url = f"http://127.0.0.1:{srv.server_address[1]}"

    def run_tool(self, *a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            T.main([*a, "--data", str(self.data), "--page", str(self.page)])
        return out.getvalue()

    def add(self, e):
        f = self.art / "entry.json"
        f.write_text(json.dumps(e))
        return self.run_tool("add", str(f))

    def http(self, path, body=None, **headers):
        r = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(r) as x:
                return x.status, x.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_a_click_is_on_disk_after_a_reload_and_a_build(self):
        self.assertEqual(self.http("/answer", {"key": "a.q", "value": "No"})[0], 200)
        self.add(entry("b"))
        self.assertEqual(json.loads(self.http("/answers")[1])["a.q"]["value"], "No")
        self.assertIn("CHANGED", self.run_tool("answers"))
        self.http("/answer", {"key": "a.q", "value": None})
        self.assertEqual(json.loads((self.page / "answers.json").read_text())["answers"], {})
        self.assertEqual(len((self.page / "answers.log.jsonl").read_text().splitlines()), 2)

    def test_clicks_at_the_same_time_are_all_kept(self):
        ts = [threading.Thread(target=self.http, args=("/answer", {"key": f"k{i}", "value": "x"})) for i in range(20)]
        [t.start() for t in ts], [t.join() for t in ts]
        self.assertEqual(len(json.loads(self.http("/answers")[1])), 20)

    def test_an_answers_file_that_cannot_be_read_is_an_error_and_is_not_overwritten(self):
        (self.page / "answers.json").write_text("{broken")
        self.assertEqual(self.http("/answers")[0], 500)
        self.assertEqual(self.http("/answer", {"key": "a.q", "value": "No"})[0], 500)
        self.assertEqual((self.page / "answers.json").read_text(), "{broken")

    def test_add_puts_one_more_design_on_the_page_and_the_same_id_replaces_it(self):
        self.assertIn("2 designs", self.add(entry("b")))
        self.assertIn("2 designs", self.add(entry("b", name="Newer")))
        self.assertIn(b"Newer", self.http("/")[1])

    def test_a_faulty_entry_changes_nothing(self):
        before = self.data.read_text()
        two = [dict(QS[0], id="b.q", pick=2)]
        for bad in (entry("b", idea="word " * 61), entry("b", picture="gone.png"), entry("b", questions=two), entry("b", questions=QS)):
            with self.assertRaises(SystemExit):
                self.add(bad)
        self.assertEqual(self.data.read_text(), before)

    def test_only_the_folders_of_the_designs_are_served_and_no_other_site_writes(self):
        self.assertEqual(self.http("/art/plan-a/look.html")[0], 200)
        for p in ("/art/private/look.html", "/art/plan-a/../private/look.html", "/art/plan-a/%2e%2e/designs.json", "/answers.json"):
            self.assertEqual(self.http(p)[0], 404, p)
        self.assertEqual(self.http("/answer", {"key": "a.q", "value": "No"}, Origin="http://evil.example")[0], 403)


if __name__ == "__main__":
    unittest.main()
