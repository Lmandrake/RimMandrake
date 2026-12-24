#!/usr/bin/env python3
"""selftest_design_triage.py: a click reaches the answers file and survives a build; a faulty entry changes nothing.

    python3 src/RimMandrake/Utils/selftest_design_triage.py
"""
import contextlib
import http.server
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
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

    def http_full(self, path, body=None, **headers):
        r = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(r, timeout=30) as x:
                return x.status, x.read(), dict(x.headers.items())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read(), dict(e.headers.items())

    def http(self, path, body=None, **headers):
        code, data, _ = self.http_full(path, body, **headers)
        return code, data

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

    def test_the_last_new_card_added_stands_first_and_a_replaced_card_keeps_its_place(self):
        for e in (entry("b", new="x"), entry("c", new="y"), entry("d"), entry("b", new="z")):
            self.add(e)
        self.assertEqual([e["id"] for e in json.loads(self.data.read_text())["designs"]], ["c", "b", "a", "d"])

    def test_a_faulty_entry_changes_nothing(self):
        before = self.data.read_text()
        two = [dict(QS[0], id="b.q", pick=2)]
        for bad in (entry("b", idea="word " * 61), entry("b", picture="gone.png"), entry("b", questions=two), entry("b", questions=QS),
                    entry("b", questions=[dict(QS[0], id="b.note")])):
            with self.assertRaises(SystemExit):
                self.add(bad)
        self.assertEqual(self.data.read_text(), before)

    def test_only_the_folders_of_the_designs_are_served_and_no_other_site_writes(self):
        self.assertEqual(self.http("/art/plan-a/look.html")[0], 200)
        for p in ("/art/private/look.html", "/art/plan-a/../private/look.html", "/art/plan-a/%2e%2e/designs.json", "/answers.json"):
            self.assertEqual(self.http(p)[0], 404, p)
        self.assertEqual(self.http("/answer", {"key": "a.q", "value": "No"}, Origin="http://evil.example")[0], 403)
        self.assertEqual(json.loads(self.http("/answers")[1]), {})
        self.assertEqual(self.http("/answer", {"key": "a.q", "value": "No"}, Origin=self.url)[0], 200)
        self.assertEqual(json.loads(self.http("/answers")[1])["a.q"]["value"], "No")

    def test_extra_pictures_canon_rows_lists_and_links_reach_the_page(self):
        canon = {"id": "b.lore", "text": "Trees walk.", "no": "They stand.", "options": ["Change it", "Keep it"], "pick": 0, "group": "canon"}
        (self.art / "older").mkdir()
        (self.art / "older" / "look2.html").write_text("older")
        (self.art / "plan-a" / "other.html").write_text("other")
        e = entry("b", look="other.html", more=[{"picture": "p.png", "text": "the second"}], questions=[dict(QS[0], id="b.q"), canon],
                  lists=[{"title": "The nine", "rows": [["Ohm", "likes it"]]}], links=[{"folder": "older", "file": "look2.html", "text": "First plan"}])
        self.assertIn("1 lore changes", self.add(e))
        for path in ("/img/b.jpg", "/img/b+1.jpg", "/art/older/look2.html", "/art/plan-a/other.html"):
            self.assertEqual(self.http(path)[0], 200, path)
        page = self.http("/")[1]
        for needle in (b"The nine", b"Ohm", b"First plan", b"other.html"):
            self.assertIn(needle, page)
        self.http("/answer", {"key": "b.lore", "value": "Keep it"})
        self.assertIn("CHANGED Trees walk.", self.run_tool("answers"))
        before = self.data.read_text()
        for bad in (dict(e, more=[{"picture": "gone.png", "text": "x"}]), dict(e, links=[{"folder": "older", "file": "gone.html", "text": "x"}]),
                    dict(e, look="gone.html"), dict(e, questions=[{k: v for k, v in canon.items() if k != "no"}]),
                    dict(e, lists=[{"title": "x", "rows": [["only a name"]]}])):
            with self.assertRaises(SystemExit):
                self.add(bad)
        self.assertEqual(self.data.read_text(), before)

    def test_a_picture_of_a_question_names_a_question_of_its_own_card(self):
        self.assertIn("2 designs", self.add(entry("b", more=[{"picture": "p.png", "text": "x", "question": "b.q"}])))
        before = self.data.read_text()
        for bad in ("a.q", "b.gone"):
            with self.assertRaises(SystemExit):
                self.add(entry("b", more=[{"picture": "p.png", "text": "x", "question": bad}]))
        self.assertEqual(self.data.read_text(), before)

    def test_img_and_byte_ranges_are_served(self):
        code, body, _ = self.http_full("/img/a.jpg")
        self.assertEqual(code, 200)
        self.assertTrue(body.startswith(b"\xff\xd8"))
        code, body, hdrs = self.http_full("/art/plan-a/look.html", Range="bytes=0-3")
        self.assertEqual((code, body, hdrs.get("Content-Range")), (206, b"<p>f", "bytes 0-3/11"))
        code, body, hdrs = self.http_full("/art/plan-a/look.html", Range="bytes=3-")
        self.assertEqual((code, body, hdrs.get("Content-Range")), (206, b"full</p>", "bytes 3-10/11"))

    def test_dotted_design_id_paints_loads_and_saves(self):
        node = shutil.which("node") or os.path.expanduser("~/.local/bin/node")
        self.assertTrue(os.path.isfile(node), "node is required to run the page script test")
        self.add(entry("plan.1", start_here="first of the old"))
        self.add(entry("plan.new", new="read this", more=[{"picture": "p.png", "text": "of the question", "question": "plan.new.q"}]))
        self.add(entry("plan.a", more=[{"picture": "p.png", "text": "the second"}], lists=[{"title": "N", "rows": [["Ohm", "x"]]}],
                       links=[{"folder": "plan-a", "file": "look.html", "text": "Older"}],
                       questions=[dict(QS[0], id="plan.a.lore", no="It stays.", group="canon")]))
        html_text = self.http("/")[1].decode("utf-8")
        data_m = re.search(r'<script type="application/json" id="DATA">(.*?)</script>', html_text, re.S)
        script_m = re.search(r'</script>\s*<script>(.*?)</script>', html_text, re.S)
        self.assertIsNotNone(data_m)
        self.assertIsNotNone(script_m)
        harness = r"""
const DATA_TEXT = %s;
function makeEl(tag, id) {
  const cls = new Set();
  const el = {
    tagName: tag.toUpperCase(), id: id || '', className: '', textContent: '', value: '',
    dataset: {}, children: [], style: '',
    classList: {
      add(c) { cls.add(c); },
      toggle(c, v) { if (v === undefined ? !cls.has(c) : v) cls.add(c); else cls.delete(c); },
      contains(c) { return cls.has(c); }
    },
    append(...kids) {
      for (const k of kids) if (k && typeof k === 'object') this.children.push(k);
    },
    querySelectorAll(sel) {
      const out = [];
      const walk = n => {
        for (const c of n.children) {
          if (matches(c, sel)) out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    }
  };
  return el;
}
function hasClass(el, c) {
  return el.classList.contains(c) || el.className.split(/\s+/).includes(c);
}
function matches(el, sel) {
  if (sel.startsWith('#')) {
    const parts = sel.slice(1).split('.');
    for (let i = 1; i < parts.length; i++) {
      if (/^[0-9]/.test(parts[i])) throw new SyntaxError("'" + sel + "' is not a valid selector");
    }
    return el.id === parts[0] && parts.slice(1).every(c => hasClass(el, c));
  }
  if (sel.startsWith('.')) return hasClass(el, sel.slice(1));
  return el.tagName === sel.toUpperCase();
}
const root = makeEl('body');
const staticIds = ['bar', 'start', 'cards', 'fresh', 'sd', 'srows', 'coll', 'big'];
for (const id of staticIds) root.append(makeEl('div', id));
root.children.find(c => c.id === 'big').append(makeEl('img'));
root.children.find(c => c.id === 'sd').append(makeEl('summary'));
const dataEl = makeEl('script', 'DATA');
dataEl.textContent = DATA_TEXT;
root.append(dataEl);
const pageNote = makeEl('textarea');
pageNote.dataset.key = 'page.note';
root.append(pageNote);
function walkAll(n, out = []) {
  for (const c of n.children) { out.push(c); walkAll(c, out); }
  return out;
}
global.document = {
  activeElement: null,
  createElement: tag => makeEl(tag),
  getElementById: id => walkAll(root).find(e => e.id === id) || null,
  querySelector(sel) {
    const parts = sel.trim().split(/\s+/);
    let nodes = walkAll(root);
    for (let i = 0; i < parts.length; i++) {
      const m = nodes.filter(e => matches(e, parts[i]));
      if (i === parts.length - 1) return m[0] || null;
      nodes = m.flatMap(e => walkAll(e));
    }
    return null;
  },
  querySelectorAll: sel => walkAll(root).filter(e => matches(e, sel))
};
global.localStorage = {};
global.addEventListener = () => {};
global.navigator = { sendBeacon: () => true };
const fetches = [];
global.fetch = async (url, opts) => {
  fetches.push({ url, body: opts && opts.body ? JSON.parse(opts.body) : null });
  if (url === '/answers') {
    return { ok: true, json: async () => ({ 'plan.1.verdict': { value: 'Love it' }, 'plan.a.verdict': { value: 'Love it' } }) };
  }
  return { ok: true, json: async () => ({ at: 'now' }) };
};
%s
setTimeout(() => {
  const n1 = document.getElementById('n-plan.1');
  const na = document.getElementById('n-plan.a');
  const btn = document.querySelectorAll('.btns').find(b => b.dataset.key === 'plan.1.q').children[1];
  btn.onclick();
  setTimeout(() => {
    console.log(JSON.stringify({
      done1: n1 && n1.classList.contains('done'),
      donea: na && na.classList.contains('done'),
      lore: document.querySelectorAll('.btns').filter(b => b.dataset.key === 'plan.a.lore').length,
      pics: document.querySelectorAll('img').filter(i => i.src && i.src.startsWith('/img/plan.a')).map(i => i.src),
      cards: document.getElementById('cards').children.map(c => c.id),
      fresh: walkAll(document.getElementById('fresh')).filter(e => e.href).map(e => e.href),
      inQuestion: document.querySelectorAll('.q').filter(q => q.querySelectorAll('.btns').some(b => b.dataset.key === 'plan.new.q'))
        .flatMap(q => q.querySelectorAll('img').map(i => i.src)),
      planATexts: walkAll(document.getElementById('plan.a')).map(e => e.textContent).filter(Boolean),
      planALinks: walkAll(document.getElementById('plan.a')).filter(e => e.href).map(e => [e.textContent, e.href]),
      fetches
    }));
  }, 20);
}, 20);
""" % (json.dumps(data_m.group(1)), script_m.group(1))
        r = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["done1"])
        self.assertTrue(out["donea"])
        self.assertEqual((out["lore"], out["pics"]), (1, ["/img/plan.a.jpg", "/img/plan.a+1.jpg"]))
        self.assertEqual(out["cards"], ["plan.new", "plan.1", "a", "plan.a"])       # new, then start_here, then the rest
        self.assertEqual((out["fresh"], out["inQuestion"]), (["#plan.new"], ["/img/plan.new+1.jpg"]))
        self.assertIn("N", out["planATexts"])
        self.assertIn("Ohm", out["planATexts"])
        self.assertIn(["Older", "/art/plan-a/look.html"], out["planALinks"])
        self.assertIn("/answers", [f["url"] for f in out["fetches"]])
        self.assertIn({"key": "plan.1.q", "value": "No"}, [f["body"] for f in out["fetches"] if f["url"] == "/answer"])


if __name__ == "__main__":
    unittest.main()
