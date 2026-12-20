#!/usr/bin/env python3
"""selftest_troubleshooter_prod.py: the Troubleshooter's 15-minute prod (troubleshooter_prod.py).

Harm guarded: a fresh Conductor window forgets that it is the Troubleshooter (2026-12-11 12:28 AM PST: the wakeup
lived in the old window), or a prod keeps coming after the user switched the mode off.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_end_wake as W  # noqa: E402
import troubleshooter_prod as T  # noqa: E402

FAILS = []


def check(ok, name):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        FAILS.append(name)


def role(tmp, word):
    p = os.path.join(tmp, "CONDUCTOR.md")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("## Cards\n- `troubleshooter.md`: %s. Read it first.\n- `walk.md`: a walk.\n" % word if word else
                 "## Cards\n- `walk.md`: a walk.\n")
    return p


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "state")
        # ON, and no live window (no armed.json at all): the record is still written, for the next window.
        rc, line = T.post(root=root, role_file=role(tmp, "ON"), now=1796978000.0)
        path = T.pending_path(root)
        check(rc == 0 and line.startswith("POSTED ") and os.path.isfile(path),
              "mode-on-posts-with-no-live-window (%s)" % line)
        check(W.live_window(root) is None and W.has_pending(root), "the-prod-waits-for-the-next-window")
        # Twice while the window is busy: one record, not a pile.
        T.post(root=root, role_file=role(tmp, "ON"), now=1796978900.0)
        check(os.listdir(os.path.dirname(path)) == ["%s.json" % T.UNIT], "a-busy-window-finds-one-prod-not-a-pile")
        recs = W.take(root)
        text = W.render(recs)
        check(len(recs) == 1 and recs[0]["kind"] == W.PROD_KIND and not W.has_pending(root),
              "the-wake-consumes-the-prod-once")
        check(text.startswith("== TROUBLESHOOTER PROD") and "You are the Troubleshooter" in text
              and "three steps" in text and "detached run(s) ended" not in text and "idle assets check" not in text,
              "the-wake-text-says-troubleshooter-and-the-three-steps")
        # A prod beside a run end: the prod stands first and the run end is still shown.
        mixed = W.render(recs + [{"unit": "rm-x", "state": "success", "result": os.path.join(tmp, "none.json"),
                                  "at": 1796978001.0}])
        check(mixed.startswith("== TROUBLESHOOTER PROD") and "1 detached run(s) ended" in mixed and "rm-x" in mixed,
              "a-prod-beside-a-run-end-hides-neither")
        # The user switched the mode off: nothing is posted and a prod that still waits is removed.
        T.post(root=root, role_file=role(tmp, "ON"))
        rc, line = T.post(root=root, role_file=role(tmp, "off"))
        check(rc == 0 and line.startswith("MODE OFF") and not os.path.exists(path),
              "mode-off-posts-nothing-and-removes-the-waiting-prod (%s)" % line)
        # Could not look is not "off": no troubleshooter line, and no file.
        rc, line = T.post(root=root, role_file=role(tmp, None))
        check(rc == 1 and line.startswith("COULD NOT LOOK"), "no-mode-line-is-could-not-look (%s)" % line)
        rc, line = T.post(root=root, role_file=os.path.join(tmp, "absent.md"))
        check(rc == 1 and line.startswith("COULD NOT LOOK"), "unreadable-role-file-is-could-not-look (%s)" % line)
    # The real role file is readable by the same pattern (ON or off, never could-not-look).
    try:
        T.mode()
        ok = True
    except LookupError as e:
        ok = False
        print(e)
    check(ok, "the-real-CONDUCTOR.md-holds-a-readable-mode-line")
    # The unit runs the program from the deploy and is a clock.
    sysd = os.path.join(HERE, "..", "Utils", "systemd")
    conf = json.load(open(os.path.join(sysd, "ops_clocks.json"), encoding="utf-8"))
    svc = open(os.path.join(sysd, "rm-troubleshooter-prod.service"), encoding="utf-8").read()
    tim = open(os.path.join(sysd, "rm-troubleshooter-prod.timer"), encoding="utf-8").read()
    check(conf["clocks"].get("rm-troubleshooter-prod") == "rm-troubleshooter-prod.timer"
          and "ExecStart=/home/mandrake/ClaudeWork/python/py %s/src/RimMandrake/rimflow/troubleshooter_prod.py post" % conf["deploy"] in svc
          and "OnUnitActiveSec=15min" in tim, "the-unit-runs-from-the-deploy-every-15-minutes-and-is-a-clock")
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
