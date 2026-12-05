#!/usr/bin/env python3
"""Require a separate test and planted fault for each promise on a page."""
import contextlib
import io
from pathlib import Path
import tempfile
from unittest.mock import patch

import lint_reads_promise_breaks_accept as acceptance


def main():
    mod = "seat_restart"
    with tempfile.TemporaryDirectory() as directory:
        page = Path(directory) / "boundary.md"
        page.write_text(
            "## PROMISES\n\n"
            "- **unreadable-transcript-is-no-reading.** Unreadable transcripts return None.\n"
            "- **unreadable transcript is no reading.** Truncated transcripts return None.\n",
            encoding="utf-8",
        )
        mutations = [acceptance.MUT[0]]
        output = io.StringIO()
        with patch.object(acceptance, "PAGES", {mod: page}), patch.object(acceptance, "MUT", mutations):
            with contextlib.redirect_stdout(output):
                result = acceptance.main()
    if result != 3 or "t_unreadable_transcript_is_no_reading" not in output.getvalue():
        print(f"FAIL: expected duplicate-test refusal, got exit {result}\n{output.getvalue()}")
        return 1
    print("PASS: distinct promises that map to the same test are refused")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
