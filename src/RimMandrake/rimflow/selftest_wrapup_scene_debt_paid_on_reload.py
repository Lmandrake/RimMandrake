#!/usr/bin/env python3
"""selftest_wrapup_scene_debt_paid_on_reload.py — RIMMANDRAKE_PAY_SCENE_DEBT_WHEN_ITS_GAME_RELOADS.

A wrap-up debt of kind `scene` (a staged review map, undo: drop or reload) is paid by sweep once its game's driver lock
shows a later claim or a later game start than the debt.

  S1  a scene debt older than a later claim of its game (live DRIVER_LOCK.json) stops standing and is paid by sweep
  S2  a released later claim (DRIVER_LOCK.json absent, DRIVER_LOCK.json.gen kept) also pays the scene debt
  S3  a scene debt owed under claim generation N stays owed during claim N (even under clock skew) and is paid as soon
      as generation N+1 claims the game
  S4  a scene debt with no later claim (absent lock, earlier claim, claim within clock-skew margin, unreadable lock,
      or later claim only on another game) stays owed
  S5  a debt of another kind (`setting`, `other`) stays owed after a later claim of its game
  S6  filed scene debt rows in open/*.json (both new `debt_kind` and legacy `what="scene: ..."`) clear on a later
      claim while filed setting rows keep standing
  S7  a later game start than the debt (including RimWorld 1.7 Logs/Player-prev.log and Logs/Player.log Started:)
      clears the scene debt; a debt owed after that start stays owed
"""
import atexit
import glob
import json
import os
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="selftest_wrapup_scene_debt_")
atexit.register(shutil.rmtree, TMP, True)

LOCK_A = os.path.join(TMP, "lock_a", "DRIVER_LOCK.json")
INST_ROOT = os.path.join(TMP, "instances")
LOCK_B = os.path.join(INST_ROOT, "b", "DRIVER_LOCK.json")
os.makedirs(os.path.dirname(LOCK_A), exist_ok=True)
os.makedirs(os.path.dirname(LOCK_B), exist_ok=True)

os.environ["RM_WRAPUP_DIR"] = os.path.join(TMP, "state")
os.environ["RM_WRAPUP_PREV_LOG"] = ""
os.environ["RM_HOST"] = "archmagi"
os.environ["RM_GAME_INSTANCE"] = "a"
os.environ["RIMFLOW_DRIVER_LOCK"] = LOCK_A
os.environ["RM_INSTANCES_ROOT"] = INST_ROOT
os.environ["RIMFLOW_LEDGER"] = os.path.join(TMP, "ledger.jsonl")

import driver_lock  # noqa: E402
import wrapup  # noqa: E402

FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def reset():
    for pat in (wrapup._p("*", "*.json"), wrapup._p("debts", "filed", "*.json"),
                os.path.join(TMP, "lock_a", "*"), os.path.join(INST_ROOT, "b", "*")):
        for f in glob.glob(pat):
            if os.path.isdir(f):
                shutil.rmtree(f, ignore_errors=True)
            else:
                try:
                    os.remove(f)
                except OSError:
                    pass


def put_debt(kind, at, game="b", owner="pid:999999991", lock_gen=None):
    tok = "T%d-%s-%s" % (int(at), kind, game)
    body = {"token": tok, "kind": kind, "what": "staged %s on %s" % (kind, game),
            "undo": "drop or reload", "owner": owner, "at": wrapup._iso(at),
            "cwd": TMP, "game": game}
    if lock_gen is not None:
        body["lock_gen"] = lock_gen
    wrapup._write_json(wrapup._p("debts", tok + ".json"), body)
    return tok


def write_lock(path, acquired_epoch, gen=10):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = {"seat": "BENCH", "purpose": "later run",
            "identity": {"pid": os.getpid(), "start": 1.0, "boot_id": "b", "platform": "wsl", "host": "archmagi"},
            "acquired": wrapup._iso(acquired_epoch), "heartbeat": wrapup._iso(acquired_epoch),
            "generation": gen, "clone": TMP}
    wrapup._write_json(path, body)
    with open(path + ".gen", "w", encoding="utf-8") as fh:
        fh.write(str(gen))
    os.utime(path + ".gen", (acquired_epoch, acquired_epoch))


def standing_tokens(world, now):
    return sorted(r.get("token") for _, _, rs in wrapup.standing(world, now=now) for r in rs if r.get("token"))


now = time.time()
old = now - wrapup.DEBT_AGE_S - 3600        # 7 hours ago (aged past DEBT_AGE_S)
later = old + 2 * 3600                      # 2 hours after the debt (5 hours ago)

# S1: live later claim on the debt's own game pays the scene debt ----------------------------------------------------
reset()
ts1 = put_debt("scene", old, game="b")
check(standing_tokens(wrapup.World(), now) == [ts1], "S1 scene debt with no lock stands")
c0, left0 = wrapup.sweep(wrapup.World())
check(c0 == 0 and os.path.isfile(wrapup._p("debts", ts1 + ".json")), "S1 sweep leaves scene debt when no lock exists")
write_lock(LOCK_B, later, gen=10)
check(standing_tokens(wrapup.World(), now) == [], "S1 scene debt older than ArchSmall's later claim stops standing")
c1, left1 = wrapup.sweep(wrapup.World())
res1 = wrapup._read_json(wrapup._p("resolved", "debt-" + ts1 + ".json"))
check(c1 == 1 and left1 == 0 and not os.path.exists(wrapup._p("debts", ts1 + ".json"))
      and isinstance(res1, dict) and "claim" in (res1.get("resolved") or {}).get("why", ""),
      "S1 sweep pays the scene debt into resolved/ (cleared=%d left=%d)" % (c1, left1))

# S2: released later claim (DRIVER_LOCK.json removed, .gen retained) still pays the scene debt -----------------------
reset()
ts2 = put_debt("scene", old, game="b")
with open(LOCK_B + ".gen", "w", encoding="utf-8") as fh:
    fh.write("11")
os.utime(LOCK_B + ".gen", (later, later))
check(standing_tokens(wrapup.World(), now) == [], "S2 released later claim (.gen mtime) stops scene debt standing")
c2, left2 = wrapup.sweep(wrapup.World())
check(c2 == 1 and left2 == 0 and not os.path.exists(wrapup._p("debts", ts2 + ".json")),
      "S2 sweep pays scene debt after later claim was released")

# S3: owe() records lock_gen; same claim stays owed under clock skew; generation N+1 pays immediately ----------------
reset()
id1 = {"pid": 10001, "start": 10.0, "boot_id": "boot1", "platform": "wsl", "host": "archmagi"}
id2 = {"pid": 10002, "start": 20.0, "boot_id": "boot1", "platform": "wsl", "host": "archmagi"}
r1 = driver_lock.acquire(LOCK_B, "BENCH", "stage review", id1)
check(r1.get("ok") and r1.get("generation") == 1, "S3 fixture acquired ArchSmall gen 1")
ts3 = wrapup.owe("scene", "stage_review map 7", "drop or reload", owner="pid:10001", game="b")
d3 = wrapup._read_json(wrapup._p("debts", ts3 + ".json"))
check(isinstance(d3, dict) and d3.get("lock_gen") == 1, "S3 owe() records lock_gen=1 on scene debt (%r)" % d3)
driver_lock.release(LOCK_B, "BENCH", id1)
# Push .gen mtime 20 min ahead while gen is still 1 (simulated clock skew on the same claim)
os.utime(LOCK_B + ".gen", (now + 1200, now + 1200))
c3a, _ = wrapup.sweep(wrapup.World())
check(c3a == 0 and os.path.isfile(wrapup._p("debts", ts3 + ".json")),
      "S3 same claim (gen 1 == lock_gen 1) stays owed even under clock skew")
r2 = driver_lock.acquire(LOCK_B, "BENCH", "next run reloads ArchSmall", id2)
check(r2.get("ok") and r2.get("generation") == 2, "S3 fixture acquired ArchSmall gen 2")
c3b, _ = wrapup.sweep(wrapup.World())
check(c3b == 1 and not os.path.exists(wrapup._p("debts", ts3 + ".json")),
      "S3 later claim (gen 2 > lock_gen 1) pays scene debt immediately")

# S4: scene debt with no later claim stays owed (earlier claim, inside skew margin, corrupt lock, other game) --------
reset()
ts4 = put_debt("scene", old, game="b")
write_lock(LOCK_B, old - 600, gen=5)
check(standing_tokens(wrapup.World(), now) == [ts4] and wrapup.sweep(wrapup.World())[0] == 0,
      "S4 claim earlier than the scene debt leaves it owed")
write_lock(LOCK_B, old + 60, gen=6)
check(standing_tokens(wrapup.World(), now) == [ts4] and wrapup.sweep(wrapup.World())[0] == 0,
      "S4 claim within VOID_MARGIN_S of a legacy scene debt leaves it owed")
with open(LOCK_B, "w", encoding="utf-8") as fh:
    fh.write("{corrupt")
os.utime(LOCK_B, (old - 600, old - 600))
os.utime(LOCK_B + ".gen", (later, later))
check(standing_tokens(wrapup.World(), now) == [ts4] and wrapup.sweep(wrapup.World())[0] == 0,
      "S4 unreadable driver lock leaves scene debt owed (never clears on ignorance)")
os.remove(LOCK_B)
os.remove(LOCK_B + ".gen")
write_lock(LOCK_A, later, gen=99)
check(standing_tokens(wrapup.World(), now) == [ts4] and wrapup.sweep(wrapup.World())[0] == 0,
      "S4 later claim on ArchBig does NOT pay a scene debt on ArchSmall")

# S5: debts of another kind (setting, other) stay owed after a later claim of their game -----------------------------
reset()
t_set = put_debt("setting", old, game="b")
t_oth = put_debt("other", old + 1, game="b")
t_scn = put_debt("scene", old + 2, game="b")
write_lock(LOCK_B, later, gen=20)
check(standing_tokens(wrapup.World(), now) == sorted([t_set, t_oth]),
      "S5 later claim clears only scene debt; setting and other debts still stand")
c5, left5 = wrapup.sweep(wrapup.World())
check(c5 == 1 and not os.path.exists(wrapup._p("debts", t_scn + ".json"))
      and os.path.isfile(wrapup._p("debts", t_set + ".json"))
      and os.path.isfile(wrapup._p("debts", t_oth + ".json")),
      "S5 sweep pays only the scene debt; setting and other debts stay on the register (cleared=%d)" % c5)

# S6: filed scene debts in open/*.json (new debt_kind and legacy what='scene: ...') ----------------------------------
reset()
os.environ["RM_ROLE_UNIT"] = "s6"
try:
    t6_scn = wrapup.owe("scene", "staged review map", "drop or reload", game="b")
    t6_set = wrapup.owe("setting", "forced debug flag", "restore flag", game="b")
    # Backdate both debts before filing so a later lock timestamp is past VOID_MARGIN_S
    for tok in (t6_scn, t6_set):
        wrapup.amend(tok, {"at": wrapup._iso(old)})
    ctx6 = wrapup.unit_ctx("s6", "BENCH", None)
    wrapup.run(wrapup.World(), ctx6)
finally:
    os.environ.pop("RM_ROLE_UNIT", None)

# Also write a scene-only legacy open record (no debt_kind field, only what='scene: ...')
legacy_rec = {"at": wrapup._iso(old), "kind": "unit", "key": "s6-legacy", "seat": "BENCH", "owner": "unit:s6-legacy",
              "clones": [], "filed": 1,
              "rows": [{"kind": "debt", "what": "scene: stage_review map 0", "act": "filed",
                        "why": "still owed", "token": "legacy-scn", "at": wrapup._iso(old), "game": "b"}]}
wrapup._write_json(wrapup._p("open", "unit-s6-legacy.json"), legacy_rec)
check(sorted(r.get("token") for _, _, rs in wrapup.standing(wrapup.World(), now=now) for r in rs if r.get("token"))
      == sorted([t6_scn, t6_set, "legacy-scn"]),
      "S6 with no later claim all three filed debt rows stand")
write_lock(LOCK_B, later, gen=30)
check([r.get("token") for _, _, rs in wrapup.standing(wrapup.World(), now=now) for r in rs if r.get("token")]
      == [t6_set],
      "S6 later claim stops both new and legacy filed scene rows standing, keeps filed setting row standing")
c6, left6 = wrapup.sweep(wrapup.World())
check(not os.path.exists(wrapup._p("open", "unit-s6-legacy.json"))
      and os.path.isfile(wrapup._p("open", "unit-s6.json")) and c6 == 1 and left6 == 1,
      "S6 sweep resolves the scene-only open file and keeps the one with a standing setting row (%d, %d)" % (c6, left6))

# S7: later game start via RimWorld 1.7 Logs/Player.log Started: and Logs.a/Player-prev.log --------------------------
reset()
ts7_old = put_debt("scene", old, game="b")
ts7_new = put_debt("scene", later + 60, game="b")
logs_b = os.path.join(INST_ROOT, "b", "Logs")
os.makedirs(logs_b, exist_ok=True)
# Format `later` as -08:00 local time just like Waylith writes
local_str = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(later - 8 * 3600)) + ".123 -08:00"
with open(os.path.join(logs_b, "Player.log"), "w", encoding="utf-8") as fh:
    fh.write("=== Waylith log ===\nStarted:   %s\nVersion:   1.7.5028.893\n" % local_str)
check(standing_tokens(wrapup.World(), later + 60 + wrapup.DEBT_AGE_S + 60) == [ts7_new],
      "S7 Waylith 1.7 Logs/Player.log Started: voids older ArchSmall scene debt and keeps newer one")
c7, _ = wrapup.sweep(wrapup.World())
check(c7 == 1 and not os.path.exists(wrapup._p("debts", ts7_old + ".json"))
      and os.path.isfile(wrapup._p("debts", ts7_new + ".json")),
      "S7 sweep pays the pre-start scene debt and keeps the post-start scene debt")

# ArchSmall can also prove a restart from the previous log alone.
reset()
ts7_prev = put_debt("scene", old, game="b")
os.makedirs(logs_b, exist_ok=True)
prev_b = os.path.join(logs_b, "Player-prev.log")
with open(prev_b, "w", encoding="utf-8"):
    pass
os.utime(prev_b, (later, later))
check(standing_tokens(wrapup.World(), now) == [],
      "S7 ArchSmall Logs/Player-prev.log alone stops the older scene debt standing")
c7_prev, _ = wrapup.sweep(wrapup.World())
check(c7_prev == 1 and not os.path.exists(wrapup._p("debts", ts7_prev + ".json")),
      "S7 sweep pays the older ArchSmall scene debt using Logs/Player-prev.log alone")

# Also check ArchBig Logs.a/Player-prev.log (1.7 log_route) is read without reading Logs/ junction
a_base = os.path.join(TMP, "locallow_a")
os.makedirs(os.path.join(a_base, "Logs.a"), exist_ok=True)
os.makedirs(os.path.join(a_base, "Logs"), exist_ok=True)
prev_a = os.path.join(a_base, "Logs.a", "Player-prev.log")
open(prev_a, "w").close()
os.utime(prev_a, (later, later))
fake_junc = os.path.join(a_base, "Logs", "Player-prev.log")
open(fake_junc, "w").close()
os.utime(fake_junc, (later + 7200, later + 7200))
with patch.dict(os.environ, RM_GAME_A_LOGDIR=a_base):
    os.environ.pop("RM_WRAPUP_PREV_LOG", None)
    got_a = wrapup.World().game_relaunched("a")
    check(got_a is not None and abs(got_a - later) < 1.0,
          "S7 ArchBig reads Logs.a/Player-prev.log (never the Logs junction): got=%r want=%r" % (got_a, later))

print("selftest_wrapup_scene_debt_paid_on_reload: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
