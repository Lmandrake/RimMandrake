"""selftest_debug_children_all_pages.py - rimworld/list_debug_action_children answers in pages (40 children of 443 on
Steve2, 2026-12-14, with `page.nextOffset`). A caller that gives no offset reads every child through
RimBridge.call; a caller that gives an offset still gets that one page. The danger guarded: every Deepfire proof and
LuminousPigment validation.py read page one only, found no Deepfire action and read COULD NOT LOOK on a game that
had all of them. No game, no socket: _call_one is stubbed.
"""
import json
import os
import shutil
import sys
import tempfile
import atexit

tempfile.tempdir = os.environ["TMPDIR"] = tempfile.mkdtemp(prefix="st_debug_children_pages_")
atexit.register(shutil.rmtree, tempfile.tempdir, True)
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(tempfile.tempdir, "bridge_calls.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = ""
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rimbridge_client as C  # noqa: E402

KIDS = [{"label": "a%d" % i, "path": "Actions\\a%d" % i} for i in range(95)]
fails = []


def stub(wrapped):
    sent = []

    def call_one(tool, params=None, check=True):
        p = dict(params or {})
        sent.append(p)
        off = p.get("offset", 0)
        chunk = KIDS[off:off + 40]
        nxt = off + 40 if off + 40 < len(KIDS) else None
        d = {"success": True, "path": p.get("path"), "childCount": len(KIDS), "children": chunk,
             "page": {"offset": off, "returned": len(chunk), "total": len(KIDS), "nextOffset": nxt}}
        return {"content": [{"type": "text", "text": json.dumps(d)}]} if wrapped else d
    return call_one, sent


def check(name, cond, detail=""):
    if not cond:
        fails.append("%s %s" % (name, detail))


for wrapped in (False, True):
    b = C.RimBridge(token="t")
    b._call_one, sent = stub(wrapped)
    out = b.call("rimworld/list_debug_action_children", {"path": "Actions"})
    d, _ = C._reply_dict(out)
    labels = [c["label"] for c in d.get("children") or []]
    check("all-pages wrapped=%s" % wrapped, labels == [k["label"] for k in KIDS], "got %d" % len(labels))
    check("three-requests wrapped=%s" % wrapped, [s.get("offset", 0) for s in sent] == [0, 40, 80], str(sent))
    check("page-says-whole wrapped=%s" % wrapped, (d.get("page") or {}).get("nextOffset") is None, str(d.get("page")))

    b = C.RimBridge(token="t")
    b._call_one, sent = stub(wrapped)
    out = b.call("rimworld/list_debug_action_children", {"path": "Actions", "offset": 40})
    d, _ = C._reply_dict(out)
    check("explicit-offset-one-page wrapped=%s" % wrapped,
          sent == [{"path": "Actions", "offset": 40}]
          and [c["label"] for c in d["children"]] == [k["label"] for k in KIDS[40:80]], str(sent))

if fails:
    print("FAIL", *fails, sep="\n  ")
    sys.exit(1)
print("OK debug children: an offset-less call reads every page; an explicit offset reads one")
