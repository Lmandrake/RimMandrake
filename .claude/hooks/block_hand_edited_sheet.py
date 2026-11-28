#!/usr/bin/env python3
"""PreToolUse (Bash|Write|Edit|MultiEdit): a biome art sheet is only ever produced by the GATED tools.

Owner, 2026-10-05: "Add hooks to the scaled image review sheet so it MUST pass its requirements to be generated."
Spec: skills/rimworld-review-sheets/SKILL.md. The instrument is
`src/RimMandrake/Utils/art/scaled_review_gate.py`, run by `art_sheet.py --biome` / `refresh_sheets.py`; servers start only
through `src/RimMandrake/Utils/art/serve_gated.py`, which refuses an HTML without a valid gate stamp.

Refused here:
  * Write/Edit/MultiEdit on Transient/biome_ffar/*_sheet_*.html
  * Write of ANY review-sheet HTML (an ITEMS block) whose pictures are game art, and Edit/MultiEdit of any HTML that
    carries a gate stamp or is such a sheet (owner card 2026-10-11: game art is reviewed only on a gated, scaled
    sheet; game art is decided from the pictures by src/RimMandrake/Utils/art/game_art.py, never by the sheet's say-so)
  * a Bash command that writes, edits, copies over, moves or deletes such a file (redirect, sed -i, tee, cp, mv, rm,
    python write_text/open(...,'w'), perl -i, truncate ...) unless it runs a gated tool itself
  * a Bash command that starts review-sheets' serve_sheet.py for a sheet (use serve_gated.py)
  * a Bash command that copies a sheet out of the clone: a copy has no live writer, so his picks would not save
    (owner 2026-10-31). Give him the served URL instead.

Reading (cat, grep, ls, head, git add/commit of the file) is fine. Fail open on unreadable input.

    python3 .claude/hooks/selftest_block_hand_edited_sheet.py
"""
import json
import re
import sys

SHEET = r"[\w./\\:~-]*biome_ffar[\w./\\-]*_sheet_[\w.-]*\.html"
SHEET_PATH = re.compile(SHEET)
GATED_TOOLS = re.compile(r"\b(art_sheet\.py|refresh_sheets\.py|scaled_review_gate\.py|serve_gated\.py)\b")
WRITE_VERB = re.compile(
    r"(>>?\s*[\"']?" + SHEET + r"|\bsed\s+(-[A-Za-z]*i|--in-place)|\bperl\s+-[A-Za-z]*i|(?:^|[;&|(]|\bsudo)\s*(?:tee|cp|mv|rm|truncate|dd|install)\b|"
    r"\bwrite_text\b|\bwrite_bytes\b|open\([^)]*[\"'][wa]b?\+?[\"']|\bshutil\.(copy|move)|\bos\.(replace|rename|remove|unlink)\b|"
    r"\bgit\s+(checkout|restore)\b)")
SERVER = re.compile(r"\bserve_sheet\.py\b")
SERVER_READONLY = re.compile(r"--(status|selftest|help)\b")
# The quoted value of a long option or of -m is prose (a ledger --text/--why, a commit message): the server's name there
# starts nothing, and refusing it refused ledger closes (RIMMANDRAKE_SERVE_HELPER_SHEETS_OFF_POOL_CLONES_TWO_PINNED_TODAY).
# `-c "..."` is not blanked, so `bash -c "python3 serve_sheet.py ..."` is still refused.
PROSE_ARG = re.compile(r"""(--[\w-]+|-m)(\s+|=)("(?:[^"\\]|\\.)*"|'[^']*')""")
# The 2026-10-31 copy was `cp $N.html $D/`: variables, so no sheet path to match. Here the three parts may sit anywhere in the
# command, because a helper builds them in shell variables. The page's own block (art/sheet_live_guard.py) stands behind this.
COPY_VERB = re.compile(r"(?:^|[;&|(]|\bsudo)\s*(?:cp|rsync|install|scp)\b|\bshutil\.copy|\bCopy-Item\b|\brobocopy\b")
SHEETISH = re.compile(r"_sheet_|biome_ffar")
OUTSIDE = re.compile(r"/mnt/[a-zA-Z]/|ClaudeWork|\b[A-Za-z]:[\\/]")

REASON = (
    "Blocked: a biome art sheet (Transient/biome_ffar/*_sheet_*.html) may only be produced by the gated tools "
    "(owner, 2026-10-05: the scaled-image review sheet MUST pass its requirements to be generated).\n\n"
    "The instrument is src/RimMandrake/Utils/art/scaled_review_gate.py (spec: skills/rimworld-review-sheets/SKILL.md). "
    "It runs inside `python3 src/RimMandrake/Utils/art/art_sheet.py --biome <RM_X>` and `refresh_sheets.py`, which build to a "
    "temp file, check every requirement of the gate, and only then replace the sheet (stamped); a failing sheet is never written and the last "
    "good one stays. Servers start only through `python3 src/RimMandrake/Utils/art/serve_gated.py --sheet <html> --decisions <json>`, "
    "which refuses an HTML without a valid stamp.\n\n"
    "If the tool fails a requirement, fix the TOOL and add a selftest — never patch one HTML file. To check a sheet: "
    "`python3 src/RimMandrake/Utils/art/scaled_review_gate.py check <html>`.\n\n"
    "Game art that is not a biome roster (buildings, items, gear, a batch of renders) gets the same gated, scaled sheet: "
    "`python3 src/RimMandrake/Utils/art/art_sheet.py --subjects <defName>... [--jobs <artpipe id>...] --name <name>`. "
    "A hand-written sheet of game art is refused even when it declares itself non-art. Skill: rimworld-review-sheets.\n\n"
    "A sheet is never copied out of the clone: a copy has no live writer, so picks would not save. Serve it and give the URL."
)
ART_DIR = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..",
                                     "src", "RimMandrake", "Utils", "art")


def _game_art_sheet(html: str, path: str, edit: bool) -> bool:
    """A review sheet showing game art (or, for an edit, any gate-stamped HTML). Fails open on any error."""
    try:
        if edit and 'name="scaled-review-gate"' in html:
            return True
        if 'id="ITEMS"' not in html:
            return False
        sys.path.insert(0, ART_DIR)
        import game_art
        return game_art.classify(html, path)["game_art"]
    except Exception:       # noqa: BLE001
        return False


def deny():
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": REASON}}))


def refused(tool: str, ti: dict) -> bool:
    if tool in ("Write", "Edit", "MultiEdit"):
        fp = str(ti.get("file_path") or "").replace("\\", "/")
        if SHEET_PATH.fullmatch(fp) or re.search(r"biome_ffar/[^/]*_sheet_[^/]*\.html$", fp):
            return True
        if not fp.lower().endswith((".html", ".htm")):
            return False
        if tool == "Write":
            return _game_art_sheet(str(ti.get("content") or ""), fp, edit=False)
        try:
            disk = open(fp, encoding="utf-8", errors="replace").read()
        except OSError:
            return False
        return _game_art_sheet(disk, fp, edit=True)
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        # A gated tool excuses only the command it is part of: `art_sheet.py --help; rm <sheet>` used to
        # pass because the exemption looked at the whole line (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1).
        segs = [x for x in re.split(r"&&|\|\||;|\n", cmd) if x.strip()]
        run_segs = [x for x in re.split(r"&&|\|\||;|\n", PROSE_ARG.sub(r"\1\2''", cmd)) if x.strip()]
        if any(SERVER.search(x) and not SERVER_READONLY.search(x) and "serve_gated.py" not in x for x in run_segs):
            return True
        if SHEETISH.search(cmd) and OUTSIDE.search(cmd) and any(COPY_VERB.search(x.strip()) and re.search(r"\.html?\b|biome_ffar", x, re.I) for x in segs):
            return True
        if SHEET_PATH.search(cmd) and any(WRITE_VERB.search(x) and not GATED_TOOLS.search(x) for x in segs):
            return True
    return False


def main() -> int:
    try:
        ev = json.load(sys.stdin)
    except Exception:
        return 0
    if refused(ev.get("tool_name", ""), ev.get("tool_input") or {}):
        deny()
        return 0
    import block_owner_doc_wsl_paths as OWNER_DOC
    OWNER_DOC.refuse(ev)
    return 0


if __name__ == "__main__":
    sys.exit(main())
