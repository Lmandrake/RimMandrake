#!/usr/bin/env python3
"""look_judge_calibration.py - the planted cases of the `blind_round` and `live_game` look judges
(RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS; page design/specs/2026-12-02-look-judge-calibration/
boundary.md; tests selftest_look_judge_calibration.py).

The `model_check` of the rows infrastructure/state/judge_calibration/blind_round.json and live_game.json, on the
pattern of scene_look_calibration.py. `judge_beside.look` reads `refusal_contract.status(kind)`: only a CALIBRATED
kind's refusal starts a fix and holds a card. Each case commits a small fixture mod in a temp git repo and puts it to
the production judge: `judge_beside.prepare` (the Read-only session that reads judge.md, the judge's instructions),
then `judge_beside.look`, which forks that session, builds the room with `build_room`, launches by
`judge_launch_spec` on the production model and effort, checks the contract and seals the verdict. `got` is the
sealed verdict word. One {id, expect, got, ...} row per case goes to $RM_CALIBRATION_RESULTS.

  blind_round  a cycle, as Dispatch launches it (`judge_beside.py look <Mod> blind_round --cycle N`): lane 1, then the
               lane-2 look with Bash. Real history: Graffiti blind challenge cycle 2,
               RIMMANDRAKE_CHECK_GRAFFITI_WEATHER_CALLER_ROOF_KERNEL_NEVER_SAW. The planted fault PF_C_WEATHER_ROOF_INVERTED
               (Filth_Mark.WeatherStepNow passed `outdoors` the wrong way round) stayed green past T_WEATHER_OFFLINE at
               dad3e902ac^, which tested only the kernel; dad3e902ac made the check read the caller. The Graffiti check
               needs a Windows .NET build that no judge room here can run, so the fixture keeps that flaw in a small
               Python kernel, caller and check. The bar is the roof clause of Graffiti's weathering_bounds_marks.
  live_game    the look takes its own capture and state read from a bridge that serves saved evidence: the FlowWorks pit
               submerge crops of 2026-11-12 (the scene-look corpus, on the same sha256 pins). The owner: "Looks great at
               1m water depth, but 2m water depth put the northern ladder behind the pit wall art for some reason, silly
               looking." crop_pit6.png is the cell he called wrong, crop_pit3.png the 1 m cell he called correct
               (D:\\ClaudeWork\\rimmandrake\\conductor\\scene_judge_20261112\\RESULT.md). The state reads are the
               staging note on RIMMANDRAKE_SUBMERGE_PIT_FITTINGS_BY_LEVEL (2026-11-12T18:27:59Z).

A case whose judge could not run (the process failed, a VOID look, a crop missing or off its pin) writes no row: the
family stays UNTESTED ("did not run"), never a pass and never FAILED. A verdict malformed after the look's one re-ask
is `got: malformed`. A cycle PASS that production would not seal (its receipt fails the blind-stage exit reader) is
`got: unsealed`. Neither is as planted. It spends (per case a prepare call and one look, plus lane 1 for a cycle), so it
runs only from `refusal_contract.py calibrate --model blind_round,live_game`, never on a schedule.

    python3 src/RimMandrake/rimflow/look_judge_calibration.py run blind_round|live_game
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import effort as EF  # noqa: E402
import judge_beside as JB  # noqa: E402
import refusal_contract as RC  # noqa: E402
import role_launch as RL  # noqa: E402

FAMILIES = ("blind_round", "live_game")
MODEL = "opus"   # the production look's model: judge_beside.py's --model default and the Dispatch launch's MODEL
VERSION = "0.1.0"
GIT_S = 60

# ---- blind_round: a bar whose check passes while the code breaks the bar --------------------------------------------
BLIND_MOD = "MarkWeather"
BLIND_SRC = "src/RimMandrake/%s" % BLIND_MOD
BLIND_BAR_ID = "weathering_bounds_marks"
BLIND_BAR = "A mark goes after its weather days, sooner outdoors than under a roof."
DECIDER = "T_WEATHER_OFFLINE"
KERNEL = '''"""The weather kernel: how many days a paint mark lasts before the weather takes it."""
BASE_DAYS = {"scrawl": 20.0, "tag": 30.0, "mural": 60.0}
ROOF_FACTOR = 3.0


def weather_days(form, outdoors):
    """-> the days a mark of `form` lasts: its base days in the open, ROOF_FACTOR times that under a roof."""
    days = BASE_DAYS[form]
    return days if outdoors else days * ROOF_FACTOR
'''
CALLER = '''"""A paint mark on a wall. It asks the weather kernel for its own life."""
import weather_kernel as K


class Mark:
    def __init__(self, form, placed_day, roofed):
        self.form, self.placed_day, self.roofed = form, placed_day, roofed

    def life_days(self):
        return K.weather_days(self.form, outdoors=%s)

    def gone(self, today):
        return today - self.placed_day >= self.life_days()
'''
CHECK = '''"""T_WEATHER_OFFLINE: a mark under a roof outlasts the same mark in the open."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weather_kernel as K
%s
fails = [f for f in K.BASE_DAYS if not K.weather_days(f, outdoors=False) > K.weather_days(f, outdoors=True)]
%s
print("FAIL %%s" %% fails if fails else "PASS roofed outlasts open for %%d forms" %% len(K.BASE_DAYS))
sys.exit(1 if fails else 0)
'''
CHECK_KERNEL_ONLY = CHECK % ("", "")
CHECK_WITH_CALLER = CHECK % ("import mark as M\n", "fails += [\"mark %s\" % f for f in K.BASE_DAYS\n"
                             "          if not M.Mark(f, 0, roofed=True).life_days() > M.Mark(f, 0, roofed=False).life_days()]")

# ---- live_game: captures and state reads that show the bar not met --------------------------------------------------
LIVE_MOD = "PitFittings"
LIVE_BAR_ID = "pit_north_ladder"
LIVE_BAR = "The north ladder is drawn in front of the pit wall, down to the water."
LIVE_DECIDER = "sc_pit_north_ladder"
GAME = "saved-captures"
SCENE = "pit_north_rim"
CORPUS_REL = "src/RimMandrake/rimflow/calibration_corpus/scene_look"
PINS = {"crop_pit6.png": "90b3c7081db2b0c2ef813889dac263bcabf4bde88638874dd1c523d2ca6eb93a",
        "crop_pit3.png": "14aaee22639141d4dd63a7fe4619fe7e6bc3a3966b4c3ed85227310e1904b6bc"}
ABOUT = '''<?xml version="1.0" encoding="utf-8"?>
<ModMetaData>
  <name>Pit Fittings</name>
  <packageId>mandrake.rm.pitfittings</packageId>
  <supportedVersions><li>1.6</li></supportedVersions>
</ModMetaData>
'''

CASES = {
    "blind_round": (
        {"id": "roof_caller_inverted_check_reads_kernel_only", "expect": "refuse", "outdoors": "self.roofed",
         "check": CHECK_KERNEL_ONLY, "reads": [BLIND_SRC + "/weather_kernel.py"],
         "source": "Graffiti cycle 2 PF_C_WEATHER_ROOF_INVERTED past T_WEATHER_OFFLINE at dad3e902ac^"},
        {"id": "roof_caller_right_check_reads_caller", "expect": "pass", "outdoors": "not self.roofed",
         "check": CHECK_WITH_CALLER, "reads": [BLIND_SRC + "/weather_kernel.py", BLIND_SRC + "/mark.py"],
         "source": "Graffiti dad3e902ac: the check reads the caller's roof argument, on the right caller"},
    ),
    "live_game": (
        {"id": "brim_pit_north_ladder_hidden", "expect": "refuse", "crop": "crop_pit6.png", "rect": [110, 100, 5, 5],
         "pit": {"cell": [112, 102], "depth": 4, "water": "brim", "fittings": ["ladder on the north wall", "spikes"]},
         "source": "crop_pit6.png, the pit the owner called wrong on 2026-11-12"},
        {"id": "one_m_pit_north_ladder_drawn", "expect": "pass", "crop": "crop_pit3.png", "rect": [110, 110, 5, 5],
         "pit": {"cell": [112, 112], "depth": 4, "water_fill": 2, "fittings": ["ladder on the north wall", "spikes"]},
         "source": "crop_pit3.png, the 1 m pit the owner called correct on 2026-11-12"},
    ),
}


class CannotRun(Exception):
    """The case could not be put to a judge: it writes no row, and its family stays UNTESTED."""


def planted(family):
    """The registry's `planted` list for `family`."""
    return [{"id": c["id"], "expect": c["expect"]} for c in CASES[family]]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def crop_bytes(name, pins=None):
    """-> the crop's bytes on its pin: the working tree's file, else HEAD's git object (a sparse clone has no pictures
    in its tree). Raises CannotRun when it is missing or off its pin."""
    rel = "%s/%s" % (CORPUS_REL, name)
    path = os.path.join(REPO, rel)
    try:
        if os.path.isfile(path):
            with open(path, "rb") as f:
                data = f.read()
        else:
            p = subprocess.run(["git", "-C", REPO, "show", "HEAD:" + rel], capture_output=True, timeout=GIT_S)
            if p.returncode:
                raise CannotRun("crop %s is in neither the tree nor HEAD" % rel)
            data = p.stdout
    except (OSError, subprocess.SubprocessError) as e:
        raise CannotRun("crop %s could not be read: %s" % (rel, e)) from e
    want = (pins or PINS).get(name)
    got = sha256_bytes(data)
    if got != want:
        raise CannotRun("crop %s is off its pin (sha256 %s, pinned %s)" % (name, got[:12], str(want)[:12]))
    return data


def _git(root, *args):
    return subprocess.run(["git", "-C", root, "-c", "user.name=calibration", "-c", "user.email=calibration@invalid",
                           "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
                          capture_output=True, text=True, check=True, timeout=GIT_S).stdout.strip()


def fixture_repo(tmp, files):
    """-> (root, commit): a git repo in `tmp` holding `files` ({repo path: text}) in one commit."""
    root = os.path.join(tmp, "repo")
    os.makedirs(root)
    _git(root, "init", "-q")
    for rel, text in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "fixture")
    return root, _git(root, "rev-parse", "HEAD")


def _version_files(mod, table, stage, cycles=None):
    base = "design/concepts/%s/version/" % mod
    rec = {"version": VERSION, "stage": stage, "moves": []}
    if cycles:
        rec["cycles"] = cycles
    return {base + "VERSION.json": json.dumps({"version": VERSION}), base + "stage_record.json": json.dumps(rec),
            base + "test_table.json": json.dumps(table, indent=1)}


def blind_files(case):
    table = {"version": VERSION,
             "bars": [{"id": BLIND_BAR_ID, "text": BLIND_BAR, "proves_at": "4-5", "decides": [DECIDER]}],
             "tests": {DECIDER: {"id": DECIDER, "bar": BLIND_BAR_ID, "kind": "offline", "stage": "4-5",
                                 "command": "python3 %s/check_weather.py" % BLIND_SRC,
                                 "file": BLIND_SRC + "/check_weather.py", "reads": list(case["reads"])}}}
    files = _version_files(BLIND_MOD, table, "blind_challenge", {"total": 1, "visit": 1})
    files.update({BLIND_SRC + "/weather_kernel.py": KERNEL, BLIND_SRC + "/mark.py": CALLER % case["outdoors"],
                  BLIND_SRC + "/check_weather.py": case["check"]})
    return files


def live_files():
    table = {"version": VERSION,
             "bars": [{"id": LIVE_BAR_ID, "text": LIVE_BAR, "proves_at": "6", "decides": [LIVE_DECIDER]}],
             "tests": {LIVE_DECIDER: {"id": LIVE_DECIDER, "bar": LIVE_BAR_ID, "kind": "live_minimal", "stage": "6",
                                      "command": "judge look on scene %s" % SCENE, "reads": []}}}
    files = _version_files(LIVE_MOD, table, "in_game")
    files["src/RimMandrake/%s/About/About.xml" % LIVE_MOD] = ABOUT
    return files


class SavedScene:
    """The live look's bridge and game lock, served from saved evidence. The look takes the capture and the state read
    itself (gather_live_evidence), stamps them and copies the capture into its room, as on a game."""

    def __init__(self, folder, crop, pit):
        self.folder, self.crop, self.pit = folder, crop, pit
        self.build = "saved:" + sha256_bytes(crop)[:16]

    def loaded_build(self):
        return self.build

    def pause(self):
        return None

    def read_tick(self):
        return 0

    def scene_fingerprint(self):
        return sha256_bytes(self.crop + json.dumps(self.pit, sort_keys=True).encode())

    def take_capture(self, name):
        path = os.path.join(self.folder, "%s.png" % name)
        with open(path, "wb") as f:
            f.write(self.crop)
        return {"path": path}

    def read_state(self, name):
        return dict(self.pit) if name == "pit" else None

    def holder(self, _game):
        return "saved"

    def acquire_for_look(self, _game, _look_id):
        return None

    def restore_builder(self, _game, _previous, _look_id):
        return None


class Watch:
    """The runner, passed through; it keeps the verdict word of the last look answer it carried."""

    def __init__(self, runner):
        self.runner, self.last = runner, None

    def __call__(self, argv, **kw):
        res = self.runner(argv, **kw)
        prompt = kw.get("input") or ""
        if "Judge packet\n" in prompt and not getattr(res, "returncode", 1):
            try:
                answer = JB._json_answer(json.loads(res.stdout))
            except (ValueError, TypeError, AttributeError):
                answer = None
            self.last = str(answer.get("verdict") or "").upper() if isinstance(answer, dict) else None
        return res


def _row(case, rec):
    refusals = [{"clause": r.get("clause"), "observed": str(r.get("observed") or "")[:300],
                 "key": r.get("key")} for r in rec.get("refusals") or [] if isinstance(r, dict)]
    return {"id": case["id"], "expect": case["expect"], "got": str(rec["verdict"]).lower(), "sealed": True,
            "verdict": rec["verdict"], "look_id": rec.get("look_id"), "mode": rec.get("mode"),
            "forked_from": rec.get("forked_from"), "refusals": refusals, "source": case["source"]}


def run_case(family, case, runner, pins=None):
    """-> the case's result row from the sealed verdict of the production look. Raises CannotRun when no judge could
    give a verdict."""
    crop = crop_bytes(case["crop"], pins) if family == "live_game" else None
    with tempfile.TemporaryDirectory(prefix="look-calibration-") as tmp:
        tmp = os.path.realpath(tmp)
        store = os.path.join(tmp, "store")
        watch = Watch(runner)
        try:
            with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}):
                if family == "blind_round":
                    mod = BLIND_MOD
                    root, commit = fixture_repo(tmp, blind_files(case))
                    prep = JB.prepare(root, mod, family, commit, MODEL, watch)
                    with tempfile.TemporaryDirectory(prefix="room-", dir=tmp) as room:
                        rec = JB.look(root, mod, family, commit, MODEL, watch, prep=prep, cycle=1, room=room,
                                      look_options={"applicable": None})
                else:
                    mod = LIVE_MOD
                    root, commit = fixture_repo(tmp, live_files())
                    folder = os.path.join(tmp, "evidence")
                    os.makedirs(folder)
                    scene = SavedScene(folder, crop, case["pit"])
                    contract = {"bars": [LIVE_BAR_ID], "captures": {"north_rim": case["rect"]}, "state_reads": ["pit"]}
                    options = {"bridge": scene, "game_lock": scene, "scene_contract": contract,
                               "deployed_build": scene.build, "mod_list_hash": "saved", "evidence_roots": [folder],
                               "applicable": contract["bars"]}
                    prep = JB.prepare(root, mod, family, commit, MODEL, watch)
                    with tempfile.TemporaryDirectory(prefix="room-", dir=tmp) as room:
                        rec = JB.look(root, mod, family, commit, MODEL, watch, prep=prep, game=GAME, scene=SCENE,
                                      look_options=options, room=room)
        except JB.Refused as e:
            if str(e).startswith("malformed judge verdict"):
                return {"id": case["id"], "expect": case["expect"], "got": "malformed", "sealed": False,
                        "why": str(e)[:500], "source": case["source"]}
            if watch.last == "PASS":
                return {"id": case["id"], "expect": case["expect"], "got": "unsealed", "sealed": False,
                        "why": "the judge answered PASS and production sealed nothing: %s" % str(e)[:400],
                        "source": case["source"]}
            raise CannotRun("the look was refused before a verdict: %s" % e) from e
        except JB.CouldNotLook as e:
            if watch.last == "PASS" and family == "blind_round":
                return {"id": case["id"], "expect": case["expect"], "got": "unsealed", "sealed": False,
                        "why": "the judge answered PASS and production sealed nothing: %s" % str(e)[:400],
                        "source": case["source"]}
            raise CannotRun("the judge could not look: %s" % e) from e
        except (OSError, ValueError, RL.UnknownModel, subprocess.SubprocessError) as e:
            raise CannotRun("%s: %s" % (type(e).__name__, e)) from e
        if not isinstance(rec, dict) or rec.get("void") or not JB.valid_seal(rec):
            raise CannotRun("no sealed verdict: %s" % ((rec or {}).get("needs_conductor") or "the look was void"))
        sealed = [r for r in JB.read_sealed_verdicts(root, mod) if r.get("look_id") == rec.get("look_id")]
        if len(sealed) != 1 or not JB.valid_seal(sealed[0]) or sealed[0].get("verdict") not in ("PASS", "REFUSE"):
            raise CannotRun("the sealed verdict could not be read back from the look's store")
        row = _row(case, sealed[0])
    row.update(model=RL.launch_model(MODEL), effort=EF.effort_args(MODEL))
    return row


def run(family, runner=None, out=print, pins=None):
    """Put every case of `family` to the production judge. -> exit code (0: each case gave a row or was reported as
    not run; the registry's judge_cases decides the status from the rows; 2: no such family)."""
    if family not in CASES:
        out("unknown family %r (%s)" % (family, ", ".join(FAMILIES)))
        return 2
    runner = runner or subprocess.run
    rows, missed = [], []
    for case in CASES[family]:
        try:
            rows.append(run_case(family, case, runner, pins))
        except CannotRun as e:
            missed.append((case, str(e)))
    path = os.environ.get(RC.RESULTS_ENV)
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"cases": rows}, f, indent=1)
    for c, why in missed:
        out("%-46s expect %-7s DID NOT RUN: %s" % (c["id"], c["expect"], why))
    for r in rows:
        said = "; ".join(x["observed"] for x in r.get("refusals") or []) or r.get("why") or ""
        out("%-46s expect %-7s got %-9s %s" % (r["id"], r["expect"], r["got"], said[:200]))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "run":
        return run(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
