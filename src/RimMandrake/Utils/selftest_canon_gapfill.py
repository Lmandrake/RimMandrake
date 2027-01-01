#!/usr/bin/env python3
"""selftest_canon_gapfill.py — canon_gapfill.py keeps its two promises, on a fake wiki in a temp dir.

    python3 src/RimMandrake/Utils/selftest_canon_gapfill.py

No network, and the real canon_references/ is never touched.

  1. An existing description.md is only ever appended to: two defs with one label, a folder the sheet's
     matcher did not match, and a def with no label of its own.
  2. A lookup that failed (outage, rate limit) is not a finished miss: it is not stored as done, no entry is
     written, and the next run retries it. A page that is truly missing is still a finished "no title match".
"""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "design" / "RimStarWars" / "canon_references" / "canon_gapfill.py"
spec = importlib.util.spec_from_file_location("canon_gapfill", SCRIPT)
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

FAILS = []


def eq(got, want, what):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (what, got, want))


class Wiki:
    """Stands in for G._get. `down` names the request kinds that raise, as _get does after its 3 tries."""

    def __init__(self, pages=("Nuna",), images=("a.png", "b.png"), down=()):
        self.pages, self.images, self.down = pages, images, set(down)

    def __call__(self, params, raw_url=None):
        kind = "download" if raw_url else {"query": "imageinfo", "parse": "parse"}[params["action"]]
        if kind == "imageinfo" and params.get("list") == "search":
            kind = "search"
        if kind in self.down or (raw_url and raw_url.rsplit("/", 1)[-1] in self.down):
            raise OSError("HTTP Error 429: Too Many Requests")
        if kind == "download":
            return b"\x89PNG" + bytes(3000)
        if kind == "search":
            return json.dumps({"query": {"search": [{"title": t} for t in self.pages]}}).encode()
        if kind == "parse":
            if params["page"] not in self.pages:
                return json.dumps({"error": {"code": "missingtitle"}}).encode()
            wt = "{{Top}}\n{{Species\n|name=x}}\nA bird.\n==Appearance==\n" + "".join(
                f"[[File:{i}|thumb|cap]]\n" for i in self.images)
            return json.dumps({"parse": {"title": params["page"], "wikitext": {"*": wt}}}).encode()
        name = params["titles"].removeprefix("File:")
        url = "https://img.invalid/" + urllib.parse.quote(name)
        return json.dumps({"query": {"pages": {"1": {"imageinfo": [{"url": url}]}}}}).encode()


def creature(dn, label="nuna"):
    return {"defName": dn, "label": label, "entry": None, "nimg": 0, "variants": []}


def run(rows, state, report):
    """main() as `run`, over `rows`. Returns the exit status, or the exception's name."""
    G.census = lambda: [dict(r) for r in rows]
    G.STATE = state
    old = sys.argv
    sys.argv = ["canon_gapfill.py", "run", "--report", str(report)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return G.main()
    except Exception as e:  # noqa: BLE001 - a crash is one of the answers under test
        return "raised " + type(e).__name__
    finally:
        sys.argv = old


def fresh(wiki):
    G.HERE = Path(tempfile.mkdtemp(dir=TMP))
    G._get = wiki
    return G.HERE


def done(state):
    return sorted(json.loads(state.read_text())["done"]) if state.exists() else []


def test_one_label_two_defs():
    here = fresh(Wiki())
    G.process(creature("RSW_Nuna"), 2)
    first = (here / "nuna" / "description.md").read_text()
    G.process(creature("RSW_NunaTwo"), 2)
    after = (here / "nuna" / "description.md").read_text()
    eq("`RSW_Nuna`" in after, True, "second def with one label keeps the first def's entry")
    eq([ln for ln in first.splitlines() if ln and ln not in after.splitlines()], [],
       "second def with one label loses no line of the first entry")
    unlisted = [p.name for p in (here / "nuna").glob("wookieepedia_*") if p.name not in after]
    eq(unlisted, [], "every saved image is listed in the entry")


def test_unmatched_folder_with_a_ruling():
    for images, what in ((("a.png",), "with images"), ((), "with no image")):
        here = fresh(Wiki(images=images))
        (here / "nuna").mkdir()
        p = here / "nuna" / "description.md"
        p.write_text("# Nuna\n\n## ruling\n**RULED** keep the green one\n")
        rec = G.process(creature("RSW_Nuna"), 2)
        eq("**RULED** keep the green one" in p.read_text(), True, f"reviewed ruling survives, {what}")
        if not images:
            eq(p.read_text(), "# Nuna\n\n## ruling\n**RULED** keep the green one\n", "file untouched with no image")
            eq("already" in rec["status"], True, f"the collision is reported (status {rec['status']!r})")


def test_no_label():
    here = fresh(Wiki(pages=("Nuna", "Bantha")))
    G.process(creature("RSW_Nuna", ""), 1)
    G.process(creature("RSW_Bantha", ""), 1)
    eq((here / "description.md").exists(), False, "no entry is written into canon_references/ itself")
    eq(sorted(p.name for p in here.iterdir()), ["bantha", "nuna"], "a def with no label gets its defName's folder")


def test_failed_lookup_is_retried():
    for down in ("search", "parse", "imageinfo", "download"):
        here = fresh(Wiki(down=[down]))
        state, report = here / "state.json", here / "report.md"
        state.write_text(json.dumps({"done": {}, "probe": 1}))
        rc = run([creature("RSW_Nuna")], state, report)
        eq(done(state), [], f"{down} outage: the creature is not stored as done")
        eq((here / "nuna" / "description.md").exists(), False, f"{down} outage: no entry is written")
        text = report.read_text() if report.exists() else ""
        eq("lookup failed" in text, True, f"{down} outage: the report says lookup failed (report {text!r})")
        eq(rc, 4, f"{down} outage: exit status says a lookup failed")
        G._get = Wiki()
        eq(run([creature("RSW_Nuna")], state, report), 0, f"{down} outage: the next run ends well")
        eq(done(state), ["RSW_Nuna"], f"{down} outage: the next run retries it")
        eq((here / "nuna" / "description.md").exists(), True, f"{down} outage: the retry writes the entry")


def test_one_failure_does_not_stop_the_rest():
    here = fresh(None)
    good = Wiki(pages=("Nuna", "Bantha"))

    def only_bantha_down(params, raw_url=None):
        if params.get("srsearch") == "bantha":
            raise OSError("timed out")
        return good(params, raw_url)
    G._get = only_bantha_down
    state = here / "state.json"
    state.write_text(json.dumps({"done": {}, "probe": 1}))
    run([creature("RSW_Bantha", "bantha"), creature("RSW_Nuna")], state, here / "report.md")
    eq(done(state), ["RSW_Nuna"], "the creature after a failed one is still done")


def test_one_image_of_two_down():
    here = fresh(Wiki(down=["a.png"]))
    rec = G.process(creature("RSW_Nuna"), 2)
    eq((rec["status"], rec["img_after"]), ("filled", 1), "a saved image counts when another download failed")
    eq((here / "nuna" / "description.md").exists(), True, "and the entry is written")


def test_missing_page_is_a_finished_miss():
    here = fresh(Wiki(pages=()))
    state = here / "state.json"
    state.write_text(json.dumps({"done": {}, "probe": 1}))
    eq(run([creature("RSW_Nuna")], state, here / "report.md"), 0, "a true miss ends well")
    eq(done(state), ["RSW_Nuna"], "a true miss is stored as done")
    G._get = Wiki(pages=())
    eq(G.wikitext("Nuna"), None, "a page that does not exist reads None")


def test_probe_outage_stops():
    here = fresh(Wiki(down=["search"]))
    eq(run([creature("RSW_Nuna")], here / "state.json", here / "report.md"), 2, "probe outage exits as a failed probe")


TMP = tempfile.mkdtemp(prefix="canon_gapfill_selftest_")
try:
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - one broken case must not hide the others
                FAILS.append("%s raised %s: %s" % (name, type(e).__name__, e))
finally:
    shutil.rmtree(TMP, ignore_errors=True)

for f in FAILS:
    print("FAIL", f)
print("selftest_canon_gapfill: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
sys.exit(1 if FAILS else 0)
