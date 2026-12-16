#!/usr/bin/env python3
"""Static ledger metadata avoids live controls; recorded view output and fresh controls stay intact."""
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modledger as M

VALUES = {"context.holder_max_tokens": 400000, "modledger.packet_budget_tokens": 25000,
          "modledger.lease_idle_minutes": 45}


def t_recorded_views_avoid_static_control_reads():
    fixture = json.loads((Path(__file__).parent / "fixtures/modledger_static_metadata.json").read_text())
    with patch.object(M.CS, "read_snapshot", return_value=VALUES) as snapshots:
        with patch.object(M, "read", return_value=fixture["events"]), patch.object(M, "_offsets", return_value=fixture["offsets"]):
            views = M.render_views("/fixture", "GimmeSomeSlack")
    digest = hashlib.sha256(json.dumps(views, sort_keys=True).encode()).hexdigest()
    assert digest == fixture["views_sha256"], (digest, fixture["views_sha256"])
    assert snapshots.call_count <= 3, ("control snapshots", snapshots.call_count, "maximum", 3)
    print("PASS recorded 15-event views keep the same bytes; control snapshots", snapshots.call_count)


def t_static_metadata_needs_no_control_snapshot():
    expected = json.loads(Path(M.CONFIG_PATH).read_text())
    with patch.object(M.CS, "read_snapshot", side_effect=AssertionError("static metadata reached controls")):
        assert M.std() == expected["standard"]
        assert M.tokens("a" * 18) == 10
        assert M.kind_allowed("DISPATCH", "version.open")
        assert M._one("an ordinary line", "modledger show") == "an ordinary line"


def t_offsets_use_file_sizes():
    with tempfile.TemporaryDirectory() as root:
        folder = Path(root) / "design/concepts/Fixture/ledger"
        folder.mkdir(parents=True)
        (folder / "BACKFILL.jsonl").write_bytes("Δelta\n".encode())
        (folder / "OWNER.jsonl").write_bytes(b"")
        (folder / "unexpected.jsonl").write_bytes(b"x")
        original_open = Path.open

        def reject_shard_open(path, *args, **kwargs):
            if path.parent == folder and path.suffix == ".jsonl":
                raise AssertionError(f"offsets opened shard {path.name}")
            return original_open(path, *args, **kwargs)

        with patch.object(M, "_shard_bytes", wraps=M._shard_bytes) as whole_reads:
            with patch.object(Path, "open", reject_shard_open):
                offsets = M._offsets(root, "Fixture")
        assert offsets == {"BACKFILL": 7, "OWNER": 0, "unexpected": 1}, offsets
        assert whole_reads.call_count == 0, ("whole shard reads", whole_reads.call_count)


def t_public_config_reads_current_controls():
    changed = dict(VALUES, **{"context.holder_max_tokens": 300000, "modledger.packet_budget_tokens": 12000,
                              "modledger.lease_idle_minutes": 60})
    with patch.object(M.CS, "read_snapshot", side_effect=[VALUES, changed]) as snapshots:
        first = dict(M.config())
        second = dict(M.config())
    assert first["holder_context_ceiling_tokens"] == 400000
    assert second["holder_context_ceiling_tokens"] == 300000
    assert first["packet_budget_tokens"] == 25000 and second["packet_budget_tokens"] == 12000
    assert first["lease_idle_minutes"] == 45 and second["lease_idle_minutes"] == 60
    assert snapshots.call_count == 2


def main():
    failures = []
    for test in (t_recorded_views_avoid_static_control_reads, t_static_metadata_needs_no_control_snapshot,
                 t_public_config_reads_current_controls, t_offsets_use_file_sizes):
        try:
            test()
            print("PASS", test.__name__)
        except AssertionError as error:
            failures.append(test.__name__)
            print("FAIL", test.__name__, str(error))
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
