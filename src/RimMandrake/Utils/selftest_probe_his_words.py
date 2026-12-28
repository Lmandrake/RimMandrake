"""Repeated requests have independent ledger windows."""
import json
import tempfile
from pathlib import Path

import probe_his_words as probe


def main():
    monday, friday = "2026-12-21T12:00:00Z", "2026-12-25T12:00:00Z"
    words = "Please review the new colony report"
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp) / name for name in ("first.jsonl", "second.jsonl")]
        first, second = [
            {"uuid": uid, "type": "user", "timestamp": stamp, "message": {"content": words}}
            for uid, stamp in (("first", monday), ("second", friday))
        ]
        paths[0].write_text(json.dumps(first) + "\n")
        paths[1].write_text("\n".join(map(json.dumps, (first, second))) + "\n")
        rows = probe.classify(probe.messages(monday, "2026-12-26", paths),
                              [{"ts": monday, "ownerSaid": words}])
        assert [row["home"] for row in rows] == ["QUOTED", "NO HOME"], rows


if __name__ == "__main__":
    main()
