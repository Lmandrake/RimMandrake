#!/usr/bin/env python3
"""selftest_scene_lock_with_owner.py - a scene that carries the owner's words passes the pipe hold of its game.

The acceptance test of RIMMANDRAKE_LET_OWNER_SCENE_PASS_HOLD_REFUSED_HIS_GO, and the test of the promise
with-owner-passes-the-pipe-hold (design/specs/2026-11-23-scene-library/boundary.md). The real scene lock
(scene.Session._lock -> scene_world.RealWorld.lock_take -> game_lock.claim) runs against a throwaway control store
with `pipe off game:ArchBig` set and a throwaway driver lock. No game, no bridge.

  - with --with-owner '<his words>': the lock is granted and the lock record holds his words;
  - without --with-owner, or with blank words: refused OWNER_HOLD, and no lock is written;
  - a flight scene with his words passes the flyer gate (his act, him present); without them it stays refused;
  - his OWNER lock and an unreadable control store still refuse, words or not.
"""
import json
import os
import shutil
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="st_scene_lock_owner_")
for _k in ("RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "RM_HOST_GUARD_GEN", "RM_DRIVER_PID", "RM_ROLE_UNIT",
           "GABP_SERVER_PORT", "GABP_TOKEN", "RIMFLOW_BRIDGE_SEAT", "MATURATION_BRIDGE_IDLE", "RM_DESPITE_HOLD"):
    os.environ.pop(_k, None)
LOCK = os.path.join(TMP, "DRIVER_LOCK.json")
DB = os.path.join(TMP, "control.db")
os.makedirs(os.path.join(TMP, "instances", "b"))
os.makedirs(os.path.join(TMP, "items"))
os.environ.update(RIMFLOW_DRIVER_LOCK=LOCK, RM_INSTANCES_ROOT=os.path.join(TMP, "instances"), RM_CONTROL_DB=DB,
                  RIMFLOW_LEDGER=os.path.join(TMP, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(TMP, "items"),
                  RIMFLOW_OWNER_ACT_STAMP=os.path.join(TMP, "stamp.json"), RIMFLOW_PROBE="no-reading",
                  RIMFLOW_BRIDGE_LOCK=os.path.join(TMP, "bridge.lock"), RIMFLOW_SEAT="BENCH", RM_HOST="archmagi",
                  RM_UNDER_SELFTEST="1", TMPDIR=TMP)
HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.join(HERE, "..", "rimflow")
sys.path.insert(0, HERE)
sys.path.insert(1, RIMFLOW)
import scene          # noqa: E402
import scene_world    # noqa: E402
import control        # noqa: E402
import game_lock      # noqa: E402
FAILS = []
WORDS = "I am at the desk for the flyer sitting"


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:900])
    if not cond:
        FAILS.append(msg)


def lock_record():
    try:
        with open(LOCK, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def free():
    if os.path.exists(LOCK):
        os.remove(LOCK)


def session(script="scene_test_with_owner.py", with_owner=None):
    scene.LAUNCH["script"] = script
    W = scene_world.RealWorld()
    try:
        s = scene.Session(W, "ArchBig", "archmagi", "a", with_owner=with_owner)
    except TypeError:                     # the base: a Session that takes no owner words (the red run)
        s = scene.Session(W, "ArchBig", "archmagi", "a")
    return W, s


def take(script="scene_test_with_owner.py", with_owner=None):
    """-> (refusal word or None, phase 'did' lines, lock record while held). Releases what it took."""
    W, s = session(script, with_owner)
    p = {"did": []}
    try:
        s._lock(p)
    except scene.Refused as e:
        return e.name, p["did"], lock_record()
    except scene.Fault as e:
        return "FAULT " + str(e)[:200], p["did"], lock_record()
    rec = lock_record()
    W.lock_release("a")
    return None, p["did"], rec


def main():
    control.init(DB)
    control.switch("game:a", True, "his walk on ArchBig", p=DB)
    check(game_lock.query("a")["code"] == 3, "the fake store holds ArchBig under pipe off game:ArchBig")

    free()
    word, did, rec = take(with_owner=WORDS)
    check(word is None, "a scene with --with-owner '<words>' on a pipe-held ArchBig is granted the lock", word)
    check(rec is not None and WORDS in str(rec.get("purpose")),
          "the lock record holds his words", rec)
    check(any(WORDS in d for d in did), "the scene's phase report names his words", did)
    check(control.game_held("a", p=DB) is not None, "the pipe switch stays set after the scene's take")

    free()
    word, did, rec = take(with_owner=None)
    check(word is not None and "OWNER_HOLD" in word and rec is None,
          "the same call without --with-owner is refused OWNER_HOLD and writes no lock", (word, rec))
    free()
    word, did, rec = take(with_owner="   ")
    check(word is not None and "OWNER_HOLD" in word and rec is None,
          "blank owner words are refused OWNER_HOLD", (word, rec))

    free()
    word, did, rec = take(script="scene_flight_takeoff_and_flap.py", with_owner=WORDS)
    check(word is None, "a flight scene with his words passes the flyer gate", word)
    free()
    control.switch("game:a", False, "test: off", p=DB)
    word, did, rec = take(script="scene_flight_takeoff_and_flap.py", with_owner=None)
    check(word is not None and "OWNER_HOLD" in word and rec is None,
          "a flight scene without his words stays refused (flyer gate), with no pipe hold", (word, rec))
    control.switch("game:a", True, "his walk on ArchBig", p=DB)

    free()
    try:
        r = game_lock.claim("a", "scene.open x (y.py)", with_owner=WORDS, path=LOCK)
    except TypeError as e:                # the base: claim takes no owner words
        r = {"ok": False, "code": None, "line": str(e)}
    check(r["ok"] and r["code"] == 0, "game_lock.claim with_owner passes the pipe hold", r)
    rec = lock_record()
    check(rec is not None and WORDS in str(rec.get("purpose")), "game_lock.claim records his words in the purpose", rec)
    free()

    with open(LOCK, "w", encoding="utf-8") as f:
        json.dump({"seat": "OWNER", "purpose": "his walk", "identity": {"pid": os.getpid()},
                   "acquired": "2026-11-28T00:00:00Z", "heartbeat": "2026-11-28T00:00:00Z", "generation": 7}, f)
    before = lock_record()
    word, did, rec = take(with_owner=WORDS)
    check(word is not None and "OWNER_HOLD" in word and lock_record() == before,
          "his OWNER lock still refuses a scene with his words, and stays as it was", (word, lock_record()))
    free()

    # the --despite-hold WHY of walk_stage.py reaches its rebuild scene in RM_DESPITE_HOLD (Ignition 0.2.0 walk, 2026-12-11:
    # the rebuild's scene was refused OWNER_HOLD under the pipe hold that walk_stage itself had passed)
    os.environ["RM_DESPITE_HOLD"] = "the user's walk"
    try:
        free()
        word, did, rec = take(with_owner=None)
        check(word is None, "a scene with RM_DESPITE_HOLD on a pipe-held ArchBig is granted the lock", word)
        check(any("the user's walk" in d for d in did), "the scene's phase report names the hold reason", did)
        free()
        word, did, rec = take(script="scene_flight_takeoff_and_flap.py", with_owner=None)
        check(word is not None and "OWNER_HOLD" in word and rec is None,
              "a hold reason never passes the flyer gate (his act)", (word, rec))
        free()
        with open(LOCK, "w", encoding="utf-8") as f:
            json.dump({"seat": "OWNER", "purpose": "his walk", "identity": {"pid": os.getpid()},
                       "acquired": "2026-11-28T00:00:00Z", "heartbeat": "2026-11-28T00:00:00Z", "generation": 7}, f)
        before = lock_record()
        word, did, rec = take(with_owner=None)
        check(word is not None and "OWNER_HOLD" in word and lock_record() == before,
              "his OWNER lock still refuses a scene with a hold reason", (word, lock_record()))
        free()
        os.environ["RM_DESPITE_HOLD"] = "  "
        word, did, rec = take(with_owner=None)
        check(word is not None and "OWNER_HOLD" in word and rec is None, "a blank hold reason is refused OWNER_HOLD",
              (word, rec))
    finally:
        os.environ.pop("RM_DESPITE_HOLD", None)
        free()

    os.environ["RM_CONTROL_DB"] = TMP          # a folder: the store cannot be read
    word, did, rec = take(with_owner=WORDS)
    check(word is not None and ("COULD_NOT_LOOK" in word or "FAULT" in word) and rec is None,
          "an unreadable control store is COULD NOT LOOK, never a grant", (word, rec))
    os.environ["RM_CONTROL_DB"] = DB

    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        shutil.rmtree(TMP, True)
    sys.exit(rc)
