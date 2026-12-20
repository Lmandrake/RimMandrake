#!/usr/bin/env python3
"""Selftest for block_paste_handoff.py (Stop hook).

Covers every stated promise of block_paste_handoff.py:
  * blocks `!`-prefixed paste handoffs in the final assistant message (including broadcast.py)
  * allows OWNERS_OWN carve-outs (./game, cloud auth, ssh-add, passwd, sudo) and non-command `!` prose
  * reads only the final assistant message from a JSONL transcript (string or content-block list)
  * never loops when stop_hook_active is true
  * fails open on malformed stdin or missing/unreadable transcript

    python3 .claude/hooks/selftest_block_paste_handoff.py
"""
import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "block_paste_handoff.py")


def run_hook(payload, hook_path=HOOK):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    p = subprocess.run([sys.executable, hook_path], input=raw,
                       capture_output=True, text=True, timeout=20)
    out = p.stdout.strip()
    return p.returncode, (json.loads(out) if out else None)


def write_transcript(directory, name, entries):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as fh:
        for entry in entries:
            fh.write((entry if isinstance(entry, str) else json.dumps(entry)) + "\n")
    return path


def msg(text, as_str=False):
    content = text if as_str else [{"type": "text", "text": text}]
    return {"type": "assistant", "message": {"content": content}}


def run_suite(hook_path=HOOK):
    passed, failed = [], []

    def check(name, cond, detail=""):
        if cond:
            passed.append(name)
            print("ok    %s" % name)
        else:
            failed.append(name)
            print("FAIL  %s%s" % (name, (": " + detail) if detail else ""))

    with tempfile.TemporaryDirectory(prefix="selftest_paste_") as tmp:
        def run_text(text, active=False, as_str=False, prior=None):
            entries = list(prior or []) + [msg(text, as_str=as_str)]
            path = write_transcript(tmp, "t.jsonl", entries)
            return run_hook({"transcript_path": path, "stop_hook_active": active}, hook_path)

        # ---- must BLOCK: paste handoffs ----
        for label, text in (
            ("python handoff", "Run this:\n! python3 src/RimMandrake/rimflow/cli.py list"),
            ("bare executable", "! pwd"),
            ("env-assignment handoff", "! RIMFLOW_SEAT=OWNER python3 cli.py close X"),
            ("dot-slash script handoff", "! ./publish -m msg file.py"),
            ("broadcast.py is no longer carved out", "! python3 src/RimMandrake/rimflow/broadcast.py hi"),
            ("backtick-wrapped command after bang", "! `python3 foo.py`"),
        ):
            rc, out = run_text(text)
            check("BLOCK " + label,
                  rc == 0 and isinstance(out, dict) and out.get("decision") == "block" and out.get("reason"),
                  "rc=%s out=%r" % (rc, out))

        rc, out = run_text("! python3 foo.py", as_str=True)
        check("BLOCK string-form assistant content",
              rc == 0 and isinstance(out, dict) and out.get("decision") == "block",
              "rc=%s out=%r" % (rc, out))

        # ---- must ALLOW: OWNERS_OWN carve-outs ----
        for label, text in (
            ("./game verb", "! ./game up"),
            ("bare game verb", "! game down"),
            ("gcloud auth", "! gcloud auth login"),
            ("gh auth", "! gh auth status"),
            ("sudo", "! sudo visudo"),
            ("ssh-add", "! ssh-add ~/.ssh/id_ed25519"),
            ("passwd", "! passwd"),
        ):
            rc, out = run_text(text)
            check("ALLOW carve-out " + label, rc == 0 and out is None, "rc=%s out=%r" % (rc, out))

        # ---- must ALLOW: ordinary prose and non-command bangs ----
        for label, text in (
            ("!important prose", "!important: do not edit"),
            ("!= operator", "!= 3"),
            ("prose without bang", "You could run python3 foo.py"),
            ("prior paste superseded by clean final message", "All done, ran it myself."),
        ):
            prior = [msg("! python3 old.py")] if "prior" in label else None
            rc, out = run_text(text, prior=prior)
            check("ALLOW " + label, rc == 0 and out is None, "rc=%s out=%r" % (rc, out))

        # ---- anti-loop guard ----
        rc, out = run_text("! python3 foo.py", active=True)
        check("ALLOW when stop_hook_active is true (never loops)",
              rc == 0 and out is None, "rc=%s out=%r" % (rc, out))

        # ---- malformed / missing transcript & stdin fail open ----
        rc, out = run_hook("not json at all", hook_path)
        check("ALLOW malformed stdin JSON", rc == 0 and out is None, "rc=%s out=%r" % (rc, out))

        rc, out = run_hook({"transcript_path": os.path.join(tmp, "missing.jsonl")}, hook_path)
        check("ALLOW missing transcript", rc == 0 and out is None, "rc=%s out=%r" % (rc, out))

        mixed = write_transcript(tmp, "mixed.jsonl", [
            "{not valid json",
            msg("! python3 foo.py"),
            {"type": "system", "text": "done"},
        ])
        rc, out = run_hook({"transcript_path": mixed, "stop_hook_active": False}, hook_path)
        check("BLOCK despite trailing non-assistant and corrupt earlier line",
              rc == 0 and isinstance(out, dict) and out.get("decision") == "block",
              "rc=%s out=%r" % (rc, out))

    print("\n%d/%d passed" % (len(passed), len(passed) + len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run_suite(sys.argv[1] if len(sys.argv) > 1 else HOOK))
