#!/usr/bin/env python3
"""visit_kit.py - open a live visit, run scenes in order without hiding deaths, write rows and summary skeleton.

Boundary page: design/specs/2026-11-23-visit-and-cycle-kits/boundary.md
Acceptance:    design/specs/2026-11-23-agent-work-to-code/acceptance/rank2_visit_and_cycle_kits_accept.py
Item:          RIMMANDRAKE_BUILD_VISIT_AND_CYCLE_KITS_SEVENTEEN_COPIES_TODAY

Scope: handles what happens around scenes (open folder/plan, build check before each scene, running a list of scenes,
writing rows.jsonl and a blank-judgement SUMMARY.md skeleton, row lookup, optional contact sheets). Everything inside
one scene stays in `src/RimMandrake/Utils/scene.py` (`scene.py accept`, `scene.py explore`).

CLI:
    python3 src/RimMandrake/rimflow/visit_kit.py open <Mod> <visits_dir>
    python3 src/RimMandrake/rimflow/visit_kit.py row <rows.jsonl> <check_name>
    python3 src/RimMandrake/rimflow/visit_kit.py bring-up <Mod> <Game>
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import spend_talk  # noqa: E402

# budget: danger=a hung live scene holds the visit runner and game lock; evidence=rank2_visit_and_cycle_kits_accept.py contract deadline_s=3600; longest=180s (live scene run)
DEFAULT_SCENE_DEADLINE_S = 3600
VISIT_DIR_RX = re.compile(r"^visit_(\d+)$")


def _clean_text(text):
    return spend_talk.strip(str(text or "")).strip()


def open_plan(mod, visits_dir):
    """Open the next visit folder for `mod` under `visits_dir` without copying scripts or reading other mods.
    -> {"visit", "folder", "last_visit": path or None, "could_not_look": [str], "text"}."""
    if not isinstance(mod, str) or not mod.strip():
        raise ValueError("mod must be a non-empty string")
    mod_name = mod.strip()
    vdir = os.path.abspath(visits_dir)
    cnl = []
    existing = []
    if os.path.isdir(vdir):
        try:
            for entry in os.listdir(vdir):
                m = VISIT_DIR_RX.match(entry)
                if m and os.path.isdir(os.path.join(vdir, entry)):
                    existing.append((int(m.group(1)), entry))
        except OSError as exc:
            cnl.append("visits_dir: %s" % exc)

    if existing:
        existing.sort()
        last_n, last_name = existing[-1]
        last_visit = os.path.join(vdir, last_name)
        next_n = last_n + 1
    else:
        last_visit = None
        next_n = 1

    visit_name = "visit_%d" % next_n
    folder = os.path.join(vdir, visit_name)
    os.makedirs(folder, exist_ok=True)

    lines = [
        "VISIT PLAN: %s %s" % (mod_name, visit_name),
        "Folder: %s" % folder,
        "Scripts copied: none (use visit_kit.py and scene.py accept)",
    ]
    if last_visit is None:
        lines.append("Last visit: no last visit for %s" % mod_name)
    else:
        lines.append("Last visit: %s" % last_visit)
        summary_path = os.path.join(last_visit, "SUMMARY.md")
        if os.path.isfile(summary_path):
            try:
                with open(summary_path, encoding="utf-8", errors="replace") as fh:
                    raw_summary = fh.read()
                cleaned = _clean_text(raw_summary)
                lines.append("Last visit summary:")
                lines.append(cleaned if cleaned else "(empty summary)")
            except OSError as exc:
                cnl.append("last_visit_summary: %s" % exc)
                lines.append("Last visit summary: COULD NOT LOOK (%s)" % exc)
        else:
            lines.append("Last visit summary: none (no SUMMARY.md in %s)" % os.path.basename(last_visit))

    return {
        "visit": visit_name,
        "folder": folder,
        "last_visit": last_visit,
        "could_not_look": cnl,
        "text": "\n".join(lines),
    }


def _parse_rows_from_stdout(stdout, sid, cur_build):
    """Parse `ROW {json}` lines from scene stdout, enforcing class=None and attaching scene/build."""
    parsed = []
    for raw_line in (stdout or "").splitlines():
        line = raw_line.strip()
        if not line.startswith("ROW "):
            continue
        payload = line[4:].strip()
        try:
            obj = json.loads(payload)
        except ValueError:
            continue
        if not isinstance(obj, dict) or "verdict" not in obj:
            continue
        parsed.append({
            "scene": sid,
            "check": str(obj.get("check") or sid),
            "verdict": str(obj["verdict"]),
            "why": _clean_text(obj.get("why") or ""),
            "build": cur_build,
            "class": None,  # The kit never sets a failure class.
        })
    return parsed


def _run_process_with_deadline(argv, deadline_s):
    """Run `argv` in its own session and kill its whole process group if `deadline_s` expires."""
    proc = subprocess.Popen(
        list(argv),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",  # scene bytes that are not UTF-8 must not abort the visit
        start_new_session=True,
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
    )
    try:
        stdout, stderr = proc.communicate(timeout=deadline_s)
        return proc.returncode, stdout, stderr, False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            stdout, stderr = proc.communicate(timeout=5)  # budget: danger=wait for killed child pipe drain; evidence=reaping SIGKILLed process; longest=0.1s
        except subprocess.TimeoutExpired:
            stdout, stderr = "", ""
        return None, stdout, stderr, True


def _cnl_row(sid, build, why):
    return {
        "scene": sid,
        "check": sid,
        "verdict": "COULD NOT LOOK",
        "why": _clean_text(why),
        "build": build,
        "class": None,
    }


def run_scenes(scenes, out_dir, build_read, expect_build, deadline_s=DEFAULT_SCENE_DEADLINE_S):
    """Run each scene in `scenes` in order, checking `build_read()` before every scene, and write `<out_dir>/rows.jsonl`.
    -> {"status": "value"|"empty", "rows": [row]}."""
    os.makedirs(out_dir, exist_ok=True)
    rows_path = os.path.join(out_dir, "rows.jsonl")
    scene_list = list(scenes or ())
    if not scene_list:
        with open(rows_path, "w", encoding="utf-8") as fh:
            fh.write("")
        return {"status": "empty", "rows": []}

    all_rows = []
    with open(rows_path, "w", encoding="utf-8") as fh:
        for sc in scene_list:
            sid = str(sc.get("id") or "scene")
            argv = sc.get("argv")
            try:
                cur_build = build_read()
            except Exception as exc:  # noqa: BLE001 - unreadable build leaves COULD NOT LOOK
                cur_build = None
                build_err = "unreadable build: build_read raised %s: %s" % (type(exc).__name__, exc)
            else:
                build_err = "unreadable build: build_read returned None" if not cur_build else ""

            scene_rows = []
            if build_err:
                scene_rows.append(_cnl_row(sid, None, build_err))
            elif cur_build != expect_build:
                scene_rows.append(
                    _cnl_row(
                        sid,
                        cur_build,
                        "stale/wrong build: loaded %s, expected %s" % (cur_build, expect_build),
                    )
                )
            elif not argv:
                scene_rows.append(_cnl_row(sid, cur_build, "scene has no argv command"))
            else:
                try:
                    rc, stdout, stderr, hung = _run_process_with_deadline(argv, deadline_s)
                except (OSError, ValueError) as exc:
                    scene_rows.append(_cnl_row(sid, cur_build, "could not start scene: %s" % exc))
                else:
                    emitted = _parse_rows_from_stdout(stdout, sid, cur_build)
                    scene_rows.extend(emitted)
                    if hung:
                        scene_rows.append(
                            _cnl_row(sid, cur_build, "hung: scene timed out after %gs" % deadline_s)
                        )
                    elif rc != 0:
                        err_tail = " ".join((stderr or "").strip().splitlines()[-1:])
                        cause = "scene died with exit %d%s" % (rc, (": " + err_tail) if err_tail else "")
                        scene_rows.append(_cnl_row(sid, cur_build, cause))
                    elif not emitted:
                        scene_rows.append(
                            _cnl_row(sid, cur_build, "scene exited 0 with no ROW output (never PASS)")
                        )

            for row in scene_rows:
                all_rows.append(row)
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()

    return {"status": "value", "rows": all_rows}


def write_summary(out_dir, mod, visit_name, rows, expect_build):
    """Write `<out_dir>/SUMMARY.md` skeleton with blank Class and Why lines for agent judgement."""
    os.makedirs(out_dir, exist_ok=True)
    counts = {}
    for r in rows or ():
        v = str(r.get("verdict") or "UNKNOWN")
        counts[v] = counts.get(v, 0) + 1
    lines = [
        "# %s %s" % (mod, visit_name),
        "",
        "Expected build: `%s`" % expect_build,
        "Rows: %d total (%s)" % (
            len(rows or ()),
            ", ".join("%s=%d" % (k, counts[k]) for k in sorted(counts)) or "empty",
        ),
        "",
        "## Non-PASS rows (agent writes Class and Why)",
    ]
    non_pass = [r for r in (rows or ()) if r.get("verdict") != "PASS"]
    if not non_pass:
        lines.append("- none")
    else:
        for r in non_pass:
            lines.append("- `%s` (`%s`): verdict=%s build=%s (%s)" % (
                r.get("scene"), r.get("check"), r.get("verdict"), r.get("build"), r.get("why") or "",
            ))
            lines.append("  Class:")
            lines.append("  Why:")
    path = os.path.join(out_dir, "SUMMARY.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def query_row(rows_path, check_name):
    """Read rows matching `check_name` (by `check` or `scene`) from a `rows.jsonl` file."""
    if not os.path.isfile(rows_path):
        return {"status": "could_not_look", "rows": [], "why": "no rows file at %s" % rows_path}
    matches = []
    try:
        with open(rows_path, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    obj = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(obj, dict) and (obj.get("check") == check_name or obj.get("scene") == check_name):
                    matches.append(obj)
    except OSError as exc:
        return {"status": "could_not_look", "rows": [], "why": str(exc)}
    return {"status": "value" if matches else "empty", "rows": matches, "why": ""}


def make_contact_sheet(image_paths, out_path, cols=3):
    """Combine screenshots into one grid image using Pillow when available; never chooses which picture to judge."""
    imgs = [p for p in (image_paths or ()) if p and os.path.isfile(p)]
    if not imgs:
        return {"status": "empty", "path": None, "why": "no image files provided"}
    try:
        from PIL import Image
    except ImportError as exc:
        return {"status": "could_not_look", "path": None, "why": "PIL not available: %s" % exc}
    opened = []
    try:
        for p in imgs:
            opened.append(Image.open(p).convert("RGB"))
        w = max(im.width for im in opened)
        h = max(im.height for im in opened)
        c = max(1, int(cols))
        rows = (len(opened) + c - 1) // c
        sheet = Image.new("RGB", (w * c, h * rows), (24, 24, 24))
        for idx, im in enumerate(opened):
            r, col = divmod(idx, c)
            sheet.paste(im, (col * w, r * h))
        os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
        sheet.save(out_path)
        return {"status": "value", "path": out_path, "count": len(opened), "why": ""}
    except OSError as exc:
        return {"status": "could_not_look", "path": None, "why": str(exc)}
    finally:
        for im in opened:
            im.close()


def bring_up_commands(mod, game):
    """Return the existing pipeline tool commands to lock, deploy, launch, and accept-run a live visit (no duplication of scene.py)."""
    return [
        "python3 src/RimMandrake/rimflow/game_lock.py claim %s --for %s" % (game, mod),
        "python3 src/RimMandrake/Utils/modset_builder.py --mod %s --game %s" % (mod, game),
        "python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod %s --apply" % mod,
        "python3 src/RimMandrake/rimflow/game_instance.py start %s" % game,
        "python.exe src/RimMandrake/Utils/scene.py accept <scene_script.py> --game %s" % game,
    ]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Live visit orchestration kit (around scenes, never inside scene.py).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_open = sub.add_parser("open")
    p_open.add_argument("mod")
    p_open.add_argument("visits_dir")
    p_row = sub.add_parser("row")
    p_row.add_argument("rows_path")
    p_row.add_argument("check_name")
    p_up = sub.add_parser("bring-up")
    p_up.add_argument("mod")
    p_up.add_argument("game")
    args = ap.parse_args(argv)
    if args.cmd == "open":
        res = open_plan(args.mod, args.visits_dir)
        print(res["text"])
        return 0
    if args.cmd == "row":
        res = query_row(args.rows_path, args.check_name)
        print(json.dumps(res, indent=2))
        return 0 if res["status"] != "could_not_look" else 2
    for cmd in bring_up_commands(args.mod, args.game):
        print(cmd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
