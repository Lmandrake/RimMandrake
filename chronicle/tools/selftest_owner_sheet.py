#!/usr/bin/env python3
"""Selftest of owner_sheet.py, the owner's blind sheet for rating ten calibration records himself.
  the pick   is the same on every run, has ten records over every two-week span, at least five where the readers
             differ, at most two long ones, and none that PICK_A_READER.md shows with the readers' levels
  the form   the page's level texts are FORM.md's own words
  blind      the built page carries no reader's name or rating outside the records' own text
  export     only a complete rating becomes owner/<record>.json in the readers' shape; a cleared rating loses its file
Run: python3 chronicle/tools/selftest_owner_sheet.py   (exit 0 = pass)
Add --browser to exercise the renderer and sidecar with Playwright and Chromium installed."""
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import owner_sheet as OS  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def check_browser(sheet, dec, rid):
    from http.server import ThreadingHTTPServer
    from threading import Thread

    from playwright.sync_api import expect, sync_playwright

    sys.path.insert(0, os.path.dirname(OS.TEMPLATE))
    import serve_sheet

    serve_sheet.Ctx.sheet = sheet
    serve_sheet.Ctx.root = os.path.dirname(sheet)
    serve_sheet.Ctx.store = serve_sheet.DecisionsFile(dec)
    serve_sheet.Ctx.token = ""
    with ThreadingHTTPServer(("127.0.0.1", 0), serve_sheet.Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                row = page.locator(f'.row[data-id="{rid}"]')
                for mood in OS.MOODS:
                    row.locator(f'[data-rm="mood"][data-k="{mood}"][value="1"]').check()
                row.locator('[data-rm="share"][data-k="pipeline"]').fill("100")
                with page.expect_response(lambda r: r.request.method == "POST"
                                          and r.url.endswith("/decisions"), timeout=5000) as saved:
                    row.locator('[data-rm="pres"][value="user_away"]').check()
                check(saved.value.ok, "the sidecar accepted the form save")
                with open(dec, encoding="utf-8") as fh:
                    stored = json.load(fh)["decisions"].get(rid, {})
                check(stored.get("decision") == "rated" and stored.get("rating") == {
                    "moods": dict.fromkeys(OS.MOODS, 1), "work_kind": {"pipeline": 100},
                    "presence": "user_away",
                }, "the sidecar saved the rating and its rated decision")
                page.reload()
                expect(row.locator("[data-rm-status]")).to_have_text("✓ rated")
                expect(row.locator('[data-rm="mood"][value="1"]:checked')).to_have_count(4)
                expect(row.locator('[data-rm="share"][data-k="pipeline"]')).to_have_value("100")
                expect(row.locator('[data-rm="pres"][value="user_away"]')).to_be_checked()
                rendered = page.evaluate("RM.recordHtml({text: 'Literal `**bold**` and **bold**'})")
                check("<code>**bold**</code> and <b>bold</b>" in rendered,
                      "inline code preserves literal bold markers")
        finally:
            server.shutdown()
            thread.join()


pk = OS.pick()
check(pk == OS.pick(), "the pick is the same on every run")
recs = pk["records"]
check(len(recs) == OS.SIZE, "ten records (%d)" % len(recs))
check(sum(r["differ"] for r in recs) >= OS.MIN_DIFFER, "at least five where the readers differ (%d)"
      % sum(r["differ"] for r in recs))
check(sum(r["length"] == "long" for r in recs) <= OS.MAX_LONG, "at most two long records")
seen = OS.shown_with_ratings()
check(len(seen) == 8 and not seen & {r["id"] for r in recs}, "none of the 8 records PICK_A_READER.md shows rated")
draw = json.load(open(os.path.join(OS.CAL, "draw.json")))
check({r["span"] for r in recs} == {r["span"] for r in draw["records"]}, "every two-week span gives a record")
check(len({r["id"] for r in recs}) == len(recs), "no record twice")

form = OS.form_parts()
text = open(OS.FORM, encoding="utf-8").read()
check(all("- %d: %s" % (lv, t) in text for m in form["moods"] for lv, t in enumerate(m["levels"])),
      "every mood level text is FORM.md's own line")
check([k["key"] for k in form["kinds"]] == OS.KINDS and [p["key"] for p in form["presence"]] == OS.PRESENCE,
      "the six work kinds and three presence values, in the form's order")

with tempfile.TemporaryDirectory() as tmp:
    sheet, dec = OS.build(pk, out_dir=tmp, declare=False)
    html = open(sheet, encoding="utf-8").read()
    items = json.loads(re.search(r'<script id="ITEMS" type="application/json">\n(.*?)\n</script>', html, re.S)
                       .group(1).replace("<\\/", "</"))
    check([it["id"] for it in items] == [r["id"] for r in recs], "the page holds the ten records, in date order")
    check(all(it["text"] == open(os.path.join(OS.REPO, r["path"]), encoding="utf-8", errors="replace").read()
              for it, r in zip(items, recs)), "each record's text is the record file, whole")
    rest = html
    for it in items:
        rest = rest.replace(json.dumps(it["text"], ensure_ascii=False).replace("</", "<\\/"), '""')
    named = sorted(set(m.lower() for m in re.findall(r"sonnet|gemini|\bgpt\b", rest, re.I)))
    check(not named, "no reader is named outside the records' own text (%s)" % ", ".join(named))
    lv = re.findall(r'"level"\s*:', rest)
    check(not lv, "no reader rating data on the page (%d level fields)" % len(lv))
    check(all(it.get("prefill") is None for it in items), "nothing is pre-filled")
    doc = json.load(open(dec, encoding="utf-8"))
    check(doc["decisions"] == {} and doc["reviewStatus"]["state"] == "prefill", "the decisions file starts empty")
    if "--browser" in sys.argv:
        check_browser(sheet, dec, recs[0]["id"])
    with open(dec, "w") as fh:
        fh.write('{"decisions": {"x": {}}}')
    OS.build(pk, out_dir=tmp, declare=False)
    check(open(dec).read() == '{"decisions": {"x": {}}}', "a rebuild never replaces a decisions file")

    # export
    json.dump(pk, open(os.path.join(tmp, "pick.json"), "w"))
    a, b, c, d = (r["id"] for r in recs[:4])
    full = {"moods": {m: 1 for m in OS.MOODS}, "work_kind": {"pipeline": 80, "hardware": 20}, "presence": "user_away"}
    rows = {a: {"decision": "rated", "rating": full, "note": "n"},
            b: {"decision": "", "rating": dict(full, presence="")},                   # unfinished
            c: {"decision": "cant_rate", "rating": full},
            d: {"decision": "rated", "rating": dict(full, work_kind={"pipeline": 90})}}  # sum 90: not complete
    with open(dec, "w") as fh:
        json.dump({"decisions": rows}, fh)
    line = OS.export(dec, tmp)
    files = sorted(f for f in os.listdir(tmp) if re.match(r"\d{4}-.*\.json$", f))
    check(files == [a + ".json"], "only the complete rating is exported (%s)" % files)
    got = json.load(open(os.path.join(tmp, a + ".json")))
    want_keys = set(json.load(open(os.path.join(OS.CAL, "sonnet", a + ".json")))["rating"])
    check(set(got["rating"]) == want_keys, "the export has the readers' rating shape")
    check(got["rating"]["moods"][OS.MOODS[0]]["level"] == 1
          and got["rating"]["work_kind"] == dict({k: 0 for k in OS.KINDS}, pipeline=80, hardware=20)
          and got["rating"]["presence"]["value"] == "user_away", "the exported values are his")
    check("1 rated, 1 can't rate, 2 unfinished" in line, "the export line counts each kind: " + line[:90])
    rows[a] = {"decision": "", "rating": {}}
    with open(dec, "w") as fh:
        json.dump({"decisions": rows}, fh)
    OS.export(dec, tmp)
    check(not os.path.exists(os.path.join(tmp, a + ".json")), "a cleared rating loses its exported file")

    # A replacement pick may exclude a record whose previous export is still on disk.
    rows[a] = {"decision": "rated", "rating": full}
    with open(dec, "w", encoding="utf-8") as fh:
        json.dump({"decisions": rows}, fh)
    OS.export(dec, tmp)
    unrelated = os.path.join(tmp, "distance.json")
    with open(unrelated, "w", encoding="utf-8") as fh:
        json.dump({"summary": True}, fh)
    with open(os.path.join(tmp, "pick.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(pk, records=recs[1:]), fh)
    OS.export(dec, tmp)
    check(not os.path.exists(os.path.join(tmp, a + ".json")), "a record dropped from the pick loses its export")
    check(os.path.exists(unrelated), "export preserves unrelated JSON")

check(OS.check_rating(full) == [], "a complete rating has nothing missing")
check(OS.check_rating({"moods": {}, "work_kind": {"other": 100}, "presence": "user_away"}) == OS.MOODS[:],
      "missing moods are named")
check(any("sum" in m for m in OS.check_rating(dict(full, work_kind={"other": 101}))), "shares over 100 are refused")
check(any("sum" in m for m in OS.check_rating(dict(full, work_kind={"other": 110, "hardware": -10}))),
      "a negative share is refused")
print("FAIL\n - " + "\n - ".join(fails) if fails else "PASS selftest_owner_sheet")
sys.exit(1 if fails else 0)
