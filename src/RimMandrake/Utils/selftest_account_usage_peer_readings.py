#!/usr/bin/env python3
"""Selftest for account_usage's peer readings: a machine that polls no meters of its own (SteveDesktop) reads the
machine that does (Archmagi), named in the conf file's `readings_from`, and keeps that reading's own timestamps.
Danger guarded: a machine with no latest.json prints UNMEASURED for every account, so HanSolo's account check there
reads COULD NOT LOOK (RIMMANDRAKE_READ_STEVEDESKTOP_METERS_FOR_HANSOLO_ACCOUNT_CHOICE).
Cases: no peer configured -> nothing (UNMEASURED stays); peer answers -> MEASURED rows with the peer's age, cached;
peer down + cache -> the cached reading, still aged by its own time; peer down + no cache -> nothing;
peer sends garbage -> nothing, never a made-up row; a local latest.json wins over the peer. Fixture ssh only."""
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="st_acct_peer_"))
atexit.register(shutil.rmtree, ROOT, True)
os.environ["RM_ACCOUNTS_DIR"] = str(ROOT / "acc")
os.environ["RM_ACCOUNT_USAGE_DIR"] = str(ROOT / "data")
os.environ["RM_ACCOUNT_USAGE_CONF"] = str(ROOT / "conf.json")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_usage as au  # noqa: E402

FAILS = []
NOW = 1793043764.0


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {detail}"))
    if not cond:
        FAILS.append(name)


def peer_doc(at, used=76.0):
    rec = {"account": "system", "source": "MEASURED", "ts": au.iso(at), "measured_at": au.iso(at), "machine": "peer",
           "week_pct_used": used, "week_resets_at": au.iso(NOW + 3 * 86400), "session_pct_used": None,
           "session_resets_at": None, "other_weeks": {"Fable": {"pct_used": 90.0, "resets_at": au.iso(NOW + 3 * 86400)}}}
    return {"schema": 1, "updated": au.iso(at), "accounts": {"system": rec}}


CALLS = []
ANSWER = {"rc": 0, "out": ""}


def fake_ssh(target, script, timeout=120):
    CALLS.append((target, script))
    return ANSWER["rc"], ANSWER["out"]


au._ssh = fake_ssh
(ROOT / "acc").mkdir()

# 1. no conf: nothing, no ssh
check("no peer configured: no reading", au.read_latest() is None and not CALLS, CALLS)

# 2. peer configured and answering: MEASURED rows, aged by the peer's own time, Fable meter kept
(ROOT / "conf.json").write_text(json.dumps({"readings_from": ["me@peer"]}))
ANSWER.update(rc=0, out=json.dumps(peer_doc(NOW - 600)))
st = au.read_now(NOW)["accounts"]
d = st.get("system") or {}
check("peer answers: MEASURED row", d.get("source") == "MEASURED" and d.get("week_pct_left") == 24.0, d)
check("peer answers: age is the peer's (10 min), not zero", d.get("age_min") == 10.0 and d.get("stale") is False, d)
check("peer answers: Fable meter kept", (d.get("model_weeks") or {}).get("Fable", {}).get("pct_left") == 10.0, d)
check("peer answers: names where it was carried from", d.get("carried_from") == "me@peer", d)
check("peer asked once, for its latest.json", len(CALLS) == 1 and "latest.json" in CALLS[0][1], CALLS)

# 3. a second read inside the cache window does not ask again
au.read_now(NOW + 60)
check("cache: no second ssh inside five minutes", len(CALLS) == 1, CALLS)

# 4. peer down after the cache is old: re-polls peer; cached reading kept, honestly older (and stale when over 45 min)
ANSWER.update(rc=255, out="")
d = au.read_now(NOW + 3600)["accounts"].get("system") or {}
check("peer down: re-polled peer after cache expired", len(CALLS) == 2, CALLS)
check("peer down: cached reading kept, aged 70 min and STALE", d.get("age_min") == 70.0 and d.get("stale") is True, d)

# 5. peer sends garbage after cache expired: re-polls peer; the cache stays, nothing invented
ANSWER.update(rc=0, out="not json")
d = au.read_now(NOW + 3600)["accounts"].get("system") or {}
check("garbage: re-polled peer after cache expired", len(CALLS) == 3, CALLS)
check("garbage: keeps the last good reading", d.get("age_min") == 70.0, d)

# 5b. peer answers with a newer reading after cache expired: replaces the stale cache
ANSWER.update(rc=0, out=json.dumps(peer_doc(NOW + 3540, used=82.0)))
d = au.read_now(NOW + 3600)["accounts"].get("system") or {}
check("refresh: re-polled peer and replaced expired cache",
      len(CALLS) == 4 and d.get("week_pct_left") == 18.0 and d.get("age_min") == 1.0 and d.get("stale") is False,
      (len(CALLS), d))

# 6. peer down / garbage / empty and no cache: nothing
for p in (ROOT / "data").glob("*"):
    p.unlink()
ANSWER.update(rc=255, out="")
check("peer down, no cache: no reading (UNMEASURED stays)", au.read_latest() is None)
ANSWER.update(rc=0, out="not json")
check("peer sends garbage, no cache: no reading", au.read_latest() is None)
ANSWER.update(rc=0, out=json.dumps({"schema": 1, "accounts": {}}))
check("peer answers with no accounts: no reading", au.read_latest() is None)

# 7. a local latest.json wins and the peer is not asked
CALLS.clear()
ANSWER.update(rc=0, out=json.dumps(peer_doc(NOW)))
(ROOT / "data").mkdir(exist_ok=True)
(ROOT / "data" / "latest.json").write_text(json.dumps({"schema": 1, "updated": au.iso(NOW), "accounts": {
    "lukas": {"account": "lukas", "source": "MEASURED", "ts": au.iso(NOW), "measured_at": au.iso(NOW),
              "week_pct_used": 10.0, "week_resets_at": au.iso(NOW + 86400)}}}))
a = au.read_now(NOW)["accounts"]
check("local latest.json wins, no ssh", list(a) == ["lukas"] and not CALLS, (list(a), CALLS))

print("FAILED: " + ", ".join(FAILS) if FAILS else "ALL PASS")
sys.exit(1 if FAILS else 0)
