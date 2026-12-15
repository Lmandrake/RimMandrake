"""validation_aerial.py -- Gimme Some Slack L5 (aerial power lines) functional script, beside validation.py.

Design: design/RimMandrake/messy_conduit_phase2_design_2026-10-02.md section 2 (walk rows M13-M16, M19).
Offline half: the Verse-free AerialMath.cs is checked by the C# SelfTest (AerialSelfTest.cs, run by
validation.py's O3 row). State is read through RimMandrake.GimmeSomeSlack.Aerial.AerialProbe (written/read with
jawa/mod_settings_field, answered by RM_MapComponent_Aerial on its next frame), never from screenshots.

    python.exe validation_aerial.py --live                      # on the current map (after validation.py --live)
    python.exe validation_aerial.py --flips                     # only M20a-e: the fallen-wire / gravship setting flips
    python.exe validation_aerial.py --wire-clicks severed|lone  # station 48 click regressions, on a disposable small-list map
    python.exe validation_aerial.py --flips --kinetic-damage RM_Repulse_Palm  # actual KineticArms M22 proof
    python.exe validation_aerial.py --save-load NAME            # M16: links + span states survive save/load
    python.exe validation_aerial.py --removal-check NAME        # M9b: a save WITH anchors on a tier WITHOUT the mod
    python.exe validation_aerial.py --merge OUT base.json [more.json ...]   # one 'live' result for modcheck record
    python.exe validation_aerial.py --theft catch|day|stop --out R.json   # POWER_THEFT A2/A3 (phases share R.json)

Batch order (one session): validation.py --live --fresh-map, validation.py --save-load A (a cords-only save, so M9
stays the clean check), THEN this --live and --save-load B, then the tier swap and both removal checks.

LEARNED (each line is a check below):
  * The despawn gap (design 2.2) is REAL, not only reasoned: row M14_gap_control removes the middle mast with the
    re-seed switched off (test-only AerialProbe "skipreseed:true") and the far mast must read NO net; with the fix
    on (M14a) it must read a net. If the control ever reads a net, the theory went false and the fix is dead code.
  * A clamp built as a TRANSMITTER would merge the grids by adjacency (every vanilla generator is a transmitter);
    the clamp is a plain CompPowerTrader connector, guarded onto our faction's nets (M19 net ids must differ).
  * Station 48, severed poles (2026-12-01): the old Unlink wire did clear A-B through a menu option. A map
    click was the missing entry point. Link wire refused the cut partner as AlreadyLinked. The owner's
    confusing image read A-B Cut, B-C Cut and A-C Up. On the fix, Unlink wire clicked on B cleared just A-B.
    Link wire clicked on B restored A-B and cleared B-C through the rejoin rule. The reverse read restored
    B-C and cleared A-B. Unlink all on B left A-C up. Reads:
    /mnt/d/ClaudeWork/rimmandrake/testpilot_gss_47_48/PROGRESS.md and st48_fix_{a,b,c,d}.txt beside it.
    O3 covers AerialSelfTest.SeveredPoleClicks. The scripted `--wire-clicks severed` scene is UNRUN.
  * Station 48, lone pole (2026-12-01): the dead partner leaves no link record. PostDeSpawn leaves a fallen
    cord with cutPartner -1 toward its cell. The old gizmos counted links, Unlink all walked links, and a new
    link cleared only cords toward its target cell. A pending auto-link on the paused-built replacement caused
    the link seen after reload. Auto-link left both cords. The fixer clicked a dead partner's cell and the
    pole itself with the new span up, then checked Unlink all and Link wire on a true lone pole. The faint
    line at the bases survived cleanup. Its identity as a vanilla power line was a guess.
    Reads: /mnt/d/ClaudeWork/rimmandrake/testpilot_gss_48_lone/PROGRESS.md and fix_{a,b,c,d}_census.txt beside it.
    O3 covers AerialSelfTest.LonePoleBrokenWires. The scripted `--wire-clicks lone` scene is UNRUN.
"""
import collections
import json
import math
import os
import re
import shutil
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validation as V  # noqa: E402

APROBE = "RimMandrake.GimmeSomeSlack.Aerial.AerialProbe"
AX0, AZ0 = 90, 180
SITE = (AX0 - 2, AZ0 - 10, 46, 32)
BAT = (AX0 + 1, AZ0 + 5)                     # Battery 1x2 rot N: cells z..z+1; M1 is cardinally adjacent
M1, M2, M3 = (AX0 + 2, AZ0 + 5), (AX0 + 14, AZ0 + 5), (AX0 + 26, AZ0 + 5)      # 12-cell spans, range 20
LAMP = (AX0 + 27, AZ0 + 7)                   # hooks up to M3 (nearest transmitter)
ROOM = (AX0 + 6, AZ0 + 2, AX0 + 10, AZ0 + 8)  # walled + roofed room under the M1-M2 span
# LayFallen can route around a shed. A complete wall across the fixture keeps M14b's blocked control decisive.
M14_BARRIER = [(ROOM[0], z) for z in range(SITE[1], SITE[1] + SITE[3])]
HMAST = (AX0 + 20, AZ0 + 15)                 # a HOSTILE mast: never a link target
HBAT = (AX0 + 30, AZ0 + 12)                  # victim grid: hostile battery + 2 conduit
HCOND = [(AX0 + 31, AZ0 + 12), (AX0 + 32, AZ0 + 12)]
CLAMP = (AX0 + 33, AZ0 + 12)
OCOND = [(AX0 + 35, AZ0 + 12), (AX0 + 36, AZ0 + 12)]                          # our cable, not adjacent to theirs
OLAMP = (AX0 + 38, AZ0 + 13)                 # our only consumer on the tapped side; no source of our own
BLAST = (AX0 + 20, AZ0 + 4)                  # under the M2-M3 span, 6 cells from both masts
DSITE = (AX0 - 2, AZ0 - 30, 20, 16)          # M15d: a separate diagonal span south of the main site
D1, D2 = (AX0 + 2, AZ0 - 25), (AX0 + 12, AZ0 - 18)                             # 10 x 7: a true diagonal, range 20
DBLAST = (AX0 + 7, AZ0 - 22)                 # a cell the line crosses OFF its centre (line z at x=97.5 is 159.0)
MSITE = (AX0 + 20, AZ0 - 30, 16, 10)         # M19m: hostile conduit run with ONE of ours on its end (one mixed net)
MHCOND = [(AX0 + 23, AZ0 - 25), (AX0 + 24, AZ0 - 25), (AX0 + 25, AZ0 - 25)]
MOCOND = (AX0 + 26, AZ0 - 25)                # ours, adjacent -> same net as the hostile run
MCLAMP = (AX0 + 22, AZ0 - 25)                # nearest transmitter is FOREIGN (1 cell); ours is 4 cells away
SHOTS = os.path.join(V.REPO, "Transient", "messy_conduit_live_20261002")
# M20 (GSS_SWITCHES_PROVE_TWENTY_UNFLIPPED): the fallen-wire / gravship setting flips, on their own small site south of DSITE
FSITE = (AX0 - 2, AZ0 - 48, 30, 14)
FBAT = (AX0 + 1, AZ0 - 45)                   # Battery 1x2 rot N, cardinally adjacent to F1: the cut half stays LIVE
F1, F2 = (AX0 + 2, AZ0 - 45), (AX0 + 14, AZ0 - 45)
FBLAST = (AX0 + 8, AZ0 - 45)


def _ap_serial(reply, raw=None):
    """AerialProbe.serial from a single-field reply shape {success, value}: a non-negative integer, else ValueError."""
    value = reply.get("value")
    if reply.get("success") is not True or not (type(value) is int or
            isinstance(value, str) and re.fullmatch(r"[0-9]+", value)) or int(value) < 0:
        raise ValueError("unreadable aerial probe serial: %r" % (raw if raw is not None else reply))
    return int(value)


def _ap_reply(cmd, res, serial):
    """The parsed probe reply for `cmd`, stamped with its serial; a failure dict when it is not a dict for this command."""
    try:
        parsed = json.loads(res)
        if not isinstance(parsed, dict):
            raise ValueError("probe result is not an object")
        matches = parsed.get("cmd") == cmd
        # AerialProbe.Net's established reply carries the verb and independent requested coordinates.
        if cmd.startswith("net:"):
            matches = parsed.get("cmd") in ("net", cmd) and all(type(parsed.get(k)) is int for k in ("x", "z")) and \
                cmd == "net:%d,%d" % (parsed["x"], parsed["z"])
        if not matches:
            raise ValueError("mismatched probe command or coordinates")
        parsed["_probeSerial"] = serial
        return parsed
    except Exception:  # noqa: BLE001
        return {"success": False, "raw": res}


class A(V.Bridge):
    def ap(self, cmd, wait_s=20.0, poll_s=0.05):
        """Post `cmd` to AerialProbe and return the reply of the frame that serviced it. Two calls through
        jawa/mod_settings_fields (serial read + request posted in one main-thread pass, then serial + result read
        together); the old single-field calls when the companion lacks the tool (remembered, as probe_of does).
        Raises ValueError on an unreadable serial, before anything is posted."""
        if self.__dict__.get("_fields_batch_ok") is not False:
            got = self._ap_batched(cmd, wait_s, poll_s)
            if got is not None:
                return got

        def serial():
            return _ap_serial(self.call("jawa/mod_settings_field", typeName=APROBE, action="get", field="serial"))

        before = serial()
        s = self.call("jawa/mod_settings_field", typeName=APROBE, action="set", field="request", value=cmd)
        if not s.get("success"):
            return {"success": False, "error": "aerial probe set failed", "raw": s}
        t0 = time.time()
        while time.time() - t0 < wait_s:
            now = serial()
            if now > before:
                reply = self.call("jawa/mod_settings_field", typeName=APROBE, action="get", field="result")
                res = reply.get("value")
                try:
                    stable = reply.get("success") is True and serial() == now
                except ValueError:
                    stable = False
                if not stable:
                    return {"success": False, "raw": res}
                return _ap_reply(cmd, res, now)
            time.sleep(poll_s)
        return {"success": False, "error": "aerial probe timed out (no frame serviced it)"}

    def _ap_batched(self, cmd, wait_s, poll_s):
        """ap over jawa/mod_settings_fields; None when the companion has no such tool (the caller falls back)."""
        try:
            s = self.call(V.VC.FIELDS_BATCH, typeName=APROBE, fields="serial", setField="request", setValue=cmd)
        except Exception:  # noqa: BLE001 - a transport that raises on an unknown tool: the single-field probe still works
            if self.__dict__.get("_fields_batch_ok"):
                raise           # the tool exists here: this request may have been posted, so never post it twice
            s = {}
        if not isinstance(s.get("values"), dict):
            self.__dict__["_fields_batch_ok"] = False
            return None
        self.__dict__["_fields_batch_ok"] = True
        # an unreadable serial stops the set inside the tool, so nothing was posted
        before = _ap_serial({"success": "serial" in s["values"], "value": s["values"].get("serial")}, s)
        if not s.get("success") or not s.get("set"):
            return {"success": False, "error": "aerial probe set failed", "raw": s}
        t0 = time.time()
        while time.time() - t0 < wait_s:
            r = self.call(V.VC.FIELDS_BATCH, typeName=APROBE, fields="serial,result")
            vals = r.get("values") if isinstance(r.get("values"), dict) else {}
            now = _ap_serial({"success": r.get("success") is True and "serial" in vals, "value": vals.get("serial")}, r)
            if now > before:
                # serial and result come from one main-thread pass: the result is this frame's, never a later one's
                return _ap_reply(cmd, vals.get("result"), now)
            time.sleep(poll_s)
        return {"success": False, "error": "aerial probe timed out (no frame serviced it)"}

    def shot(self, name, rect):
        self.call("jawa/clear_ui", all=True)
        self.call("rimworld/frame_cell_rect", x=rect[0], z=rect[1], width=rect[2], height=rect[3], paddingCells=1)
        time.sleep(2.0)
        r = self.call("jawa/take_screenshot", fileName=name + "_" + uuid.uuid4().hex)
        src = r.get("filePath")
        if r.get("success") is not True or not src or not matrix_support().wait_png(src):
            return "copy failed: screenshot incomplete (%s)" % src
        try:
            os.makedirs(SHOTS, exist_ok=True)
            dst = os.path.join(SHOTS, name + ".png")
            shutil.copyfile(src, dst)
            return dst
        except Exception as ex:  # noqa: BLE001
            return "copy failed: %s (%s)" % (ex, src)


def anchors_by_pos(c):
    return {(a["x"], a["z"]): a for a in c.get("anchors") or []}


def live_fallen_wires(c):
    """Every anchor in an AerialProbe census holding a fallen cord that may be live (fallenLive true, or null = not polled
    yet). The census has NO top-level "links"/"fallen" keys: they are per anchor under "anchors" (total "fallenCords").
    GSS_FALLEN_WIRE_FIX_SHOCK_HOTSPOT: a probe reading c.get("fallen") saw 0 beside a live cut half that downed 3 colonists."""
    out = []
    for a in (c or {}).get("anchors") or []:
        fl = a.get("fallen") or []
        if fl and a.get("fallenLive") is not False:
            out.append({"id": a.get("id"), "def": a.get("def"), "at": [a.get("x"), a.get("z")], "fallenLive": a.get("fallenLive"),
                        "cords": len(fl), "tips": [f.get("tip") for f in fl], "cutPartners": [f.get("cutPartner") for f in fl]})
    return out


def restring_plan(c):
    """Each Cut span in a census once, as (lower id, higher id), both anchors on the map: what `restring:a,b` re-joins."""
    ids = {a.get("id") for a in (c or {}).get("anchors") or []}
    pairs = set()
    for a in (c or {}).get("anchors") or []:
        for l in a.get("links") or []:
            o = l.get("other", -1)
            if l.get("state") == "Cut" and o in ids and o != a.get("id"):
                pairs.add((min(a["id"], o), max(a["id"], o)))
    return sorted(pairs)


def clear_live_fallen(B):
    """Re-string every Cut span an earlier block left (proof_all's save_load cuts M2-M3 before its save and keeps it), so a
    scene played on the same map is not downed by a wire it never built. A live cord with no partner left cannot be
    re-strung: it is reported in "after", never hidden."""
    c0 = B.ap("census")
    before, plan = live_fallen_wires(c0), restring_plan(c0)
    done = [list(p) for p in plan if B.ap("restring:%d,%d" % p).get("done")]
    if plan:
        B.ap("poll")
    return {"before": before, "restrung": done, "after": live_fallen_wires(B.ap("census")) if plan else before}


def net_at(B, cell):
    return B.ap("net:%d,%d" % cell)


def observed_power(reply, def_name):
    if reply.get("success") is not True or not isinstance(reply.get("things"), list):
        return None
    values = [t.get("powerOn") for t in reply["things"] if t.get("def") == def_name]
    return values[0] if len(values) == 1 and isinstance(values[0], bool) else None


def taps_off_control(before, after, lamp):
    power = observed_power(lamp, "StandingLamp")
    values = [r.get("storedWd") for r in (before, after)]
    measured = all(r.get("success") is True for r in (before, after)) and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)
    drop = values[0] - values[1] if measured else None
    status = "UNMEASURED" if not measured or power is None else "PASS" if power is False and drop < 0.5 else "FAIL"
    return status, {"ourLampDark": None if power is None else not power, "victimDrop600": drop,
                    "note": "battery self-discharge only (5 W ~ 0.05 Wd/600 ticks)"}


def park_restring_colonists(B, home):
    """Return the suite's workers and hold them through subsequent falling-wire rows."""
    replies = []
    for pawn in home:
        pid, pos = pawn["id"], pawn["pos"]
        for cmd in ("pawn:%d=draft" % pid, "pawn:%d=tp:%d,%d" % (pid, pos[0], pos[1])):
            try:
                replies.append(B.probe(cmd))
            except Exception as ex:
                replies.append({"success": False, "cmd": cmd, "error": str(ex)})
    try:
        current = B.probe("colonists")
        replies.append(current)
        by_id = {p["id"]: p for p in current["pawns"]}
        safe = all(isinstance(r, dict) and r.get("success") is True for r in replies) and all(
            by_id.get(p["id"], {}).get("pos") == p["pos"] and
            by_id.get(p["id"], {}).get("drafted") is True for p in home)
    except Exception as ex:
        replies.append({"success": False, "error": str(ex)})
        safe = False
    if not safe:
        raise RuntimeError("colonist return/draft readback failed: %r" % replies)
    return replies


def restring_style_job(B, rows, left, right):
    """M15f's production path. Probe failures retain their payload and never pass."""
    evidence = {"schema": 1, "jobDef": "RM_RestringSpan", "readings": [], "cleanup": []}
    status, cls = "UNMEASURED", "HARNESS"
    home, default_key = [], None

    def require(ok, reason):
        if not ok:
            raise ValueError(reason)

    def read(cmd, pawn=False):
        reply = B.probe(cmd) if pawn else B.ap(cmd)
        evidence["readings"].append({"cmd": cmd, "reply": reply})
        require(isinstance(reply, dict) and reply.get("success") is True and reply.get("cmd") == cmd,
                "failed or mismatched reading " + cmd)
        return reply

    def integer(value):
        return type(value) is int and value >= 0

    def state(cmd):
        value = read(cmd)
        require(all(integer(value.get(k)) for k in ("cut", "jobsDone", "spansRestrung")) and
                type(value.get("designated")) is bool, "malformed job state")
        return value

    def span(expected):
        census = read("census")
        anchors = census.get("anchors")
        require(isinstance(anchors, list) and all(isinstance(a, dict) for a in anchors), "malformed census")
        pair = []
        for pid, pos, other in ((left, M2, right), (right, M3, left)):
            matches = [a for a in anchors if a.get("id") == pid and (a.get("x"), a.get("z")) == pos]
            require(len(matches) == 1, "missing or duplicate span anchor")
            a = matches[0]
            require(all(type(a.get(k)) is int for k in ("id", "x", "z")), "malformed anchor identity")
            links = a.get("links")
            require(isinstance(links, list) and all(isinstance(l, dict) and integer(l.get("other")) for l in links), "malformed links")
            require([l.get("state") for l in links if l.get("other") == other] == [expected],
                    "span is not reciprocally " + expected)
            require(integer(a.get("net")), "missing registered net")
            pair.append(a["net"])
        require((pair[0] == pair[1]) == (expected == "Up"), "registered nets do not match span state")
        return pair

    def styles():
        reading = read("cstyles")
        members = reading.get("members")
        require(isinstance(members, list) and all(isinstance(m, dict) for m in members), "malformed style members")
        looks, runs = [], []
        for pid, pos in ((left, M2), (right, M3)):
            matches = [m for m in members if m.get("id") == pid and (m.get("x"), m.get("z")) == pos]
            require(len(matches) == 1, "missing or duplicate style member")
            require(all(type(matches[0].get(k)) is int for k in ("id", "x", "z")), "malformed style identity")
            look = matches[0].get("look")
            require(isinstance(look, str) and bool(look.strip()), "missing nonempty style")
            raw, colour, run = matches[0].get("rawStyle"), matches[0].get("colour"), matches[0].get("run")
            require(isinstance(raw, str) and bool(raw.strip()) and "colour" in matches[0] and
                    (colour is None or isinstance(colour, str)) and integer(run), "missing full style or run")
            looks.append([look, colour, raw])
            runs.append(run)
        return reading, looks, runs

    try:
        require(integer(left) and integer(right) and left != right, "missing distinct anchors")
        colonists = read("colonists", pawn=True).get("pawns")
        require(isinstance(colonists, list) and bool(colonists), "no colonist")
        require(all(isinstance(p, dict) and integer(p.get("id")) and
                    isinstance(p.get("pos"), list) and len(p["pos"]) == 2 and
                    all(type(v) is int for v in p["pos"]) and type(p.get("drafted")) is bool and
                    type(p.get("downed")) is bool for p in colonists), "malformed colonists")
        require(len({p["id"] for p in colonists}) == len(colonists), "duplicate colonists")
        home = colonists
        require(any(p["downed"] is False for p in home), "no upright colonist")
        evidence["parkBeforeCut"] = park_restring_colonists(B, home)
        baseline = read("cstyles")
        default_key = baseline.get("defaultKey")
        require(isinstance(default_key, str) and bool(default_key.strip()), "missing suite default style")
        require(read("cut:%d,%d" % (left, right)).get("done") is True, "span cut failed")
        B.ticks(2)
        read("cprocess")
        evidence["splitNets"] = span("Cut")
        read("crestyle:%d,%d:Modern_Orange" % M2)
        read("crestyle:%d,%d:Industrial" % M3)
        _, before, split_runs = styles()
        evidence["before"] = before
        evidence["splitRuns"] = split_runs
        require(split_runs[0] != split_runs[1], "style runs never disconnected")
        require(before[0] != before[1], "styles already equal before job")
        order = state("restringorder:%d" % left)
        require(order["designated"] is True and order["cut"] == 1, "order did not leave the only joining span cut")
        # Everyone stays held until setup is measured. The probe chooses the nearest eligible worker.
        for p in home:
            if not p["downed"]:
                read("pawn:%d=undraft" % p["id"], pawn=True)
        evidence["order"] = order
        job = state("restringjob:%d" % left)
        evidence["job"] = job
        require(isinstance(job.get("by"), str) and bool(job["by"].strip()), "job has no colonist")
        require(job["cut"] == 1 and job["jobsDone"] == order["jobsDone"] and
                job["spansRestrung"] == order["spansRestrung"], "job bypassed work")
        worker = B.call("jawa/pawn_get", pawn=job["by"])
        evidence["worker"] = worker
        require(isinstance(worker, dict) and worker.get("success") is True and
                isinstance(worker.get("pawns"), list) and len(worker["pawns"]) == 1, "missing job worker identity")
        identity = worker["pawns"][0]
        require(isinstance(identity, dict) and identity.get("thingId") == job["by"] and
                integer(identity.get("thingIdNumber")), "mismatched worker identity")
        active = read("colonists", pawn=True).get("pawns")
        require(isinstance(active, list) and any(isinstance(p, dict) and
                integer(p.get("id")) and p.get("id") == identity["thingIdNumber"] and p.get("id") in {c["id"] for c in home} and
                p.get("job") == "RM_RestringSpan" and p.get("downed") is False
                for p in active), "no running RM_RestringSpan job for the named worker")
        status, cls = "FAIL", "MOD"
        after_job = job
        for _ in range(12):
            B.ticks(250)
            after_job = state("restringstate:%d" % left)
            if after_job["cut"] == 0:
                break
        evidence["completion"] = after_job
        require(after_job["cut"] == 0 and after_job["designated"] is False and
                after_job["jobsDone"] == order["jobsDone"] + 1 and
                after_job["spansRestrung"] == order["spansRestrung"] + 1, "job did not complete one splice within 3000 ticks")
        B.ticks(3)
        read("cprocess")
        evidence["joinedNets"] = span("Up")
        joined, after, joined_runs = styles()
        evidence["after"] = after
        evidence["joinedRuns"] = joined_runs
        require(joined_runs[0] == joined_runs[1], "style runs remain disconnected")
        require(after[0] == after[1], "joined styles differ")
        require(all([m.get("look"), m.get("colour"), m.get("rawStyle")] == after[0]
                    for m in joined["members"] if m.get("run") == joined_runs[0]),
                "another member of the joined run has a different style")
        status = "PASS"
    except Exception as ex:  # retain bridge and malformed-payload failures as a nonpassing row
        evidence["error"] = "%s: %s" % (type(ex).__name__, ex)
    finally:
        cleanup_errors = []
        if home:
            try:
                evidence["cleanup"].append({"colonists": park_restring_colonists(B, home)})
            except Exception as ex:
                cleanup_errors.append(str(ex))
        if default_key:
            for cmd in ("crestyle:%d,%d:%s" % (M2[0], M2[1], default_key),
                        "crestyle:%d,%d:%s" % (M3[0], M3[1], default_key), "cprocess"):
                try:
                    read(cmd)
                except Exception as ex:
                    cleanup_errors.append(str(ex))
        if cleanup_errors:
            status, cls = "FAIL", "HARNESS"
            evidence["cleanupErrors"] = cleanup_errors
    V.row(rows, "M15f_restring_joined_run_one_look", status, cls, evidence)
    if cleanup_errors:
        raise RuntimeError("M15f cleanup failed, stopping before further falling wires")


def build_mast(B, cell, faction="player", d="RM_AerialMast"):
    return B.call("jawa/build_batch", ops="%s:%d,%d" % (d, cell[0], cell[1]), faction=faction, wipeExisting=False)


def wire_click_state(census, ids):
    """Read fixture links, cut partners, and the target cells of fallen cords whose partners are gone."""
    if census.get("success") is not True or not isinstance(census.get("anchors"), list):
        return None
    masts = [a for a in census["anchors"] if a["id"] in ids]
    return {
        "masts": sorted(a["id"] for a in masts),
        "links": sorted((a["id"], link["other"], link["state"]) for a in masts for link in a["links"]),
        "fallen": sorted((a["id"], f["cutPartner"], tuple(f["toward"]) if f["cutPartner"] < 0 else ())
                         for a in masts for f in a["fallen"]),
    }


def wire_gizmo(B, mast, label, target):
    selected = B.call("jawa/select_things", ids="RM_AerialMast%d" % mast, action="select")
    if selected.get("success") is not True:
        return None, {"selection": selected}
    listing = B.call("rimworld/list_selected_gizmos")
    if listing.get("success") is not True:
        return None, {"gizmos": listing}
    gizmo = next((g for g in listing.get("gizmos", []) if g.get("label") == label), None)
    if not gizmo or gizmo.get("disabled"):
        return False, {"gizmo": gizmo}
    press = B.call("rimworld/execute_gizmo", gizmoId=gizmo.get("gizmoId") or gizmo["id"])
    if press.get("success") is not True or target is None:
        return press.get("success"), {"press": press}
    pick = B.call("jawa/targeter_pick", x=target[0], z=target[1])
    return pick.get("success"), {"press": press, "pick": pick}


def wire_click_trial(B, rows, rect, cells, action):
    """Stage with the probe, then drive the actual gizmo and targeter. Each action starts with its own cut."""
    rid = "wire_click_" + action
    if not V.VC.prepare_site(B, rect, rows, rid + "_site"):
        return
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", cells), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(4)
    census = B.ap("census")
    if census.get("success") is not True or not all(p in anchors_by_pos(census) for p in cells):
        V.row(rows, rid, "UNMEASURED", "SITE", {"why": "fixture masts unreadable"})
        return

    x, y, z, other = cells
    a, b, c, d = ids = tuple(anchors_by_pos(census)[p]["id"] for p in cells)

    def pair(i, j, state):
        return [(i, j, state), (j, i, state)]

    severed = action in ("unlink", "restore")
    keep = action in ("unlink", "restore", "cell")
    kept_links = pair(a, d, "Up") if keep else []
    if keep:
        B.ap("link:%d,%d" % (a, d))
    B.ap("link:%d,%d" % (a, b))
    B.ap("cut:%d,%d" % (a, b))
    if severed:
        standing = ids
        before_links = kept_links + pair(a, b, "Cut")
        before_fallen = [(a, b, ()), (b, a, ())]
    else:
        B.ap("link:%d,%d" % (a, c))
        B.ap("kill:%d" % b)
        B.ap("kill:%d" % c)
        standing = (a, d)
        before_links = kept_links
        before_fallen = [(a, -1, y), (a, -1, z)]

    before = wire_click_state(B.ap("census"), ids)
    opportunity = {"masts": sorted(standing), "links": sorted(before_links), "fallen": sorted(before_fallen)}
    if before != opportunity:
        V.row(rows, rid, "UNMEASURED", "SITE", {"before": before, "wanted": opportunity})
        return

    label, target, new_links, fallen = {
        "unlink": ("Unlink wire", y, [], []),
        "restore": ("Link wire", y, pair(a, b, "Up"), []),
        "cell": ("Unlink wire", y, [], [(a, -1, z)]),
        "self": ("Unlink wire", x, [], []),
        "all": ("Unlink all", None, [], []),
        "new": ("Link wire", other, pair(a, d, "Up"), []),
    }[action]
    clicked, ui = wire_gizmo(B, a, label, target)
    after = wire_click_state(B.ap("census"), ids)
    expected = {"masts": sorted(standing), "links": sorted(kept_links + new_links), "fallen": fallen}
    status = "UNMEASURED" if clicked is None or after is None else "PASS" if clicked and after == expected else "FAIL"
    V.row(rows, rid, status, "HARNESS" if status == "UNMEASURED" else "MOD",
          {"before": before, "ui": ui, "after": after, "wanted": expected})


def wire_click_cells(origin):
    """The station 48 fixture: (rect, (a, b, c, d) cells). The "cell" trial clicks b's cell and must take only the cord toward b,
    so c stands off the line from a through b (selftest_gss_wire_click_fixture.py checks it against AerialMath.CordClickReach)."""
    x, z = origin
    return (x - 3, z - 3, 23, 13), ((x, z), (x + 8, z), (x + 16, z + 6), (x, z + 6))


def wire_clicks(B, rows, case, origin):
    """Run the station 48 click regressions on cleared soil; restore the auto-link setting after teardown."""
    rect, cells = wire_click_cells(origin)
    prior = _aerial_setting(B, "autoLink")
    # 0.4.0 (visit 1, 2026-12-10, SITE): with wireWorkIsJob on (the shipped default) a hand link or restore is Planned until
    # a colonist strings it, and the scene read 'Planned' where it waited for 'Up' (wire_click_new / wire_click_restore).
    # These rows read what the click targets and does; the colonist job is sc_wire_jobs_live's. Restored after.
    prior_job = _aerial_setting(B, "wireWorkIsJob")
    if prior not in ("True", "False") or prior_job not in ("True", "False"):
        V.row(rows, "wire_click_settings", "UNMEASURED", "HARNESS", {"autoLink": prior, "wireWorkIsJob": prior_job})
        return
    started = False
    try:
        B.ap("set:autoLink=False")
        if os.environ.get("GSS_PLANT_CLICKS") != "jobs":   # the known-bad state: the old staging, wire work a colonist job
            B.ap("set:wireWorkIsJob=False")
        if _aerial_setting(B, "autoLink") != "False":
            V.row(rows, "wire_click_settings", "UNMEASURED", "HARNESS", {"why": "could not turn auto-link off"})
            return
        actions = ("unlink", "restore") if case == "severed" else ("cell", "self", "all", "new")
        started = True
        for action in actions:
            wire_click_trial(B, rows, rect, cells, action)
    finally:
        try:
            if started:
                B.call("rimworld/clear_selection")
                B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % rect, categories="Building")
        finally:
            B.ap("set:autoLink=%s" % prior)
            B.ap("set:wireWorkIsJob=%s" % prior_job)
        if _aerial_setting(B, "autoLink") != prior or _aerial_setting(B, "wireWorkIsJob") != prior_job:
            V.row(rows, "wire_click_settings", "UNMEASURED", "HARNESS", {"why": "could not restore auto-link or wire jobs"})


FALLEN_CURVE_ROWS = ["FW_staged", "FW_open_ground_no_kink", "FW_wall_kinks_forced_only", "FW_touchdown_curves",
                     "FW_live_end_sparks_dead_does_not",
                     "FW_shock_cells_under_drawn_wire", "FW_no_new_errors", "FW_look_judged"]
KINK_ARC, KINK_DEG, KINK_STEP, FORCE_NEAR = 0.12, 50.0, 0.02, 0.3   # CordShapeAudit.KinkArc/KinkDeg/KinkStep/ForceNear


def resample(pts, step):
    """Geo.Resample (_Shared/SlackGeometry/CordMath.cs) in Python: n = ceil(length / step) + 1 points spaced evenly by ARC
    length along the line. The earlier port stepped by the straight distance from the last sample to each vertex; on a tight
    ground coil (points 0.04 apart) its spacing drifted and the turn summed over a window read 51.2 deg where the mod's own
    CordShapeAudit.Kinks read 47.0 on the same drawn points (ArchSmall, visit 1 of 0.4.0, 2026-12-10, SelfTest --kink-file)."""
    p = [tuple(x) for x in pts]
    if not p:
        return []
    cl = [0.0]
    for a, b in zip(p, p[1:]):
        cl.append(cl[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    tot = cl[-1]
    if tot < 1e-9:
        return [p[0], p[0]]
    n = max(2, int(math.ceil(tot / step)) + 1)
    out, j = [], 1
    for k in range(n):
        s = tot * k / (n - 1)
        while j < len(cl) - 1 and cl[j] < s:
            j += 1
        seg = cl[j] - cl[j - 1]
        u = 0.0 if seg < 1e-12 else min(1.0, max(0.0, (s - cl[j - 1]) / seg))
        out.append((p[j - 1][0] + (p[j][0] - p[j - 1][0]) * u, p[j - 1][1] + (p[j][1] - p[j - 1][1]) * u))
    return out


def kink_turns(pts):
    """The kink instrument (CordShapeAudit.Kinks) in Python: the line resampled at KINK_STEP (Geo.Resample), its signed turns summed over KINK_ARC; ->
    [(arc of the window's middle, |turn| deg)] for every window, so a caller reads the worst and the kinks (>= KINK_DEG)."""
    q = resample(pts, KINK_STEP)
    n, k = len(q), max(2, int(round(KINK_ARC / KINK_STEP)))
    if n < k + 2:
        return []
    tr = [0.0] * n
    for i in range(1, n - 1):
        ux, uz, vx, vz = q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1], q[i + 1][0] - q[i][0], q[i + 1][1] - q[i][1]
        tr[i] = math.atan2(ux * vz - uz * vx, ux * vx + uz * vz)
    return [((i - 1 + (k - 1) / 2.0) * KINK_STEP, abs(sum(tr[i:i + k - 1])) * 180 / math.pi, q[i + (k - 1) // 2]) for i in range(1, n - k)]


TOUCH_ARC, TOUCH_PAST, TOUCH_PASS_DEG, TOUCH_FAIL_DEG = 0.25, 0.6, 45.0, 60.0   # AerialSelfTest.TouchArc/TouchPast/TouchPassDeg/TouchFailDeg


def touchdown_turn(pts, ground_from):
    """AerialSelfTest.TouchTurn in Python (bar fallen_wire_curves_onto_ground): the largest turn in degrees summed over TOUCH_ARC of line, on the
    stretch from the insulator to TOUCH_PAST cell past the touchdown -> (deg, (x, z)). CordShapeAudit.Kinks (50 deg in 0.12 cell) let the
    judged V through (Steve2, 2026-12-12: 94 deg in 0.42 cell read 41 in 0.12; this reads it 70)."""
    if ground_from is None or ground_from < 0 or len(pts) < 3:
        return 0.0, tuple(pts[-1]) if pts else None
    cum = 0.0
    for a, b in zip(pts[:ground_from], pts[1:ground_from + 1]):
        cum += math.dist(a, b)
    end = cum + TOUCH_PAST
    total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    q = resample(pts, KINK_STEP)
    n, k = len(q), max(2, int(round(TOUCH_ARC / KINK_STEP)))
    step = total / max(1, n - 1)
    tr = [0.0] * n
    for i in range(1, n - 1):
        ux, uz, vx, vz = q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1], q[i + 1][0] - q[i][0], q[i + 1][1] - q[i][1]
        tr[i] = math.atan2(ux * vz - uz * vx, ux * vx + uz * vz)
    worst, at = 0.0, tuple(pts[-1])
    i = 1
    while i + k - 1 < n - 1 and i * step <= end:
        d = abs(sum(tr[i:i + k - 1])) * 180 / math.pi
        if d > worst:
            worst, at = d, tuple(q[i + (k - 1) // 2])
        i += 1
    return worst, at


STRAIGHT_DEG, STRAIGHT_STEP = 8.0, 0.1


def straight_run(pts, tol=STRAIGHT_DEG, step=STRAIGHT_STEP):
    """The longest stretch (cells) of a line whose heading stays within `tol` degrees, the line resampled every `step` cell: a straight
    rod reads its whole length, a meandering cable reads short. 0.0 for a line under two steps."""
    q = resample(pts, step)
    if len(q) < 3:
        return 0.0
    seg = sum(math.dist(a, b) for a, b in zip(q, q[1:])) / (len(q) - 1)
    hd, prev = [], None
    for a, b in zip(q, q[1:]):
        h = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if prev is not None:
            h += 360.0 * round((prev - h) / 360.0)
        hd.append(h)
        prev = h
    best, lo, mx, mn = 0, 0, collections.deque(), collections.deque()
    for i, h in enumerate(hd):
        while mx and hd[mx[-1]] <= h:
            mx.pop()
        mx.append(i)
        while mn and hd[mn[-1]] >= h:
            mn.pop()
        mn.append(i)
        while hd[mx[0]] - hd[mn[0]] > tol:
            lo += 1
            if mx[0] < lo:
                mx.popleft()
            if mn[0] < lo:
                mn.popleft()
        best = max(best, i - lo + 1)
    return best * seg


def fallen_hang_readings(pts, ground_from, base, top=None):
    """The fallen wire as the owner's walk of 2026-12-15 asks it to read (said S20261215T150347Z-e750: "They should hand nearly straight
    down and then curve onto the ground, where they then meander towards the lost connection"). Height is drawn as screen +z, so the
    pole's drawn vertical through the insulator is the screen line x = top.x from the top down to the pole's foot (base.z). ->
    {"hangOff": the largest sideways step off that line (cells) while the wire is still in the upper half of its height, a step above
    the insulator counted in full; "touchFromFoot": cells from the touchdown to the foot under the insulator (top.x, base.z);
    "straightRun": the longest stretch (cells) of the ground part that runs straight, its heading within STRAIGHT_DEG (a rod lying
    there; a meandering cable keeps it short)}. Pure: points in, readings out (tools/fallen_hang_sweep.py draws the same points)."""
    pts = [tuple(p) for p in pts]
    if len(pts) < 2:
        return None
    top = tuple(top) if top else pts[0]
    h = top[1] - base[1]
    half = base[1] + 0.5 * h
    off = 0.0
    for p in pts:
        if p[1] < half:
            break
        off = max(off, abs(p[0] - top[0]), p[1] - top[1])
    g = ground_from if ground_from is not None and 0 <= ground_from < len(pts) else len(pts) - 1
    td = pts[g]
    touch = math.hypot(td[0] - top[0], td[1] - base[1])
    run = straight_run(pts[g:])
    return {"hangOff": round(off, 3), "touchFromFoot": round(touch, 3), "straightRun": round(run, 2)}


def grid_walk(a, b):
    """Cells segment a-b passes through (Amanatides-Woo), the scene's own instrument for the cells under the drawn wire."""
    x, z, xe, ze = math.floor(a[0]), math.floor(a[1]), math.floor(b[0]), math.floor(b[1])
    dx, dz = b[0] - a[0], b[1] - a[1]
    sx, sz = (dx > 0) - (dx < 0), (dz > 0) - (dz < 0)
    tdx = abs(1 / dx) if sx else float("inf")
    tdz = abs(1 / dz) if sz else float("inf")
    tx = ((x + 1 - a[0]) * tdx if sx > 0 else (a[0] - x) * tdx) if sx else float("inf")
    tz = ((z + 1 - a[1]) * tdz if sz > 0 else (a[1] - z) * tdz) if sz else float("inf")
    out = [(x, z)]
    for _ in range(10000):
        if (x, z) == (xe, ze):
            break
        if tx < tz:
            x += sx
            tx += tdx
        else:
            z += sz
            tz += tdz
        if min(tx, tz) > 1 + 1e-9 and (x, z) != (xe, ze):
            break
        out.append((x, z))
    return out


def FW_fallen_wire_curves_on_open_ground(B, rows, shots=True):
    """0.3.0 sc_fallen_wire_curve_look (bar fallen_wire_curves_onto_ground). Kind A. Three masts in a row 12 cells apart on a cleared soil site; the
    first fed by a full battery (live), a steel wall across its line 4 cells out (it forces a turn), the third unpowered on open ground. The middle
    mast is killed: the first and third each hold a fallen wire. Rows: FALLEN_CURVE_ROWS. The kink reading is CordShapeAudit's (kink_turns): on open
    ground none; beside the wall only within FORCE_NEAR of a wall cell. Live end glows, dead end does not. The live shock cells (census
    shockCellList) are the cells a grid walk finds under the drawn ground wire, the anchor's own cell left out (RebuildContacts skips it).
    FW_look_judged stays UNMEASURED until a judge who did not make the change reads the two captures (open: a loose cable with no bent-rod corner;
    walled: turning only at the wall). Run: python.exe validation_aerial.py --fallen-curve (game up, gimmesomeslack small list, bridge held)."""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    site = (AX0 - 2, AZ0 - 10, 46, 32)
    m1, m2, m3 = (AX0 + 2, AZ0 + 5), (AX0 + 14, AZ0 + 5), (AX0 + 26, AZ0 + 5)
    wall = [(AX0 + 6, z) for z in range(AZ0 + 2, AZ0 + 9)]

    def stage():
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        B.call("jawa/build_batch", ops=V.ops("Wall", wall), stuff="Steel", faction="player")
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (AX0 + 1, AZ0 + 5), faction="player")
        B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [m1, m2, m3]), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % (AX0 + 1, AZ0 + 5), limit=3).get("things") or []:
            B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
        B.ticks(4)
    if not _standing().stand(B, V, rows, "fallen_wire_curve", stage):
        return
    c0 = B.ap("census")
    ab = anchors_by_pos(c0)
    if not all(m in ab for m in (m1, m2, m3)):
        V.row(rows, "FW_staged", "UNMEASURED", "SITE", {"anchors": sorted(ab), "want": [m1, m2, m3]})
        return
    for a, b in ((m1, m2), (m2, m3)):
        if not any(l.get("other") == ab[b]["id"] and l.get("state") == "Up" for l in ab[a].get("links") or []):
            B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(3)
    B.ap("kill:%d" % ab[m2]["id"])
    B.ticks(4)
    B.ap("poll")
    B.ticks(8)
    fp = B.ap("fallenpts")
    wires = fp.get("wires") or []
    w1 = [w for w in wires if tuple(w.get("at") or ()) == m1]
    w3 = [w for w in wires if tuple(w.get("at") or ()) == m3]
    staged = fp.get("success") is True and len(w1) >= 1 and len(w3) >= 1
    V.row(rows, "FW_staged", "PASS" if staged else "UNMEASURED", "SITE" if not staged else "HARNESS",
          {"wiresAtM1": len(w1), "wiresAtM3": len(w3), "read": None if staged else fp})
    if not staged:
        return
    wallset = set(wall)

    def forced(p):
        for (x, z) in wallset:
            dx = max(x - p[0], p[0] - (x + 1), 0)
            dz = max(z - p[1], p[1] - (z + 1), 0)
            if dx + dz <= FORCE_NEAR:
                return True
        return False

    open_worst, open_kinks = 0.0, 0
    for w in w3:
        for arc, deg, at in kink_turns(w["pts"]):
            open_worst = max(open_worst, deg)
            open_kinks += deg >= KINK_DEG
    hooked = fp.get("unkinkHooked")
    V.row(rows, "FW_open_ground_no_kink", "PASS" if open_kinks == 0 and hooked is True else "FAIL", "MOD",
          {"wires": len(w3), "worstTurnDeg": round(open_worst, 1), "limitDeg": KINK_DEG, "kinkWindows": open_kinks, "unkinkHooked": hooked})
    unforced, forced_n, wall_worst = [], 0, 0.0
    for w in w1:
        for arc, deg, at in kink_turns(w["pts"]):
            wall_worst = max(wall_worst, deg)
            if deg >= KINK_DEG:
                if forced(at):
                    forced_n += 1
                else:
                    unforced.append([round(at[0], 2), round(at[1], 2), round(deg, 1)])
    V.row(rows, "FW_wall_kinks_forced_only", "PASS" if not unforced else "FAIL", "MOD",
          {"wires": len(w1), "blocked": [w.get("blocked") for w in w1], "worstTurnDeg": round(wall_worst, 1), "forcedWindows": forced_n,
           "unforced": unforced[:5]})
    # the touchdown (no sharp bend where it touches down): two readings; between them a look decides. Beside the wall a reading over
    # the PASS line stands only where it is forced (a wall cell within FORCE_NEAR)
    td = []
    for w in w1 + w3:
        deg, at = touchdown_turn(w["pts"], w.get("groundFrom", -1))
        td.append((deg, at, tuple(w["at"]) == m1 and forced(at)))
    td_open = [d for d, at, f in td if not f]
    td_worst = max(td_open or [0.0])
    td_out = "PASS" if td_worst <= TOUCH_PASS_DEG else "FAIL" if td_worst >= TOUCH_FAIL_DEG else "UNDECIDED"
    V.row(rows, "FW_touchdown_curves", td_out, "MOD",
          {"worstTurnDeg": round(td_worst, 1), "passAtMost": TOUCH_PASS_DEG, "failAtLeast": TOUCH_FAIL_DEG, "arcCell": TOUCH_ARC,
           "wires": [[round(d, 1), [round(at[0], 2), round(at[1], 2)], f] for d, at, f in td]})
    c1 = B.ap("census")
    a1 = anchors_by_pos(c1)
    live1, live3 = a1.get(m1, {}).get("fallenLive"), a1.get(m3, {}).get("fallenLive")
    V.row(rows, "FW_live_end_sparks_dead_does_not", "PASS" if live1 is True and live3 is False and (c1.get("glowDraws") or 0) >= 1 else "FAIL", "MOD",
          {"m1Live": live1, "m3Live": live3, "glowDraws": c1.get("glowDraws")})
    want = set()
    for w in wires:
        if not w.get("live") or w.get("groundFrom", -1) < 0:
            continue
        g = w["pts"][w["groundFrom"]:]
        if g:
            want.add((math.floor(g[0][0]), math.floor(g[0][1])))
        for a, b in zip(g, g[1:]):
            want.update(grid_walk(a, b))
        want.discard(tuple(w["at"]))
    got = {tuple(c) for c in c1.get("shockCellList") or []}
    clipped = len(c1.get("shockCellList") or []) >= 200
    V.row(rows, "FW_shock_cells_under_drawn_wire", ("PASS" if got == want and c1.get("shockOrphans") == 0 else "FAIL") if not clipped else "UNMEASURED",
          "MOD", {"shockCells": len(got), "drawnCells": len(want), "offWire": sorted(got - want)[:8], "uncovered": sorted(want - got)[:8],
                  "orphans": c1.get("shockOrphans")})
    lg = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
    errs = [str(e.get("Message"))[:300] for e in lg.get("logs") or [] if (e.get("Sequence") or 0) > base and str(e.get("Level", "")).lower() in ("error", "exception")]
    V.row(rows, "FW_no_new_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": errs[:5]})
    caps = {}
    if shots:
        # at play zoom: frame_cell_rect does not zoom in past the camera's zoom, so the cell-rect capture with its own root size
        shotlog = []
        caps["open"] = V.shot(B, "fw_open_ground_wire", (m2[0] + 1, m3[1] - 4, 13, 9), shotlog, root=9)
        caps["wall"] = V.shot(B, "fw_wall_wire", (m1[0] - 2, m1[1] - 8, 14, 17), shotlog, root=12)
        if shotlog:
            caps["log"] = shotlog[-3:]
    V.row(rows, "FW_look_judged", "UNMEASURED", "LOOK",
          {"shots": caps, "judge": "a judge who did not make the change: the open-ground wire reads as a loose cable with no bent-rod corner; the "
                                   "walled wire turns only at the wall"})


def matrix_support():
    from northstar_matrix import run_live
    return run_live


def with_journal(args, runner, shared=False):
    B = A()
    if shared:
        return runner(args, B, None)
    previous = list(V.VC.TAP)
    tap = V.VC.tap_start(matrix_support().JournalReader(B))
    try:
        return runner(args, B, tap)
    finally:
        V.VC.TAP[:] = previous


def run_live(args):
    return with_journal(args, _run_live, shared=V.SHARED)


def _run_live(args, B, tap):
    rows, log = [], []
    res = {"mod": V.MOD, "mode": "live", "script": "validation_aerial.py", "tier": V.TIER,
           "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows, "screenshots": []}
    res["kineticDamage"] = getattr(args, "kinetic_damage", "kinetic")
    env = {}
    rm = B.call("jawa/running_mods", assembly="RimMandrakeGimmeSomeSlack", details=False)
    if rm.get("success"):
        import hashlib
        env["running"] = [p.lower() for p in rm.get("packageIds") or []]
        env["running_sha256"] = hashlib.sha256("\n".join(env["running"]).encode("utf-8")).hexdigest()
    res["env"] = env
    try:
        sys.path.insert(0, os.path.join(V.UTILS, "modcheck"))
        import status as _mc  # noqa: E402
        res["mod_hash"] = _mc.mod_hash(HERE)
    except Exception as ex:  # noqa: BLE001
        res["mod_hash"] = None
        log.append("mod_hash unavailable: %s" % ex)
    d = B.ap("defaults")
    if not d.get("success"):
        V.row(rows, "A_probe_channel", "FAIL", "HARNESS", d)
        res["aborted"] = "aerial probe dead"
        return res
    B.ap("skipreseed:false")

    # ---------------------------------------------------------------- scene
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % SITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % SITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % SITE)
    walls = sorted(set(V.perimeter(*ROOM) + M14_BARRIER))
    b_w = B.call("jawa/build_batch", ops=V.ops("Wall", walls), stuff="Steel", faction="player")
    rx0, rz0, rx1, rz1 = ROOM
    roof = B.call("jawa/set_roof_batch", ops="RoofConstructed:%d,%d,%d,%d" % (rx0 + 1, rz0 + 1, rx1 - rx0 - 1, rz1 - rz0 - 1))
    b_b = B.call("jawa/build_batch", ops="Battery:%d,%d,0" % BAT, faction="player")
    b_m = B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [M1, M2, M3]), faction="player", wipeExisting=False)
    b_l = B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % LAMP, faction="player")
    b_h = build_mast(B, HMAST, faction="hostile")
    B.call("jawa/map_commit")
    lt = B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % BAT, limit=3)
    bat_id = next((t.get("id") or t.get("thingId") for t in lt.get("things") or []), None)
    bs = B.call("jawa/battery_set", thing=bat_id, mode="setPct", value=1.0) if bat_id else {}
    V.frame_fit(B, SITE)      # 2026-10-10: the whole site in view (R2 counts the masts drawn), not just framed at the kept zoom
    B.ticks(3)                                      # tick 1: auto-link queue; tick 2: nets rebuilt
    time.sleep(1.0)
    c0 = B.ap("census")
    ap0 = anchors_by_pos(c0)
    ok = all(p in ap0 for p in (M1, M2, M3, HMAST)) and (bs.get("storedEnergyAfter") or 0) > 0
    V.hrow(rows, "A0_scene_built", "PASS" if ok else "FAIL", "SITE",
          {"walls": b_w.get("survived"), "roof": roof.get("success"), "battery": bat_id, "stored": bs.get("storedEnergyAfter"),
           "masts": b_m.get("survived"), "lamp": b_l.get("survived"), "hostileMast": b_h.get("survived"), "anchors": sorted(ap0)})
    if not ok:
        res["aborted"] = "scene not built"
        res["log"] = [c0]
        return res
    i1, i2, i3, ih = (ap0[p]["id"] for p in (M1, M2, M3, HMAST))

    def nets(c):
        a = anchors_by_pos(c)
        return {k: (a[p]["net"] if p in a else None) for k, p in (("m1", M1), ("m2", M2), ("m3", M3))}

    # a mast missing from the census reads None, and None == None != -1 is True: a net is only real when it is a
    # registered id (Codex review 2026-11-09)
    def real(x):
        return isinstance(x, int) and not isinstance(x, bool) and x != -1

    def one_net(n, *keys):
        return all(real(n[k]) for k in keys) and len({n[k] for k in keys}) == 1

    # ---------------------------------------------------------------- M13: one net across the gap
    n0 = nets(c0)
    lamp0 = net_at(B, LAMP)
    lamp_on = any(t.get("powerOn") for t in lamp0.get("things") or [])
    m13 = one_net(n0, "m1", "m2", "m3") and ap0[M1]["netLive"] and c0.get("spansUp") == 2 \
        and c0.get("autoLinks", 0) >= 2 and c0.get("postfixAppends", 0) > 0
    V.row(rows, "M13a_linked_one_net_across_gap", "PASS" if m13 else "FAIL", "MOD",
          {"nets": n0, "gapCells": M2[0] - M1[0], "spansUp": c0.get("spansUp"), "autoLinks": c0.get("autoLinks"),
           "postfixAppends": c0.get("postfixAppends"), "m1Live": ap0[M1]["netLive"]})
    B.ticks(210)                                    # a consumer is switched on at most every 200 ticks (PowerNetTick)
    lamp1 = net_at(B, LAMP)
    lamp_on = any(t.get("powerOn") for t in lamp1.get("things") or [])
    V.row(rows, "M13b_far_consumer_powered", "PASS" if lamp_on else "FAIL", "MOD",
          {"lamp": lamp1.get("things"), "net": lamp1.get("net"), "live": lamp1.get("live"),
           "note": "the lamp hooks to M3, 24 cells from the battery, across a walled ROOFED room (spans may pass over roofs)"})
    # unlink -> two nets; relink -> one
    B.ap("unlink:%d,%d" % (i2, i3))
    B.ticks(30)
    c1 = B.ap("census")
    n1 = nets(c1)
    lamp2 = net_at(B, LAMP)
    lamp_power = observed_power(lamp2, "StandingLamp")
    off = lamp_power is False
    B.ap("link:%d,%d" % (i2, i3))
    B.ticks(3)
    n1b = nets(B.ap("census"))
    V.row(rows, "M13c_unlink_two_nets_relink_one", "PASS" if (one_net(n1, "m1", "m2") and real(n1["m3"]) and n1["m3"] != n1["m1"] and off and
                                                           one_net(n1b, "m1", "m3")) else "FAIL" if lamp_power is not None else "UNMEASURED",
          "MOD" if lamp_power is not None else "HARNESS",
          {"afterUnlink": n1, "lampOffAfterUnlink": off, "afterRelink": n1b})
    v_far = B.ap("link:%d,%d" % (i1, i3))
    v_hm = B.ap("link:%d,%d" % (i3, ih))
    bat_num = int("".join(ch for ch in str(bat_id) if ch.isdigit()) or 0)      # list_things ids read "Battery19643"
    v_bat = B.ap("link:%d,%d" % (i1, bat_num)) if bat_num else {}
    V.row(rows, "M13d_refusals", "PASS" if (v_far.get("verdict") == "OutOfRange" and v_hm.get("verdict") == "Foreign"
                                          and v_bat.get("verdict") == "NotAnchor") else "FAIL", "MOD",
          {"m1->m3 (24 cells)": v_far.get("verdict"), "m3->hostile mast": v_hm.get("verdict"), "m1->battery": v_bat.get("verdict")})
    hm_links = anchors_by_pos(B.ap("census")).get(HMAST, {}).get("links")
    V.row(rows, "M13e_hostile_mast_not_autolinked", "PASS" if hm_links == [] else "FAIL", "MOD", {"hostileMastLinks": hm_links})

    # ---------------------------------------------------------------- drawing: altitude + spans drawn
    time.sleep(0.6)
    c2 = B.ap("census")
    al = c2.get("altitudes") or {}
    alt_ok = al and al["pawn"] < al["pawnState"] < al["top"] < al["span"] < al["blueprint"] < al["weather"]
    V.row(rows, "R1_span_altitude_above_pawns_below_blueprints", "PASS" if alt_ok else "FAIL", "MOD", al)
    # KEPT although the consolidation doc proposed cutting it "if MX_A's census row reads R2's fields (verify)": verified
    # 2026-10-05, run_live.aerial_compare reads spans_up/cut/fallen/pole_live/anchors, never spanDraws/topDraws/spanMeshes.
    V.row(rows, "R2_spans_and_heads_drawn", "PASS" if c2.get("spanDraws", 0) >= 2 and c2.get("topDraws", 0) >= 3 and c2.get("spanMeshes", 0) >= 2 else "FAIL",
          "MOD", {k: c2.get(k) for k in ("spanDraws", "topDraws", "spanMeshes", "groundVerts")})
    res["screenshots"].append(B.shot("aerial_01_lines_up", (AX0 - 1, AZ0 + 1, 30, 10)))

    # ---------------------------------------------------------------- M14: the despawn gap
    B.ap("skipreseed:true")
    try:                                            # a governor stop mid-control must not leave reseeding off in the game
        B.ap("dismantle:%d" % i2)
        B.ticks(2)
        cg = B.ap("census")
        ng = nets(cg)
    finally:
        B.ap("skipreseed:false")
    agc = anchors_by_pos(cg)
    raw = {k: agc[p].get("compNet") for k, p in (("m1", M1), ("m3", M3)) if p in agc}
    V.row(rows, "M14_gap_control_without_fix", "PASS" if ng["m3"] == -1 and ng["m1"] == -1 else "FAIL", "HARNESS",
          {"registeredNets": ng, "compNets(stale pointer)": raw,
           "meaning": "PASS = the despawn gap is real: with the re-seed OFF both sides are left on NO registered net (their "
                      "CompPower.transNet still points at the same deleted net: a same-net read alone looks healthy)"})
    B.ap("reseed:%d" % i3)
    B.ap("reseed:%d" % i1)                         # the gap strands BOTH sides: the shared net was destroyed whole
    B.ticks(2)

    def rebuild_m2():
        B.call("jawa/destroy_batch", rects="%d,%d,1,1" % M2, categories="All")   # a killed mast leaves debris on its cell
        build_mast(B, M2)
        B.ticks(3)
        cc = B.ap("census")
        m2 = anchors_by_pos(cc).get(M2)
        if not m2:   # a None id would crash later as a bare TypeError on "%d"; name the harness failure instead
            raise RuntimeError("HARNESS: rebuild_m2 found no mast anchor at M2 %s after build_mast" % (M2,))
        linked = {l["other"] for l in m2["links"]}
        for o in (i1, i3):
            if o not in linked:
                B.ap("link:%d,%d" % (m2["id"], o))
        B.ticks(3)
        return m2["id"]

    i2 = rebuild_m2()
    nr0 = B.ap("census").get("netRepairs")
    B.ap("dismantle:%d" % i2)
    B.ticks(2)
    cd = B.ap("census")
    nd = nets(cd)
    B.ticks(260)                                    # one watchdog sweep
    cd2 = B.ap("census")
    m14a = real(nd["m1"]) and real(nd["m3"]) and nd["m1"] != nd["m3"] and cd.get("fallenCords") == 0 and \
        cd2.get("netRepairs") == nr0 and cd2.get("watchdogRuns", 0) > 0
    V.row(rows, "M14a_remove_middle_both_ends_resolve", "PASS" if m14a else "FAIL", "MOD",
          {"nets": nd, "fallenCords(dismantle coils)": cd.get("fallenCords"), "netRepairs": [nr0, cd2.get("netRepairs")],
           "watchdogRuns": cd2.get("watchdogRuns")})

    # kill (not dismantle) -> each survivor holds a fallen live/dead cord
    i2 = rebuild_m2()
    B.ap("kill:%d" % i2)
    B.ticks(2)
    B.ap("poll")
    ck = B.ap("census")
    ak = anchors_by_pos(ck)
    f1, f3 = ak[M1]["fallen"], ak[M3]["fallen"]
    nk = nets(ck)
    # The full-height west-wall barrier blocks every LayFallen aim, including routes around the room.
    # M3's cable lies on open ground and must reach out its full length (12 cells x 1.05).
    m14b = len(f1) == 1 and len(f3) == 1 and ak[M1]["fallenLive"] is True and ak[M3]["fallenLive"] is False and \
        real(nk["m1"]) and real(nk["m3"]) and f1[0]["toward"] == list(M2) and f1[0]["blocked"] and f1[0]["tip"][0] < ROOM[0] and \
        not f3[0]["blocked"] and f3[0]["laidLen"] > 0.85 * 12.6
    V.row(rows, "M14b_dead_pole_drops_live_and_dead_cords", "PASS" if m14b else "FAIL", "MOD",
          {"m1Fallen": f1, "m1Live": ak[M1]["fallenLive"], "m3Fallen": f3, "m3Live": ak[M3]["fallenLive"], "nets": nk})
    time.sleep(0.5)
    V.row(rows, "M14c_live_tip_glows", "PASS" if B.ap("census").get("glowDraws", 0) >= 1 else "FAIL", "MOD",
          "look only (owner 2026-10-02): no shock; glow per frame at the live tip")
    res["screenshots"].append(B.shot("aerial_02_dead_pole_fallen_cords", (AX0 - 1, AZ0 + 1, 30, 10)))

    # ---------------------------------------------------------------- M15: explosion cuts a span
    i2 = rebuild_m2()
    ce = B.ap("explode:%d,%d,2.5,50" % BLAST)
    B.ticks(30)
    B.ap("poll")
    cx = B.ap("census")
    ax = anchors_by_pos(cx)
    nx = nets(cx)
    halves = [f for p in (M2, M3) for f in ax.get(p, {}).get("fallen", []) if f.get("cutPartner", -1) != -1]
    m15 = ce.get("cuts") == 1 and cx.get("spansCut") == 1 and len(halves) == 2 and one_net(nx, "m1", "m2") and real(nx["m3"]) and nx["m3"] != nx["m1"]
    V.row(rows, "M15_explosion_cuts_span", "PASS" if m15 else "FAIL", "MOD",
          {"cuts": ce.get("cuts"), "spansCut": cx.get("spansCut"), "halves": halves, "nets": nx,
           "m2Live": ax.get(M2, {}).get("fallenLive"), "m3Live": ax.get(M3, {}).get("fallenLive")})
    res["screenshots"].append(B.shot("aerial_03_explosion_cut_halves", (AX0 + 10, AZ0, 20, 10)))
    # WIRE_DOWN_ALERT_1: the alert's culprit set is the cut halves' anchors; switched off it reports inactive
    al = B.ap("alert")
    B.ap("set:wireDownAlert=false"); al_off = B.ap("alert"); B.ap("set:wireDownAlert=true")
    V.row(rows, "M15a_wire_down_alert_lists_cut", "PASS" if al.get("down", 0) >= 2 and al.get("enabled") is True and al_off.get("enabled") is False else "FAIL", "MOD",
          {"down": al.get("down"), "ids": al.get("ids"), "enabledOff": al_off.get("enabled")})
    rs = B.ap("restring:%d,%d" % (i2, i3)) if i2 else {}
    B.ticks(3)
    nrs = nets(B.ap("census"))
    V.row(rows, "M15b_restring_rejoins", "PASS" if rs.get("done") and one_net(nrs, "m1", "m3") else "FAIL", "MOD", {"nets": nrs})
    al2 = B.ap("alert")
    V.row(rows, "M15c_wire_down_alert_clears_on_restring", "PASS" if rs.get("done") and al2.get("down") == 0 else "FAIL", "MOD", {"down": al2.get("down")})
    # M15e (owner by card 2026-10-15: "Re-stringing a cut power line is instant and free... What ships? -> Make it a colonist
    # job"): the gizmo's order splices NOTHING by itself; a colonist walks to the cut, works ~300 ticks, and the span is up
    if i2:
        B.ap("cut:%d,%d" % (i2, i3))
        B.ticks(2)
        home = B.probe("colonists").get("pawns") or []
        try:
            o = B.ap("restringorder:%d" % i2)
            B.ticks(5)
            st0 = B.ap("restringstate:%d" % i2)
            j = B.ap("restringjob:%d" % i2)
            st1 = st0
            for _ in range(12):
                if not j.get("success"):
                    break
                B.ticks(250)
                st1 = B.ap("restringstate:%d" % i2)
                if st1.get("cut") == 0:
                    break
            nre = nets(B.ap("census"))
            if not j.get("success"):
                V.row(rows, "M15e_restring_is_a_colonist_job", "UNMEASURED", "SITE", {"order": o, "job": j, "meaning": "no free colonist could take the job"})
            else:
                ok = o.get("designated") and st0.get("cut", 0) >= 1 and st1.get("cut") == 0 and st1.get("jobsDone", 0) > st0.get("jobsDone", 0) \
                    and not st1.get("designated") and one_net(nre, "m1", "m3")
                V.row(rows, "M15e_restring_is_a_colonist_job", "PASS" if ok else "FAIL", "MOD",
                      {"order": o, "before": st0, "after": st1, "by": j.get("by"), "nets": nre, "jobDef": "RM_RestringSpan",
                       "meaning": "PASS = the order alone leaves the span cut; the colonist's job restores it, clears the order and rejoins the nets"})
        finally:
            park_restring_colonists(B, home)

    # M15f (GSS_RESTRING_FIX_STYLES_UNRECONCILED): the actual job must join the differently styled sides.
    restring_style_job(B, rows, i2, i3)

    # ---------------------------------------------------------------- M15d: a DIAGONAL span's halves meet on the line
    # AERIAL_CUT_POINT_PRECISION_1: both halves must end at the SAME point ON the line between the poles. The M15 span is
    # axis-aligned, so its cut point is also a cell centre and could not tell the fix from the old cell-centre aim.
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % DSITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % DSITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % DSITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % DSITE)
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [D1, D2]), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(3)
    cd0 = anchors_by_pos(B.ap("census"))
    dlinked = D1 in cd0 and D2 in cd0 and any(l.get("state") == "Up" for l in cd0[D1].get("links") or []) if D1 in cd0 else False
    if D1 in cd0 and D2 in cd0 and not dlinked:
        B.ap("link:%d,%d" % (cd0[D1]["id"], cd0[D2]["id"]))
        B.ticks(2)
    ced = B.ap("explode:%d,%d,2.5,50" % DBLAST)
    B.ticks(30)
    B.ap("poll")
    cdx = anchors_by_pos(B.ap("census"))
    dh = [f for p in (D1, D2) for f in cdx.get(p, {}).get("fallen", []) if f.get("cutPartner", -1) != -1]
    ax_, az_, bx_, bz_ = D1[0] + 0.5, D1[1] + 0.5, D2[0] + 0.5, D2[1] + 0.5
    m15d, geo = False, {}
    if len(dh) == 2:
        (p1x, p1z), (p2x, p2z) = dh[0]["breakAt"], dh[1]["breakAt"]
        dx, dz = bx_ - ax_, bz_ - az_
        L2 = dx * dx + dz * dz
        t = ((p1x - ax_) * dx + (p1z - az_) * dz) / L2
        perp = abs((p1x - ax_) * dz - (p1z - az_) * dx) / L2 ** 0.5
        same = abs(p1x - p2x) < 0.01 and abs(p1z - p2z) < 0.01
        # a fallen wire lies as a loose cut cord: its end lies somewhere near the break, and the two halves' ends apart, never pinched to one point (blind judge, pass 1)
        tips = all(not f["blocked"] and ((f["tip"][0] - f["breakAt"][0]) ** 2 + (f["tip"][1] - f["breakAt"][1]) ** 2) ** 0.5 < 4.0 for f in dh) \
            and ((dh[0]["tip"][0] - dh[1]["tip"][0]) ** 2 + (dh[0]["tip"][1] - dh[1]["tip"][1]) ** 2) ** 0.5 > 0.3
        centre = all(abs(f["breakAt"][0] - (f["toward"][0] + 0.5)) < 0.01 and abs(f["breakAt"][1] - (f["toward"][1] + 0.5)) < 0.01 for f in dh)
        geo = {"breakAt": [p1x, p1z], "same": same, "t": round(t, 3), "perpToLine": round(perp, 4), "tipsNearBreakApart": tips, "tips": [dh[0]["tip"], dh[1]["tip"]],
               "isCellCentre(old aim)": centre}
        m15d = same and perp < 0.1 and 0 < t < 1 and tips and not centre
    V.row(rows, "M15d_diagonal_cut_halves_meet_on_line", "PASS" if m15d else "FAIL", "MOD",
          dict(geo, cuts=ced.get("cuts"), halves=len(dh), linkedBefore=dlinked, masts=[D1, D2], blast=DBLAST))
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % DSITE, categories="All")

    # ---------------------------------------------------------------- sway (motion is NOT a bar; state proxy only)
    B.ap("set:sway=CPU")
    time.sleep(0.6)
    s_on = B.ap("census")
    B.ap("set:sway=Off")
    time.sleep(0.6)
    s_off = B.ap("census")
    B.ap("set:sway=Auto")
    # CPU is the "Always" mode: with the game's plant-sway pref off it still sways, reason "cpu (Always: ...)" (WireSway.Active)
    # With Ignition loaded its wind law moves the spans instead of the vanilla wind, and in its calm air a span rests by
    # design (RM_MapComponent_Aerial.MapComponentUpdate): the same reading as vanilla "no wind". Measured 2026-12-15 on
    # the GSS small list (Ignition in it): spanDraws 2, swayDraws 0, ignitionwind calm, 4 runs of 4 -- not a mod fault.
    iw = B.ap("ignitionwind")
    ign_calm = bool(iw.get("available")) and bool(iw.get("calm"))
    on_ok = (s_on.get("swayDraws", 0) > 0 or (ign_calm and s_on.get("swayDraws", 0) == 0)) \
        if (s_on.get("swayReason") or "").startswith("cpu") else s_on.get("swayReason") == "no wind"
    V.row(rows, "R3_sway_proxy", "PASS" if on_ok and s_off.get("swayDraws") == 0 and s_off.get("swayReason") == "setting off" else "FAIL", "MOD",
          {"on": {k: s_on.get(k) for k in ("swayReason", "swayDraws", "spanDraws", "wind", "plantSwayPref")},
           "off": {k: s_off.get(k) for k in ("swayReason", "swayDraws")},
           # spanDraws 0 = no span in the camera view (nothing could sway); the Ignition wind at the map centre, when that
           # mod is loaded, is the wind the spans follow instead of the vanilla wind (calm -> spans rest)
           "ignitionWind": iw})
    # R3b (owner 2026-11-16, "They're too stiff."): each hanging-wire look draws when chosen; the pins and the shape are
    # offline (AerialSelfTest.SwayLooks: attachment error 0 at every frame); this row proves the setting reaches the draw
    looks = {}
    B.ap("set:sway=CPU")
    for lk in ("Pendulum", "Rope", "Gust"):
        B.ap("set:swayLook=%s" % lk)
        time.sleep(0.6)
        c = B.ap("census")
        looks[lk] = {k: c.get(k) for k in ("swayLook", "swayDraws", "spanDraws", "swayReason", "wind")}
    B.ap("set:swayLook=Gust")                       # back to the shipped default (Gust since 0.1.1)
    B.ap("set:sway=Auto")
    calm = ign_calm or all((v.get("swayReason") or "") == "no wind" for v in looks.values())   # no wind moves a span to show a look
    drew = all(v.get("swayLook") == k and (v.get("swayDraws") or 0) > 0 for k, v in looks.items())
    V.row(rows, "R3b_sway_looks_each_draw", "UNMEASURED" if calm else ("PASS" if drew else "FAIL"), "MOD" if not calm else "SITE",
          dict(looks, ignitionCalm=ign_calm))

    # ---------------------------------------------------------------- M19: the one-way power tap
    tb = [B.call("jawa/build_batch", ops="Battery:%d,%d,0" % HBAT, faction="hostile"),
          B.call("jawa/build_batch", ops=V.ops("PowerConduit", HCOND), faction="hostile", wipeExisting=False),
          B.call("jawa/build_batch", ops=V.ops("PowerConduit", OCOND), faction="player", wipeExisting=False),
          B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % OLAMP, faction="player"),
          B.call("jawa/build_batch", ops="RM_PowerTapClamp:%d,%d" % CLAMP, faction="player")]
    lt = B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % HBAT, limit=3)
    hb_id = next((t.get("id") or t.get("thingId") for t in lt.get("things") or []), None)
    hs = B.call("jawa/battery_set", thing=hb_id, mode="setPct", value=1.0) if hb_id else {}
    B.ticks(5)
    ct = B.ap("census")
    power_tap = (ct.get("taps") or [{}])[0]
    v0 = net_at(B, HBAT)
    B.ticks(210)
    ol = net_at(B, OLAMP)
    lamp_on = any(t.get("powerOn") for t in ol.get("things") or [])
    v1 = net_at(B, HBAT)
    B.ticks(600)
    v2 = net_at(B, HBAT)
    ct2 = B.ap("census")
    tap2 = (ct2.get("taps") or [{}])[0]
    drop = (v1.get("storedWd") or 0) - (v2.get("storedWd") or 0)
    m19 = power_tap.get("connected") and power_tap.get("ourNet", -1) != -1 and power_tap.get("victimNet", -1) != -1 and power_tap["ourNet"] != power_tap["victimNet"] \
        and tap2.get("ourNet") != tap2.get("victimNet") and (tap2.get("outputW") or 0) > 400 and lamp_on and drop > 3.0
    V.row(rows, "M19_tap_drains_one_way", "PASS" if m19 else "FAIL", "MOD",
          {"built": [b.get("survived") for b in tb], "victimStoredSet": hs.get("storedEnergyAfter"), "tap": tap2,
           "ourLamp": ol.get("things"), "victimStored": [v0.get("storedWd"), v1.get("storedWd"), v2.get("storedWd")],
           "victimDrop600": round(drop, 3), "expectedDrop600~": round(500 * 600 * 1.6666667e-05, 3),
           "victimNet": v2.get("net"), "ourNet": tap2.get("ourNet"), "guardRefused": ct2.get("tapGuardRefused"),
           "tapEvents": ct2.get("tapEventsRaised")})
    res["screenshots"].append(B.shot("aerial_04_power_tap_clamp", (AX0 + 28, AZ0 + 9, 12, 7)))
    # control: taps off -> victim stops draining, our lamp goes dark
    B.ap("set:tapsEnabled=False")
    B.ticks(40)
    w0 = net_at(B, HBAT)
    B.ticks(600)
    w1 = net_at(B, HBAT)
    ol2 = net_at(B, OLAMP)
    off_status, off_detail = taps_off_control(w0, w1, ol2)
    B.ap("set:tapsEnabled=True")
    V.row(rows, "M19n_taps_off_control", off_status, "HARNESS" if off_status == "UNMEASURED" else "MOD", off_detail)

    # ---------------------------------------------------------------- M19m: a tap beside a MIXED-faction net
    # POWER_TAP_MIXED_NET_CONNECT_1: the clamp's nearest transmitter is foreign, but that net also holds one of OUR
    # conduits. The tap must connect to OUR conduit (own-faction transmitter), and the guard must not keep refusing.
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % MSITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % MSITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % MSITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % MSITE)
    mb = [B.call("jawa/build_batch", ops=V.ops("PowerConduit", MHCOND), faction="hostile", wipeExisting=False),
          B.call("jawa/build_batch", ops=V.ops("PowerConduit", [MOCOND]), faction="player", wipeExisting=False),
          B.call("jawa/build_batch", ops="RM_PowerTapClamp:%d,%d" % MCLAMP, faction="player", wipeExisting=False)]
    B.call("jawa/map_commit")
    B.ticks(5)
    cm0 = B.ap("census")
    r0 = cm0.get("tapGuardRefused")
    B.ticks(300)
    cm1 = B.ap("census")
    r1 = cm1.get("tapGuardRefused")
    mtap = next((t for t in cm1.get("taps") or [] if t.get("id") not in (power_tap.get("id"),)), {})
    mn_a, mn_b = net_at(B, MHCOND[0]).get("net"), net_at(B, MOCOND).get("net")
    mixed_net = real(mn_a) and mn_a == mn_b                 # two failed reads (None == None) are not one net
    ours = ap0[M1].get("faction")
    m19m = bool(mtap) and mtap.get("connected") is True and mtap.get("connectFaction") == ours and counter_status(r0, r1) == "PASS"
    st19, cl19 = m19m_status(mixed_net, m19m)
    V.row(rows, "M19m_tap_mixed_net_connects_own_conduit", st19, cl19,
          {"built": [b.get("survived") for b in mb], "mixedNet": mixed_net, "tap": mtap, "ourFaction": ours,
           "guardRefused_t0": r0, "guardRefused_t300": r1})
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % MSITE, categories="All")

    # ---------------------------------------------------------------- M17: GS-5 owner change cuts wires to the other owner
    # POLE_OWNER_CHANGE_DROPS_WIRES_1. Two player masts linked; one changes owner; the 250-tick sweep (or the explicit
    # ownersweep verb) must unlink them. Control: cutWiresOnOwnerChange=False leaves the link standing.
    # PROVISIONAL: the L2 outcome is owed until a live run records it.
    O1, O2 = (MSITE[0] + 2, MSITE[1] + 3), (MSITE[0] + 12, MSITE[1] + 3)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % MSITE, categories="All")
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [O1, O2]), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(3)
    oc = anchors_by_pos(B.ap("census"))
    o1, o2 = oc[O1]["id"], oc[O2]["id"]
    B.ap("link:%d,%d" % (o1, o2))
    n1, n2 = net_at(B, O1).get("net"), net_at(B, O2).get("net")
    linked0 = real(n1) and n1 == n2
    B.ap("set:cutWiresOnOwnerChange=False")
    B.ap("owner:%d,hostile" % o2)
    off = B.ap("ownersweep").get("cut", -1)
    B.ap("set:cutWiresOnOwnerChange=True")
    on = B.ap("ownersweep").get("cut", -1)
    V.row(rows, "M17_owner_change_cuts_cross_owner_wires", "PASS" if linked0 and off == 0 and on >= 1 else "FAIL", "MOD",
          {"linkedBefore": linked0, "cutWhenToggleOff": off, "cutWhenOn": on, "provisional": True})
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % MSITE, categories="All")

    # ---------------------------------------------------------------- M20: settings flips (fallen wire, gravship)
    flips_block(B, rows, res)
    # ---------------------------------------------------------------- M21: the last four switches (owner change, drips, gravship)
    four_switches_block(B, rows, res)

    # ---------------------------------------------------------------- log budget
    if not V.SHARED:                 # SHARED: proof_all's one run-end Z over the whole session (doc section 2 "Log budget")
        new, coverage = matrix_support().streamed_logs(tap, tap.base)
        alive = V.VC.log_alive(B, "aerial AZ")
        errs = [e for e in new if str(e.get("Level", "")).lower() in ("error", "exception")]
        site = [e for e in errs if "non-destroyable" in str(e.get("Message", ""))]
        errs = [e for e in errs if e not in site]
        complete = coverage["complete"] and alive.get("alive") is True
        V.row(rows, "AZ_log_budget", ("PASS" if not errs else "FAIL") if complete else "UNMEASURED", "MOD" if complete else "HARNESS",
              {"errors": [str(e.get("Message", ""))[:240] for e in errs[:8]], "newWarnings": len(new),
               "siteClearErrorsExcluded": len(site), "coverage": coverage, "sentinel": alive})
    B.ap("defaults")
    res["log"] = log
    res["sceneIds"] = {"m1": i1, "m3": i3, "hostileMast": ih, "battery": bat_id, "hostileBattery": hb_id}
    return res


# ============================================================================ M20: the settings flips (short)
def _pos_of(p):
    pos = p.get("pos") or p.get("position") or p.get("cell")
    if isinstance(pos, dict):
        return (pos.get("x"), pos.get("z"))
    if isinstance(pos, (list, tuple)) and len(pos) >= 2:
        return (pos[0], pos[-1])
    return (p.get("x"), p.get("z"))


def _pawn_row(B, pid, cell):
    r = B.call("jawa/list_pawns", rect="%d,%d,9,9" % (cell[0] - 4, cell[1] - 4), includeHealth=True, limit=50)
    if r.get("success") is not True:
        return None
    return next((p for p in r.get("pawns") or [] if p.get("id") == pid), None)


def _wire_trial(B, cell, settle=24):
    """A fresh DOWNED animal on the live tip cell (downed so it cannot wander: its start cell is fixed), `settle` ticks
    (> RM_FallenWireShock.CheckInterval, 4 since 2026-10-22), then (shocked?, start cell, end cell). The pawn is left lying; the site is
    cleared at the end."""
    sp = B.call("jawa/spawn_pawn", kindDef="Muffalo", x=cell[0], z=cell[1], faction="none", count=1)
    pid = ((sp.get("pawns") or [{}])[0]).get("id")
    if not pid:
        return {"error": "spawn_pawn gave no pawn", "raw": sp}
    B.call("jawa/pawn_force_incapacitate", pawn=pid, action="downed")
    p0 = _pawn_row(B, pid, cell)
    B.ticks(settle)
    p1 = _pawn_row(B, pid, cell)
    if p0 is None or p1 is None:
        return {"error": "pawn not in list_pawns", "id": pid}
    health = p1.get("health")
    if (not isinstance(health, dict) or not isinstance(health.get("hediffs"), list)
            or any(not isinstance(h, dict) or not isinstance(h.get("def"), str) for h in health["hediffs"])):
        return {"error": "pawn health.hediffs not observed", "id": pid}
    start, end = _pos_of(p0), _pos_of(p1)
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in start + end):
        return {"error": "pawn start/end position not observed", "id": pid}
    if not isinstance(p1.get("dead"), bool):
        return {"error": "pawn dead state not observed", "id": pid}
    hed = [h["def"] for h in health["hediffs"]]
    return {"id": pid, "shocked": "RM_FallenWireShock" in hed, "dead": bool(p1.get("dead")),
            "start": start, "end": end}


def _trial_errors(*trials):
    """True when any _wire_trial came back as an error dict (spawn or list_pawns failed): it measured nothing."""
    return any(t.get("error") for t in trials)


def _moved(t):
    a, b = t.get("start"), t.get("end")
    if not a or not b or None in a or None in b:
        return False
    return (a[0], a[1]) != (b[0], b[1])


def _in_rect(c, rect):
    x, z, w, h = rect
    return x <= c[0] < x + w and z <= c[1] < z + h


def shock_outlives_verdict(before, after, trial, tip, site):
    """M20e (GSS_FALLEN_WIRE_FIX_SHOCK_OUTLIVES_WIRE). before/after: aerial census reads around removing the mast that holds the
    live fallen half; trial: a _wire_trial on the old tip afterwards. Returns (status, class, detail).
    UNMEASURED SITE: the census has no shock fields (an old DLL) or the live wire never made a shock cell on its tip.
    UNMEASURED HARNESS: the trial animal never ran. PASS: no shock cell left on the site, no orphan, the animal unshocked."""
    def cells(c):
        return [tuple(x) for x in (c or {}).get("shockCellList") or []]
    det = {"before": {"shockCells": (before or {}).get("shockCells"), "orphans": (before or {}).get("shockOrphans")},
           "after": {"shockCells": (after or {}).get("shockCells"), "orphans": (after or {}).get("shockOrphans"),
                     "onSite": [c for c in cells(after) if _in_rect(c, site)]},
           "tip": list(tip), "trial": trial}
    if any("shockCells" not in (c or {}) or "shockOrphans" not in (c or {}) for c in (before, after)):
        return "UNMEASURED", "SITE", dict(det, why="census has no shockCells/shockOrphans: the deployed DLL predates them")
    if tuple(tip) not in cells(before):
        return "UNMEASURED", "SITE", dict(det, why="the live half made no shock cell on its tip before the removal")
    if (trial or {}).get("error"):
        return "UNMEASURED", "HARNESS", det
    ok = (not det["after"]["onSite"] and after.get("shockOrphans") == 0 and before.get("shockOrphans") == 0
          and trial.get("shocked") is False)
    return ("PASS" if ok else "FAIL"), "MOD", det


def flips_block(B, rows, res):
    """Rows M20a-M20d. Scene: battery + two masts, the span blown (M15's explosion), so mast F1 holds a LIVE fallen half
    (its battery is adjacent). Each flip: switch off -> behaviour absent, on -> present, restore the shipped value."""
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % FSITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % FSITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % FSITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % FSITE)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % FBAT, faction="player")
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [F1, F2]), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    lt = B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % FBAT, limit=3)
    bid = next((t.get("id") or t.get("thingId") for t in lt.get("things") or []), None)
    if bid:
        B.call("jawa/battery_set", thing=bid, mode="setPct", value=1.0)
    B.ticks(3)
    time.sleep(1.0)
    for k, v in (("shockReach", "All"), ("fallenWireIgnites", "True"), ("fallenWireKnockback", "2")):
        B.ap("set:%s=%s" % (k, v))
    ap_ = anchors_by_pos(B.ap("census"))
    if F1 not in ap_ or F2 not in ap_:
        V.hrow(rows, "M20_flip_scene_built", "FAIL", "SITE", {"anchors": sorted(ap_)})
        return
    B.ap("link:%d,%d" % (ap_[F1]["id"], ap_[F2]["id"]))
    B.ticks(3)
    ce = B.ap("explode:%d,%d,2.5,50" % FBLAST)
    B.ticks(30)
    B.ap("poll")
    cx = anchors_by_pos(B.ap("census"))
    f1 = (cx.get(F1) or {})
    half = next((f for f in f1.get("fallen") or [] if f.get("cutPartner", -1) != -1), None)
    live = f1.get("fallenLive") is True and half is not None
    if not live:
        V.hrow(rows, "M20_flip_scene_built", "FAIL", "SITE", {"cuts": ce.get("cuts"), "fallenLive": f1.get("fallenLive"), "half": half})
        return
    tip = (int(half["tip"][0] // 1), int(half["tip"][1] // 1))
    V.hrow(rows, "M20_flip_scene_built", "PASS", "SITE", {"tipCell": tip, "cuts": ce.get("cuts")})

    # M20a shockReach (the old fallenWireShock): None -> no hediff, All -> hediff
    B.ap("set:fallenWireKnockback=0")
    B.ap("set:shockReach=None")
    B.ticks(250)                    # contacts are rebuilt only on the 250-tick sweep: let one run after each flip
    t_off = _wire_trial(B, tip)
    B.ap("set:shockReach=All")
    B.ticks(250)                    # run 4 (2026-10-12): trial 24 ticks after the flip saw no contact cells -> 0 of 3 shocked
    t_on = _wire_trial(B, tip)
    if _trial_errors(t_off, t_on):       # a trial that never ran (no pawn spawned / listed) is not "no shock"
        V.row(rows, "M20a_fallen_wire_shock_flip", "UNMEASURED", "HARNESS", {"off": t_off, "on": t_on})
    else:
        V.row(rows, "M20a_fallen_wire_shock_flip", "PASS" if t_on.get("shocked") and t_off.get("shocked") is False else "FAIL", "MOD",
              {"off": t_off, "on": t_on})

    # M20b fallenWireKnockback: 0 -> shocked but not moved; 3 -> shocked and moved (up to 3 fresh pawns: a random direction
    # when the pawn stands on the tip can be blocked by a contact cell, which stops the throw)
    t0 = _wire_trial(B, tip)
    B.ap("set:fallenWireKnockback=3")
    t3 = [_wire_trial(B, tip)]
    while not (t3[-1].get("shocked") and _moved(t3[-1])) and len(t3) < 3:
        t3.append(_wire_trial(B, tip))
    B.ap("set:fallenWireKnockback=2")
    if _trial_errors(t0) or (t3 and all(t.get("error") for t in t3)):
        V.row(rows, "M20b_fallen_wire_knockback_flip", "UNMEASURED", "HARNESS", {"knockback0": t0, "knockback3": t3})
    else:
        V.row(rows, "M20b_fallen_wire_knockback_flip",
              "PASS" if t0.get("shocked") and not _moved(t0) and any(t.get("shocked") and _moved(t) for t in t3) else "FAIL", "MOD",
              {"knockback0": t0, "knockback3": t3})

    # M20c fallenWireIgnites: spilled fuel on the live tip; off -> no fire over 12 sweeps; on -> fire (35% per 250-tick sweep)
    B.ap("set:shockReach=None")                 # no pawn is there, but a shock-free contact map isolates the ignite switch
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % tip, categories="All")

    if os.path.join(HERE, "northstar") not in sys.path:
        sys.path.append(os.path.join(HERE, "northstar"))
    from scene_rows import ignition_control
    B.ap("set:fallenWireIgnites=False")
    off_status, off_detail = ignition_control(B, tip)
    B.ap("set:fallenWireIgnites=True")
    on_status, on_detail = ignition_control(B, tip, stop_on_fire=True)
    B.ap("set:shockReach=All")
    measured = "UNMEASURED" not in (off_status, on_status)
    V.row(rows, "M20c_fallen_wire_ignites_flip", ("PASS" if off_status == "PASS" and on_status == "FAIL" else "FAIL") if measured else "UNMEASURED",
          "MOD" if measured else "HARNESS",
          {"fireWhenOff_12sweeps": off_detail["fires"], "fireWhenOn": on_detail["fires"], "sweepsToIgnite": on_detail["sweeps"],
           "offObservations": off_detail["observations"], "onObservations": on_detail["observations"],
           "note": "ignite is a 35% roll per 250-tick sweep; P(miss in 12) = 0.6%"})

    # M20e GSS_FALLEN_WIRE_FIX_SHOCK_OUTLIVES_WIRE: a shock cell dies with its wire. F1's live half lies across the site; the
    # census lists the shock cells (shockCellList) and how many of them a fresh rebuild would not produce (shockOrphans). Remove
    # F1 (its fallen half goes with it): within a few ticks no shock cell is left on the site, none is an orphan, and a fresh
    # animal on the old tip is not shocked. (Filed from a 2026-10-29 hotspot whose "0 fallen" came from a probe reading census
    # keys that never existed; the hotspot was proof debris, so this row is the reading that would have said so.)
    B.ticks(250)
    before = B.ap("census")
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % F1, categories="All")
    B.ticks(3)                      # Deregister marks contacts dirty; the next tick rebuilds them
    after = B.ap("census")
    gone = _wire_trial(B, tip)
    st, cls, det = shock_outlives_verdict(before, after, gone, tip, FSITE)
    V.row(rows, "M20e_shock_cells_die_with_wire", st, cls, det)

    # M20d keepWiresOnGravship: the BEHAVIOUR needs a gravship launch (GravshipUtility.generatingGravship is only true
    # inside the engine's despawn loop; a quicktest map has no engine), so this row proves only the wiring: the field flips,
    # reads back, and Apply() accepts it. The behaviour stays owed (item note).
    a = B.ap("set:keepWiresOnGravship=False")
    b = B.ap("set:keepWiresOnGravship=True")
    V.row(rows, "M20d_keep_wires_setting_roundtrip", "PASS" if a.get("value") == "False" and b.get("value") == "True" else "FAIL", "MOD",
          {"off": a.get("value"), "on": b.get("value"), "behaviourOwed": "gravship launch rig; wiring only"})
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % FSITE, categories="All")


# ============================================================================ M21: the last four switches standing
# GSS_SWITCHES_PROVE_LAST_FOUR_STANDING: cutWiresOnOwnerChange, dripLoops, keepWiresOnGravship (slideUnder is core,
# validation.py M12). Each row names ONE switch (mod_completion credits a row to every key its text names), each switch
# is read ON and OFF, and every value touched is restored to what census read before the block and read back.
DRIP_STEP = 0.5                                 # AerialMath.SpanCurve / SpanCurveDrip default step


def _links_to(anchor, other_id):
    return [l for l in (anchor or {}).get("links") or [] if l.get("other") == other_id]


def owner_change_verdict(cut_on, linked_before, a_after, b_after, id_a, id_b):
    """M21a/b. linked_before: the census read the span Up both ways before the owner change; a_after/b_after: the two
    anchors' census rows after the sweep (None = gone from census). ON: neither side lists the other. OFF: both still
    do. A span that never stood, or an anchor gone from census, is (UNMEASURED, SITE): the row could not ask."""
    if not linked_before or a_after is None or b_after is None:
        return "UNMEASURED", "SITE"
    kept = bool(_links_to(a_after, id_b)) and bool(_links_to(b_after, id_a))
    gone = not _links_to(a_after, id_b) and not _links_to(b_after, id_a)
    return ("PASS" if (gone if cut_on else kept) else "FAIL"), "MOD"


def drip_expected_points(ax, az, bx, bz, drip, depth=0.12, reach=0.45, step=DRIP_STEP):
    """The point count AerialMath builds for one strand A->B. SpanCurve uses SpanTs, including end samples.
    SpanCurveDrip (depth, reach > 0, len >= 1e-6) 12 loop samples + (n'+1) + 12 with reach' = min(reach, len/4),
    n' = max(2, ceil((1 - 2 reach'/len) len / step))."""
    ln = math.hypot(bx - ax, bz - az)
    if not drip or not (depth > 0) or not (reach > 0) or ln < 1e-6:
        n = max(4, int(math.ceil(ln / max(0.05, step))))
        fractions = [i / n for i in range(n + 1)]
        if ln > 1e-6:
            for distance in (0.08, 0.16, 0.3):  # AerialMath.SpanEndSamples
                if distance < ln / 4:
                    fractions.extend((distance / ln, 1 - distance / ln))
        fractions.sort()
        return 1 + sum(b - a >= 1e-9 for a, b in zip(fractions, fractions[1:]))
    r = min(reach, ln / 4)
    n = max(2, int(math.ceil((1 - 2 * r / ln) * ln / max(0.05, step))))
    return n + 25


def drip_verdict(spans, drip_on, depth=0.12, reach=0.45):
    """M21c/d. spans: the styles probe's span rows of the scene's link. Every Power strand's built point count must be
    the formula's for the switch's value (+-1: the probe prints ends to 4 places, which can move a ceil) and NOT the other
    formula's. A deployed build without strandPts -> (UNMEASURED, HARNESS); strands where the two formulas sit within 2
    of each other decide nothing; none decisive -> (UNMEASURED, SITE). Also the mesh's vertices fit its strands
    (ribbon_verts_ok: a ribbon pair per sample plus the UV cut stations) or FAIL."""
    pw = [s for s in spans or [] if s.get("kind") == "Power"]
    if not pw or any(not isinstance(s.get("strandPts"), list) or not isinstance(s.get("strandEnds"), list)
                     or len(s["strandPts"]) != len(s["strandEnds"]) for s in pw):
        return "UNMEASURED", "HARNESS", []
    checks = []
    for s in pw:
        for cnt, e in zip(s["strandPts"], s["strandEnds"]):
            want = drip_expected_points(*e, drip=drip_on, depth=depth, reach=reach)
            other = drip_expected_points(*e, drip=not drip_on, depth=depth, reach=reach)
            if abs(want - other) <= 2:
                continue
            checks.append({"pts": cnt, "want": want, "other": other, "ok": abs(cnt - want) <= 1 and abs(cnt - other) > 1})
    if not checks:
        return "UNMEASURED", "SITE", checks
    verts_ok = all(ribbon_verts_ok(s, depth) for s in pw)
    return ("PASS" if verts_ok and all(c["ok"] for c in checks) else "FAIL"), "MOD", checks


def ribbon_verts_ok(span, depth=0.12):
    """The span mesh's vertex count against its strands (SpanMesh.Build): two vertices per UV station, and a station per
    sampled point plus the cut stations Core/UvRun.Stations adds where a strand's u (arc length / (4 x width)) crosses a
    whole number: one or two per crossing (one when a point sits on the whole number). So verts - 2 x points is even and
    half of it lies between the crossings the chord alone forces (less one per strand) and twice the crossings of a
    generous arc (1.25 x chord, plus a drip loop at each end, plus half a cell). A span row without its width (an older
    probe) keeps only the parity and floor reading. The rule before 2026-12-10 (verts == 2 x points) predates the UV cut
    of 5d1919f666 and misread every cut span (+252 on the 12-cell Scrapper span, both settings, visit 1)."""
    pts = sum(span.get("strandPts") or [])
    verts = span.get("verts")
    if not isinstance(verts, int):
        return False
    extra = verts - 2 * pts
    if extra < 0 or extra % 2:
        return False
    w = span.get("width")
    if not w or w <= 0:
        return True
    lo = hi = 0
    for ax, az, bx, bz in span.get("strandEnds") or []:
        chord = math.hypot(bx - ax, bz - az)
        lo += max(0, int(math.floor(chord / (4 * w))) - 1)
        hi += 2 * (int(math.ceil((1.25 * chord + 2 * math.pi * max(0.0, depth) * 2 + 0.5) / (4 * w))) + 1)
    return lo <= extra // 2 <= hi


def _aerial_setting(B, key):
    """The value the aerial census reports for one AerialSettings field (a string, "True"/"False"), None if unread."""
    return (B.ap("census").get("settings") or {}).get(key)


KINETIC_DAMAGE = "RM_Repulse_Palm"  # KineticArms/Defs/DamageDefs/RM_KineticArms_Damages.xml, RM_RepulseBase child
KINETIC_ROWS = ("M22a_kinetic_sway_on_swings_never_cuts", "M22b_kinetic_sway_off_does_nothing")


def kinetic_sway_rows(B, rows, damage="kinetic"):
    """Each arm measures its own census delta. Generic GSS suites retain the synthetic token."""
    mid = ((F1[0] + F2[0]) // 2, (F1[1] + F2[1]) // 2)
    synthetic = damage == "kinetic"
    expected_def = "Bomb" if synthetic else damage
    for rid, enabled in zip(KINETIC_ROWS, (True, False)):
        evidence = {"schema": 1, "setting": "kineticSway", "enabled": enabled,
                    "damageSelector": damage, "damageDef": expected_def, "readings": []}
        last_serial = -1

        def require(ok, reason):
            if not ok:
                raise ValueError(reason)

        def integer(value):
            return type(value) is int and value >= 0

        def read(cmd):
            nonlocal last_serial
            reply = B.ap(cmd)
            evidence["readings"].append({"cmd": cmd, "reply": reply})
            require(isinstance(reply, dict) and reply.get("success") is True and reply.get("cmd") == cmd,
                    "failed or mismatched " + cmd)
            current = reply.get("_probeSerial")
            require(integer(current) and current > max(0, last_serial), "missing or stale probe serial")
            last_serial = current
            return reply

        def census(left, right):
            value = read("census")
            settings = value.get("settings")
            require(isinstance(settings, dict) and settings.get("kineticSway") == str(enabled), "kineticSway readback failed")
            require(all(integer(value.get(k)) for k in ("kineticSways", "explosionCuts")), "missing or malformed census counters")
            anchors = value.get("anchors")
            require(isinstance(anchors, list) and all(isinstance(a, dict) for a in anchors), "malformed anchors")
            nets = []
            health = []
            for pid, pos, other in ((left, F1, right), (right, F2, left)):
                matches = [a for a in anchors if a.get("id") == pid and (a.get("x"), a.get("z")) == pos]
                require(len(matches) == 1, "missing or duplicate anchor")
                a = matches[0]
                require(all(type(a.get(k)) is int for k in ("id", "x", "z")) and integer(a.get("net")), "malformed anchor/net identity")
                links = a.get("links")
                require(isinstance(links, list) and all(isinstance(l, dict) and integer(l.get("other")) for l in links), "malformed links")
                require([l.get("state") for l in links if l.get("other") == other] == ["Up"], "span not reciprocally Up")
                hp = [l.get("hp") for l in links if l.get("other") == other][0]
                require(type(hp) in (int, float) and math.isfinite(hp) and hp > 0, "missing span health")
                health.append(hp)
                nets.append(a["net"])
            require(nets[0] == nets[1], "span nets disconnected")
            require(health[0] == health[1], "reciprocal span health differs")
            return value, health

        try:
            left, right, up = _scene_pair(B)  # fresh span per arm; no prior arm's swinging span survives
            evidence["anchors"] = [left, right]
            require(integer(left) and integer(right) and left != right and up is True, "scene pair not linked")
            setting = read("set:kineticSway=%s" % enabled)
            require(setting.get("value") == str(enabled), "kineticSway set echo failed")
            before, health_before = census(left, right)  # independent setting read, immediately before this arm's explosion
            blast = read("explode:%d,%d,2.5,50,%s" % (*mid, damage))
            require(blast.get("damageDef") == expected_def and blast.get("synthetic") is synthetic, "wrong damage definition or synthetic mode")
            require(blast.get("kinetic") is True and blast.get("harmsHealth") is True and
                    integer(blast.get("spansReached")) and blast["spansReached"] > 0, "blast not kinetic, harmful or in reach")
            require(all(integer(blast.get(k)) for k in ("cuts", "sways")), "missing or malformed explosion counters")
            B.ticks(3)
            after, health_after = census(left, right)
            delta = after["kineticSways"] - before["kineticSways"]
            cuts = after["explosionCuts"] - before["explosionCuts"]
            evidence.update(censusSwayDelta=delta, censusCutDelta=cuts, spanStillUp=True,
                            synthetic=blast["synthetic"], kinetic=blast["kinetic"], harmsHealth=blast["harmsHealth"],
                            spansReached=blast["spansReached"], settingBefore=before["settings"]["kineticSway"],
                            settingAfter=after["settings"]["kineticSway"], hpBefore=health_before, hpAfter=health_after)
            require(health_before == health_after, "blast wounded span")
            require(cuts == blast["cuts"] == 0, "blast cut a span")
            require(delta == blast["sways"] and (delta > 0 if enabled else delta == 0), "wrong kineticSways delta")
            status = "PASS"
        except Exception as ex:
            status = "FAIL"
            evidence["error"] = "%s: %s" % (type(ex).__name__, ex)
        V.row(rows, rid, status, "MOD", evidence)


def four_switches_block(B, rows, res):
    """M21a-f on the flips site (FSITE, cleared). Two player masts F1, F2 linked; then per switch OFF and ON."""
    keys = ("cutWiresOnOwnerChange", "dripLoops", "keepWiresOnGravship", "kineticSway")
    c0 = B.ap("census").get("settings") or {}
    prior = {k: c0.get(k) for k in keys}
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % FSITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % FSITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % FSITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % FSITE)
    try:
        _four_switches(B, rows, res)
    finally:
        back = {}
        for k in keys:
            v = prior.get(k) if prior.get(k) in ("True", "False") else "True"   # every one ships True
            B.ap("set:%s=%s" % (k, v))
            back[k] = _aerial_setting(B, k)
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % FSITE, categories="All")
        bad = {k: (prior.get(k), back.get(k)) for k in keys if prior.get(k) in ("True", "False") and back.get(k) != prior.get(k)}
        if bad or any(prior.get(k) is None for k in keys):
            V.hrow(rows, "M21_restore_settings", "FAIL", "HARNESS", {"priorThenRestored": bad, "prior": prior})


def _scene_pair(B):
    """Build and link F1-F2 (player). -> (id1, id2, linkedUp) with linkedUp read from census both ways."""
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % FSITE, categories="Building")
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [F1, F2]), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(3)
    ap_ = anchors_by_pos(B.ap("census"))
    if F1 not in ap_ or F2 not in ap_:
        return None, None, False
    i1, i2 = ap_[F1]["id"], ap_[F2]["id"]
    B.ap("link:%d,%d" % (i1, i2))
    B.ticks(3)
    ap_ = anchors_by_pos(B.ap("census"))
    up = any(l.get("state") == "Up" for l in _links_to(ap_.get(F1), i2)) and \
        any(l.get("state") == "Up" for l in _links_to(ap_.get(F2), i1))
    return i1, i2, up


def _four_switches(B, rows, res):
    # ------------------------------------------------ M21a/b cutWiresOnOwnerChange
    # PROVE  link F1-F2 (player); set the switch OFF (readback); owner:F2,hostile; ownersweep; 260 ticks (the periodic
    #        250-tick sweep runs too); census -> both anchors still list each other. Then ON (readback); ownersweep;
    #        census -> neither lists the other.
    # EXPECT OFF: link kept both sides; ON: link gone both sides. The bar is the census, not the sweep's cut count (the
    #        periodic sweep may cut first and the explicit one then reads 0, as M17's count could).
    # LIES   the hostile faction never taking (owner: fails) would read OFF-kept as PASS and ON as FAIL, so the owner
    #        verb's own faction readback is required or the pair is UNMEASURED/HARNESS; a span that never stood is SITE.
    i1, i2, up = _scene_pair(B)
    s_off = B.ap("set:cutWiresOnOwnerChange=False")
    ow = B.ap("owner:%d,hostile" % i2) if i2 else {}
    cut_off = B.ap("ownersweep").get("cut")
    B.ticks(260)
    a_off = anchors_by_pos(B.ap("census"))
    s_on = B.ap("set:cutWiresOnOwnerChange=True")
    cut_on = B.ap("ownersweep").get("cut")
    B.ticks(3)
    a_on = anchors_by_pos(B.ap("census"))
    took = bool(ow.get("success")) and a_off.get(F2, {}).get("faction") not in (None, a_off.get(F1, {}).get("faction"))
    for rid, on, snap, s, cut in (("M21a_cut_wires_on_owner_change_off_keeps_link", False, a_off, s_off, cut_off),
                                  ("M21b_cut_wires_on_owner_change_on_cuts_link", True, a_on, s_on, cut_on)):
        d = {"linkedBefore": up, "readback": s.get("value"), "ownerSet": ow.get("faction"), "sweepCut": cut,
             "f1Links": (snap.get(F1) or {}).get("links"), "f2Links": (snap.get(F2) or {}).get("links"),
             "factions": [(snap.get(F1) or {}).get("faction"), (snap.get(F2) or {}).get("faction")]}
        if up and not took:
            V.row(rows, rid, "UNMEASURED", "HARNESS", d)
            continue
        st, cl = owner_change_verdict(on, up, snap.get(F1), snap.get(F2), i1, i2)
        if st == "PASS" and s.get("value") != str(on):
            st = "FAIL"
        V.row(rows, rid, st, cl, d)

    # ------------------------------------------------ M21c/d dripLoops
    # PROVE  a fresh linked F1-F2 pair; set the switch OFF / ON (readback); styles -> the span's strandPts, strandEnds,
    #        verts (SpanMeshFor rebuilds on the switch: it is in the mesh signature).
    # EXPECT every Power strand's point count = SpanCurve's n+1 OFF, SpanCurveDrip's n'+13 ON (drip_expected_points),
    #        from its own reported ends; verts fit the strands (2 x the points plus the UV cut stations, ribbon_verts_ok).
    # LIES   this reads the built mesh data, not the picture: a shader or draw that hid the loop would still PASS, and
    #        the loop's depth/shape is not judged (a screenshot review owns that). A build without strandPts (the probe
    #        field landed with this row) is UNMEASURED/HARNESS until GimmeSomeSlack is redeployed.
    i1, i2, up = _scene_pair(B)
    c = B.ap("census").get("settings") or {}
    try:
        depth, reach = float(c.get("DripDepth", 0.12)), float(c.get("DripReach", 0.45))
    except (TypeError, ValueError):
        depth, reach = 0.12, 0.45
    for rid, val in (("M21c_drip_loops_off_plain_curve", False), ("M21d_drip_loops_on_loop_samples", True)):
        s = B.ap("set:dripLoops=%s" % val)
        B.ticks(2)
        st_ = B.ap("styles")
        spans = [sp for a in st_.get("anchors") or [] if a.get("id") in (i1, i2)
                 for sp in a.get("spans") or [] if sp.get("other") in (i1, i2)]
        if not up:
            V.row(rows, rid, "UNMEASURED", "SITE", {"linkedBefore": up})
            continue
        st, cl, checks = drip_verdict(spans, val, depth, reach)
        if st == "PASS" and s.get("value") != str(val):
            st = "FAIL"
        V.row(rows, rid, st, cl, {"readback": s.get("value"), "spans": len(spans), "checks": checks,
                                  "verts": [sp.get("verts") for sp in spans], "depth": depth, "reach": reach})

    kinetic_sway_rows(B, rows, damage=res.get("kineticDamage", "kinetic"))
    # ------------------------------------------------ M21e/f keepWiresOnGravship
    # PROVE  set the switch OFF / ON; the field's value as the aerial census reads it back (a second read, not the set
    #        verb's echo).
    # EXPECT "False" then "True".
    # LIES   this is the SETTING's state, not its behaviour. The behaviour (spans to anchors aboard a launching gravship
    #        kept) runs only inside the engine's GravshipUtility.generatingGravship despawn loop with DestroyMode
    #        .WillReplace; no bridge tool or probe verb can stage that without a launch, and a gravship launch is not
    #        live-tested unattended. The removal plan's aboard rule is proved offline by AerialSelfTest (PlanRemoval
    #        aboard cases). A PASS here does not show a single wire kept on a gravship.
    for rid, val in (("M21e_keep_wires_on_gravship_off_setting_state", False),
                     ("M21f_keep_wires_on_gravship_on_setting_state", True)):
        s = B.ap("set:keepWiresOnGravship=%s" % val)
        read = _aerial_setting(B, "keepWiresOnGravship")
        if not s.get("success") or read is None:
            V.row(rows, rid, "UNMEASURED", "HARNESS", {"set": s, "census": read})
            continue
        V.row(rows, rid, "PASS" if s.get("value") == str(val) and read == str(val) else "FAIL", "MOD",
              {"readback": s.get("value"), "censusRead": read, "behaviourObserved": False,
               "owed": "gravship launch keeps spans aboard: engine-only path, offline AerialSelfTest PlanRemoval"})


def run_flips(args):
    """--flips: ONLY the M20 + M21 rows on a fresh scene of their own (a few minutes of game time; the ignite flip dominates)."""
    B = A()
    rows = []
    res = {"mod": V.MOD, "mode": "flips", "script": "validation_aerial.py", "tier": V.TIER,
           "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows, "screenshots": []}
    res["kineticDamage"] = getattr(args, "kinetic_damage", "kinetic")
    d = B.ap("defaults")
    if not d.get("success"):
        V.row(rows, "A_probe_channel", "FAIL", "HARNESS", d)
        res["aborted"] = "aerial probe dead"
        return res
    B.ap("skipreseed:false")
    try:
        flips_block(B, rows, res)
        four_switches_block(B, rows, res)
    finally:
        B.ap("defaults")
    return res


# ============================================================================ PT: power theft (--theft)
# POWER_THEFT_BUILD_SLOW_GOODWILL_LEAK A2/A3, ported from BENCH's ad-hoc Transient/bench_live_20261011/gss_live_checks.py +
# gss_theft_day.py (2026-10-11) after b6241f975 changed the letter (says REMOVE: the clamp has no CompFlickable, C5) and the
# goodwill clock (counts DRAINING ticks, C7; caught once per faction, C8). Three phases, one result file (--out) carried
# between them, so no single call outlives a 10-minute foreground budget:
#   --theft catch   build a non-player battery grid + a player clamp biting it + witnesses 5 cells away -> A2 rows
#   --theft day     play until one in-game day of draining has elapsed since the catch (resumable: re-run until it
#                   reports done) -> A3 rows: goodwill fell by theftGoodwillPerDay, our charge counter moved by the same
#   --theft stop    remove the clamp, play one more day -> A3 stop row: goodwill and the counter do not move
# LEARNED:
#   * (BENCH 2026-10-11) one 60,500-tick rimworld/step_game_ticks hit its 120 s timeout after ~7,200 ticks, so "a day"
#     never elapsed (HARNESS). B.ticks (validation_core: clockgate safe_advance, 2,500-tick chunks) is the road now.
#   * (BENCH) "switching the clamp off" is not a thing: the stop control is REMOVAL (no CompFlickable; C5 fixed the letter).
#   * jawa/letter_list carries the label + lookTargetIds but NOT the body; the body text is checked offline (O7 vs
#     PowerTheftConsequences.StopAdvice) and by eye on the opened-letter screenshot.
#   * The goodwill "reason" (HistoryEventDef RM_PowerTheftCaught, label "power theft") is only on screen, in vanilla's
#     "relations changed" message: no bridge tool reads Messages or HistoryEventsManager. The day phase therefore steps the
#     last stretch in 250-tick events and screenshots the moment our charge counter moves (the message is on screen then).
THEFT = "RimMandrake.GimmeSomeSlack.Aerial.PowerTheftConsequences"
PT_DAY = 60000
PT_SLOP = 300                                    # the catch event + one 250-tick event window
PT_WALL_S = 420                                  # wall budget per day/stop call (re-run to resume)


def _pt_scene(sx, sz):
    """Cells of the theft scene from an origin (sx, sz): an E-W victim conduit run at z=sz+10, three victim batteries south
    of it, the clamp on the run's south side, our own conduit + a lamp further south, witnesses 5 cells north of the clamp."""
    return {"rect": (sx, sz, 30, 22), "bats": [(sx + 4, sz + 8), (sx + 6, sz + 8), (sx + 8, sz + 8)],
            "run": [(x, sz + 10) for x in range(sx + 4, sx + 22)], "clamp": (sx + 14, sz + 9),
            "ours": [(sx + 14, sz + 6), (sx + 14, sz + 5), (sx + 14, sz + 4)], "lamp": (sx + 15, sz + 3),
            "witness": (sx + 14, sz + 14)}


def _pt_stat(B, f):
    reply = B.call("jawa/mod_settings_field", typeName=THEFT, action="get", field=f)
    return counter_value(reply.get("value")) if reply.get("success") is True else None


def _pt_faction(B, dn):
    reply = B.call("jawa/list_factions")
    return next((f for f in reply.get("factions") or [] if f.get("defName") == dn), None) if reply.get("success") is True else None


def _pt_tick(B):
    return B.call("rimworld/get_game_info").get("ticksGame")


def _pt_victim(facs):
    """A non-player, non-hostile, visible faction whose goodwill can still fall (Outlander first, as BENCH)."""
    ok = [f for f in facs if not f.get("isPlayer") and not f.get("hostile") and not f.get("permanentEnemy")
          and not f.get("hidden") and (f.get("goodwill") is None or f.get("goodwill") > -80)]
    return next((f for f in ok if str(f.get("defName", "")).startswith("Outlander")), None) or (ok[0] if ok else None)


def _pt_ids(B, defn, rect):
    lt = B.call("jawa/list_things", defName=defn, rect="%d,%d,%d,%d" % tuple(rect), limit=20)
    if lt.get("success") is not True or not isinstance(lt.get("things"), list):
        return None
    return [t.get("id") or t.get("thingId") for t in lt.get("things") or []]


def counter_value(value):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    try:
        return int(value)  # the reflection tool serializes field values as strings
    except ValueError:
        return None


def counter_status(before, after, delta=0):
    before, after = counter_value(before), counter_value(after)
    if before is None or after is None:
        return "UNMEASURED"
    return "PASS" if after == before + delta else "FAIL"


def theft_stopped_status(before, goodwill, charged):
    values = tuple(counter_value(v) for v in (before.get("goodwill"), before.get("goodwillCharged"), goodwill, charged))
    if not isinstance(before.get("clampLeft"), list) or any(v is None for v in values):
        return "UNMEASURED"
    return "PASS" if not before["clampLeft"] and values[2] == values[0] and values[3] == values[1] else "FAIL"


def theft_stage(B, rows, res, control_row, clear_clamps=True):
    """The theft scene of --theft catch and of proof_all's tap_goodwill block: a victim battery grid, our clamp biting it, no victim pawn
    in sight. clear_clamps False keeps the clamps of other blocks (a 300-tick window charges none of them). -> {scene, faction, clamp, batteries, built, goodwill0}, or None with `control_row` written UNMEASURED SITE."""
    gi = B.call("jawa/map_info")
    sx, sz = res.get("origin") or (20, 20)       # a corner, away from the quicktest colonists at the map centre
    S = _pt_scene(sx, sz)
    res["scene"] = S
    rm = B.call("jawa/running_mods", assembly="RimMandrakeGimmeSomeSlack", details=False)
    res["env"] = {"running": rm.get("count"), "gssAssembly": (rm.get("assembly") or {}).get("matches"), "map": gi.get("mapBiome"),
                  "size": [gi.get("sizeX"), gi.get("sizeZ")], "tick": _pt_tick(B)}
    B.ap("defaults")
    res["settings"] = {f: B.call("jawa/mod_settings_field", typeName="RimMandrake.GimmeSomeSlack.Aerial.AerialSettings",
                                 action="get", field=f).get("value") for f in ("theftGoodwill", "theftGoodwillPerDay", "theftSightRange",
                                                                              "tapsEnabled", "tapEvents", "tapRate")}
    facs = B.call("jawa/list_factions").get("factions") or []
    vic = _pt_victim(facs)
    res["victim"] = vic and {k: vic.get(k) for k in ("defName", "name", "goodwill", "hostile")}
    if not vic:
        V.row(rows, control_row, "UNMEASURED", "SITE", "no non-hostile, visible, non-player faction in this world")
        return None
    nf = vic["defName"]
    # every clamp already on the map goes first: live 2026-10-21 a clamp left at an earlier --origin was still draining the
    # same faction (and caught), so the global goodwillCharged counter read -4 for "one day" -- two clamps x 2, no mod bug
    old = [] if not clear_clamps else B.call("jawa/list_things", defName="RM_PowerTapClamp", rect="0,0,%d,%d" % (gi.get("sizeX") or 250, gi.get("sizeZ") or 250),
                 limit=50).get("things") or []
    for t in old:
        B.call("jawa/destroy_batch", rects="%d,%d,1,1" % (t["x"], t["z"]), categories="All")
    res["clampsRemovedFirst"] = [t.get("id") for t in old]
    res["liveWiresClearedFirst"] = clear_live_fallen(B)     # GSS_FALLEN_WIRE_FIX_SHOCK_HOTSPOT: proof_all's cut M2-M3 half
    r = "%d,%d,%d,%d" % S["rect"]
    B.call("jawa/destroy_batch", rects=r, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:" + r)
    B.call("jawa/set_fog", action="unfog", rect=r)
    B.call("jawa/set_roof_batch", ops="None:" + r)
    b = [B.call("jawa/build_batch", ops=V.ops("Battery", S["bats"], rot=0), faction=nf, wipeExisting=False),
         B.call("jawa/build_batch", ops=V.ops("PowerConduit", S["run"]), faction=nf, wipeExisting=False),
         B.call("jawa/build_batch", ops="RM_PowerTapClamp:%d,%d" % S["clamp"], faction="player", wipeExisting=False),
         B.call("jawa/build_batch", ops=V.ops("PowerConduit", S["ours"]), faction="player", wipeExisting=False),
         B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % S["lamp"], faction="player", wipeExisting=False)]
    B.call("jawa/map_commit")
    bats = _pt_ids(B, "Battery", S["rect"])
    for bid in bats or []:
        B.call("jawa/battery_set", thing=bid, mode="setPct", value=1.0)
    clamp = _pt_ids(B, "RM_PowerTapClamp", S["rect"])
    gw0 = vic.get("goodwill")
    # the control needs a map with no victim pawn in sight range: live 2026-10-21 a stray visitor from an earlier attempt
    # (walking to the map edge) caught the clamp during the "no witness" control, so wait them out or call it SITE
    near = []
    for _ in range(12):
        near = [(p["id"], p.get("x"), p.get("z")) for p in B.call("jawa/pawn_census").get("pawns") or []
                if p.get("faction") == nf and p.get("x") is not None
                and ((p["x"] - S["clamp"][0]) ** 2 + (p["z"] - S["clamp"][1]) ** 2) ** 0.5 <= float(res["settings"]["theftSightRange"]) + 4]
        if not near:
            break
        B.ticks(250)
    if near:
        V.row(rows, control_row, "UNMEASURED", "SITE", {"victimPawnsNearClamp": near, "fix": "--origin elsewhere"})
        return None
    return {"scene": S, "faction": nf, "clamp": clamp, "batteries": bats, "built": [x.get("survived") for x in b], "goodwill0": gw0}


def theft_witness(B, res, S, nf):
    """Two villagers of the victim faction 5 cells from the clamp, held there by a defend lord. -> their ids."""
    wit = B.call("jawa/spawn_pawn", kindDef="Villager", x=S["witness"][0], z=S["witness"][1], faction=nf, count=2)
    wids = [p.get("id") or p.get("thingId") for p in wit.get("pawns") or []]
    # a lordless visitor's first job is Goto the map edge (live 2026-10-21: out of 12-cell sight before the next 250-tick
    # drain event, so nobody ever caught it); a defend lord on the witness cell keeps them looking at the clamp
    lord = B.call("jawa/lord_defend_spawn", pawns=",".join(wids), point="%d,%d" % S["witness"], wanderRadius=2.0,
                  defendRadius=3.0, addFleeToil=False) if wids else {}
    res["witnessLord"] = {k: lord.get(k) for k in ("success", "message", "error")}
    return wids


def theft_catch(B, rows, res):
    st = theft_stage(B, rows, res, "PT_A2_drain_no_witness_no_letter")
    if st is None:
        if not res.get("victim"):
            rows[-1]["id"] = "PT_A2_letter"          # the row the catch phase owes (THEFT_PHASE_ROW)
        return
    S, nf, clamp, bats, gw0 = st["scene"], st["faction"], st["clamp"], st["batteries"], st["goodwill0"]
    cc0 = _pt_stat(B, "caughtCount")
    # control first: draining with NO witness on the map must not catch (the letter needs a pawn of THEIRS that sees it)
    B.ticks(300)
    cc_ctrl = _pt_stat(B, "caughtCount")
    taps = B.ap("census").get("taps") or []
    # list_things says "RM_PowerTapClamp767378", the probe's census says 767378 (live 2026-10-21: a bare == never matched)
    tap = next((t for t in taps if clamp and str(clamp[0]).endswith(str(t.get("id")))), None)
    ctrl_status = counter_status(cc0, cc_ctrl)
    ctrl_status = "UNMEASURED" if not tap or ctrl_status == "UNMEASURED" else "PASS" if (tap.get("lastStolenW") or 0) > 0 and ctrl_status == "PASS" else "FAIL"
    V.row(rows, "PT_A2_drain_no_witness_no_letter", ctrl_status, "HARNESS" if ctrl_status == "UNMEASURED" else "MOD",
          {"tap": tap, "caughtCount": [cc0, cc_ctrl], "built": st["built"], "batteries": bats})
    wids = theft_witness(B, res, S, nf)
    B.ticks(300)
    cc1 = _pt_stat(B, "caughtCount")
    letters = [l for l in B.call("jawa/letter_list").get("letters") or [] if "Power theft" in json.dumps(l)]
    lt = letters[-1] if letters else {}
    ids = [str(x) for x in lt.get("lookTargetIds") or []]
    ends = lambda n: any(i.endswith(str(n)) for i in ids)   # noqa: E731  ThingID "RM_PowerTapClamp50026" vs id 50026
    res["catch"] = {"tick": _pt_tick(B), "goodwill0": gw0, "goodwillCharged0": _pt_stat(B, "goodwillCharged"),
                    "caughtCount": [cc0, cc_ctrl, cc1], "witness": wids, "clamp": clamp}
    shot = B.shot("PT_A2_letter_and_clamp", (S["clamp"][0] - 6, S["clamp"][1] - 6, 13, 13))
    res.setdefault("screenshots", []).append(shot)
    letter_status = counter_status(cc_ctrl, cc1, 1)
    letter_status = letter_status if letters or letter_status == "UNMEASURED" else "FAIL"
    V.row(rows, "PT_A2_letter", letter_status, "HARNESS" if letter_status == "UNMEASURED" else "MOD",
          {"letter": lt, "caughtCount": [cc_ctrl, cc1], "witness": wids, "victim": nf, "shot": shot})
    V.row(rows, "PT_A2_letter_targets", "PASS" if clamp and ends(clamp[0]) and any(ends(w) for w in wids) else
          ("UNMEASURED" if not letters else "FAIL"), "MOD",
          {"lookTargetIds": ids, "clamp": clamp, "witness": wids, "bar": "the letter jumps to the clamp AND the witness"})
    # a second witness of the SAME faction later does not re-catch (once per clamp per faction, C8)
    B.ticks(500)
    cc2 = _pt_stat(B, "caughtCount")
    once_status = counter_status(cc1, cc2)
    V.row(rows, "PT_A2_caught_once", once_status, "HARNESS" if once_status == "UNMEASURED" else "MOD",
          {"caughtCount": [cc1, cc2], "letters": len([l for l in B.call("jawa/letter_list").get("letters") or []
                                                                            if "Power theft" in json.dumps(l)])})


# the quicktest colony on the owner's full list starves, dehydrates and walks into pits during a day of play (live
# 2026-10-21: Captain downed by RM_PitDrowning 0.6); none of it is this mod's, all of it stops the clock governor
# RM_SwimExhaustion is on the list because stripping RM_PitDrowning alone is not a rescue: RM_Swim.KeepsHeadUp is false
# while exhaustion is 1, so a pawn left in the same cell starts drowning again at once (2026-10-21, Captain re-downed every
# ~2,000 ticks; RM_PitDrowning is RM_Swim's hediff on NATURAL water too, not evidence of a pit - read
# flowworks_excavation_report excavatedCellCount first).
PT_SITE_HEDIFFS = ("RM_PitDrowning", "RM_SwimExhaustion", "DBHDehydration", "Malnutrition", "Heatstroke", "Hypothermia",
                   "BloodLoss")
# heuristic, by defName (no bridge tool exposes TerrainDef.IsWater): a pawn standing on one of these is walked ashore
PT_WET_TERRAIN = re.compile(r"Water|Marsh|Mud|Brine|Ocean|Sea|Lake|River|Bog|Swamp", re.I)


def _pt_ashore(B, p, r=10):
    """Walk a colonist standing on wet terrain to the nearest dry cell it can reach (drafted, so it holds there instead of
    wading straight back in; it stays drafted for the rest of the phase, which this backdrop colony does not need).
    Returns None when already dry, else {"from", "to", "terrain", "ok"}; to=None means no dry reachable cell in range.
    The game is not unpaused here: the walk happens in the next B.ticks."""
    x, z = p.get("x"), p.get("z")
    if x is None or z is None:
        return None
    cells = {}
    for run in str(B.call("jawa/get_terrain_batch", rects="%d,%d,%d,%d" % (x - r, z - r, 2 * r + 1, 2 * r + 1)).get("ops") or "").split(";"):
        if ":" not in run:
            continue
        d, nums = run.rsplit(":", 1)
        rx, rz, w = (int(v) for v in nums.split(",")[:3])
        for i in range(w):
            cells[(rx + i, rz)] = d
    here = cells.get((x, z), "")
    if here and not PT_WET_TERRAIN.search(here):
        return None
    out = {"from": [x, z], "terrain": here, "to": None, "ok": False}
    dry = sorted((c for c, d in cells.items() if not PT_WET_TERRAIN.search(d)), key=lambda c: (c[0] - x) ** 2 + (c[1] - z) ** 2)
    for cx, cz in dry[:6]:                       # canGo is computed before the order; an unreachable Goto is "accepted"
        o = B.call("jawa/order_pawn", pawnId=p["id"], x=cx, z=cz, draft=True, waitTicks=0, unpause=False)
        row = (o.get("pawns") or [{}])[0]
        if row.get("canGo") and row.get("ok"):
            out.update(to=[cx, cz], ok=True, dryTerrain=cells[(cx, cz)])
            break
    return out


def _pt_calm(B):
    """Fill every colonist's needs, strip PT_SITE_HEDIFFS and walk anyone on wet terrain ashore (_pt_ashore); returns the
    refused removals and failed rescues. The owner's full-list quicktest colony sits at 'minor break risk x5', and a break
    stops the clock governor (live 2026-10-21: InsultingSpree after 1,440 ticks of the first day chunk)."""
    refused = []
    B.call("jawa/kill_hostiles")                 # a raid landed mid-day (live 2026-10-21: Hutt Cartel enforcers)
    for p in B.call("jawa/pawn_census").get("pawns") or []:
        if not p.get("isColonist"):
            continue
        # jawa/pawn_refresh_needs only re-walks WHICH needs exist (it fills nothing; live 2026-10-21 the colony starved
        # through it); pawn_need sets the level. Needs a pawn lacks are refused harmlessly.
        for nd in ("Food", "Rest", "Joy", "Mood", "DBHThirst", "Hygiene", "Bladder"):
            B.call("jawa/pawn_need", pawn=p["id"], action="need", need=nd, level=1.0)
        for h in (B.call("jawa/pawn_get", pawn=p["id"]).get("pawns") or [{}])[0].get("hediffs") or []:
            if h.get("def") in PT_SITE_HEDIFFS:
                r = B.call("jawa/pawn_health", pawn=p["id"], action="remove", hediff=h["def"])
                if r.get("success") is not True:
                    refused.append((p["id"], h["def"], str(r.get("message") or r.get("error"))[:60]))
        a = _pt_ashore(B, p)                     # after the strip: a still-downed pawn cannot walk, and says so here
        if a is not None and not a["ok"]:
            refused.append((p["id"], "ashore", json.dumps(a)[:60]))
    return refused


def _pt_play(B, res, key, target, since_tick):
    """Advance until ticksGame - since_tick >= target or the wall budget is spent (played is MEASURED from ticksGame, so a
    crashed call loses nothing). The last 2,500 ticks run in 250-tick events, and the first event that moves
    goodwillCharged is screenshotted (vanilla's "relations changed (power theft)" message). A governor stop for a colonist's
    mental break is a SITE event: ended, colony calmed, recorded, play resumes; any other stop halts the phase."""
    cg = V.VC._clockgate()
    st = res.setdefault(key, {"since": since_tick, "chargeShot": None, "siteEvents": []})
    st.pop("halted", None)
    st.setdefault("liveWiresCleared", []).append(clear_live_fallen(B))
    _pt_calm(B)
    w0 = time.time()
    st["played"] = _pt_tick(B) - since_tick
    while st["played"] < target and time.time() - w0 < PT_WALL_S:
        left = target - st["played"]
        step = 250 if left <= 2500 else min(2500, left - 2500)
        g0 = _pt_stat(B, "goodwillCharged")
        try:
            B.ticks(step)
        except cg.GovernorStop as g:
            r = g.result if isinstance(g.result, dict) else {}
            by = r.get("stopBy") or {}
            det, who = str(by.get("detail") or r), by.get("subjectId")
            ev = {"tick": _pt_tick(B), "detail": det[:200], "subject": who}
            if det.startswith("downed"):          # a fallen-wire downing names the wires that could have done it
                ev["liveFallen"] = live_fallen_wires(B.ap("census"))
            st["siteEvents"].append(ev)
            if (det.startswith("mental") or det.startswith("food")) and who:
                B.call("jawa/pawn_mental", pawn=who, action="end")
                _pt_calm(B)
            elif det.startswith("downed") and who and not _pt_calm(B) and not any(
                    p.get("downed") for p in B.call("jawa/pawn_census").get("pawns") or [] if p.get("isColonist")):
                pass                                     # healed: the downed colonist is up again
            else:
                st["halted"] = det[:200]
                break
        st["played"] = _pt_tick(B) - since_tick
        if step == 250 and st["chargeShot"] is None and _pt_stat(B, "goodwillCharged") != g0:
            st["chargeShot"] = B.shot("PT_A3_goodwill_charge_message_" + key, tuple(res["scene"]["rect"]))
            st["chargeAtPlayed"] = st["played"]
            res.setdefault("screenshots", []).append(st["chargeShot"])
    st["done"] = st["played"] >= target
    return st


def theft_day(B, rows, res):
    if not res.get("catch"):
        V.row(rows, "PT_A3_goodwill_day", "UNMEASURED", "HARNESS", "run --theft catch first (same --out)")
        return
    st = _pt_play(B, res, "day", PT_DAY + PT_SLOP, res["catch"]["tick"])
    print("day: played %d / %d, site events %s" % (st["played"], PT_DAY + PT_SLOP, st["siteEvents"]), flush=True)
    if not st["done"]:
        return
    nf = res["victim"]["defName"]
    gw0, gc0 = res["catch"]["goodwill0"], res["catch"]["goodwillCharged0"]
    f = _pt_faction(B, nf) or {}
    gw1, gc1 = f.get("goodwill"), _pt_stat(B, "goodwillCharged")
    per = int(float(res["settings"].get("theftGoodwillPerDay") or 0))
    taps = B.ap("census").get("taps") or []
    res["day"].update({"goodwill1": gw1, "goodwillCharged1": gc1, "taps": taps})
    dc = int(gc1 or 0) - int(gc0 or 0)
    day_status = "UNMEASURED" if any(v is None for v in (gw0, gw1, gc0, gc1)) or per <= 0 else "PASS" if dc == -per and gw0 - gw1 == per else "FAIL"
    V.row(rows, "PT_A3_goodwill_day", day_status,
          "HARNESS" if day_status == "UNMEASURED" else "MOD", {"setting": "theftGoodwill", "goodwill": [gw0, gw1], "goodwillCharged": [gc0, gc1], "perDay": per, "played": st["played"],
                  "chargeAtPlayed": st.get("chargeAtPlayed"), "chargeShot": st.get("chargeShot"), "taps": taps})


def theft_stop(B, rows, res):
    if not (res.get("day") or {}).get("done"):
        V.row(rows, "PT_A3_removed_stops", "UNMEASURED", "HARNESS", "run --theft day to done first (same --out)")
        return
    if not res.get("stopFrom"):
        B.call("jawa/destroy_batch", rects="%d,%d,1,1" % tuple(res["scene"]["clamp"]), categories="All")
        res["stopFrom"] = {"goodwill": (_pt_faction(B, res["victim"]["defName"]) or {}).get("goodwill"),
                           "goodwillCharged": _pt_stat(B, "goodwillCharged"), "tick": _pt_tick(B),
                           "clampLeft": _pt_ids(B, "RM_PowerTapClamp", res["scene"]["rect"])}
    st = _pt_play(B, res, "stop", PT_DAY + PT_SLOP, res["stopFrom"]["tick"])
    print("stop: played %d / %d" % (st["played"], PT_DAY + PT_SLOP), flush=True)
    if not st["done"]:
        return
    a = res["stopFrom"]
    gw2, gc2 = (_pt_faction(B, res["victim"]["defName"]) or {}).get("goodwill"), _pt_stat(B, "goodwillCharged")
    stop_status = theft_stopped_status(a, gw2, gc2)
    V.row(rows, "PT_A3_removed_stops", stop_status,
          "HARNESS" if stop_status == "UNMEASURED" else "MOD", {"goodwill": [a["goodwill"], gw2], "goodwillCharged": [a["goodwillCharged"], gc2], "clampLeft": a["clampLeft"],
                  "played": st["played"], "stop": "clamp removed (it has no switch)"})


UNFINISHED = "UNFINISHED"
THEFT_PHASE_ROW = {"catch": "PT_A2_letter", "day": "PT_A3_goodwill_day", "stop": "PT_A3_removed_stops"}


def theft_phase_gap(phase, rows):
    """The row id a --theft phase owes and did not write, else None (review 9.4)."""
    rid = THEFT_PHASE_ROW[phase]
    return None if any(r.get("id") == rid for r in rows) else rid


def m19m_status(mixed_net, connects):
    """(status, class). The row proves a tap on a MIXED-faction net connects its own conduit; when the staged conduits did
    not land on one net the scene never posed that question, so it is UNMEASURED SITE, not a FAIL or PASS (review 9.5)."""
    if not mixed_net:
        return "UNMEASURED", "SITE"
    return ("PASS" if connects else "FAIL"), "MOD"


def restart_theft_phase(res, phase):
    rows = res.setdefault("rows", [])
    if phase == "catch":
        rows[:] = [r for r in rows if not str(r.get("id", "")).startswith(("PT_A2_", "PT_A3_"))]
        for key in ("catch", "day", "stop", "stopFrom"):
            res.pop(key, None)
    else:
        obsolete = {THEFT_PHASE_ROW[phase]}
        if phase == "day":
            obsolete.add(THEFT_PHASE_ROW["stop"])
            res.pop("stop", None)
            res.pop("stopFrom", None)
        rows[:] = [r for r in rows if r.get("id") not in obsolete]
    rows[:] = [r for r in rows if not str(r.get("detail", "")).startswith(UNFINISHED)]
    return rows


def run_theft(args):
    global SHOTS
    SHOTS = os.path.join(V.REPO, "Transient", "power_theft_live_" + time.strftime("%Y%m%d"))
    B = A()
    prior = {}
    if args.out and os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            prior = json.load(f)
    res = prior or {"mod": V.MOD, "mode": "theft", "script": "validation_aerial.py", "tier": "the live list (env.running)",
                    "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": []}
    rows = res["rows"]
    if args.origin and not res.get("origin"):
        res["origin"] = [int(v) for v in args.origin.split(",")]
    phase = args.theft
    restart_theft_phase(res, phase)
    {"catch": theft_catch, "day": theft_day, "stop": theft_stop}[phase](B, rows, res)
    res.setdefault("phases", []).append({"phase": phase, "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    gap = theft_phase_gap(phase, rows)
    res["aborted"] = None
    if gap:                                  # review 9.4: an unfinished phase wrote no row and the run exited 0
        V.row(rows, gap, "UNMEASURED", "HARNESS", UNFINISHED + ": phase %r stopped before its row; rerun the same command with the same --out" % phase)
        res["aborted"] = "theft phase %s unfinished" % phase
    return res


# ============================================================================ M16 / M9b
def _aerial_set(c):
    pos = {a["id"]: (a["x"], a["z"]) for a in c.get("anchors") or []}
    links = sorted({tuple(sorted([pos[a["id"]], pos.get(l["other"], (-1, -1))])) + (l["state"],)
                    for a in c.get("anchors") or [] for l in a["links"]})
    fallen = sorted((pos[a["id"]], tuple(f["toward"]), f["cutPartner"] != -1) for a in c.get("anchors") or [] for f in a["fallen"])
    netgroups = {}
    for a in c.get("anchors") or []:
        netgroups.setdefault(a["net"], []).append((a["x"], a["z"]))
    return {"anchors": sorted(pos.values()), "links": links, "fallen": fallen,
            "netGroups": sorted(sorted(v) for v in netgroups.values()), "taps": len(c.get("taps") or [])}


def run_save_load(args):
    B = A()
    rows = []
    res = {"mod": V.MOD, "mode": "save-load", "script": "validation_aerial.py", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    name = args.save_load
    B.call("rimworld/frame_cell_rect", x=SITE[0], z=SITE[1], width=SITE[2], height=SITE[3], paddingCells=1)
    B.ticks(2)
    ca = B.ap("census")
    # the save must carry a CUT span and its two fallen halves too, not only UP links
    ap_ = anchors_by_pos(ca)
    if M2 in ap_ and M3 in ap_ and not any(l["state"] == "Cut" for a in ca.get("anchors") or [] for l in a["links"]):
        B.ap("cut:%d,%d" % (ap_[M2]["id"], ap_[M3]["id"]))
        B.ticks(3)
        B.ap("poll")
        ca = B.ap("census")
    if not ca.get("anchors"):
        V.row(rows, "M16_save_load_links", "FAIL", "SITE", "no anchors on the current map")
        return res
    before = V._saves_stat()
    if name + ".rws" in before:
        V.row(rows, "M16_save_load_links", "FAIL", "HARNESS", "%s.rws exists" % name)
        return res
    B.call("rimworld/save_game", saveName=name)
    V._wait_saved(name)
    after = V._saves_stat()
    new = sorted(set(after) - set(before))
    changed = sorted(n for n in before if n in after and after[n] != before[n])
    ok_save = new == [name + ".rws"] and not changed
    V.row(rows, "M16a_save_landed_new_file_only", "PASS" if ok_save else "FAIL", "HARNESS", {"new": new, "changed": changed})
    if not ok_save:
        res["aborted"] = "save did not land as a new file only"
        return res
    with open(os.path.join(V.SAVES, name + ".rws"), "rb") as f:
        blob = f.read()
    comp_hits = blob.count(b"RM_MapComponent_Aerial")
    V.row(rows, "M16b_component_not_in_save", "PASS" if comp_hits == 0 else "FAIL", "MOD", {"RM_MapComponent_Aerial mentions": comp_hits})
    B.call("rimworld/load_game", saveName=name)
    ok, waited = V._wait_playing(B)
    if not ok:
        V.row(rows, "M16_save_load_links", "FAIL", "SITE", {"state": waited})
        return res
    B.call("rimworld/frame_cell_rect", x=SITE[0], z=SITE[1], width=SITE[2], height=SITE[3], paddingCells=1)
    B.ticks(2)
    time.sleep(1.0)
    cb = B.ap("census")
    # LEARNED live 2026-10-04: the census read right after load can be EMPTY (anchors register a little later); the
    # first failure of this row was that race, not lost state -- poll up to 12 s and report how long it took.
    t_poll = time.time()
    while not cb.get("anchors") and time.time() - t_poll < 12.0:
        B.ticks(10)
        time.sleep(1.0)
        cb = B.ap("census")
    registered_after_s = round(time.time() - t_poll, 1)
    sa, sb = _aerial_set(ca), _aerial_set(cb)
    diff = sorted(k for k in sa if sa[k] != sb[k])
    V.row(rows, "M16_save_load_links", "PASS" if not diff and sa["links"] and sa["fallen"] else "FAIL", "MOD",
          {"differs": diff, "links": len(sa["links"]), "fallen": len(sa["fallen"]), "netGroups": sb["netGroups"], "loadSeconds": waited,
           "netRepairsAfterLoad": cb.get("netRepairs"), "registeredAfterS": registered_after_s})
    res["before"], res["after"] = sa, sb
    res["screenshots"] = [B.shot("aerial_05_after_save_load", (AX0 - 1, AZ0 + 1, 42, 16))]
    return res


def run_removal_check(args):
    """M9b: a save holding anchors, loaded on a tier WITHOUT the mod. Expected (design 2.4): vanilla's missing-def
    errors name ONLY our defs and the game loads; nothing may name one of our C# classes."""
    return with_journal(args, _run_removal_check)


def _run_removal_check(args, B, tap):
    rows = []
    res = {"mod": V.MOD, "mode": "removal-check", "script": "validation_aerial.py", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    rm = B.call("jawa/running_mods", details=False)
    running = [p.lower() for p in rm.get("packageIds") or []]
    if not running or V.PKG in running:
        V.row(rows, "M9b_remove_mod_with_anchors", "UNMEASURED", "SITE", "mod list unreadable or the mod still running")
        return res
    B.call("rimworld/load_game", saveName=args.removal_check, ignoreModCompatibility=True)
    ok, waited = V._wait_playing(B)
    if not ok:
        V.row(rows, "M9b_remove_mod_with_anchors", "FAIL", "MOD", {"state": waited})
        return res
    B.ticks(60)
    time.sleep(1.0)
    new, coverage = matrix_support().streamed_logs(tap, tap.base)
    alive = V.VC.log_alive(B, "aerial removal")
    errs = [str(e.get("Message", "")) + " " + str(e.get("StackTrace", "")) for e in new if str(e.get("Level", "")).lower() in ("error", "exception")]
    our_defs = ("RM_AerialMast", "RM_AerialLampMast", "RM_AerialWallBracket", "RM_PowerTapClamp", "RM_AerialLines")
    class_hits = [e[:240] for e in errs if "RimMandrake.GimmeSomeSlack" in e]
    def_hits = [e[:200] for e in errs if any(d in e for d in our_defs)]
    other = [e[:160] for e in errs if "RimMandrake.GimmeSomeSlack" not in e and not any(d in e for d in our_defs)]
    complete = coverage["complete"] and alive.get("alive") is True
    V.row(rows, "M9b_remove_mod_with_anchors", ("PASS" if not class_hits else "FAIL") if complete else "UNMEASURED", "MOD" if complete else "HARNESS",
          {"loadSeconds": waited, "errorsNamingOurClasses": class_hits[:6], "errorsNamingOurDefs(expected)": len(def_hits),
           "firstDefErrors": def_hits[:3], "otherErrors": other[:6], "coverage": coverage, "sentinel": alive})
    return res


def merge(out, paths):
    """One 'live' result for `modcheck record`: rows of every input, each tagged with its source file. The FIRST
    input must be a live run (it provides mod_hash and env); an UNCOVERED row is dropped when another input
    measured that same id."""
    parts = [json.load(open(p, encoding="utf-8")) for p in paths]
    base = dict(parts[0])
    assert base.get("mode") == "live", "first input must be a live run"
    measured = {r["id"] for p in parts for r in p.get("rows") or [] if r.get("status") not in ("UNCOVERED",)}
    rows = []
    for p, path in zip(parts, paths):
        if p.get("mod_hash") and base.get("mod_hash") and p["mod_hash"] != base["mod_hash"]:
            raise SystemExit("REFUSED: %s ran at another mod hash" % path)
        for r in p.get("rows") or []:
            if r.get("status") == "UNCOVERED" and r["id"] in measured:
                continue
            rows.append(dict(r, source=os.path.basename(path)))
    base.update(rows=rows, merged_from=[os.path.basename(p) for p in paths], script="validation.py+validation_aerial.py")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(base, f, indent=1, default=str)
    t = {}
    for r in rows:
        t[r["status"]] = t.get(r["status"], 0) + 1
    print("merged %d rows %s -> %s" % (len(rows), t, out))
    return 0


# budget: danger=a colonist job that never ends holds the game; a wire job is span cells * 35 ticks / construction speed
# budget: (AerialMath.WireWorkTicks: 10 cells at speed 0.5 = 700 ticks) plus the walk; 120 chunks of 30 ticks ends early on done
WJ_WAIT_CHUNKS = 120


def _wj_stage_workers(B, near, park):
    """Blind cycle 1 (judge-1796606538), staging of sc_wire_jobs_live: one colonist walks to NEAR and is undrafted (it takes
    every wire job: the nearest free colonist); the others walk to PARK drafted and stay, off the wire line. Live on Steve2
    2026-12-06 the colonists started ~30 cells away, the link job outran the 1200-tick wait, and a bystander still at the
    pole was knocked out by the live wires part 3 drops (the clock governor stopped the run). -> {worker, near, park} or
    None when no colonist stood up."""
    cols = [p["id"] for p in B.call("jawa/pawn_census").get("pawns") or [] if p.get("isColonist") and not p.get("downed")]
    if not cols:
        return None
    out = {"worker": cols[0]}
    if len(cols) > 1:
        out["park"] = B.call("jawa/order_pawn", pawnId=",".join(cols[1:]), x=park[0], z=park[1], draft=True, waitTicks=1500,
                             timeoutSeconds=120, unpause=True, stopOnArrival=True).get("waitEnded")
    out["near"] = B.call("jawa/order_pawn", pawnId=cols[0], x=near[0], z=near[1], draft=True, undraftAfter=True,
                         waitTicks=1500, timeoutSeconds=120, unpause=True, stopOnArrival=True).get("waitEnded")
    return out


def WJ1_link_unlink_retract_jobs(B, rows):
    """0.4.0 sc_wire_jobs_live (bars link_is_colonist_job, unlink_is_colonist_job, retract_broken_wires_job). Kind A.
    Small list, bridge held. (1) Hand-link between two poles creates a Planned wire carrying no power until a colonist
    completes the job, and a second planned link cancels cleanly; (2) Hand-unlink keeps power flowing until a colonist
    takes the wire down, and a cancelled unlink stays up; (3) checks retract order/job on broken wires.
    Run: python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py --wire-jobs"""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    B.ap("set:autoLink=false")
    B.ap("set:wireWorkIsJob=true")
    site = (AX0 - 2, AZ0 - 8, 36, 24)
    p1, p2, p3 = (AX0 + 2, AZ0 + 4), (AX0 + 12, AZ0 + 4), (AX0 + 22, AZ0 + 4)

    def stage():
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (AX0 + 1, AZ0 + 4), faction="player")
        B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [p1, p2, p3]), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % (AX0 + 1, AZ0 + 4), limit=3).get("things") or []:
            B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
        B.ticks(4)
    if not _standing().stand(B, V, rows, "wire_jobs", stage):
        return
    ab = anchors_by_pos(B.ap("census"))
    if not all(m in ab for m in (p1, p2, p3)):
        V.row(rows, "WJ1_staged", "UNMEASURED", "SITE", {"anchors": sorted(ab), "want": [p1, p2, p3]})
        return
    id1, id2, id3 = ab[p1]["id"], ab[p2]["id"], ab[p3]["id"]
    near, park = (AX0 + 2, AZ0), (AX0 + 30, AZ0 - 6)        # 4 cells south of p1; 9+ cells from every wire of the scene
    staged = _wj_stage_workers(B, near, park)
    if not staged:
        V.row(rows, "WJ1_staged", "UNMEASURED", "SITE", {"why": "no colonist stands up"})
        return
    # 1. Planned link carries no power until a colonist finishes stringing it
    hl = B.ap("handlink:%d,%d" % (id1, id2))
    B.ticks(4)
    n1_plan = B.ap("net:%d,%d" % p1)
    n2_plan = B.ap("net:%d,%d" % p2)
    ws_plan = B.ap("wirestate:%d" % id1)
    no_power_planned = (hl.get("state") == "Planned" and ws_plan.get("planned", 0) == 1 and
                        (n1_plan.get("net") != n2_plan.get("net") or n2_plan.get("net", -1) < 0))
    V.row(rows, "WJ1_planned_no_power", "PASS" if no_power_planned else "FAIL", "MOD",
          {"handlink": hl, "wirestate": ws_plan, "net1": n1_plan, "net2": n2_plan})
    # Assign colonist job to string p1-p2
    wj = B.ap("wirejob:%d" % id1)
    done_link = False
    if wj.get("success"):
        for _ in range(WJ_WAIT_CHUNKS):
            B.ticks(30)
            st = B.ap("wirestate:%d" % id1)
            if st.get("up", 0) >= 1 and st.get("planned", 0) == 0:
                done_link = True
                break
    B.ticks(4)
    n1_up = B.ap("net:%d,%d" % p1)
    n2_up = B.ap("net:%d,%d" % p2)
    powered_after = done_link and n1_up.get("net", -1) >= 0 and n1_up.get("net") == n2_up.get("net")
    V.row(rows, "WJ1_link_job_completes", "PASS" if powered_after else "FAIL", "MOD",
          {"wirejob": wj, "done": done_link, "net1": n1_up, "net2": n2_up})
    # Cancel a second planned link cleanly
    hl2 = B.ap("handlink:%d,%d" % (id2, id3))
    co2 = B.ap("cancelorder:%d,%d" % (id2, id3))
    ws3 = B.ap("wirestate:%d" % id3)
    cancel_link_ok = hl2.get("state") == "Planned" and co2.get("state") == "Removed" and ws3.get("planned", 0) == 0 and ws3.get("up", 0) == 0
    V.row(rows, "WJ1_planned_cancel", "PASS" if cancel_link_ok else "FAIL", "MOD",
          {"handlink": hl2, "cancel": co2, "wirestate": ws3})
    # 2. Pending unlink keeps power until taken down; cancelled unlink stays up
    hu = B.ap("handunlink:%d,%d" % (id1, id2))
    B.ticks(4)
    n1_un = B.ap("net:%d,%d" % p1)
    n2_un = B.ap("net:%d,%d" % p2)
    keeps_power = hu.get("state") == "Unlinking" and n1_un.get("net", -1) >= 0 and n1_un.get("net") == n2_un.get("net")
    V.row(rows, "WJ1_unlink_keeps_power", "PASS" if keeps_power else "FAIL", "MOD",
          {"handunlink": hu, "net1": n1_un, "net2": n2_un})
    cu = B.ap("cancelorder:%d,%d" % (id1, id2))
    B.ticks(3)
    n1_cu = B.ap("net:%d,%d" % p1)
    n2_cu = B.ap("net:%d,%d" % p2)
    cancel_unlink_ok = cu.get("state") == "Up" and n1_cu.get("net", -1) >= 0 and n1_cu.get("net") == n2_cu.get("net")
    V.row(rows, "WJ1_unlink_cancel", "PASS" if cancel_unlink_ok else "FAIL", "MOD",
          {"cancel": cu, "net1": n1_cu, "net2": n2_cu})
    B.ap("handunlink:%d,%d" % (id1, id2))
    wj_u = B.ap("wirejob:%d" % id1)
    done_unlink = False
    if wj_u.get("success"):
        for _ in range(WJ_WAIT_CHUNKS):
            B.ticks(30)
            st = B.ap("wirestate:%d" % id1)
            if st.get("up", 0) == 0 and st.get("unlinking", 0) == 0:
                done_unlink = True
                break
    B.ticks(4)
    n1_after = B.ap("net:%d,%d" % p1)
    n2_after = B.ap("net:%d,%d" % p2)
    split_after = done_unlink and n1_after.get("net") != n2_after.get("net")
    V.row(rows, "WJ1_unlink_job_completes", "PASS" if split_after else "FAIL", "MOD",
          {"wirejob": wj_u, "done": done_unlink, "net1": n1_after, "net2": n2_after})
    # 3. Safely retract broken wires (orphaned partner killed + cut span; colonist not shocked by retracted wires)
    # Blind cycle 1 (judge-1796606538): the bar's far pole "out of reach" stands with its half of the cut wire lying at it;
    # retracting at p1 must clear that half too ("none of them is left on the ground"). A cut span p1-p3, then a span limit
    # under p1-p3's length, puts p3 out of reach while it stands.
    _wj_stage_workers(B, near, park)                       # the worker off the line before live wires fall
    B.ap("link:%d,%d" % (id1, id2))
    B.ap("kill:%d" % id2)
    B.ticks(6)
    B.ap("link:%d,%d" % (id1, id3))
    B.ticks(2)
    B.ap("cut:%d,%d" % (id1, id3))
    B.ap("set:maxSpan=8")
    B.ticks(4)
    def far_half():
        """p3's half of the cut wire p1-p3 only (census: its fallen pieces whose cut partner is p1, its Cut link to p1);
        another broken wire at p3 is not this retract's to clear."""
        a = {x.get("id"): x for x in B.ap("census").get("anchors") or []}.get(id3) or {}
        return {"fallen": sum(1 for f in a.get("fallen") or [] if f.get("cutPartner") == id1),
                "cut": sum(1 for l in a.get("links") or [] if l.get("other") == id1 and l.get("state") == "Cut"),
                "anchorSeen": bool(a)}
    far_before = far_half()
    rs_before = B.ap("retractstate:%d" % id1)
    shocks_before = B.ap("zapstats").get("shocks", 0)
    rj = B.ap("retractjob:%d" % id1)
    done_retract = False
    if rj.get("success"):
        for _ in range(WJ_WAIT_CHUNKS):
            B.ticks(30)
            rst = B.ap("retractstate:%d" % id1)
            if rst.get("fallen", 1) == 0 and rst.get("cut", 1) == 0:
                done_retract = True
                break
    B.ticks(4)
    rs_after = B.ap("retractstate:%d" % id1)
    shocks_after = B.ap("zapstats").get("shocks", 0)
    retract_ok = (rs_before.get("hasBroken") and done_retract and rs_after.get("fallen", 1) == 0
                  and rs_after.get("cut", 1) == 0 and shocks_after == shocks_before)
    V.row(rows, "WJ1_retract_job_clears_safely", "PASS" if retract_ok else "FAIL", "MOD",
          {"before": rs_before, "job": rj, "after": rs_after, "shocksBefore": shocks_before, "shocksAfter": shocks_after})
    # the far pole's half: staged (p3 had a fallen half and a cut link before), and gone after the retract at p1
    far_after = far_half()
    far_staged = far_before.get("fallen", 0) >= 1 and far_before.get("cut", 0) >= 1
    far_clear = lambda st: st.get("anchorSeen") and st.get("fallen", 1) == 0 and st.get("cut", 1) == 0
    # control, a state known bad: the same wire cut again leaves a half at the far pole; the read must call that not clear
    B.ap("set:maxSpan=20")
    B.ap("link:%d,%d" % (id1, id3))
    B.ticks(2)
    B.ap("cut:%d,%d" % (id1, id3))
    B.ticks(2)
    far_bad = far_half()
    control_red = not far_clear(far_bad)
    if not far_staged or not control_red:
        V.row(rows, "WJ1_retract_clears_far_pole_half", "UNMEASURED", "SITE",
              {"farBefore": far_before, "farAfter": far_after, "controlBad": far_bad, "controlRed": control_red})
    else:
        V.row(rows, "WJ1_retract_clears_far_pole_half", "PASS" if (done_retract and far_clear(far_after)) else "FAIL", "MOD",
              {"farBefore": far_before, "farAfter": far_after, "controlBad": far_bad, "controlRed": control_red})
    # A CUT span unlinked by hand with wire jobs on is taken down at once, never ordered as an unlink job (a job on a
    # cut wire would put it back in the nets while it waits: RIMMANDRAKE_STOP_CUT_WIRE_UNLINK_REPOWERING_ITS_NETS). The
    # rows above unlink Up spans only, so blind cycle 1's plant PF_G_CUT_SPAN_UNLINK_ORDERED was never seen live
    # (visit 1, 2026-12-10).
    c1, c2 = (AX0 + 2, AZ0 + 12), (AX0 + 12, AZ0 + 12)
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [c1, c2]), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(3)
    abc = anchors_by_pos(B.ap("census"))
    cut_row = {"masts": [c1, c2]}
    if c1 in abc and c2 in abc:
        i1, i2 = abc[c1]["id"], abc[c2]["id"]
        B.ap("link:%d,%d" % (i1, i2))
        B.ticks(2)
        B.ap("cut:%d,%d" % (i1, i2))
        B.ticks(2)
        before = [l.get("state") for l in (anchors_by_pos(B.ap("census")).get(c1) or {}).get("links") or [] if l.get("other") == i2]
        un = B.ap("handunlink:%d,%d" % (i1, i2))
        B.ticks(2)
        after = [l.get("state") for l in (anchors_by_pos(B.ap("census")).get(c1) or {}).get("links") or [] if l.get("other") == i2]
        cut_row.update(before=before, unlink=un, after=after)
        if before != ["Cut"] or not (isinstance(un, dict) and un.get("success")):
            V.row(rows, "WJ1_cut_span_unlink_takes_it_down", "UNMEASURED", "SITE", cut_row)
        else:
            V.row(rows, "WJ1_cut_span_unlink_takes_it_down", "PASS" if (un.get("state") == "Removed" and not after) else "FAIL", "MOD", cut_row)
    else:
        V.row(rows, "WJ1_cut_span_unlink_takes_it_down", "UNMEASURED", "SITE", dict(cut_row, anchors=sorted(abc)))
    lg1 = B.call("rimbridge/list_logs", limit=50, minimumLevel="error").get("logs") or []
    errs = [e for e in lg1 if (e.get("Sequence") or 0) > base]
    V.row(rows, "WJ1_no_log_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": len(errs)})
    B.ap("defaults")


def EL1_live_wire_in_water_and_sea(B, rows):
    """0.4.0 sc_electrified_liquid_live (bars live_wire_electrifies_liquid, electrified_liquid_shown_and_cut,
    liquid_conducts_by_its_nature). Kind A. Small list (no FlowWorks needed): vanilla fresh water pond, vanilla sea
    patch, and spilled Filth_Fuel control with switched live fallen wires.
    Run: python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py --electrified-liquid"""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    B.ap("set:autoLink=false")
    B.ap("set:shockOn=true")
    B.ap("set:electrifiedLiquidEnabled=true")
    site = (AX0 - 2, AZ0 - 10, 44, 30)
    fresh_z, sea_z, fuel_z = AZ0 + 2, AZ0 + 10, AZ0 + 16

    def stage():
        _park_colonists(B)   # in stage: a standing map is saved with its colonists parked, so a load walks nobody
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        # Strip 1: fresh water (WaterShallow), Strip 2: salt water (WaterOceanShallow), Strip 3: soil + Filth_Fuel control
        # each strip three rows deep (z - 1 .. z + 1): a cut wire's seeded wander lays its live tips a row off the mast's line,
        # and a one-row strip left every live tip on dry ground in 2 of 8 runs (ArchSmall, visit 1 of 0.4.0, 2026-12-10:
        # tips on rows 181 and 183 beside water on row 182; the mod then rightly electrified nothing)
        B.call("jawa/set_terrain_batch", ops="WaterShallow:%d,%d,14,3;WaterOceanShallow:%d,%d,16,3" % (AX0 + 4, fresh_z - 1, AX0 + 4, sea_z - 1))
        B.call("jawa/build_batch", ops="Battery:%d,%d,0;PowerSwitch:%d,%d,0;RM_AerialMast:%d,%d,0;RM_AerialMast:%d,%d,0" % (
            AX0 + 1, fresh_z, AX0 + 2, fresh_z, AX0 + 3, fresh_z, AX0 + 9, fresh_z), faction="player")
        B.call("jawa/build_batch", ops="Battery:%d,%d,0;RM_AerialMast:%d,%d,0;RM_AerialMast:%d,%d,0" % (
            AX0 + 2, sea_z, AX0 + 3, sea_z, AX0 + 9, sea_z), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0;RM_AerialMast:%d,%d,0;RM_AerialMast:%d,%d,0" % (
            AX0 + 2, fuel_z, AX0 + 3, fuel_z, AX0 + 9, fuel_z), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        for bz in (fresh_z, sea_z, fuel_z):
            for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,2,2" % (AX0 + 1, bz), limit=3).get("things") or []:
                B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
        B.ticks(4)
    if not _standing().stand(B, V, rows, "electrified_liquid", stage):
        return
    ab = anchors_by_pos(B.ap("census"))
    pairs = [((AX0 + 3, fresh_z), (AX0 + 9, fresh_z)), ((AX0 + 3, sea_z), (AX0 + 9, sea_z)), ((AX0 + 3, fuel_z), (AX0 + 9, fuel_z))]
    if not all(p in ab for pair in pairs for p in pair):
        V.row(rows, "EL1_staged", "UNMEASURED", "SITE", {"anchors": sorted(ab)})
        return
    for a, b in pairs:
        B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(3)
    for a, b in pairs:
        B.ap("cut:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(4)
    B.ap("poll")
    B.ticks(10)
    # the valid opportunity: a live tip of the fresh line's cut mast lies in water (else the row has nothing to read)
    abt = anchors_by_pos(B.ap("census"))
    tips = [we.get("now") or we.get("laid") for f in (abt.get(pairs[0][0]) or {}).get("fallen") or [] for we in f.get("wireEnds") or []]
    wet = [tp for tp in tips if tp and B.ap("liquidat:%d,%d" % (int(math.floor(tp[0])), int(math.floor(tp[1])))).get("conductivity") not in (None, "None")]
    fresh_live_mast = (abt.get(pairs[0][0]) or {}).get("fallenLive") is True
    if os.environ.get("GSS_PLANT_EL") == "liquidoff":    # the known-bad state for the row's own red: the water is not electrified
        B.ap("set:electrifiedLiquidEnabled=false")
        B.ticks(4)
    liq = B.ap("liquid")
    fresh_probe = B.ap("liquidat:%d,%d" % (AX0 + 7, fresh_z))
    sea_probe = B.ap("liquidat:%d,%d" % (AX0 + 10, sea_z))
    fuel_probe = B.ap("liquidat:%d,%d" % (AX0 + 7, fuel_z))
    if not (wet and fresh_live_mast):
        V.row(rows, "EL1_fresh_electrified_and_inspect", "UNMEASURED", "SITE",
              {"why": "no live tip of the fresh line lies in water: no valid opportunity", "tips": tips, "wetTips": wet,
               "fallenLive": fresh_live_mast, "fresh": fresh_probe})
    else:
        V.row(rows, "EL1_fresh_electrified_and_inspect",
              "PASS" if (fresh_probe.get("live") and "Electrified:" in (fresh_probe.get("inspect") or "")) else "FAIL", "MOD",
              {"liquid": liq, "fresh": fresh_probe, "wetTips": wet})
    V.row(rows, "EL1_sea_reaches_farther_than_fresh",
          "PASS" if (sea_probe.get("conductivity") == "Strong" and sea_probe.get("reach", 0) > fresh_probe.get("reach", 0)) else "FAIL", "MOD",
          {"sea": sea_probe, "fresh": fresh_probe})
    V.row(rows, "EL1_fuel_control_not_conductive",
          "PASS" if (not fuel_probe.get("live") and fuel_probe.get("conductivity") == "None") else "FAIL", "MOD",
          {"fuel": fuel_probe})
    # A floor cord's DEAD end beside water electrifies nothing; the same end made live does (the control that the scene
    # can see a floor end in water at all). EL1's wires above are aerial; blind cycle 1's plant
    # PF_G_DEAD_END_ELECTRIFIES_WATER (a floor end's liveness skipped) was never seen live (visit 1, 2026-12-10).
    ez = AZ0 - 6
    # A WaterproofConduit run laid IN a water row (the bar: "a live wire end lying in water"; an end on dry ground beside
    # water rightly electrifies nothing), cut at AX0+8: the west half ends at AX0+7 on a full battery (live), the east half
    # at AX0+9 on an empty one (dead). Then the east battery is charged: its end turning live must electrify the water too.
    # two pools, the cut cell AX0+8 dry between them: the live west end's water never reaches the east end's
    B.call("jawa/set_terrain_batch", ops="WaterShallow:%d,%d,4,1;WaterShallow:%d,%d,4,1" % (AX0 + 4, ez, AX0 + 9, ez))
    B.call("jawa/build_batch", ops=V.ops("WaterproofConduit", [(AX0 + 4 + i, ez) for i in range(9)]), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0;Battery:%d,%d,0" % (AX0 + 3, ez, AX0 + 13, ez), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    bats = {}
    for bx in (AX0 + 3, AX0 + 13):
        for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % (bx, ez), limit=3).get("things") or []:
            bats[bx] = t.get("id") or t.get("thingId")
    if bats.get(AX0 + 3):
        B.call("jawa/battery_set", thing=bats[AX0 + 3], mode="setPct", value=1.0)
    if bats.get(AX0 + 13):
        B.call("jawa/battery_set", thing=bats[AX0 + 13], mode="setPct", value=0.0)
    B.ticks(3)
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % (AX0 + 8, ez), categories="Building")
    B.ticks(4)
    B.ap("poll")
    B.ticks(260)     # the liquid sources rebuild on the aerial sweep (every 250 ticks): a floor cord change does not dirty them
    end_dead = B.ap("liquidat:%d,%d" % (AX0 + 9, ez))
    end_live = B.ap("liquidat:%d,%d" % (AX0 + 7, ez))
    ends = B.probe("rect:%d,%d,12,2" % (AX0 + 3, ez))
    if bats.get(AX0 + 13):
        B.call("jawa/battery_set", thing=bats[AX0 + 13], mode="setPct", value=1.0)
    B.ticks(4)
    B.ap("poll")
    B.ticks(520)
    end_flipped = B.ap("liquidat:%d,%d" % (AX0 + 9, ez))
    ev = {"deadEnd": end_dead, "liveEnd": end_live, "flippedEnd": end_flipped, "ends": ends, "water": [[AX0 + 4, ez, 4, 1], [AX0 + 9, ez, 4, 1]], "batteries": bats, "cutAt": [AX0 + 8, ez]}
    if not (isinstance(end_live, dict) and end_live.get("live") is True):
        V.row(rows, "EL1_dead_floor_end_electrifies_nothing", "UNMEASURED", "SITE", dict(ev, why="the live control end did not electrify the water: no valid opportunity"))
    else:
        V.row(rows, "EL1_dead_floor_end_electrifies_nothing", "PASS" if end_dead.get("live") is False else "FAIL", "MOD", ev)
    V.row(rows, "EL1_floor_end_turned_live_electrifies", "PASS" if (isinstance(end_flipped, dict) and end_flipped.get("live") is True) else "FAIL", "MOD", ev)
    # Cut power via switch off / unlink and verify crackle & electrified cells clear at once
    B.ap("set:electrifiedLiquidEnabled=false")
    B.ticks(4)
    liq_off = B.ap("liquid")
    V.row(rows, "EL1_power_or_switch_cut_clears", "PASS" if liq_off.get("count", -1) == 0 else "FAIL", "MOD", {"liquid_off": liq_off})
    lg1 = B.call("rimbridge/list_logs", limit=50, minimumLevel="error").get("logs") or []
    errs = [e for e in lg1 if (e.get("Sequence") or 0) > base]
    V.row(rows, "EL1_no_log_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": len(errs)})
    B.ap("defaults")


def _spawn_one(B, kind_def, cell, faction):
    """One pawn of kind_def at cell through jawa/spawn_pawn (its argument is kindDef: the old kind= was refused by the
    companion's argument guard, so no pawn came and SF1/ZB1 read a MOD FAIL; GSS visit 1, 2026-12-10)."""
    return B.call("jawa/spawn_pawn", kindDef=kind_def, x=cell[0], z=cell[1], faction=faction, count=1)


def _spawned_or(sp, verdict):
    """(status, class) of a row that needs the pawn: UNMEASURED/HARNESS when the spawn gave no pawn (could not ask)."""
    sp = sp if isinstance(sp, dict) else {}
    if not ((sp.get("pawns") or [{}])[0] or {}).get("id"):   # jawa/spawn_pawn answers pawns[{id}] (as _fallen_shock_probe reads it)
        return "UNMEASURED", "HARNESS"
    return verdict, "MOD"


def _standing():
    """northstar/standing.py (the standing saved map of a scene), imported from the mod's northstar folder."""
    nd = os.path.join(HERE, "northstar")
    if nd not in sys.path:
        sys.path.insert(0, nd)
    import standing
    return standing


def _park_colonists(B, park=(AX0 + 60, AZ0 + 40)):
    """Every standing colonist walks drafted to PARK and stays: a quicktest colonist (or WJ1's undrafted worker) that wanders
    onto a scene's live wire is downed and stops the clock governor (EL1, visit 1 ArchSmall 2026-12-10: Purchy). -> the
    order's waitEnded, or None when no colonist stands."""
    cols = [p["id"] for p in B.call("jawa/pawn_census").get("pawns") or [] if p.get("isColonist") and not p.get("downed")]
    if not cols:
        return None
    # a standing map is saved with its colonists parked, so its later loads walk nobody (0.4 s against 25 s a scene,
    # measured 2026-12-15 ArchBig: from the calm site's start the walk needs two 1500-tick orders)
    tries = 4 if _standing().mode() == "make" else 1
    for _ in range(tries):
        ended = B.call("jawa/order_pawn", pawnId=",".join(cols), x=park[0], z=park[1], draft=True, waitTicks=1500,
                       timeoutSeconds=120, unpause=True, stopOnArrival=True).get("waitEnded")
        if ended == "arrived":
            break
    return ended


def _floor_zaps(B):
    """-> the shock floors' own zap count (shockfloor probe `zaps`, RM_FallenWireShock.shockFloorZaps), or None when the
    probe gives none. The SF1 rows read this, never zapstats' `shocks` (every source: fallen wire, cord end, electrified
    water): in the combined planted build an electrified-water zap turned SF1_unpowered_floor_harmless red, so the row
    did not show PF_G_DEAD_FLOOR_ZAPS caught (repaired_check judge on be46e21b96, 2026-12-10)."""
    z = (B.ap("shockfloor") or {}).get("zaps")
    return z if isinstance(z, int) else None


def _zaps_rose(a, b):
    return isinstance(a, int) and isinstance(b, int) and b > a


def _zaps_same(a, b):
    return isinstance(a, int) and isinstance(b, int) and b == a


def _counted_or(a, b, verdict):
    """(status, class): UNMEASURED/HARNESS when the shock-floor counter could not be read on either side, else verdict."""
    return verdict if isinstance(a, int) and isinstance(b, int) else ("UNMEASURED", "HARNESS")


def SF1_shock_floor_live_and_dead(B, rows):
    """0.4.0 sc_shock_floor_live (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers). Kind A. Small list,
    NO raid: a shock floor patch laid cell by cell on a switched battery grid across the four looks, sparked when
    powered, dead when switch open; one hostile pawn and one animal walk across the live floor and are zapped with
    battery drain, and a second crossing with the switch open causes zero zaps.
    Run: python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py --shock-floor"""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    B.ap("set:shockOn=true")
    B.ap("set:shockFloorsEnabled=true")
    site = (AX0 - 2, AZ0 - 8, 30, 20)
    bat_pos = (AX0 + 2, AZ0 + 4)
    sw_pos = (AX0 + 4, AZ0 + 4)
    sf_cells = [(AX0 + 5 + i, AZ0 + 4) for i in range(4)]

    def stage():
        _park_colonists(B)   # in stage: a standing map is saved with its colonists parked, so a load walks nobody
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0;PowerConduit:%d,%d,0;PowerSwitch:%d,%d,0" % (
            bat_pos[0], bat_pos[1], AX0 + 3, AZ0 + 4, sw_pos[0], sw_pos[1]), faction="player")
        B.call("jawa/build_batch", ops=V.ops("RM_ShockFloor", sf_cells), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        bats = B.call("jawa/list_things", defName="Battery", rect="%d,%d,2,2" % bat_pos, limit=3).get("things") or []
        bat_id = (bats[0].get("id") or bats[0].get("thingId")) if bats else None
        if bat_id:
            B.call("jawa/battery_set", thing=bat_id, mode="setPct", value=1.0)
    if not _standing().stand(B, V, rows, "shock_floor", stage):
        return
    B.ticks(20)
    sf_live = B.ap("shockfloor")
    V.row(rows, "SF1_live_floor_sparks", "PASS" if (sf_live.get("defExists") and sf_live.get("liveCells", 0) >= 4) else "FAIL", "MOD",
          {"shockfloor": sf_live})
    # One animal walks across live floor -> zapped and battery drains (no raid staged)
    z0, f0 = B.ap("zapstats"), _floor_zaps(B)
    b0 = B.call("jawa/list_things", defName="Battery", rect="%d,%d,2,2" % bat_pos, limit=1).get("things") or []
    sp = _spawn_one(B, "Muffalo", sf_cells[0], "none")
    B.ticks(16)
    z1, f1 = B.ap("zapstats"), _floor_zaps(B)
    b1 = B.call("jawa/list_things", defName="Battery", rect="%d,%d,2,2" % bat_pos, limit=1).get("things") or []
    zapped_live = _zaps_rose(f0, f1)
    V.row(rows, "SF1_live_floor_zaps_crosser", *_counted_or(f0, f1, _spawned_or(sp, "PASS" if zapped_live else "FAIL")),
          {"floorZapsBefore": f0, "floorZapsAfter": f1, "before": z0, "after": z1, "spawn": sp, "batBefore": b0, "batAfter": b1})
    # Open power switch (or disable shockFloorsEnabled) -> dead floor causes zero zaps
    B.ap("set:shockFloorsEnabled=false")
    B.ticks(8)
    sf_dead = B.ap("shockfloor")
    z2, f2 = B.ap("zapstats"), _floor_zaps(B)
    sp2 = _spawn_one(B, "Muffalo", sf_cells[2], "none")
    B.ticks(16)
    z3, f3 = B.ap("zapstats"), _floor_zaps(B)
    dead_ok = sf_dead.get("liveCells", -1) == 0 and _zaps_same(f2, f3)
    V.row(rows, "SF1_dead_floor_harmless", *_counted_or(f2, f3, _spawned_or(sp2, "PASS" if dead_ok else "FAIL")),
          {"shockfloor_dead": sf_dead, "floorZapsBefore": f2, "floorZapsAfter": f3, "before": z2, "after": z3, "spawn": sp2})
    # Unpowered floor (shock floors enabled, the in-line switch opened: the floor's net has no battery) -> no live cell
    # (no spark) and zero shock-floor zaps. PF_G_DEAD_FLOOR_ZAPS (powered ignored in RebuildShockFloorContacts) leaves the
    # unpowered floor live and sparking while its zap path still refuses: liveCells is the reading that sees it
    # (planted alone on ArchSmall, 2026-12-10).
    # SF1_dead_floor_harmless reaches a dead floor through the setting only, so a rule that ignored grid power was never
    # seen live (blind cycle 1 plant PF_G_DEAD_FLOOR_ZAPS; visit 1, 2026-12-10)
    B.ap("set:shockFloorsEnabled=true")
    fl = B.probe("flick:%d,%d=off" % sw_pos)
    B.ticks(8)
    V.VC.remove_intruders(B)
    sf_unp = B.ap("shockfloor")             # the open switch leaves the floor's net with no power: no live cell, no spark
    z4, f4 = B.ap("zapstats"), _floor_zaps(B)
    sp3 = _spawn_one(B, "Muffalo", sf_cells[1], "none")
    B.ticks(16)
    z5, f5 = B.ap("zapstats"), _floor_zaps(B)
    B.probe("flick:%d,%d=on" % sw_pos)
    if not (isinstance(fl, dict) and fl.get("success") and fl.get("on") is False):
        V.row(rows, "SF1_unpowered_floor_harmless", "UNMEASURED", "HARNESS", {"flick": fl})
    else:
        V.row(rows, "SF1_unpowered_floor_harmless", *_counted_or(f4, f5, _spawned_or(sp3, "PASS" if (_zaps_same(f4, f5) and (sf_unp or {}).get("liveCells", -1) == 0) else "FAIL")),
              {"flick": fl, "shockfloor_unpowered": sf_unp, "floorZapsBefore": f4, "floorZapsAfter": f5, "before": z4, "after": z5,
               "spawn": sp3})
    lg1 = B.call("rimbridge/list_logs", limit=50, minimumLevel="error").get("logs") or []
    errs = [e for e in lg1 if (e.get("Sequence") or 0) > base]
    V.row(rows, "SF1_no_log_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": len(errs)})
    B.ap("defaults")


def zap_row(before, after, counter, outcome, words, name, spared=()):
    """One ZB1 crossing: (status, detail). PASS when the zap counter of this body moved, the last zap is this body's
    outcome, the message names the pawn and says what happened, and no counter in spared moved (a forbidden effect: a
    mechanoid or a very large animal knocked out, a healthy colonist killed). No zap at all is FAIL (the opportunity
    was valid: the pawn stood on a live shock cell of a fallen wire)."""
    b, a = before or {}, after or {}
    moved = (a.get(counter) or 0) > (b.get(counter) or 0)
    msg = a.get("lastMessage") or ""
    forbidden = [c for c in spared if (a.get(c) or 0) > (b.get(c) or 0)]
    ok = moved and a.get("lastOutcome") == outcome and words in msg and (not name or name in msg) and not forbidden
    return ("PASS" if ok else "FAIL"), {"before": b, "after": a, "counter": counter, "want": outcome, "name": name,
                                        "forbidden": forbidden}


def ZB1_zap_bodies_and_messages(B, rows):
    """0.4.0 sc_zap_bodies_live (bars zap_reads_the_body, zap_tells_the_player). Kind A. Small list, no raid. The bar's
    bodies each cross a LIVE FALLEN WIRE (the bar: "each cross a live wire"): two masts 12 cells apart, the first fed by
    a full battery, the second killed, so the first holds a live fallen wire whose shock cells the aerial census lists.
    One pawn at a time is spawned on a shock cell of its own and read after 6 ticks (the shock check runs every 4):
    a weak-heart colonist (vanilla HeartArteryBlockage on the heart, added before any tick) dies of a heart attack;
    a healthy colonist is thrown back, knocked out and burned; a mechanoid is EMP-stunned, not knocked out; a very
    large animal (elephant) is staggered and burned, not knocked out. Each message names the pawn and the outcome.
    A pawn still standing after its read vanishes (jawa/pawn_force_incapacitate vanish) so a re-zap cannot overwrite
    the next pawn's message. Minimum force: the pawn is placed on the cell (step 1); walking it there would test the
    pathing, not the zap, and the zap rule decides nothing about how the pawn arrived.
    Repaired 2026-12-10 (visit 1, SITE): the scene before stood the bodies on a shock floor built over conduit cells
    and read no zap at all; it never staged the weak-heart colonist.
    Run: python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py --zap-bodies"""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    # the known-bad state for the scene's own red reading: GSS_PLANT_ZAP=shockoff stages the same wire with the shock
    # switch off, so no body is zapped and every crossing row must read FAIL
    plant = os.environ.get("GSS_PLANT_ZAP", "")
    B.ap("set:shockOn=%s" % ("false" if plant == "shockoff" else "true"))
    site = (AX0 - 2, AZ0 - 10, 46, 32)
    m1, m2 = (AX0 + 2, AZ0 + 5), (AX0 + 14, AZ0 + 5)

    def stage():
        _park_colonists(B)   # in stage: a standing map is saved with its colonists parked, so a load walks nobody
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (AX0 + 1, AZ0 + 5), faction="player")
        B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [m1, m2]), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % (AX0 + 1, AZ0 + 5), limit=3).get("things") or []:
            B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
        B.ticks(4)
    if not _standing().stand(B, V, rows, "zap_bodies", stage):
        return
    ab = anchors_by_pos(B.ap("census"))
    if m1 in ab and m2 in ab and not any(l.get("other") == ab[m2]["id"] and l.get("state") == "Up" for l in ab[m1].get("links") or []):
        B.ap("link:%d,%d" % (ab[m1]["id"], ab[m2]["id"]))
    B.ticks(3)
    if m2 in ab:
        B.ap("kill:%d" % ab[m2]["id"])
    B.ticks(4)
    B.ap("poll")
    B.ticks(8)
    c1 = B.ap("census")
    a1 = anchors_by_pos(c1).get(m1) or {}
    cells = sorted({tuple(x) for x in c1.get("shockCellList") or []}, key=lambda c: (abs(c[0] - m1[0]) + abs(c[1] - m1[1]), c))
    picks = []
    for c in cells:   # four cells at least 2 apart (a knocked-back pawn lands near its own cell, never on the next)
        if all(abs(c[0] - p[0]) + abs(c[1] - p[1]) >= 3 for p in picks):
            picks.append(c)
    staged = a1.get("fallenLive") is True and len(picks) >= 4
    V.row(rows, "ZB1_staged", "PASS" if staged else "UNMEASURED", "HARNESS" if staged else "SITE",
          {"fallenLive": a1.get("fallenLive"), "shockCells": len(cells), "picks": picks[:4]})
    if not staged:
        return
    bodies = (("ZB1_weak_heart_dies", "Colonist", "kills", "HeartAttackDeath", "weak heart gave out", ("knockouts",), True),
              ("ZB1_human_knockout_and_message", "Colonist", "knockouts", "KnockbackAndKnockout", "knocked out", ("kills",), False),
              ("ZB1_mechanoid_emp_stun", "Mech_Lifter", "empStuns", "EmpStun", "EMP-stunned", ("knockouts", "kills"), False),
              ("ZB1_large_animal_staggers", "Elephant", "staggers", "StaggerAndBurn", "staggered", ("knockouts", "kills"), False))
    for (rid, kind, counter, outcome, words, spared, weak), cell in zip(bodies, picks):
        # wild animals wander onto the live wire and are downed in the same ticks (visit 1, 2026-12-10: a muffalo's 'downed'
        # beside the weak heart's death stopped the clock): the whole map is cleared of wildlife and strangers before each body
        V.VC.remove_intruders(B)
        sp = _spawn_one(B, kind, cell, "player")
        pawn = ((sp.get("pawns") or [{}])[0] or {}) if isinstance(sp, dict) else {}
        hed = None
        if not weak and pawn.get("id") and kind != "Mech_Lifter":
            # a random colonist or animal can be generated with a chronic heart condition (an older pawn's artery
            # blockage), which the mod rightly reads as a weak heart: the healthy body is healed first (visit 1, 2026-12-10:
            # colonist Skissor, no hediff staged, died "weak heart gave out")
            hed = B.call("jawa/pawn_health", pawn=pawn["id"], action="healAll", confirmDestructive=True)
            if not (isinstance(hed, dict) and hed.get("success")):
                V.row(rows, rid, "UNMEASURED", "HARNESS", {"spawn": sp, "heal": hed})
                continue
        if weak and pawn.get("id"):
            hed = B.call("jawa/pawn_health", pawn=pawn["id"], action="add", hediff="HeartArteryBlockage", bodyPart="Heart")
            if not (isinstance(hed, dict) and hed.get("success")):
                V.row(rows, rid, "UNMEASURED", "HARNESS", {"spawn": sp, "hediff": hed})
                continue
        got = (B.call("jawa/pawn_get", pawn=pawn.get("id")).get("pawns") or [{}])[0] if pawn.get("id") else {}
        before_hediffs = [[h.get("def"), h.get("part")] for h in (got or {}).get("hediffs") or []]
        z0 = B.ap("zapstats")
        # the zap downs, hurts or (weak heart) kills THIS pawn by design: the clock governor resumes past a stop on it and
        # on nobody else (clockgate.expected_disturbance; any other pawn hurt or dead still stops the run)
        cg = V.VC._clockgate()
        mine = cg._thing_number(pawn.get("id"))
        with cg.expected_disturbance("ZB1 %s zapped by the wire" % kind,
                                     lambda t, n=mine: n is not None and cg._thing_number(t.get("subjectId")) == n
                                     and t.get("kind") in ("death", "downed", "hurt")):
            B.ticks(6)
        z1 = B.ap("zapstats")
        st, d = zap_row(z0, z1, counter, outcome, words, pawn.get("name"), spared)
        d.update(spawn={"id": pawn.get("id"), "name": pawn.get("name"), "at": list(cell), "age": (got or {}).get("ageBiologicalYears")},
                 hediff=hed if weak else None, healed=(hed or {}).get("removed") if not weak else None, hediffsBefore=before_hediffs)
        V.row(rows, rid, *_spawned_or(sp, st), d)
        if pawn.get("id"):   # every scene pawn leaves (a live one would be zapped again; a corpse vanishes or stays inert)
            B.call("jawa/pawn_force_incapacitate", pawn=pawn["id"], action="vanish")
    lg1 = B.call("rimbridge/list_logs", limit=50, minimumLevel="error").get("logs") or []
    errs = [e for e in lg1 if (e.get("Sequence") or 0) > base]
    V.row(rows, "ZB1_no_log_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": len(errs)})
    B.ap("defaults")


def _cross_span(d, vx, vz):
    """AerialMath.CrossSpanWind: the wind (vx, vz) on the span's ground normal n = (-dz, dx); its sign is the way the span leans."""
    n = math.hypot(d[0], d[1])
    return 0.0 if n < 1e-9 else (-d[1] / n) * vx + (d[0] / n) * vz


def IW1_wires_lean_with_ignition_wind(B, rows):
    """0.4.0 sc_ignition_wind_sway_live (bar wires_lean_with_ignition_wind). Kind A. Joint GimmeSomeSlack+Ignition
    small list, a map with no other span (the lean read, lastSpanLean, is the last span drawn in view). One span at a
    bearing of about 80 degrees; Ignition's own test fixture RM_IgnitionFixture_WindScript_Turn forces the weather wind
    through its Wind contract: bearing 30 (+0..+1200), true calm (+2400..+3200), bearing 130 (+3600..). The cross-span
    components of bearings 30 and 130 have opposite signs on this span. Reads at +600, +2800 and +4000: the span leans
    the way AerialMath.CrossSpanWind of Ignition's wind says (dir from the owning, lower-id anchor), the lean reverses
    between the two bearings, and the span hangs still in calm; IgnitionLawAvailable is read too.
    The first form of this scene read only that the Ignition binding answered (visit 1 of 0.4.0, 2026-12-10: no row read
    a lean; HARNESS). Known-bad state for its red: GSS_PLANT_IW=swayoff (wire sway off: no span leans).
    Run: python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py --ignition-wind"""
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    B.ap("defaults")
    B.ap("set:autoLink=false")
    B.ap("set:wireWorkIsJob=false")
    B.ap("set:sway=Off" if os.environ.get("GSS_PLANT_IW") == "swayoff" else "set:sway=CPU")   # CPU: always sway (WireSwayMode)
    site = (AX0 - 2, AZ0 - 8, 28, 24)
    p1, p2 = (AX0 + 2, AZ0), (AX0 + 4, AZ0 + 11)               # bearing atan2(11, 2) = 79.7 deg

    def stage():
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [p1, p2]), faction="player")
        B.call("jawa/map_commit")
        B.ticks(4)
    if not _standing().stand(B, V, rows, "ignition_wind", stage):
        return
    ab = anchors_by_pos(B.ap("census"))
    if p1 not in ab or p2 not in ab:
        V.row(rows, "IW1_staged", "UNMEASURED", "SITE", {"anchors": sorted(ab), "want": [p1, p2]})
        return
    B.ap("link:%d,%d" % (ab[p1]["id"], ab[p2]["id"]))
    B.ticks(6)
    others = [a for a in (B.ap("census").get("anchors") or []) if a.get("links") and (a.get("x"), a.get("z")) not in (p1, p2)]
    own, oth = (p1, p2) if ab[p1]["id"] < ab[p2]["id"] else (p2, p1)
    d = (oth[0] - own[0], oth[1] - own[1])
    V.frame_fit(B, (min(p1[0], p2[0]) - 2, min(p1[1], p2[1]) - 1, 8, 14))
    fx = (AX0 + 20, AZ0 + 12)
    fb = B.call("jawa/build_batch", ops="RM_IgnitionFixture_WindScript_Turn:%d,%d,0" % fx, faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    placed = [t for t in B.call("jawa/list_things", defName="RM_IgnitionFixture_WindScript_Turn", rect="%d,%d,1,1" % fx, limit=2).get("things") or []]
    iw = B.ap("ignitionwind")
    V.row(rows, "IW1_ignition_bridge_bound", "PASS" if (iw.get("available") and iw.get("ignitionLawAvailable")) else "FAIL", "MOD",
          {"ignitionwind": iw})
    if others or not placed:
        V.row(rows, "IW1_staged", "UNMEASURED", "SITE", {"why": "another span stands on the map (the lean read is the last span drawn)" if others
                                                          else "the wind fixture was not placed", "others": [(a.get("x"), a.get("z")) for a in others][:6], "fixture": fb})
        B.ap("defaults")
        return
    reads = {}
    for name, at in (("bearing30", 600), ("calm", 2800), ("bearing130", 4000)):
        B.ticks(at - sum(r["_dt"] for r in reads.values()))
        r = B.ap("spanlean")
        r["_dt"] = at - sum(x["_dt"] for x in reads.values())
        r["cross"] = _cross_span(d, r.get("vx") or 0.0, r.get("vz") or 0.0)
        reads[name] = r
    a, c, z = reads["bearing30"], reads["bearing130"], reads["calm"]
    sgn = lambda v: (v > 1e-6) - (v < -1e-6)
    lean_ok = all(sgn(r.get("lastSpanLean") or 0.0) != 0 and sgn(r.get("lastSpanLean") or 0.0) == sgn(r["cross"]) for r in (a, c)) and \
        sgn(a.get("lastSpanLean") or 0.0) == -sgn(c.get("lastSpanLean") or 0.0)
    forced = sgn(a["cross"]) == -sgn(c["cross"]) != 0
    ev = {"dir": d, "owner": own, "reads": reads}
    V.row(rows, "IW1_lean_follows_ignition_bearing", ("PASS" if lean_ok else "FAIL") if forced else "UNMEASURED", "MOD" if forced else "SITE",
          dict(ev, why=None if forced else "Ignition's wind did not take the two forced bearings: no valid opportunity"))
    calm_ok = z.get("calm") is True and abs(z.get("lastSpanLean") or 0.0) <= 1e-6
    V.row(rows, "IW1_calm_hangs_still", ("PASS" if calm_ok else "FAIL") if z.get("calm") is True else "UNMEASURED",
          "MOD" if z.get("calm") is True else "SITE", ev)
    lg1 = B.call("rimbridge/list_logs", limit=50, minimumLevel="error").get("logs") or []
    errs = [e for e in lg1 if (e.get("Sequence") or 0) > base]
    V.row(rows, "IW1_no_log_errors", "PASS" if not errs else "FAIL", "MOD", {"errors": len(errs)})
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % fx, categories="All")     # the fixture unregisters its forcing
    B.ap("defaults")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--flips", action="store_true", help="only the M20 settings-flip rows (short)")
    ap.add_argument("--fallen-curve", action="store_true", help="0.3.0 sc_fallen_wire_curve_look: FW_fallen_wire_curves_on_open_ground only")
    ap.add_argument("--wire-jobs", action="store_true", help="0.4.0 sc_wire_jobs_live: WJ1_link_unlink_retract_jobs")
    ap.add_argument("--electrified-liquid", action="store_true", help="0.4.0 sc_electrified_liquid_live: EL1_live_wire_in_water_and_sea")
    ap.add_argument("--shock-floor", action="store_true", help="0.4.0 sc_shock_floor_live: SF1_shock_floor_live_and_dead")
    ap.add_argument("--zap-bodies", action="store_true", help="0.4.0 sc_zap_bodies_live: ZB1_zap_bodies_and_messages")
    ap.add_argument("--ignition-wind", action="store_true", help="0.4.0 sc_ignition_wind_sway_live: IW1_wires_lean_with_ignition_wind")
    ap.add_argument("--wire-clicks", choices=("severed", "lone"), help="station 48 regression on a disposable map")
    ap.add_argument("--kinetic-damage", default="kinetic", metavar="DEF",
                    help="M22 blast selector: synthetic kinetic by default; pass a registered defName for cross-mod proof")
    ap.add_argument("--save-load", default=None, metavar="NAME")
    ap.add_argument("--removal-check", default=None, metavar="NAME")
    ap.add_argument("--merge", nargs="+", default=None, metavar="OUT IN")
    ap.add_argument("--theft", choices=("catch", "day", "stop"), default=None,
                    help="POWER_THEFT A2/A3 in phases sharing one --out (day/stop resume until done)")
    ap.add_argument("--origin", default=None, metavar="X,Z", help="--theft catch: scene origin (default 20,20)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--standing", action="store_true",
                    help="load the scene's standing save GSS_STAND_<scene> instead of building its site (northstar/standing.py)")
    ap.add_argument("--make-standing", action="store_true",
                    help="build the site on the map in hand (load the calm site first) and save it as GSS_STAND_<scene>")
    a = ap.parse_args(argv)
    if a.standing or a.make_standing:
        os.environ["GSS_STANDING"] = "use" if a.standing else "make"
    if a.wire_clicks:
        try:
            origin_x, origin_z = (int(v) for v in (a.origin or "150,150").split(","))
        except ValueError:
            ap.error("--origin must be X,Z")
        rows = []
        wire_clicks(A(), rows, a.wire_clicks, (origin_x, origin_z))
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump({"scene": a.wire_clicks, "rows": rows}, f, indent=1)
        statuses = {r["status"] for r in rows}
        return 1 if "FAIL" in statuses else 0 if statuses == {"PASS"} else 2
    if a.merge:
        return merge(a.merge[0], a.merge[1:])
    if a.theft:
        res = run_theft(a)
    elif a.save_load:
        res = run_save_load(a)
    elif a.removal_check:
        res = run_removal_check(a)
    elif a.flips:
        res = run_flips(a)
    elif a.fallen_curve:
        rows = []
        res = {"mod": V.MOD, "mode": "fallen_curve", "script": "validation_aerial.py --fallen-curve", "rows": rows,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        FW_fallen_wire_curves_on_open_ground(A(), rows)
    elif a.wire_jobs:
        rows = []
        res = {"mod": V.MOD, "mode": "wire_jobs", "script": "validation_aerial.py --wire-jobs", "rows": rows,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        WJ1_link_unlink_retract_jobs(A(), rows)
    elif a.electrified_liquid:
        rows = []
        res = {"mod": V.MOD, "mode": "electrified_liquid", "script": "validation_aerial.py --electrified-liquid", "rows": rows,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        EL1_live_wire_in_water_and_sea(A(), rows)
    elif a.shock_floor:
        rows = []
        res = {"mod": V.MOD, "mode": "shock_floor", "script": "validation_aerial.py --shock-floor", "rows": rows,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        SF1_shock_floor_live_and_dead(A(), rows)
    elif a.zap_bodies:
        rows = []
        res = {"mod": V.MOD, "mode": "zap_bodies", "script": "validation_aerial.py --zap-bodies", "rows": rows,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        ZB1_zap_bodies_and_messages(A(), rows)
    elif a.ignition_wind:
        rows = []
        res = {"mod": V.MOD, "mode": "ignition_wind", "script": "validation_aerial.py --ignition-wind", "rows": rows,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        IW1_wires_lean_with_ignition_wind(A(), rows)
    elif a.live:
        res = run_live(a)
    else:
        ap.print_help()
        return 2
    os.makedirs(os.path.join(HERE, "northstar"), exist_ok=True)
    out = a.out or os.path.join(HERE, "northstar", "validation_aerial_%s_%s.json" % (res["mode"], time.strftime("%Y%m%dT%H%M%S")))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=str)
    t = {}
    for r in res["rows"]:
        t[r["status"]] = t.get(r["status"], 0) + 1
    print("aerial %s: %s -> %s" % (res["mode"], t, out))
    return 0 if not res.get("aborted") and not t.get("FAIL") and not t.get("UNMEASURED") else 1


if __name__ == "__main__":
    sys.exit(main())
