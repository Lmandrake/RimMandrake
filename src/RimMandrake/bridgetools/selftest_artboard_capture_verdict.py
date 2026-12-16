#!/usr/bin/env python3
"""selftest_artboard_capture_verdict.py - verdict classification of selftest_artboard_capture.main().

Danger guarded:
1) An MSBuild SDK warning (`warning NETSDK1057`, `warning NETSDK1138`, etc.) during a build whose
   compiled harness then catches a real production regression (`rc != 0`, no `error CS`) must read
   FAIL (rc 1), never COULD NOT LOOK (UE.UNMEASURED_RC). Only MSBuild SDK errors (`error NETSDK`)
   trigger COULD NOT LOOK.
2) An OSError or subprocess.TimeoutExpired during the PLANTS loop after an earlier check already
   recorded a failure must keep FAIL (rc 1), never downgrade the run to UNMEASURED.

Offline: mocks dotnet() and run() against a temporary synthetic source file; builds nothing.
"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_selftests as RS  # noqa: E402
import selftest_artboard_capture as SAC  # noqa: E402
import unmeasured_exit as UE  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def _run_main(run_side_effect):
    """Run SAC.main() with a fake dotnet, synthetic SOURCE, and mocked run() -> (rc, stdout)."""
    synth = "\n".join(dict.fromkeys(old for old, _, _ in SAC.PLANTS)) + "\n"
    with tempfile.TemporaryDirectory(prefix="artboard_verdict_") as td:
        src_path = os.path.join(td, "JawaBenchArtboardTools.cs")
        with open(src_path, "w", encoding="utf-8") as f:
            f.write(synth)
        buf = io.StringIO()
        with patch.object(SAC, "dotnet", return_value="/fake/dotnet"), \
                patch.object(SAC, "SOURCE", src_path), \
                patch.object(SAC, "run", side_effect=run_side_effect), \
                contextlib.redirect_stdout(buf):
            rc = SAC.main()
        return rc, buf.getvalue()


def _planted_red_results():
    return [(1, "FAIL: " + says + "\n") for _, _, says in SAC.PLANTS]


def t_warning_netsdk_with_prod_fail_is_fail():
    prod = (
        1,
        "Microsoft.NET.Sdk.targets(1,1): warning NETSDK1057: You are using a preview version of .NET.\n"
        "FAIL: must use transparent depth ranks\n",
    )
    rc, out = _run_main([prod] + _planted_red_results())
    state = RS.classify(rc, out)[0]
    check(rc == 1 and not UE.could_not_look(rc, out) and state == "FAIL"
          and "FAIL the harness is red on JawaBenchArtboardTools.cs" in out,
          "warning NETSDK + real production failure reads FAIL, not UNMEASURED (rc=%s, state=%s)" % (rc, state))


def t_error_netsdk_is_unmeasured():
    prod = (
        1,
        "Microsoft.NET.TargetFrameworkInference.targets(166,5): error NETSDK1045: "
        "The current .NET SDK does not support targeting .NET 10.0.\n"
        "The build failed. Fix the build errors and run again.\n",
    )
    rc, out = _run_main([prod])
    state = RS.classify(rc, out)[0]
    check(rc == UE.UNMEASURED_RC and UE.could_not_look(rc, out) and state == "UNMEASURED",
          "error NETSDK1045 reads UNMEASURED (rc=%s, state=%s)" % (rc, state))


def t_planted_timeout_after_plant_fail_keeps_fail():
    seq = [
        (0, "PASS: all ArtboardCapture\n"),
        (0, "PASS: all ArtboardCapture\n"),  # plant #1 did not go red -> FAIL
        subprocess.TimeoutExpired(cmd="dotnet", timeout=600),
    ]
    rc, out = _run_main(seq)
    state = RS.classify(rc, out)[0]
    check(rc == 1 and not UE.could_not_look(rc, out) and state == "FAIL",
          "planted TimeoutExpired after earlier plant FAIL keeps FAIL (rc=%s, state=%s)" % (rc, state))


def t_planted_oserror_after_prod_fail_keeps_fail():
    seq = [
        (1, "FAIL: must never Camera.Render()\n"),
        OSError("spawn failed"),
    ]
    rc, out = _run_main(seq)
    state = RS.classify(rc, out)[0]
    check(rc == 1 and not UE.could_not_look(rc, out) and state == "FAIL",
          "planted OSError after production FAIL keeps FAIL (rc=%s, state=%s)" % (rc, state))


def t_planted_timeout_without_prior_fail_is_unmeasured():
    seq = [
        (0, "PASS: all ArtboardCapture\n"),
        subprocess.TimeoutExpired(cmd="dotnet", timeout=600),
    ]
    rc, out = _run_main(seq)
    state = RS.classify(rc, out)[0]
    check(rc == UE.UNMEASURED_RC and UE.could_not_look(rc, out) and state == "UNMEASURED",
          "planted TimeoutExpired with no prior FAIL reads UNMEASURED (rc=%s, state=%s)" % (rc, state))


def t_all_green_passes():
    seq = [(0, "PASS: all ArtboardCapture\n")] + _planted_red_results()
    rc, out = _run_main(seq)
    state = RS.classify(rc, out)[0]
    check(rc == 0 and state == "PASS",
          "green production + all planted faults red reads PASS (rc=%s, state=%s)" % (rc, state))


def main():
    for fn in (
        t_warning_netsdk_with_prod_fail_is_fail,
        t_error_netsdk_is_unmeasured,
        t_planted_timeout_after_plant_fail_keeps_fail,
        t_planted_oserror_after_prod_fail_keeps_fail,
        t_planted_timeout_without_prior_fail_is_unmeasured,
        t_all_green_passes,
    ):
        fn()
    print("selftest_artboard_capture_verdict: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
