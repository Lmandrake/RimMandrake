#!/usr/bin/env python3
"""selftest_block_sheet_server_start.py — the server-start check of block_hand_edited_sheet.py.

Page: design/specs/2026-11-28-sheet-server-hook/boundary.md. The rest of the hook is tested by
selftest_block_hand_edited_sheet.py.
"""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("block_hand_edited_sheet.py")
SERVE = "python3 ~/.claude/skills/review-sheets/assets/serve_sheet.py"
FAILS = []


def denied(cmd):
    p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
                       capture_output=True, text=True)
    return p.returncode == 0 and '"deny"' in p.stdout


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


def t_a_direct_server_start_is_refused():
    check("a direct start is refused", denied(f"{SERVE} --no-open --sheet x_sheet_2026-10-05.html"))
    check("a start under systemd-run is refused",
          denied(f"systemd-run --user --unit rm-sheet-x {SERVE} --sheet x_sheet_2026-10-05.html"))


def t_a_start_inside_bash_c_is_refused():
    check("a start inside bash -c is refused", denied(f'bash -c "{SERVE} --sheet x_sheet_2026-10-05.html"'))


def t_a_start_after_a_prose_segment_is_refused():
    check("a start after a quoted note with a ; in it is refused",
          denied(f'cli.py note X --text "a; b" ; {SERVE} --sheet x_sheet_2026-10-05.html'))


def t_the_name_in_prose_starts_nothing():
    check("the name in a ledger --evidence is allowed",
          not denied('python3 cli.py close X --evidence "gate 0); no serve_sheet.py process" --why "w" --publish'))
    check("the name in a commit -m is allowed", not denied("./publish -m 'serve_gated execs serve_sheet.py' a.py"))


def t_read_only_and_gated_starts_pass():
    check("--status is allowed", not denied(f"{SERVE} --decisions d.json --status"))
    check("--selftest is allowed", not denied(f"{SERVE} --selftest"))
    check("--help is allowed", not denied(f"{SERVE} --help"))
    check("serve_gated.py is allowed",
          not denied("python3 src/RimMandrake/Utils/art/serve_gated.py --no-open --sheet x_sheet_2026-10-05.html"))


def main():
    t_a_direct_server_start_is_refused()
    t_a_start_inside_bash_c_is_refused()
    t_a_start_after_a_prose_segment_is_refused()
    t_the_name_in_prose_starts_nothing()
    t_read_only_and_gated_starts_pass()
    print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
