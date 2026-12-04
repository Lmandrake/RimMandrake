"""Offline regression checks for the Archmagi evidence checker."""

import unittest

from check_archmagi import recurrence, timestamp


class RecurrenceTest(unittest.TestCase):
    def test_recurrence_requires_frame_in_order_four_report(self):
        trial = {
            "workload": "Read the same file in 16 KiB chunks once per second",
            "recurrence": {
                "timestamp": "2026-12-03T10:00:00+00:00",
                "report": (
                    "python3: page allocation failure: order:4, mode:0x40c40\n"
                    " alloc_pages+0x20/0x80\n"
                    "python3: page allocation failure: order:0, mode:0x40c40\n"
                    " p9_fcall_init+0x33/0x80"
                ),
            },
        }
        start = timestamp("2026-12-03T10:01:00+00:00")
        with self.assertRaisesRegex(ValueError, "missing order-4 9p recurrence evidence"):
            recurrence(trial, start)

        trial["recurrence"]["report"] += (
            "\npython3: page allocation failure: order:4, mode:0x40c40\n"
            " ? p9_fcall_init+0x33/0x80"
        )
        recurrence(trial, start)


if __name__ == "__main__":
    unittest.main()
