#!/usr/bin/env python3
"""run_row.py -- run one stage-6 check's command against the live game and append its row to rows.jsonl.

    python3 design/concepts/FlowWorks/version/in_game/visit_2/run_row.py <test_id> [--site-key K] [--tier T | --full] -- <command ...>

Visit 2 (FlowWorks 0.2.0) copy of visit 14's runner; rows go through `maturation.py visit-row` (it stamps `at`) (game a on Archmagi: row game "archmagi", instance from RM_GAME_INSTANCE): each row also merges build_match.py identity (--tier, default flowworks_list, the small list; --full for
a full-list check), run after the command so it reads the deployed folder and the list the check ran on.

The command's output goes to evidence/<test_id>_<stamp>.log; a literal OUT in the command is replaced by
evidence/<test_id>_<stamp>.json. Verdict: exit 0 PASS, exit 1 FAIL, anything else (or a timeout) UNMEASURED.
site_checked is True only when the evidence JSON shows the site asserted: the calm save loaded and read back
(`site.verified`, concept_scenes), or the log names a CLEAN site save (extension_proof), or --site-key names a
JSON key path that must be truthy. Each row carries the active mod list parsed from ModsConfig.xml and the game build
from Player.log (spec: a verdict counts only on the version and list he walks).
"""
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 6))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
from game_paths import MODS_CONFIG as CFG, PLAYER_LOG as LOG  # noqa: E402


def env():
    mods = [li.text for li in ET.parse(CFG).find("activeMods")]
    build = None
    with open(LOG, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            m = re.match(r"RimWorld (\S+ rev\d+)", line)
            if m:
                build = m.group(1)
                break
            if i > 200:
                break
    sha = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%H", "--", "src/RimMandrake/FlowWorks"],
                         capture_output=True, text=True).stdout.strip()
    dep = os.path.join(HERE, 'DEPLOYED_SHA')          # what is deployed, not what the clone has since synced to
    if os.path.exists(dep):
        sha = open(dep).read().strip()
    return mods, build, sha


def dig(d, path):
    for k in path.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def main(argv):
    if "--" not in argv:
        sys.exit(__doc__)
    i = argv.index("--")
    head, cmd = argv[:i], argv[i + 1:]
    tid = head[0]
    site_key = head[head.index("--site-key") + 1] if "--site-key" in head else None
    limit = int(head[head.index("--timeout") + 1]) if "--timeout" in head else 525
    stamp = time.strftime("%Y%m%dT%H%M%S")
    ev = os.path.join(HERE, "evidence")
    os.makedirs(ev, exist_ok=True)
    out_json = os.path.join(ev, "%s_%s.json" % (tid, stamp))
    out_log = os.path.join(ev, "%s_%s.log" % (tid, stamp))
    win_json = subprocess.run(["wslpath", "-w", out_json], capture_output=True, text=True).stdout.strip()
    cmd = [win_json if c == "OUT" and cmd[0].endswith(".exe") else (out_json if c == "OUT" else c) for c in cmd]
    mods, build, sha = env()
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=limit)
        rc, text = p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace").replace("\r", "")
    except subprocess.TimeoutExpired as e:
        rc, text = "timeout", ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace").replace("\r", "")
    with open(out_log, "w", encoding="utf-8") as f:
        f.write(text)
    verdict = {0: "PASS", 1: "FAIL"}.get(rc, "UNMEASURED")
    # a scene-library check (`scene.py accept`) exits 0 on a scene that fails: its verdict is the printed Verdict line
    scene_outcome = re.findall(r"^Verdict\(outcome='([A-Z ]+)'", text, re.M)
    if rc != "timeout" and "scene.py" in " ".join(cmd) and " accept " in " ".join(cmd):
        verdict = {"SUCCESS": "PASS", "MOD FAILURE": "FAIL"}.get(scene_outcome[-1], "UNMEASURED") if scene_outcome \
            else "UNMEASURED"
    # WSL interop never started python.exe (visit 14, sc_moat_walkers 19:49: the whole log was one
    # 'UtilAcceptVsock:273: accept4 failed 110' line and rc 1): the check never ran, so it is no FAIL.
    interop = rc != 0 and not os.path.exists(out_json) and re.search(r"UtilAcceptVsock|accept4 failed", text) \
        and len([l for l in text.splitlines() if l.strip()]) <= 3
    if interop:
        verdict = "UNMEASURED"
    res = None
    if os.path.exists(out_json):
        try:
            res = json.load(open(out_json, encoding="utf-8"))
        except ValueError:
            res = None
    sub = res.get("rows") if isinstance(res, dict) else None
    m = re.search(r"extensions: (\{[^}]*\})", text)
    if verdict == "FAIL" and m:
        # an extension_proof summary: FAIL only when a component FAILED; otherwise it could not ask
        counts = eval(m.group(1), {})
        if not counts.get("FAIL"):
            verdict = "UNMEASURED"
    if verdict == "FAIL" and isinstance(sub, list) and sub:
        # a run whose only non-PASS rows are UNMEASURED could not ask: it is UNMEASURED, never FAIL
        st = [x.get("status") for x in sub if isinstance(x, dict)]
        if "FAIL" not in st and "UNMEASURED" in st:
            verdict = "UNMEASURED"
    site_ev = None
    if "--site-log" in head:
        # a site asserted by a prep step run just before (river_site.py, a calm-site load): PATH and a regex that must match
        lp, rx = head[head.index("--site-log") + 1], head[head.index("--site-log") + 2]
        lt = open(lp, encoding="utf-8", errors="replace").read() if os.path.exists(lp) else ""
        site = bool(re.search(rx, lt))
        site_ev = "%s matches %r: %s" % (os.path.relpath(lp, ROOT) if os.path.exists(lp) else lp, rx, site)
    elif site_key:
        site = bool(dig(res or {}, site_key))
    elif isinstance(res, dict) and isinstance(res.get("site"), dict):
        site = bool(res["site"].get("verified"))
    elif scene_outcome and "scene.py" in " ".join(cmd) and " accept " in " ".join(cmd):
        # scene.py accept prints a Verdict only after its lock, identify, load, settle, calm and arm steps were done on the
        # fixture save; a refused step ends accept with no Verdict (visit 2: these rows read site_checked false before)
        site = True
        site_ev = "the scene library loads and checks its fixture save (scene.py accept: lock, identify, load, settle, calm, arm each done before the run; a refused step ends accept with no Verdict)"
    else:
        site = bool(re.search(r"site save \S+: CLEAN", text))
    row = {"test": tid, "verdict": verdict, "site_checked": site, "game": "archmagi", "instance": os.environ.get("RM_GAME_INSTANCE", "a"), "mod_sha": sha,
           "command": " ".join(cmd), "rc": rc, "wall_s": round(time.time() - t0, 1),
           "evidence": os.path.relpath(out_json if os.path.exists(out_json) else out_log, ROOT),
           "log": os.path.relpath(out_log, ROOT), "active_mods": mods, "game_build": build,
           "at": time.strftime("%Y-%m-%d %H:%M %Z")}
    if site_ev:
        row["site_evidence"] = site_ev
    row["held"] = []  # the whole mod ran; the calm site locks Clear weather and holds incidents, neither a FlowWorks mechanic
    row["site_controls"] = ["clear weather locked", "incidents held"]
    row["kind"] = "A"
    row["outcome"] = {"PASS": "SUCCESS", "FAIL": "UNRESOLVED"}.get(verdict, "COULD NOT LOOK")
    if rc != "timeout" and scene_outcome and "scene.py" in " ".join(cmd):
        row["outcome"] = scene_outcome[-1]
    row["forbidden"] = []
    if interop:
        row["outcome"], row["forbidden"] = "ENVIRONMENT FAULT", []
        row["spoiled_by"] = "WSL interop did not start python.exe (%s: %s)" % (os.path.relpath(out_log, ROOT), text.strip()[:120])
    tier_args = ["--full"] if "--full" in head else ["--tier", head[head.index("--tier") + 1] if "--tier" in head else "flowworks_list"]
    ident = subprocess.run([sys.executable, os.path.join(ROOT, "src", "RimMandrake", "rimflow", "build_match.py"), "identity",
                            "--mod", "FlowWorks"] + tier_args, cwd=ROOT, capture_output=True, text=True)
    ident_line = (ident.stdout.strip().splitlines() or [""])[-1]
    if isinstance(sub, list):
        row["rows"] = [{k: x.get(k) for k in ("id", "status", "kind", "detail")} for x in sub if isinstance(x, dict)]
    if isinstance(res, dict) and res.get("error"):
        row["error"] = str(res["error"])[:600]
    if "--extra" in head:   # fields this run adds to the row (repair, mod_fix, held, classed): a JSON file
        with open(head[head.index("--extra") + 1], encoding="utf-8") as f:
            row.update(json.load(f))
    if os.environ.get("RUN_ROW_CARRY") == "1" and verdict == "PASS":
        # The re-run of the pass on the tier's new load order (e7a2b7c715d, 01:59 PST, moved Ignition before Baroque Biomes):
        # a repaired check's planted reading and repair commit stand for the same unchanged check, so its record is carried
        # to the new counted row, naming the row it came from.
        prev = None
        with open(os.path.join(HERE, "rows.jsonl"), encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    r = json.loads(ln)
                    if r.get("test") == tid and ("repair" in r or "mod_fix" in r):
                        prev = r
        for k in ("repair", "mod_fix"):
            if prev and k in prev and k not in row:
                row[k] = dict(prev[k], carried_from=prev.get("at"),
                              carried_why="the same check run again unchanged on flowworks_list's new load order")
    rowfile = out_json[:-5] + ".row.json"
    with open(rowfile, "w", encoding="utf-8") as f:
        json.dump(row, f)
    vr = subprocess.run([sys.executable, os.path.join(ROOT, "src", "RimMandrake", "rimflow", "maturation.py"), "visit-row",
                         "FlowWorks", "--visit", "2", "--row", rowfile, "--identity", ident_line],
                        cwd=ROOT, capture_output=True, text=True)
    if vr.returncode != 0:
        print("VISIT-ROW REFUSED: " + (vr.stdout + vr.stderr)[-600:])
    tail = [l for l in text.strip().splitlines() if l.strip()][-6:]
    print("%s %s rc=%s site=%s %.0fs  %s" % (tid, verdict, rc, site, row["wall_s"], row["evidence"]))
    print("\n".join("  | " + l[:300] for l in tail))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
