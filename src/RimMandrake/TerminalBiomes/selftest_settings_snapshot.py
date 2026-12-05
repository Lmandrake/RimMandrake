"""Offline regression for a failed Terminal Biomes settings snapshot."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

import validation as V


class SettingsSnapshotTest(TestCase):
    def test_failed_snapshot_leaves_settings_alone_and_retries_all_reads(self):
        prior = {"first": True, "second": True}
        settings = {field: ("bool", False) for field in prior}
        snapshot = {}
        calls = []

        def get(_t, field):
            calls.append(field)
            if calls == ["first", "second"]:
                raise V.ExpectationFailed("read failed")
            return prior[field]

        t = SimpleNamespace(session=object())
        with patch.multiple(V, SD=settings, _SNAP=snapshot, _comp=lambda *a, **kw: nullcontext(), _get=get):
            with patch.object(V, "_put") as put:
                flip = V._make_flip("second", "bool", False)
                with self.assertRaisesRegex(V.ExpectationFailed, "read failed"):
                    flip(t)
                self.assertEqual((put.call_args_list, snapshot), ([], {}))
                flip(t)
                self.assertEqual(calls, ["first", "second", "first", "second"])
                self.assertEqual(snapshot, prior)
                self.assertEqual(put.call_args.args, (t, "second", True))


if __name__ == "__main__":
    main()
