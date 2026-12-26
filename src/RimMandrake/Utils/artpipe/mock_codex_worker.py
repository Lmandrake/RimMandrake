#!/usr/bin/env python3
"""mock_codex_worker.py — stands in for codex_image.py in artpiped selftests.

NEVER calls codex.exe, real Codex, or any network — that channel is off
limits here (the calibration agent owns it). Mirrors just the CLI surface
artpiped.py drives against codex_image.py: `generate`/`edit` subcommands with
`--prompt`/`--out`/`--codex-home`/`--timeout`/`--output-schema`/
`--output-last-message`/`--image`/`--force`/`--model`/`--reasoning-effort`/
`--verbose`. Point `--worker-script` (or $ARTPIPE_WORKER_SCRIPT) at this file
and no other artpiped.py code path changes.

Behaviour is looked up by job id — which is `Path(args.out).stem`, since
artpiped.py always names the output `<job_id>.png` — in a control file named
by $ARTPIPE_MOCK_CONTROL: a JSON object `{job_id: "behavior"}` (or
`{job_id: {"behavior": "...", ...overrides}}`). An id not listed there, or no
control file at all, behaves as "ok".

Any entry may also carry "sleep_s" (see main()) to make the run last that long.

Behaviors:
    ok            generate a candidate PNG that is a small pixel-level
                  mutation of the --image reference (same canvas/alpha
                  geometry, different bytes — passes validate_sprite.py and
                  is not byte-identical), a schema-shaped manifest at
                  --output-last-message, and a rollout JSONL with healthy
                  rate_limits under --codex-home.
    bad_image     writes a manifest CLAIMING "ok", but the PNG is fully
                  opaque with no working alpha — proves the daemon
                  re-validates rather than trusting the worker's own report.
    could_not_start, queue_full, dead_login, bad_input
                  no picture, and the door's typed verdict line for that cause
                  as the last stderr line.
    no_manifest   exits 0, writes NOTHING — the `--`-trap no-op (row 5).
    rate_limited  exits 1, stderr names TooManyRequests (row 1).
    weekly_high   like ok, but the rollout reports secondary.used_percent at
                  the given override (default 95).
    five_h_high   like ok, but the rollout reports primary.used_percent at
                  the given override (default 92), resets_at 2s out.
    tool_error    exits 1, a generic (non-throttle) stderr message, writes
                  NOTHING — a plain worker failure, distinct from row 1.
    tool_error_echo_prompt
                  like tool_error, but its stderr ALSO echoes the exact
                  --prompt text back verbatim (as codex_image.py's own
                  "--- last codex output ---" dump routinely does) — proves
                  a benign prompt phrase can't cause a false rate-limit
                  hard-stop.
    fail_with_image
                  exits 1 with a generic error, but STILL writes a
                  genuinely valid-looking image to --out (no manifest) —
                  simulating a killed/partial run that left a file behind.
                  Proves the daemon never trusts an image over a nonzero
                  exit code.
    ok_ignore_reference
                  exits 0 with a valid manifest and a synthetic image, but
                  never reads --image at all — used to put a BAD reference
                  path on the job without the worker itself tripping over
                  it, so the daemon's own re-validation is what discovers
                  the reference is unusable.
    wrong_size    writes a valid-looking 32x32 PNG regardless of the job's
                  real canvas — proves the daemon's own size check fires
                  even with no reference to make validate_sprite.py catch it.
    oversized_same_aspect
                  writes a 2x-oversized PNG at exactly double the job's
                  canvas in both dimensions (same aspect ratio) — the real
                  shape of the image tool's native-1254x1254-vs-a-square-
                  canvas failure (ARTPIPE_DOWNSCALE_INSTEAD_OF_REJECT_1);
                  proves the daemon downscales and KEEPS this rather than
                  discarding a real, paid-for render.
    oversized_wrong_aspect
                  writes an oversized PNG whose aspect ratio does NOT match
                  the job's canvas — proves the daemon still refuses this
                  one: a plain resize would distort the subject, so it is
                  not "merely the wrong size" and the gate still fires.
    fail_then_ok  fails (tool_error-style) on its FIRST invocation for a
                  given job id, succeeds normally on the second — proves
                  the daemon's one-retry (row 1 spec: one retry max, never
                  for a throttle refusal) actually rescues a transient
                  failure. Invocation count is tracked in a per-job marker
                  file beside the output, so a THIRD invocation (which
                  should never happen — max 2 attempts) would keep failing
                  rather than silently succeeding, making a bug visible.
    refused_rate_limit_in_manifest
                  exits 0 (!) with CLEAN stdout/stderr, but writes a
                  schema-valid manifest whose status is "refused" and whose
                  note names TooManyRequests — proves row 1 detection reads
                  the -o last-message file's content, not just the raw
                  transcript (the spec names "-o last message" as a
                  detection source).
    rate_limited_note_only_nonzero_exit
                  exits 1 with CLEAN stdout/stderr (so the retry loop even
                  considers retrying), but the -o last-message note names
                  TooManyRequests — every invocation behaves identically,
                  so the invocation counter proves whether the RETRY
                  decision itself (not just the final row-1 verdict) reads
                  the note before deciding to retry against an already-
                  throttled account.
    recovered_from_throttle
                  exits 0 with a genuinely good image, but the note
                  narrates an HONEST internal recovery ("first attempt
                  returned TooManyRequests; retried once internally and
                  succeeded") — proves a real success is never
                  retroactively failed or made to trip the account
                  hard-stop by its own note's words.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path

# this file -> artpipe -> Utils -> RimMandrake -> src -> repo root.
REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "src" / "RimMandrake" / "Utils"))
import image_skills  # noqa: E402  (the image skills live in MandrakeWorkflows)
image_skills.add_to_path()
import pnglib  # noqa: E402

DEFAULT_WEEKLY_HIGH = 95.0
DEFAULT_FIVE_H_HIGH = 92.0


def control_for(job_id: str) -> dict:
    path = os.environ.get("ARTPIPE_MOCK_CONTROL")
    if not path:
        return {"behavior": "ok"}
    try:
        table = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {"behavior": "ok"}
    entry = table.get(job_id, "ok")
    return entry if isinstance(entry, dict) else {"behavior": entry}


def write_rollout(codex_home: Path, weekly: float, five_h: float, resets_at=None) -> None:
    """Emit a rollout-*.jsonl line in the SAME shape
    generating-images/scripts/codex_grumpiness.py (MandrakeWorkflows) actually reads:
    `rate_limits` sits at `payload.rate_limits`, a SIBLING of `payload.info`
    inside a `token_count` event — not a bare top-level key. artpiped.py
    reuses that module's read path rather than re-implementing it, so a mock
    rollout in the wrong shape would make read_meters() silently see nothing
    (read_last_rate_limits() returns None, not an error) and every
    meter-driven detector test would have been exercising nothing at all."""
    now = time.gmtime()
    day_dir = codex_home / "sessions" / time.strftime("%Y/%m/%d", now)
    day_dir.mkdir(parents=True, exist_ok=True)
    path = day_dir / f"rollout-{time.time_ns()}-mock.jsonl"
    record = {
        "payload": {
            "type": "token_count",
            "info": {},
            "rate_limits": {
                "primary": {"used_percent": five_h, "window_minutes": 300,
                            "resets_at": resets_at or int(time.time()) + 3600},
                "secondary": {"used_percent": weekly, "window_minutes": 10080,
                              "resets_at": int(time.time()) + 86400},
                "credits": {"has_credits": False, "unlimited": False, "balance": "0"},
            },
        },
    }
    path.write_text(json.dumps(record) + "\n")


def mutate_reference(ref_path: Path, out_path: Path) -> tuple[int, int]:
    """A candidate that keeps the reference's exact geometry/alpha but is
    not byte-identical — every validate_sprite.py check that matters here is
    a ratio against the SAME reference, so this reliably passes."""
    w, h, px = pnglib.read_png(str(ref_path))
    px = bytearray(px)
    for i in range(0, len(px), 4):
        if px[i + 3] >= 32:
            px[i] = px[i] - 5 if px[i] >= 250 else 255 - px[i]
    pnglib.write_rgba(str(out_path), w, h, bytes(px))
    return w, h


def write_opaque_bad_image(ref_path: Path | None, out_path: Path) -> tuple[int, int]:
    """Canvas matches (if a reference exists), but every pixel is fully
    opaque — no usable alpha. validate_sprite.py rejects this regardless of
    the reference's own content, which is what makes it a deterministic bad
    case for the daemon's re-validation to catch."""
    if ref_path is not None and ref_path.is_file():
        w, h, _ = pnglib.read_png(str(ref_path))
    else:
        w, h = 64, 64
    rgba = bytes((200, 40, 40, 255)) * (w * h)
    pnglib.write_rgba(str(out_path), w, h, rgba)
    return w, h


def bump_invocation_counter(out: Path) -> int:
    """How many times THIS mock has been invoked for this exact --out path
    (persists as a marker file beside it, in the job's own per-job scratch
    dir) — lets a behavior act differently on attempt 1 vs attempt 2
    without any state the daemon itself provides."""
    counter_path = out.parent / f".{out.stem}.invocations"
    try:
        n = int(counter_path.read_text().strip()) if counter_path.is_file() else 0
    except (OSError, ValueError):
        n = 0
    n += 1
    counter_path.parent.mkdir(parents=True, exist_ok=True)
    counter_path.write_text(str(n))
    return n


def many(args) -> int:
    """codex_image.py many: each shot behaves as its key says. A picture without a reference is a square in a colour of its own
    (`colour_of`), so a test can tell whose render it holds. `crash` ends the worker in the middle, without a word."""
    shots = json.load(sys.stdin)["shots"]
    if os.environ.get("ARTPIPE_MOCK_REQUESTS"):
        with open(os.environ["ARTPIPE_MOCK_REQUESTS"], "a") as fh:
            fh.write(json.dumps({"keys": [s["key"] for s in shots], "home": args.codex_home, "job_name": args.job_name,
                                 "shots": shots}) + "\n")
    first, stopped = None, False
    for s in shots:
        behavior = control_for(s["key"]).get("behavior", "ok")
        if behavior == "crash":
            os._exit(3)
        t0, err = time.time(), io.StringIO()
        if stopped:
            outcome, kind = "NOT_ASKED", "could_not_start"
        else:
            image = [x for i in s["images"] for x in ("--image", i)]
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = main(["edit" if image else "generate", "--out", s["out"], "--prompt", s["prompt"], *image,
                           *(["--codex-home", args.codex_home] if args.codex_home else [])], job_id=s["key"])
            if rc == 0 and not image and behavior == "ok":
                write_square(Path(s["out"]), colour_of(s["key"]))
            said = re.search(r"VERDICT=(\w+) KIND=(\w+)", err.getvalue())
            outcome, kind = said.groups() if said else ("ANSWERED", "answered") if rc == 0 else ("NO_IMAGE", "failed")
            stopped = behavior == "rate_limited"
        first = first or (None if kind == "answered" else (outcome, kind))
        print(json.dumps({"key": s["key"], "outcome": outcome, "kind": kind, "seconds": round(time.time() - t0, 2),
                          "detail": err.getvalue(), "thread": "mock"}), flush=True)
    outcome, kind = first or ("ANSWERED", "answered")
    print(f"[image] VERDICT={outcome} KIND={kind} exit=0", file=sys.stderr)
    return 0 if first is None else 2 if kind == "could_not_start" else 1


def colour_of(key: str) -> tuple:
    return tuple(40 + b % 170 for b in hashlib.sha256(key.encode()).digest()[:3])


def write_square(out: Path, colour: tuple, n: int = 128) -> None:
    """A square with speckled bands above and below a plain middle: a wholly flat one is refused as a placeholder."""
    import random
    r, px = random.Random(0), bytearray(4 * n * n)
    for y in range(n // 4, 3 * n // 4):
        for x in range(n // 4, 3 * n // 4):
            d = 0 if abs(y - n // 2) < n // 8 else r.randrange(-40, 40)
            px[4 * (y * n + x):4 * (y * n + x) + 4] = bytes((*(c + d for c in colour), 255))
    pnglib.write_rgba(str(out), n, n, bytes(px))


def main(argv=None, job_id=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common_args(p):
        p.add_argument("--out", required=True)
        p.add_argument("--prompt", required=True)
        p.add_argument("--timeout", type=int, default=900)
        p.add_argument("--model", default=None)
        p.add_argument("--reasoning-effort", default="low")
        p.add_argument("--codex-home", default=None)
        p.add_argument("--slot-wait", type=float, default=None)
        p.add_argument("--force", action="store_true")
        p.add_argument("--dry-run", action="store_true")
        p.add_argument("--verbose", action="store_true")
        p.add_argument("--output-schema", default=None)
        p.add_argument("--output-last-message", default=None)
        p.add_argument("--job-name", default=None)

    g = sub.add_parser("generate")
    common_args(g)
    g.set_defaults(image=[])

    e = sub.add_parser("edit")
    common_args(e)
    e.add_argument("--image", action="append", required=True)

    m = sub.add_parser("many")
    for flag in ("--timeout", "--slot-wait", "--model", "--reasoning-effort", "--codex-home", "--job-name"):
        m.add_argument(flag, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "many":
        return many(args)

    if args.dry_run:
        print(f"mock: would run {args.cmd} -> {args.out}")
        return 0

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    job_id = job_id or out.stem
    ctrl = control_for(job_id)
    behavior = ctrl.get("behavior", "ok")
    # Any behavior may carry {"sleep_s": X}: hold the "codex run" open that
    # long, and, when $ARTPIPE_MOCK_TIMELINE names a file, append this run's
    # start/end wall times to it — how the selftest proves N workers really
    # overlap rather than inferring it from totals.
    sleep_s = float(ctrl.get("sleep_s", 0) or 0)
    if sleep_s > 0:
        t0 = time.time()
        time.sleep(sleep_s)
        timeline = os.environ.get("ARTPIPE_MOCK_TIMELINE")
        if timeline:
            with open(timeline, "a") as fh:
                fh.write(json.dumps({"job": job_id, "start": t0, "end": time.time()}) + "\n")
    home = Path(args.codex_home).resolve() if args.codex_home else None
    images = [Path(i) for i in (getattr(args, "image", None) or [])]
    reference = images[0] if images else None
    invocation_n = bump_invocation_counter(out)

    def write_manifest(status, note, **extra):
        if not args.output_last_message:
            return
        m = {"id": job_id, "status": status,
             "out": str(out) if out.is_file() else None, "attempts": 1,
             "note": note[:200]}
        m.update(extra)
        Path(args.output_last_message).write_text(json.dumps(m))

    if behavior == "rate_limited":
        print("codex: TooManyRequests — image generation request was rate limited",
              file=sys.stderr)
        return 1

    planted = {"could_not_start": ("TRANSPORT", "could_not_start", 2), "queue_full": ("QUEUE_FULL", "could_not_start", 2),
               "dead_login": ("AUTH", "failed", 1), "bad_input": ("BAD_INPUT", "could_not_start", 2)}
    if behavior in planted:              # the door's typed verdict line (codex_image.py's last stderr line)
        o, k, rc = planted[behavior]
        print(f"ERROR planted {behavior}\n[image] VERDICT={o} KIND={k} exit={rc}", file=sys.stderr)
        return rc

    if behavior == "no_manifest":
        return 0  # the `--`-trap no-op: exit 0, touch nothing at all.

    if behavior == "tool_error":
        print("codex: internal error — the sandbox setup step failed", file=sys.stderr)
        return 1

    if behavior == "tool_error_echo_prompt":
        print("--- last codex output ---", file=sys.stderr)
        print(args.prompt, file=sys.stderr)
        return 1

    if behavior == "rate_limited_note_only_nonzero_exit":
        # Exit 1 (a "failed" attempt, so the retry loop even CONSIDERS
        # retrying) with perfectly CLEAN stdout/stderr — the ONLY place a
        # throttle is visible is the -o last-message manifest's own note.
        # Proves the retry decision reads that note BEFORE deciding to
        # retry, not just stdout/stderr — every invocation behaves
        # identically, so the invocation counter tells the test whether it
        # was (wrongly) retried.
        write_manifest("refused", "TooManyRequests — image generation request "
                                   "was rate limited", width=0, height=0,
                        has_alpha=False, corners_transparent=False,
                        background_used="transparent")
        return 1

    if behavior == "recovered_from_throttle":
        # Exit 0, a genuinely good image, but the note HONESTLY narrates
        # an internal recovery from a throttle — exactly the AGENTS.md-
        # allowed one retry ("first attempt returned TooManyRequests;
        # retried once and succeeded"). This must never be filed failed
        # or trip the account hard-stop: a real success is not
        # retroactively punished for what its own note says about how it
        # got there.
        if reference is not None:
            w, h = mutate_reference(reference, out)
        else:
            w, h = 64, 64
            pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
        write_manifest("ok", "first attempt returned TooManyRequests; retried "
                              "once internally and succeeded",
                        width=w, height=h, has_alpha=True, corners_transparent=True,
                        background_used="transparent")
        print(f"OK {out}")
        return 0

    if behavior == "fail_with_image":
        if reference is not None:
            mutate_reference(reference, out)
        else:
            w, h = 64, 64
            pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
        print("codex: internal error after the image tool already ran", file=sys.stderr)
        return 1  # no manifest either — this is what an actually killed run looks like.

    if behavior == "ok_ignore_reference":
        w, h = 64, 64
        pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
        write_manifest("ok", "mock: produced output without reading --image at all",
                        width=w, height=h, has_alpha=True, corners_transparent=True,
                        background_used="transparent")
        print(f"OK {out}")
        return 0

    if behavior == "wrong_size":
        w, h = 32, 32
        pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
        write_manifest("ok", "mock: wrong size on purpose", width=w, height=h,
                        has_alpha=True, corners_transparent=True,
                        background_used="transparent")
        print(f"OK {out}")
        return 0

    if behavior in ("oversized_same_aspect", "oversized_wrong_aspect"):
        # 64x64 is job_dict()'s default canvas; every test using this
        # behavior relies on that default rather than reading the real job
        # file (this mock is deliberately dumb — see the module docstring).
        if behavior == "oversized_same_aspect":
            w, h = 128, 128  # 2x, same 1:1 aspect as the 64x64 canvas
        else:
            w, h = 128, 96   # oversized but 4:3, not the canvas's 1:1
        pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
        write_manifest("ok", f"mock: oversized {w}x{h} on purpose", width=w, height=h,
                        has_alpha=True, corners_transparent=True,
                        background_used="transparent")
        print(f"OK {out}")
        return 0

    if behavior == "safety_refused":
        # The real 2026-12-22 refusal: a "fail" manifest whose note quotes the image service, and no image.
        write_manifest("fail", "Your request was rejected by the safety system. No PNG was produced.")
        print("ERROR no image produced after 8s (exit 0).", file=sys.stderr)
        return 1

    if behavior == "no_image_prose":
        # The real 2026-10-09 failure: the model answers in text, --output-schema
        # coerces it into a "fail" manifest, codex exits 0 with no image and
        # codex_image.py exits 1. Every prompt seen is logged so a test can prove
        # the firm retry line arrived. Succeeds on invocation `ok_on` (default:
        # never), and only when that prompt carries the firm line.
        with open(out.parent / f".{out.stem}.prompts", "a") as fh:
            fh.write(json.dumps(args.prompt) + "\n")
        ok_on = int(ctrl.get("ok_on", 0) or 0)
        if invocation_n == ok_on and "You must call the image tool" in args.prompt:
            if reference is not None:
                w, h = mutate_reference(reference, out)
            else:
                w, h = 64, 64
                pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
            write_manifest("ok", f"mock: drew on invocation {invocation_n}",
                            width=w, height=h, has_alpha=True, corners_transparent=True,
                            background_used="transparent")
            print(f"OK {out}")
            return 0
        write_manifest("fail", "Cannot proceed because final response schema was "
                               "accidentally invoked before generating the requested image.")
        print("ERROR no image produced after 8s (exit 0).\n--- last codex output ---\n"
              + args.prompt[-300:], file=sys.stderr)
        return 1

    if behavior == "fail_then_ok":
        if invocation_n == 1:
            print("codex: transient tool error, try again", file=sys.stderr)
            return 1
        # second (and any later) invocation: succeed normally.
        if reference is not None:
            w, h = mutate_reference(reference, out)
        else:
            w, h = 64, 64
            pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
        write_manifest("ok", f"mock: succeeded on invocation {invocation_n}",
                        width=w, height=h, has_alpha=True, corners_transparent=True,
                        background_used="transparent")
        print(f"OK {out}")
        return 0

    if behavior == "refused_rate_limit_in_manifest":
        # Exit 0, CLEAN stdout/stderr - the throttle signal lives ONLY in
        # the -o last-message manifest's own note, not the transcript.
        write_manifest("refused", "TooManyRequests — image generation request "
                                   "was rate limited", width=0, height=0,
                        has_alpha=False, corners_transparent=False,
                        background_used="transparent")
        print(f"refused {out}")
        return 0

    if home is not None:
        weekly = ctrl.get("weekly", DEFAULT_WEEKLY_HIGH if behavior == "weekly_high" else 3.0)
        five_h = ctrl.get("five_h", DEFAULT_FIVE_H_HIGH if behavior == "five_h_high" else 5.0)
        resets_at = (int(time.time()) + 2) if behavior == "five_h_high" else None
        write_rollout(home, weekly=weekly, five_h=five_h, resets_at=resets_at)

    if behavior == "bad_image":
        w, h = write_opaque_bad_image(reference, out)
        write_manifest("ok", "mock: reports ok — this manifest is a lie the "
                              "daemon must catch by re-validating", width=w,
                        height=h, has_alpha=False, corners_transparent=False,
                        background_used="transparent")
        print(f"OK {out}")
        return 0

    # ok / weekly_high / five_h_high all produce a genuinely valid candidate.
    if reference is not None:
        w, h = mutate_reference(reference, out)
    else:
        w, h = 64, 64
        pnglib.write_rgba(str(out), w, h, bytes(4 * w * h))
    write_manifest("ok", "mock: mutated the reference for a deterministic, "
                          "non-identical, geometrically-honest candidate",
                    width=w, height=h, has_alpha=True, corners_transparent=True,
                    background_used="transparent")
    print(f"OK {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
