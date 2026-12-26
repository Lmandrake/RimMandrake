"""imagecall.py: one picture asked of the one Codex door, for the art daemon.

The daemon keeps the queue, the prompt, the gates and the retries; everything about Codex is the door's
(`~/dev/Dispatch`, through the image command line codex_image.py). Page:
design/specs/2026-11-24-art-daemon-over-the-one-door/boundary.md."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dispatch_door  # noqa: E402

_RIMFLOW = str(Path(__file__).resolve().parents[2] / "rimflow")
if _RIMFLOW not in sys.path:
    sys.path.insert(0, _RIMFLOW)
import codex_art_model  # noqa: E402  (every picture is a Codex art job: the model is the store's, his order of 2026-12-20)

GRACE_S = 30            # on top of the picture deadline, so the outer kill never beats the door's own
SLOT_WAIT_S = 3600      # danger: a stuck image-slot holder would hold a daemon worker for ever
VERDICT_RX = re.compile(r"^\[image\] VERDICT=(\w+) KIND=(\w+) exit=(\d+)\s*$", re.M)


@dataclass
class Call:
    code: int
    out: str
    err: str
    elapsed: float
    timed_out: bool
    outcome: str | None = None      # the door's typed outcome; None: the worker gave no verdict line
    kind: str | None = None         # answered | failed | no_answer_in_time | could_not_start | None

    @property
    def not_run(self) -> bool:
        """The door could not draw for a reason that is not the job's: it could not start, or its login is dead. A bad
        input (a reference that is not there) is the job's own fault and fails the job."""
        return (self.kind == "could_not_start" and self.outcome != "BAD_INPUT") or self.outcome == "AUTH"


def verdict(stderr: str) -> tuple[str | None, str | None]:
    m = VERDICT_RX.findall(stderr or "")
    return (m[-1][0], m[-1][1]) if m else (None, None)


def worst_case_s(timeout: float) -> float:
    return timeout + SLOT_WAIT_S + GRACE_S


def call(worker_script: Path, subcmd: str, prompt: str, out_png: Path, timeout: int, schema_path: Path,
         last_msg_path: Path, reference, model, reasoning_effort, verbose: bool, codex_home=None,
         job_name: str | None = None) -> Call:
    cmd = [sys.executable, str(worker_script), subcmd, "--prompt", prompt, "--out", str(out_png),
           "--timeout", str(timeout), "--slot-wait", str(SLOT_WAIT_S), "--force",
           "--reasoning-effort", reasoning_effort, "--output-schema", str(schema_path),
           "--output-last-message", str(last_msg_path)]
    if codex_home:
        cmd += ["--codex-home", str(codex_home)]
    cmd += ["--model", codex_art_model.art_model()]     # the job's own `model` never lowers an art call; Raises when the store cannot be read
    if reference:
        cmd += ["--image", str(reference)]
    if job_name:
        cmd += ["--job-name", job_name]
    if verbose:
        cmd.append("--verbose")
    env = None
    if job_name:
        env = dict(os.environ)
        env["RM_ART_JOB_NAME"] = job_name
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=worst_case_s(timeout), env=env)
        code, out, err, timed_out = p.returncode, p.stdout, p.stderr, False
    except subprocess.TimeoutExpired as exc:
        def text(x):
            return x.decode(errors="replace") if isinstance(x, bytes) else (x or "")
        code, out, err, timed_out = 124, text(exc.stdout), text(exc.stderr), True
    outcome, kind = verdict(err)
    return Call(code, out, err, time.monotonic() - t0, timed_out or kind == "no_answer_in_time", outcome, kind)


@dataclass
class Shot:
    """One picture of a request (Dispatch's door_images.Shot)."""
    key: str
    prompt: str                     # goes to the image tool word for word
    out: Path                       # gets the render as the image tool made it
    image: Path | None = None       # the picture to change or to follow
    transparent: bool = True
    agent_writes: bool = False      # `prompt` is an order: the agent looks at `image` and writes the image prompt
    name: str = ""                  # for people: the name of its Codex job


NOT_ASKED = "NOT_ASKED"             # the request ended before this picture was asked for: it cost nothing


def call_many(worker_script: Path, shots: list[Shot], timeout: int, reasoning_effort: str, codex_home, job_name: str | None,
              on_result) -> None:
    """Several pictures from one request (`codex_image.py many`). `on_result(key, Call)` is called once for each shot, as soon
    as it is known."""
    cmd = [sys.executable, str(worker_script), "many", "--timeout", str(timeout), "--slot-wait", str(SLOT_WAIT_S),
           "--reasoning-effort", reasoning_effort, "--model", codex_art_model.art_model()]
    if codex_home:
        cmd += ["--codex-home", str(codex_home)]
    if job_name:
        cmd += ["--job-name", job_name]
    left, t0 = {s.key: s for s in shots}, time.monotonic()
    for s in shots:
        s.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile("w+") as err:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True)
        hung = threading.Event()
        kill = threading.Timer(worst_case_s(timeout * len(shots)), lambda: (hung.set(), p.kill()))
        kill.start()
        try:
            try:
                json.dump({"shots": [{"key": s.key, "prompt": s.prompt, "out": str(s.out), "transparent": s.transparent,
                                      "images": [str(s.image)] if s.image else [], "agent_writes": s.agent_writes}
                                     for s in shots]}, p.stdin)
                p.stdin.close()
            except OSError:                 # it ended before it read them; its verdict says why
                pass
            for line in p.stdout:
                try:
                    r = json.loads(line)
                    key, outcome, kind = r["key"], r["outcome"], r["kind"]
                except (ValueError, KeyError, TypeError):
                    continue
                if left.pop(key, None):
                    on_result(key, Call({"answered": 0, "could_not_start": 2}.get(kind, 1), "", str(r.get("detail") or ""),
                                        float(r.get("seconds") or 0), kind == "no_answer_in_time", outcome, kind))
            code = p.wait()
        finally:
            kill.cancel()
            p.kill()
            p.wait()
        err.seek(0)
        text = err.read()[-4000:]
    outcome, kind = verdict(text)
    if kind == "answered":                  # and yet a picture is missing: the line about it never came
        outcome = kind = None
    for i, key in enumerate(list(left)):
        if i and kind != "could_not_start":
            on_result(key, Call(2, "", "the request ended before this picture: " + text[-500:], 0.0, False, NOT_ASKED,
                                "could_not_start"))
        else:
            on_result(key, Call(124 if hung.is_set() else code or 1, "", text, time.monotonic() - t0,
                                hung.is_set() or kind == "no_answer_in_time", outcome, kind))


def home(override=None) -> Path:
    """The one sign-in folder. Raises the door's EnvError or DoorMissing by name."""
    return Path(override) if override else Path(dispatch_door.load().default_home("linux"))


def ready(override=None) -> tuple[bool, str]:
    """Could a picture be asked for now? A file read: no launch, no network. An EXPIRED token is not a refusal, because
    the door renews it before the call."""
    try:
        door = dispatch_door.load()
        door.find_codex("linux")
        st = door.status("linux", override)
    except Exception as exc:  # noqa: BLE001 - any cause is a named refusal, never a daemon crash
        return False, f"{type(exc).__name__}: {exc}"
    if st["state"] in ("SIGNED_IN", "EXPIRED"):
        return True, f"one sign-in, {st['state']} in {st['home']}"
    return False, (f"{st['state']} in {st['home']}{': ' + st['why'] if st.get('why') else ''}; renew: python3 "
                   f"{dispatch_door.BIN / 'gpt_door.py'} renew")


def png_info(path: Path) -> dict:
    return dispatch_door.load("image_guard").png_info(Path(path))
