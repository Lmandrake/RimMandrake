#!/usr/bin/env python3
"""review_identity.py -- WHO reviewed a file, in a form a checker can verify (CODE_REVIEW_WIRE_REVIEWER_SEAT).

A code-review clean mark used to carry only the seat whose shard it landed in: the RECORDING seat. Readers took
that as the reviewer, so a BENCH helper recording a GPT review, or a FOUNDRY seat recording its own work, looked the
same. A mark-clean record now carries two things, kept apart:

  recorder  close_evidenwhoami() of the process that ran mark-clean (seat, where the seat came from, sessions)
  reviewer  {"kind": "self"}                       the recorder reviewed it (the default)
            {"kind": "agent", seat, session, agent} another agent reviewed it -- the recorder's word only
            {"kind": "external", "tool": "gpt_consult", "job", "model"}
                                                   a gpt_consult job reviewed it; mark-clean refuses unless the job's
                                                   receipt exists, was answered, and inlined these exact bytes

and `review_mac`, an HMAC under the review key over (path, sha256, reviewer, recorder), so a block edited or
transplanted by hand reads "unknown" (it stops hand edits, not a
process that holds the user's key -- gpt_review_isolated_evidence_2026-10-27.md).

gpt_consult writes one receipt per job (`receipts.jsonl`, append-only, mac'd): job id, model, whether it answered,
and the repo-relative path + sha256 of every file it inlined. The job dir is scratch and is deleted; the receipt is
what makes the job id durable.

identity(record, key, find) -> the tuple a reader compares:
  ("unknown", seat, None)       an old record, or a review block that does not verify: never independent
  ("self", seat, bridge_session) recorder reviewed; its seat came from whoami's own sources
  ("asserted", seat, session)   a reviewer the recorder only named (kind agent, or a self with no sure seat)
  ("external", "gpt_consult:<job>", None)  the receipt re-verifies for this exact (path, sha256)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_append  # noqa: E402

RECEIPTS_ENV = "RM_CONSULT_RECEIPTS"
#: whoami() seat sources that name a seat the process itself read
SEAT_SOURCES = ("RIMFLOW_SEAT", "AGENT_SEAT", "session role file")
KINDS = ("unknown", "self", "asserted", "external")


KEY_ENV = "RM_CLOSE_EVIDENCE_KEY"            # path of the mac key file (selftests); default DEFAULT_KEY
#: the name is of the retired close-evidence store: every review mark on record verifies with this key, so it stays
DEFAULT_KEY = Path.home() / ".config" / "rimmandrake" / "close_evidence.key"
_RIMFLOW = Path(__file__).resolve().parents[1] / "rimflow"
_SEATS_FALLBACK = ("BENCH", "FOUNDRY", "OWNER", "DECIDE", "BUILD", "CHECK", "REP", "RUNNER", "DISPATCHER")


def _seats_and_root():
    try:
        sys.path.insert(0, str(_RIMFLOW.parent))
        from rimflow import model
        return tuple(model.SEATS), model.ROOT
    except Exception:  # noqa: BLE001
        return _SEATS_FALLBACK, str(Path(__file__).resolve().parents[3])
    finally:
        if sys.path and sys.path[0] == str(_RIMFLOW.parent):
            sys.path.pop(0)


def whoami() -> dict:
    """WHO ran a tool, in rimflow's own seat order (rimflow/cli.py resolve_seat, minus --seat): RIMFLOW_SEAT, AGENT_SEAT,
    then `.claude/session_roles/<this session id>` -- this session's file only, never the newest. A value that is not a
    rimflow seat is kept as `seat_raw` and the seat stays None: a wrong seat is worse than none. Never raises.
    bridge_session is the id a commit's `Claude-Session:` trailer names, so a judge can tell a run made by the
    session that made the commit. -> {seat, seat_from, seat_raw, session, bridge_session, agent}"""
    seats, root = _seats_and_root()
    sid = os.environ.get("CLAUDE_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID") or None
    out = {"seat": None, "seat_from": None, "seat_raw": None, "session": sid,
           "bridge_session": os.environ.get("CLAUDE_CODE_BRIDGE_SESSION_ID") or None,
           "agent": os.environ.get("AI_AGENT") or None}
    cands = [("RIMFLOW_SEAT", os.environ.get("RIMFLOW_SEAT")), ("AGENT_SEAT", os.environ.get("AGENT_SEAT"))]
    if sid:
        try:
            words = (Path(root) / ".claude" / "session_roles" / sid).read_text(encoding="utf-8").replace("-", " ").split()
            cands.append(("session role file", next((w for w in words if w.upper() in seats), None)))
        except OSError:
            pass
    for src, val in cands:
        if not val or not val.strip():
            continue
        v = val.strip().upper()
        if v in seats:
            out.update(seat=v, seat_from=src)
        else:
            out.update(seat_raw=val.strip(), seat_from=src)
        break
    return out


def publish_once(path, content: str, mode=0o600) -> bool:
    """Publish `content` at `path` only if nothing is there, never exposing a partial file (review AB7/AB9): the text
    goes into a create-exclusive tmp file with a unique name, is fsynced, then hard-linked into place -- a link is a
    rename that refuses to replace, so of N racing initialisers exactly one wins and the rest read the winner's
    complete file. A reader can never see an empty or half-written key/salt. True when this call published it."""
    p = Path(path)
    if p.exists():
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / (".%s.%d.%s.tmp" % (p.name, os.getpid(), secrets.token_hex(6)))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            os.link(str(tmp), str(p))
            return True
        except FileExistsError:
            return False
    finally:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass


def _key(create=False) -> bytes:
    """The mac key. Reading: a missing key raises (nothing could be verified -- that is UNMEASURED, not 'no
    review'). Writing: created once, 0600, published atomically by publish_once() (review AB7: a writer racing the
    initialiser read an empty file and dropped its FAIL)."""
    p = Path(os.environ.get(KEY_ENV, "").strip() or DEFAULT_KEY)
    if not p.is_file():
        if not create:
            raise RuntimeError("review key %s missing: no line can be verified" % p)
        publish_once(p, secrets.token_hex(32))
    k = p.read_text(encoding="utf-8").strip()
    if len(k) < 32:
        raise RuntimeError("review key %s is empty or short" % p)
    return k.encode()


def receipts_path() -> Path:
    v = os.environ.get(RECEIPTS_ENV, "").strip()
    if v:
        return Path(v)
    from rmpaths import rm_path
    return rm_path("consult", "receipts.jsonl")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _mac(body: dict, key: bytes) -> str:
    return hmac.new(key, json.dumps(body, sort_keys=True, default=str).encode(), hashlib.sha256).hexdigest()


def write_receipt(job, model, answered, files, rc=None, key=None):
    """Append one receipt. files: [(repo-relative path or absolute path, bytes inlined)]. Returns the receipt."""
    key = key or _key(create=True)
    rec = {"job": str(job), "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "model": model, "rc": rc,
           "answered": bool(answered), "files": [{"path": p, "sha256": sha256_bytes(b)} for p, b in files],
           "who": whoami()}
    rec = json.loads(json.dumps(rec, default=str))
    rec["mac"] = _mac(rec, key)
    p = receipts_path()
    shared_append.append(p, json.dumps(rec, sort_keys=True) + "\n", sync=True)
    return rec


def job_name(job):
    """The bare job id: gpt_consult's first line prints the job-dir path, its receipt line the bare `consult-...` name;
    either names the same job."""
    return re.split(r"[/\\]", str(job).strip().rstrip("/\\"))[-1]


def find_receipt(job, key=None):
    """The receipt for `job` (a bare id or its job-dir path) whose mac verifies, else None (missing file, no such job,
    damaged line, no key)."""
    job = job_name(job)
    try:
        key = key or _key()
        lines = receipts_path().read_text(encoding="utf-8").splitlines()
    except (OSError, RuntimeError):
        return None
    hit = None
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("job") != job:
            continue
        m = r.get("mac")
        body = {k: v for k, v in r.items() if k != "mac"}
        if isinstance(m, str) and len(m) == 64 and hmac.compare_digest(m.encode("ascii", "replace"),
                                                                         _mac(body, key).encode()):
            hit = r
    return hit


def receipt_covers(receipt, path, sha256) -> bool:
    """The receipt answered and inlined exactly these bytes of `path`. A file inlined by an absolute path (a consult run
    from another clone's cwd) covers the repo-relative `path` it ends with, whole components only: the bytes decide."""
    def same(shown):
        return isinstance(shown, str) and (shown == path or (shown.startswith("/") and shown.endswith("/" + path)))
    return bool(receipt and receipt.get("answered") and any(
        isinstance(f, dict) and same(f.get("path")) and f.get("sha256") == sha256
        for f in receipt.get("files") or []))


def review_mac(path, sha256, reviewer, recorder, key) -> str:
    return _mac({"path": path, "sha256": sha256, "reviewer": reviewer, "recorder": recorder}, key)


def review_block(path, sha256, reviewer, recorder=None, key=None) -> dict:
    """The fields a clean record carries: reviewer, recorder (whoami() when not given), review_mac (absent when no key
    can be had: the record then reads 'unknown')."""
    recorder = whoami() if recorder is None else recorder
    out = json.loads(json.dumps({"reviewer": reviewer, "recorder": recorder}, default=str))
    try:
        key = key or _key(create=True)
    except (OSError, RuntimeError):
        return out
    out["review_mac"] = review_mac(path, sha256, out["reviewer"], out["recorder"], key)
    return out


def identity(rec, key=None, find=find_receipt):
    """(kind, who, session) for one clean record; see the module doc. Never raises."""
    seat = rec.get("seat") or "?"
    rv, rd, m = rec.get("reviewer"), rec.get("recorder"), rec.get("review_mac")
    if not isinstance(rv, dict) or not isinstance(rd, dict) or not isinstance(m, str) or key is None:
        return ("unknown", seat, None)
    try:
        good = hmac.compare_digest(m.encode("ascii", "replace"),
                                   review_mac(rec.get("path"), rec.get("sha256"), rv, rd, key).encode())
    except Exception:
        good = False
    if not good:
        return ("unknown", seat, None)
    kind = rv.get("kind")
    if kind == "external" and rv.get("tool") == "gpt_consult" and isinstance(rv.get("job"), str):
        who = "gpt_consult:%s" % rv["job"]
        try:
            ok = receipt_covers(find(rv["job"]), rec.get("path"), rec.get("sha256"))
        except Exception:
            ok = False
        return ("external", who, None) if ok else ("asserted", who, None)
    if kind == "self":
        if rd.get("seat") and rd.get("seat_from") in SEAT_SOURCES:
            return ("self", rd["seat"], rd.get("bridge_session"))
        return ("asserted", rd.get("seat") or rd.get("seat_raw") or seat, rd.get("bridge_session"))
    if kind == "agent":
        return ("asserted", rv.get("seat") or rv.get("agent") or "?", rv.get("session"))
    return ("unknown", seat, None)


# ------------------------------------------------------------------ the maker of the bytes
# CODE_REVIEW_ENFORCE_REVIEWER_NOT_AUTHOR (page design/specs/2026-11-29-reviewer-not-maker/boundary.md): the r9 hose fixer
# marked its own 10 files clean, and fresh_reader.py then owed them no reader. ./publish stamps the landing run on each
# commit; mark-clean reads the stamp of the last commit that changed the file and refuses the maker's own mark.

MAKER_SESSION = "Made-in-session"
MAKER_UNIT = "Made-in-unit"
SESSION_ENVS = ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "CODEX_SESSION_ID",
                "ANTIGRAVITY_CONVERSATION_ID")    # the last: agy (Gemini) sets it for the tools it runs
UNIT_ENVS = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT")


def _first(env, names):
    return next((env[n].strip() for n in names if (env.get(n) or "").strip()), None)


def maker_marks(env=None) -> dict:
    """-> {"session", "unit"} of the running process (either may be None)."""
    env = os.environ if env is None else env
    return {"session": _first(env, SESSION_ENVS), "unit": _first(env, UNIT_ENVS)}


def parse_makers(trailers: str) -> dict:
    """-> {"session": set, "unit": set} from `git log --format=%(trailers:only,unfold)` text."""
    out = {"session": set(), "unit": set()}
    for ln in (trailers or "").splitlines():
        key, sep, val = ln.partition(":")
        val = val.strip()
        if not sep or not val:
            continue
        if key.strip() == MAKER_SESSION:
            out["session"].add(val)
        elif key.strip() == MAKER_UNIT:
            out["unit"].add(val)
    return out


def maker_of(rel, git):
    """-> ("ok", sha, makers) for the last commit at HEAD that changed `rel`; ("none", None, makers) when no commit
    did; ("could_not_look", None, why) when git failed. git(args) -> a CompletedProcess (code_review_status.git)."""
    r = git(["log", "-1", "--format=%h%x00%(trailers:only,unfold)", "HEAD", "--", ":(literal)" + rel])
    if r.returncode != 0:
        return ("could_not_look", None, (r.stderr or "").strip() or "git log exit %s" % r.returncode)
    sha, _, trailers = (r.stdout or "").partition("\x00")
    if not sha.strip():
        return ("none", None, parse_makers(""))
    return ("ok", sha.strip(), parse_makers(trailers))


def maker_refusal(maker, mine, reviewer, rel):
    """-> the refusal text when this mark would be the maker's own (or the maker cannot be read), else None.
    maker: maker_of(); mine: maker_marks() of the recorder; reviewer: the review block's reviewer."""
    state, sha, makers = maker
    if state == "could_not_look":
        return ("git could not say which commit wrote %s (%s), so whether this run made it is unknown. Try again."
                % (rel, makers))
    if state != "ok":
        return None
    kind = (reviewer or {}).get("kind")
    hit = None
    if kind == "self":
        if mine.get("session") and mine["session"] in makers["session"]:
            hit = "%s: %s" % (MAKER_SESSION, mine["session"])
        elif mine.get("unit") and mine["unit"] in makers["unit"]:
            hit = "%s: %s" % (MAKER_UNIT, mine["unit"])
    elif kind == "agent" and reviewer.get("session") and reviewer["session"] in makers["session"]:
        hit = "%s: %s (the named reviewer)" % (MAKER_SESSION, reviewer["session"])
    if not hit:
        return None
    return ("%s was written by this reviewer's own run (commit %s, %s). The maker never marks its own work clean. "
            "A fresh reader marks it: python3 src/RimMandrake/rimflow/fresh_reader.py read --fix %s %s . If another "
            "agent read it, record that agent: --reviewer-seat <SEAT> --reviewer-agent <its name>."
            % (rel, sha, hit, sha, rel))
