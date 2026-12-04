#!/usr/bin/env python3
"""Exercise the source index client's stdio framing without a RimSage install."""

import sys
import unittest
from unittest.mock import patch

import selftest_own_source_index as client


SERVER = r"""
import json
import sys
import time

request = json.loads(sys.stdin.readline())
reply = json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": "answer"})
if sys.argv[1] == "batched":
    notification = json.dumps({"jsonrpc": "2.0", "method": "notifications/message",
                               "params": {"level": "info", "data": "ready"}})
    sys.stdout.write(notification + "\n" + reply + "\n")
    sys.stdout.flush()
    sys.stdin.read()
else:
    sys.stdout.write(reply[:10])
    sys.stdout.flush()
    time.sleep(1)
    sys.stdout.write(reply[10:] + "\n")
    sys.stdout.flush()
"""


class StdioTests(unittest.TestCase):
    def start_server(self, mode):
        deadline = patch.object(client, "ANSWER_S", 0.25)
        deadline.start()
        self.addCleanup(deadline.stop)
        server = client.Server({"command": sys.executable, "args": ["-c", SERVER, mode]})
        self.addCleanup(server.p.stdout.close)
        self.addCleanup(server.close)
        return server

    def test_reply_buffered_after_notification(self):
        server = self.start_server("batched")
        self.assertEqual(server.request("initialize", {}), "answer")

    def test_partial_reply_respects_deadline(self):
        server = self.start_server("partial")
        with self.assertRaisesRegex(client.CouldNotLook, "no answer to initialize"):
            server.request("initialize", {})


if __name__ == "__main__":
    unittest.main()
