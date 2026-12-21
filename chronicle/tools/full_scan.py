#!/usr/bin/env python3
"""The chronicle's full scan: every record of the calibration draw's pool rated once on the frozen form (FORM.md),
Gemini the reader of all, GPT the second reader of a fixed tenth (FABLE_ASSESSMENT.md, followed on the owner's
authority, 2026-12-13). A resumable batch: a stored rating is never asked again, a stop loses nothing.

  python3 chronicle/tools/full_scan.py pool     freeze the 4,226 records of draw.json's pool -> full_scan/pool.json
  python3 chronicle/tools/full_scan.py tenth    draw GPT's tenth by fixed seed, by span -> full_scan/gpt_tenth.json
  python3 chronicle/tools/full_scan.py status   one line per reader: done, quote faults, failed, left, rate per hour
  python3 chronicle/tools/full_scan.py launch   start the scan as the systemd user unit rm-chronicle-scan
  python3 chronicle/tools/full_scan.py run      the unit's payload (both readers, one thread each)

Where things land: chronicle/record/full_scan/<reader>/<record>.json, committed by the run itself with ./publish
every COMMIT_EVERY new files or COMMIT_EVERY_S seconds, and at its start (what a stopped run left).
Per record: the prompt is rate_records.build_prompt (the form, then the record with line numbers). The answer's
every quote (the four moods' and the `quotes` list) is checked against the record with agreement.quote_check; a
quote that is not in the record word for word is named back to the reader and the whole form asked again, at most
MAX_REASKS times. States in each file: good (no quote missing), quote_fault (a quote still missing after the
re-asks; kept, never asked again), door_error (the door gave no answer: no try spent, asked again), failed (no
readable JSON in MAX_ANSWER_TRIES answers; never asked again).
Accounts: before every batch the reader's account is asked (`./acct can-use agy` for Gemini, `codex` for GPT); a
refusal is a wait of GATE_POLL_S and a new ask. `./pipe off family:chronicle_scan` ends the run at the next batch.
Gemini also waits while its five-hour window (the door's own quota log) is under FIVE_HOUR_FLOOR_PCT.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(REPO, "src", "RimMandrake", "rimflow"))     # control.py, appended: shadows nothing
sys.path.append(os.path.join(REPO, "src", "RimMandrake", "Utils"))       # time_budget.py
import agreement as AG  # noqa: E402  quote_check, the one quote rule of the chronicle
import rate_records as RR  # noqa: E402  build_prompt, extract_json, CALL_DEADLINE_S

OUT = os.path.join(REPO, "chronicle", "record", "full_scan")
DRAW = os.path.join(REPO, "chronicle", "record", "calibration", "draw.json")
UNIT = "rm-chronicle-scan"
FAMILY = "chronicle_scan"
FORM_VERSION = 1
TENTH_SEED = 20261213               # the calibration draw's seed; fixed, so the tenth is the same on every machine
# The pool of draw.json (made 2026-12-13 13:16 PST): the conversation records at its commit, less one that a landing
# replayed into that commit after the draw ran. `pool` checks the result against draw.json's per-span counts.
POOL_REV = "9c1b923357"
POOL_EXCLUDE = ("2026-12-13-2113-aab2a478",)
GEMINI_DOOR = os.path.expanduser("~/dev/Dispatch/providers/antigravity/bin/consult_gemini.py")
GPT_DOOR = os.path.join(REPO, "src", "RimMandrake", "Utils", "gpt_consult.py")
# Each limit names its danger.
# MAX_REASKS guards a reader that misquotes every time: each re-ask is a full paid call. Evidence: on the 30
# calibration records Gemini and GPT changed 0 of about 120 quotes each and Sonnet 3 of 63; a re-ask is rare, and two
# that both miss mean the reader will not copy that line, so the rating is kept marked quote_fault.
MAX_REASKS = 2
# MAX_ANSWER_TRIES guards a record whose answers never hold the form's JSON: each try is a paid call. Evidence: 0 of
# 90 calibration answers lacked the JSON.
MAX_ANSWER_TRIES = 3
# GATE_POLL_S is a pace, not an end: how long a refused gate waits before it asks again (the plan's own pass reads
# the meters about every 5 minutes, `./acct status` "measured, N min old").
GATE_POLL_S = 600
# FIVE_HOUR_FLOOR_PCT guards the other Gemini users (the outside reviewer, Gemini consults): a burst that empties the
# Gemini five-hour window refuses them for hours, and `./acct can-use agy` reads the weekly meter only. Evidence: the
# 30 calibration records took 1.8 points of that window (quota.jsonl, 2026-12-13 13:16-13:30 PST).
FIVE_HOUR_FLOOR_PCT = 40
# DOOR_ERRORS_BACKOFF guards a broken door (signed out, usage limit) burning through the pool: after this many door
# errors in a row the reader waits BACKOFF_S. A door error spends no try of the record.
DOOR_ERRORS_BACKOFF = 3
BACKOFF_S = 1800
COMMIT_EVERY = 100
COMMIT_EVERY_S = 1800            # half of seat_dirt.STALE_MIN: the rest is the wait for the next rating and the publish
RATE_WINDOW_S = 3 * 3600            # status: the rate per hour is over the ratings of the last three hours
RATE_MIN = 5
LOG_LOCK = threading.Lock()
COMMIT_LOCK = threading.Lock()


def log(*a):
    with LOG_LOCK:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def scratch():
    """the scan's own scratch folder under the agent storage root (prompt copies, the heartbeat); never committed."""
    p = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                       capture_output=True, text=True, check=True)
    d = os.path.join(p.stdout.strip(), "scratch", "chronicle_full_scan")
    os.makedirs(d, exist_ok=True)
    return d


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, doc):
    """atomic: written beside the scratch folder's tmp name, then renamed, so ./publish never takes half a file and
    the ratings folder never holds a .tmp."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = os.path.join(os.path.dirname(os.path.dirname(path)), ".%s.%d.%d.tmp" % (
        os.path.basename(path), os.getpid(), threading.get_ident()))
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------------- the pool and the tenth

def cmd_pool(a):
    import draw_sample as DS
    draw = load_json(DRAW)
    at = set(subprocess.run(["git", "-C", REPO, "ls-tree", "--name-only", POOL_REV, "conversations/"],
                            capture_output=True, text=True, check=True).stdout.split())
    recs, _ = DS.pool(REPO)
    keep = [r for r in recs if r["path"] in at and os.path.basename(r["path"])[:-3] not in POOL_EXCLUDE]
    by = {}
    for r in keep:
        by[str(r["span"])] = by.get(str(r["span"]), 0) + 1
    if len(keep) != draw["pool"] or by != draw["pool_by_span"]:
        raise SystemExit("REFUSED: the pool does not match draw.json: %d records %s, draw.json %d %s"
                         % (len(keep), by, draw["pool"], draw["pool_by_span"]))
    doc = {"made_by": "chronicle/tools/full_scan.py pool", "rev": POOL_REV, "exclude": list(POOL_EXCLUDE),
           "count": len(keep), "by_span": by,
           "records": [{"id": os.path.basename(r["path"])[:-3], "path": r["path"], "span": r["span"]}
                       for r in sorted(keep, key=lambda r: r["path"])]}
    write_json(os.path.join(OUT, "pool.json"), doc)
    print("pool: %d records, by span %s -> %s" % (len(keep), by, os.path.join(OUT, "pool.json")))


def draw_tenth(pool, seed):
    """a tenth of each span (rounded half up), drawn with `seed` from the span's records in path order -> [id]."""
    rng = random.Random(seed)
    by = {}
    for r in pool:
        by.setdefault(r["span"], []).append(r["id"])
    out = []
    for s in sorted(by):
        ids = sorted(by[s])
        out.extend(sorted(rng.sample(ids, int(len(ids) * 0.1 + 0.5))))
    return out


def cmd_tenth(a):
    pool = load_pool()
    ids = draw_tenth(pool, TENTH_SEED)
    write_json(os.path.join(OUT, "gpt_tenth.json"), {
        "made_by": "chronicle/tools/full_scan.py tenth", "seed": TENTH_SEED, "count": len(ids), "records": ids})
    print("gpt tenth: %d of %d records -> %s" % (len(ids), len(pool), os.path.join(OUT, "gpt_tenth.json")))


def load_pool():
    return load_json(os.path.join(OUT, "pool.json"))["records"]


def records_for(reader):
    pool = load_pool()
    if reader == "gemini":
        return pool
    tenth = set(load_json(os.path.join(OUT, "gpt_tenth.json"))["records"])
    return [r for r in pool if r["id"] in tenth]


# ------------------------------------------------------------------------------------------------- the two doors

def door_gemini(prompt, rid, attempt, tmpdir):
    """Dispatch's Gemini door (agy), run here on Archmagi, the prompt attached. The attempt number is in the ask, so
    a re-ask is never the identical packet that the door refuses to send twice. --resend: this door is called only for a
    record with no stored answer, so a packet that Dispatch's ledger holds as sent had its answer lost (a run that died
    with the call in flight) and must go again; without the flag the door refuses it for ever."""
    pf = os.path.join(tmpdir, "%s.a%d.txt" % (rid, attempt))
    with open(pf, "w", encoding="utf-8") as fh:
        fh.write(prompt)
    ask = ("Rate the conversation record in the attached file %s exactly as its own instructions say "
           "(attempt %d). Answer with the one JSON object only." % (os.path.basename(pf), attempt))
    cmd = [sys.executable, GEMINI_DOOR, ask, "--attach", pf, "--kind", "other", "--trigger", "user_asked",
           "--resend", "--deadline", str(RR.CALL_DEADLINE_S)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=RR.CALL_DEADLINE_S + 300, cwd=REPO)
    finally:
        os.remove(pf)
    m = re.findall(r"(gemini-[a-z0-9.\-]+)", p.stderr)
    return p.returncode, p.stdout, (m[-1] if m else None), p.stderr[-2000:]


def door_gpt(prompt, rid, attempt, tmpdir):
    """the one Codex door (gpt_consult.py, Dispatch): it asks `./acct can-use codex` itself and exits 4 at the line."""
    pf = os.path.join(tmpdir, "%s.a%d.gpt.txt" % (rid, attempt))
    out = os.path.join(tmpdir, "%s.a%d.gpt.out.md" % (rid, attempt))
    with open(pf, "w", encoding="utf-8") as fh:
        fh.write(prompt)
    cmd = [sys.executable, GPT_DOOR, "--prompt-file", pf, "--lockdown", "--out", out,
           "--round", "chronicle_full_scan_v1", "--timeout", str(RR.CALL_DEADLINE_S)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=RR.CALL_DEADLINE_S + 300, cwd=REPO)
        raw = read_text(out) if os.path.exists(out) else ""
    finally:
        for f in (pf, out):
            if os.path.exists(f):
                os.remove(f)
    m = re.findall(r"model[=: ]+([A-Za-z0-9_.\-]+)", p.stderr)
    return p.returncode, (raw if p.returncode == 0 else ""), (m[-1] if m else None), p.stderr[-2000:]


DOORS = {"gemini": door_gemini, "gpt": door_gpt}
ACCOUNT = {"gemini": "agy", "gpt": "codex"}


# ------------------------------------------------------------------------------------------------ one record

def check_quotes(rating, lines):
    """every quote of the answer against the record -> ({at_line, elsewhere, not_found, empty}, [missing quotes])."""
    counts = {"at_line": 0, "elsewhere": 0, "not_found": 0, "empty": 0}
    missing = []
    moods = rating.get("moods") if isinstance(rating.get("moods"), dict) else {}
    pairs = [("mood " + k, m.get("quote"), m.get("line")) for k, m in moods.items()
             if isinstance(m, dict) and (m.get("level") or 0) >= 1]
    pairs += [("quote", q.get("text"), q.get("line")) for q in (rating.get("quotes") or []) if isinstance(q, dict)]
    for field, text, line in pairs:
        v = AG.quote_check(lines, text, line)
        counts[v] += 1
        if v == "not_found":
            missing.append({"field": field, "text": text, "line": line})
    return counts, missing


def reask_note(missing):
    lines = ["", "=== A NOTE ON YOUR EARLIER ANSWER TO THIS RECORD ===",
             "These quotes in your earlier answer are not in the record word for word:"]
    lines += ['- %s, line %s: "%s"' % (m["field"], m["line"], m["text"]) for m in missing]
    lines += ["Answer the whole form again. Copy every quote exactly as the record has it, letter for letter, "
              "with its own line number.", ""]
    return "\n".join(lines)


def rate_record(reader, rec, repo, out, tmpdir, door):
    """Rate one record with one reader, resumably. -> good | quote_fault | door_error | unreadable | failed | kept."""
    rid = rec["id"]
    dest = os.path.join(out, reader, rid + ".json")
    doc = None
    if os.path.exists(dest):
        doc = load_json(dest)
        if doc.get("reader") == reader and doc.get("form_version") == FORM_VERSION and (
                doc.get("state") in ("good", "quote_fault", "failed")):
            return "kept"
    text = read_text(os.path.join(repo, rec["path"]))
    lines = text.split("\n")
    doc = doc or {"reader": reader, "record": rid, "record_path": rec["path"], "span": rec.get("span"),
                  "form_version": FORM_VERSION, "answer_tries": 0, "reasks": 0, "attempts": []}
    doc["record_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    base = build_prompt(lines, rec["path"])
    note = ""
    while True:
        prompt = base + note
        attempt = len(doc["attempts"]) + 1
        t0 = time.time()
        try:
            rc, raw, model, err = door(prompt, rid, attempt, tmpdir)
        except subprocess.TimeoutExpired:
            rc, raw, model, err = None, "", None, "UNMEASURED: the call passed its deadline (%d s)" % RR.CALL_DEADLINE_S
        at = {"attempt": attempt, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "seconds": round(time.time() - t0, 1),
              "exit": rc, "model": model, "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
              "reask": bool(note), "raw": raw}
        doc["attempts"].append(at)
        if rc != 0 or not (raw or "").strip():
            at["door_error"] = (err or "")[-2000:] or "exit %s with no answer" % rc
            doc["state"] = "door_error"
            write_json(dest, doc)
            return "door_error"
        try:
            rating = RR.extract_json(raw)
        except ValueError as e:
            at["parse_error"] = str(e)
            doc["answer_tries"] += 1
            doc["state"] = "failed" if doc["answer_tries"] >= MAX_ANSWER_TRIES else "unreadable"
            write_json(dest, doc)
            return doc["state"]
        counts, missing = check_quotes(rating, lines)
        at["quote_check"], at["not_found"] = counts, missing
        doc["answer_tries"] += 1
        if missing and doc["reasks"] < MAX_REASKS:
            doc["reasks"] += 1
            note = reask_note(missing)
            continue
        doc.update(rating=rating, model=model, quote_check=counts, rated_at=at["at"], seconds=at["seconds"],
                   state="quote_fault" if missing else "good")
        write_json(dest, doc)
        return doc["state"]


def build_prompt(lines, path):
    """rate_records.build_prompt's text, from lines already read (the quote check reads the same lines)."""
    numbered = "\n".join("%d|%s" % (i + 1, ln) for i, ln in enumerate(lines))
    return (RR.form_text() + "\n=== THE RECORD (file %s) ===\n" % os.path.basename(path) + numbered +
            "\n=== END OF THE RECORD ===\n\nNow answer with the one JSON object of the form.\n")


# ------------------------------------------------------------------------------------------------ the gate

def can_use(reader):
    """-> (yes, the plan's line). The account plan decides; a plan that cannot be read is a no (a wait). A GPT reading is
    no art: while Codex is held for art generation only (his order of 2026-12-20), the answer is no and the scan waits."""
    if reader == "gpt":
        import codex_art_only
        held = codex_art_only.refusal("other")
        if held:
            return False, held
    try:
        p = subprocess.run([os.path.join(REPO, "acct"), "can-use", ACCOUNT[reader]], capture_output=True, text=True,
                           timeout=300, cwd=REPO)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "COULD NOT LOOK: ./acct can-use %s: %s" % (ACCOUNT[reader], e)
    said = (p.stdout + p.stderr).strip().splitlines()
    said = said[-1] if said else "exit %d, nothing said" % p.returncode
    if p.returncode != 0:
        return False, said
    if reader == "gemini":
        pct = gemini_five_hour_pct()
        if pct is not None and pct < FIVE_HOUR_FLOOR_PCT:
            return False, "the Gemini five-hour window has %.0f%% left, under the scan's floor %d%%" % (
                pct, FIVE_HOUR_FLOOR_PCT)
    return True, said


def gemini_five_hour_pct():
    """the newest five-hour reading in the Gemini door's quota log, or None when it cannot be read."""
    try:
        sys.path.insert(0, os.path.dirname(GEMINI_DOOR))
        import consult_gemini as CG
        with open(CG.QUOTA_LOG, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 20000))
            tail = fh.read().decode("utf-8", "replace").splitlines()
        for ln in reversed(tail):
            try:
                q = (json.loads(ln).get("quota") or {}).get("gemini_models_five_hour") or {}
            except ValueError:
                continue
            if "pct" in q:
                return float(q["pct"])
    except Exception:       # a log that cannot be read leaves the decision to ./acct can-use alone
        return None
    return None


def pipe_off():
    """the control store's switch for this family, or None when it is on."""
    import control as C
    return C.blocked({"family": FAMILY})


def wait_for_room(reader, ask, off, sleep, say):
    """ask until the reader's account has room. -> True to go on, False when the family is switched off."""
    while True:
        why = off()
        if why:
            say(reader, "stopping: %s" % why)
            return False
        ok, line = ask(reader)
        if ok:
            return True
        say(reader, "waiting %d s: %s" % (GATE_POLL_S, line))
        sleep(GATE_POLL_S)


# ------------------------------------------------------------------------------------------------ the run

def commit(why, force=False, state={"n": 0, "t": time.time()}):
    """land the new rating files with ./publish (the run's own clone). Returns quietly when nothing is new."""
    with COMMIT_LOCK:
        state["n"] += 0 if force else 1
        if not force and state["n"] < COMMIT_EVERY and time.time() - state["t"] < COMMIT_EVERY_S:
            return
        st = subprocess.run(["git", "-C", REPO, "status", "--porcelain", "--untracked-files=all", "--",
                             "chronicle/record/full_scan"], capture_output=True, text=True).stdout.split("\n")
        new = [ln[3:].strip().strip('"') for ln in st if ln.strip()]
        new = [f for f in new if f.endswith(".json") and not os.path.basename(f).startswith(".")]
        state["n"], state["t"] = 0, time.time()
        if not new:
            return
        import time_budget as TB
        counts = {}
        for ln in new:
            parts = ln.split("/")
            counts[parts[3] if len(parts) > 4 else "other"] = counts.get(parts[3] if len(parts) > 4 else "other",
                                                                          0) + 1
        msg = ("chronicle full scan: %d rating file(s) (%s), %s" % (
            len(new), ", ".join("%s %d" % kv for kv in sorted(counts.items())), why))
        body = ("Written by %s (chronicle/tools/full_scan.py run). Per file: the reader's whole answer, every quote "
                "checked against its record, re-asked when a quote is missing.\n\nDirect: nothing; the scan's "
                "ratings are data" % UNIT)
        try:
            p = subprocess.run([os.path.join(REPO, "publish"), "-m", msg, "-m", body] + new,
                               capture_output=True, text=True, cwd=REPO, timeout=TB.PUBLISH_S)
            log("commit", "rc=%d" % p.returncode, msg, (p.stdout + p.stderr).strip().splitlines()[-1:])
        except subprocess.TimeoutExpired:
            log("commit", "UNMEASURED: ./publish passed time_budget.PUBLISH_S; the files stay for the next commit")


def heartbeat(reader, what):
    try:
        write_json(os.path.join(scratch(), "heartbeat_%s.json" % reader),
                   {"reader": reader, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "what": what})
    except Exception:
        pass


def say(reader, what):
    log(reader, what)
    heartbeat(reader, what)


def reader_loop(reader, jobs, gap, limit, tmpdir):
    recs = records_for(reader)
    done = {"good", "quote_fault", "failed"}

    def todo():
        left = []
        for r in recs:
            f = os.path.join(OUT, reader, r["id"] + ".json")
            if os.path.exists(f):
                try:
                    if load_json(f).get("state") in done:
                        continue
                except ValueError:
                    pass
            left.append(r)
        return left

    left = todo()[:limit or None]
    say(reader, "start: %d of %d records left, %d job(s)" % (len(left), len(recs), jobs))
    errors_in_row = 0
    door_errors = {}
    door = DOORS[reader]
    next_call_at = 0

    def paced_door(prompt, rid, attempt, tmpdir):
        nonlocal next_call_at
        delay = next_call_at - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        next_call_at = time.monotonic() + gap
        return door(prompt, rid, attempt, tmpdir)

    call = paced_door if reader == "gpt" and gap > 0 else door
    while left:
        if not wait_for_room(reader, can_use, pipe_off, time.sleep, say):
            return
        batch, left = left[:jobs * 4], left[jobs * 4:]
        with cf.ThreadPoolExecutor(max_workers=jobs) as ex:
            futs = {ex.submit(rate_record, reader, r, REPO, OUT, tmpdir, call): r for r in batch}
            for f in cf.as_completed(futs):
                r = futs[f]
                try:
                    what = f.result()
                except Exception as e:      # one record's fault is logged; the batch goes on
                    what = "error %s: %s" % (type(e).__name__, e)
                log(reader, r["id"], what)
                if what in ("door_error",) or what.startswith("error"):
                    errors_in_row += 1
                    door_errors[r["id"]] = door_errors.get(r["id"], 0) + 1
                    if door_errors[r["id"]] < DOOR_ERRORS_BACKOFF:
                        left.append(r)      # asked again later in this run; no try was spent
                    else:
                        say(reader, "%s: %d door errors; left for a later run" % (r["id"], door_errors[r["id"]]))
                else:
                    errors_in_row = 0
                    commit("%s rated %s" % (reader, r["id"]))
                    if what == "unreadable":
                        left.append(r)
        say(reader, "batch done; %d left in this run" % len(left))
        if errors_in_row >= DOOR_ERRORS_BACKOFF:
            say(reader, "%d door errors in a row: waiting %d s" % (errors_in_row, BACKOFF_S))
            time.sleep(BACKOFF_S)
            errors_in_row = 0
    say(reader, "finished: no record left for this reader")
    commit("%s finished" % reader, force=True)


def cmd_run(a):
    tmpdir = a.tmp or os.path.join(scratch(), "calls")
    os.makedirs(tmpdir, exist_ok=True)
    commit("what a stopped run left", force=True)
    threads = []
    for reader, jobs, gap in (("gemini", a.gemini_jobs, 0), ("gpt", 1, a.gpt_gap)):
        if reader in a.readers:
            t = threading.Thread(target=reader_loop, args=(reader, jobs, gap, a.limit, tmpdir), name=reader)
            t.start()
            threads.append(t)
    for t in threads:
        t.join()
    commit("the run's end", force=True)


def status_line(reader, recs, out, now=None):
    now = now or time.time()
    n = {"good": 0, "quote_fault": 0, "failed": 0}
    recent, door = [], 0
    for r in recs:
        f = os.path.join(out, reader, r["id"] + ".json")
        if not os.path.exists(f):
            continue
        try:
            d = load_json(f)
        except ValueError:
            continue
        door += d.get("state") == "door_error"
        if d.get("state") in n:
            n[d["state"]] += 1
            if d.get("state") != "failed" and now - os.path.getmtime(f) <= RATE_WINDOW_S:
                recent.append(os.path.getmtime(f))
    left = len(recs) - sum(n.values())
    # the rate over the time the recent ratings took (at most the window): a scan that began 30 minutes ago is not
    # spread over three hours. Fewer than RATE_MIN ratings give no rate: one rating has no span to divide by.
    span_s = min(RATE_WINDOW_S, now - min(recent)) if len(recent) >= RATE_MIN else 0
    rate = len(recent) / (span_s / 3600.0) if span_s > 0 else 0.0
    hours = ("%.0f h left at that rate" % (left / rate)) if rate else (
        "no rate yet (fewer than %d ratings in the last 3 h)" % RATE_MIN)
    return ("%s: done %d (quote faults %d), failed %d, left %d of %d (door errors %d), %.1f/h over the last 3 h, %s"
            % (reader, n["good"] + n["quote_fault"], n["quote_fault"], n["failed"], left, len(recs), door, rate,
               hours))


def cmd_status(a):
    for reader in ("gemini", "gpt"):
        hb = os.path.join(scratch(), "heartbeat_%s.json" % reader)
        last = ""
        if os.path.exists(hb):
            h = load_json(hb)
            last = " | last: %s %s" % (h.get("at"), h.get("what"))
        print(status_line(reader, records_for(reader), OUT) + last)
    p = subprocess.run(["systemctl", "--user", "is-active", UNIT], capture_output=True, text=True)
    print("unit %s: %s" % (UNIT, p.stdout.strip() or p.stderr.strip()))


def cmd_launch(a):
    import control as C
    import time_budget as TB
    path_env = os.pathsep.join((os.path.expanduser("~/.local/bin"), os.environ.get("PATH", os.defpath)))
    args = ["--user", "--collect", "--description=RimMandrake chronicle full scan (Gemini reads all, GPT a tenth)",
            "--setenv=PATH=" + path_env, "--setenv=PYTHONUNBUFFERED=1", "--setenv=RIMFLOW_SEAT=BENCH",
            "-p", "WorkingDirectory=" + REPO, "-p", "Nice=10", "--",
            sys.executable, os.path.abspath(__file__), "run", "--gemini-jobs", str(a.gemini_jobs),
            "--gpt-gap", str(a.gpt_gap)]
    if a.limit:
        args += ["--limit", str(a.limit)]
    # reuse_name: a stopped scan is restarted under the same name; control admits it once the earlier run is over
    r = C.launch_unit(args, {"family": FAMILY, "unit": UNIT, "reuse_name": True}, capture_output=True, text=True,
                      timeout=TB.LAUNCH_S, stdin=subprocess.DEVNULL)
    if getattr(r, "refused", False):
        raise SystemExit("REFUSED: %s" % r.why)
    print("launched %s (rc %s): journalctl --user -u %s -f" % (UNIT, r.returncode, UNIT))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pool")
    sub.add_parser("tenth")
    sub.add_parser("status")
    for name in ("run", "launch"):
        r = sub.add_parser(name)
        r.add_argument("--gemini-jobs", type=int, default=2)
        r.add_argument("--gpt-gap", type=int, default=900, help="seconds between GPT calls (a pace for Codex)")
        r.add_argument("--limit", type=int, default=0, help="rate at most N records per reader in this run")
        if name == "run":
            r.add_argument("--readers", nargs="+", default=["gemini", "gpt"], choices=["gemini", "gpt"])
            r.add_argument("--tmp", default=None)
    a = ap.parse_args(argv)
    {"pool": cmd_pool, "tenth": cmd_tenth, "status": cmd_status, "run": cmd_run, "launch": cmd_launch}[a.cmd](a)


if __name__ == "__main__":
    main()
