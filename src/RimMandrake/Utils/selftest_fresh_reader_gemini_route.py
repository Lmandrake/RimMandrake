#!/usr/bin/env python3
"""A fresh read of a fix goes to Gemini (agy) as an equal of Codex.
Boundary page: design/specs/2026-12-01-fresh-read-beside-run/boundary.md (§Provider, §the-read-goes-to-the-other-reader).
Item RIMMANDRAKE_EXTEND_FRESH_READER_TO_GEMINI_EQUAL_TO_CODEX. Offline: a fixture git repo and fake readers.

The three cases of the item:
  1. Codex spent  -> `fresh_reader.py read` takes the Gemini route and seals a result.
  2. Gemini spent -> it takes the Codex route (the Gemini route is never asked while Codex can read).
  3. both spent   -> COULD NOT LOOK, naming both causes, and nothing is sealed.
Beside them: a sealed result names the provider and model that read, the repair goes back to the provider that read
(an old record with no reader name is Codex's), and the Gemini transport keeps the packet blind.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.join(HERE, "..", "rimflow")
for _p in (RIMFLOW, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fresh_reader as FR  # noqa: E402

B = FR.beside
CODEX_SPENT = "Codex is spent until 11:36 PM PST (usage limit)"
GEMINI_SPENT = "agy has 0% weekly allowance left"


def open_route(provider, model):
    return {"provider": provider, "model": model, "machine": "Host", "account": provider.lower(), "effort": None,
            "session": None, "bound": True}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name, "repo")
        self.root.mkdir()
        self.store = Path(self.temp.name, "records")
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.net")
        self.git("config", "user.name", "Test")
        (self.root / "code.py").write_text("print('fixed')\n")
        self.git("add", ".")
        self.git("commit", "-qm", "the fix")
        self.sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.sha)
        self.paths = ["code.py"]
        for name, value in (("record_store", self.store), ("check_stops", None)):
            p = patch.object(B, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        for target, name, value in ((B, "page_inputs", {"code.py": []}), (FR, "flag_kind", None),
                                    (FR, "covered_elsewhere", False)):
            p = patch.object(target, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def read(self, closed=(), reader_errors=None):
        """Run the real read_published. `closed`: providers whose router route is closed (value = why). `reader_errors`:
        providers whose reader raises CouldNotLook when called. -> (rc or the CouldNotLook, [(provider, model) asked of
        the router], [providers whose reader ran])."""
        asked, ran = [], []
        closed, reader_errors = dict(closed), dict(reader_errors or {})
        models = {"codex": B.READER_MODEL, "gemini": "gemini-4-neon-high"}

        def router(req):
            who = req["provider_order"]
            asked.append(who)
            if who in closed:
                return {"provider": None, "why": closed[who], "bound": True}
            return open_route(who.capitalize(), req.get("model") or models[who])

        def reader(packet, route):
            who = route["provider"].lower()
            ran.append(who)
            if who in reader_errors:
                raise B.CouldNotLook(reader_errors[who])
            return who + "-reader-session", {p: {"decision": "PASS"} for p in packet["requested"]}

        fx = {"router_binds": True, "router_route": router, "skip_git_makers": True, "reader": reader}
        with patch.object(B, "published_sha", side_effect=lambda root, sha: sha), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                out = FR.read_published(self.root, self.sha, self.paths, router_fx=fx)
            except B.CouldNotLook as error:
                out = error
        return out, asked, ran

    def sealed(self):
        found = list((self.store / self.sha).glob("*.json"))
        return [json.loads(p.read_text()) for p in found if not p.name.endswith(".repair.json")]


class RouteCases(Fixture):
    def test_with_codex_spent_the_read_takes_the_gemini_route_and_seals_a_result(self):
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT})
        self.assertEqual(out, 0)
        self.assertEqual(ran, ["gemini"], "the read must run on Gemini, and only on Gemini")
        self.assertTrue(B.completed(self.store, self.sha, self.paths), "a Gemini result must close the fix")
        record, = self.sealed()
        self.assertEqual(record["reader"]["provider"], "Gemini")
        self.assertEqual(record["reader"]["model"], "gemini-4-neon-high")
        self.assertEqual(record["session"], "gemini-reader-session")

    def test_with_gemini_spent_the_read_takes_the_codex_route(self):
        out, asked, ran = self.read(closed={"gemini": GEMINI_SPENT})
        self.assertEqual(out, 0)
        self.assertEqual(ran, ["codex"])
        self.assertNotIn("gemini", asked, "Gemini is asked only when Codex cannot read")
        record, = self.sealed()
        self.assertEqual(record["reader"], {"provider": "Codex", "model": B.READER_MODEL})

    def test_with_both_spent_the_read_is_could_not_look_and_names_both(self):
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT, "gemini": GEMINI_SPENT})
        self.assertIsInstance(out, B.CouldNotLook)
        text = str(out)
        self.assertIn(CODEX_SPENT, text)
        self.assertIn(GEMINI_SPENT, text)
        self.assertEqual(ran, [])
        self.assertEqual(self.sealed(), [])
        self.assertFalse(B.completed(self.store, self.sha, self.paths))

    def test_a_reader_that_cannot_look_hands_the_read_to_the_other_provider_with_no_wait(self):
        # the router had room on Codex, but the call itself said usage limit: the read goes to Gemini at once
        out, asked, ran = self.read(reader_errors={"codex": "Codex reader exited 1: usage limit"})
        self.assertEqual(out, 0)
        self.assertEqual(ran, ["codex", "gemini"])
        record, = self.sealed()
        self.assertEqual(record["reader"]["provider"], "Gemini")

    def test_both_readers_failing_after_open_routes_names_both_causes(self):
        out, asked, ran = self.read(reader_errors={"codex": "usage limit of Codex", "gemini": "agy signed out"})
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("usage limit of Codex", str(out))
        self.assertIn("agy signed out", str(out))
        self.assertEqual(self.sealed(), [])

    def test_a_route_naming_the_makers_session_is_never_a_reader(self):
        bad = {"provider": "Gemini", "model": "gemini-4-neon-high", "session": "maker-1"}
        with self.assertRaises(B.CouldNotLook):
            FR.route_fresh_read(self.root, self.sha, self.paths, provider="gemini", maker_sessions=["maker-1"],
                                router_fx={"router_binds": True, "skip_git_makers": True,
                                           "router_route": lambda req: dict(bad)})

    def test_a_route_of_another_provider_than_asked_is_refused(self):
        with self.assertRaises(B.CouldNotLook):
            FR.route_fresh_read(self.root, self.sha, self.paths, provider="gemini",
                                router_fx={"router_binds": True, "skip_git_makers": True,
                                           "router_route": lambda req: open_route("Codex", B.READER_MODEL)})
        with self.assertRaises(B.CouldNotLook):
            FR.route_fresh_read(self.root, self.sha, self.paths, provider="codex",
                                router_fx={"router_binds": True, "skip_git_makers": True,
                                           "router_route": lambda req: open_route("Gemini", "gemini-4-neon-high")})

    def test_with_the_router_off_the_unbound_route_is_codex_first_then_gemini(self):
        fx = {"router_binds": False}
        first = FR.route_fresh_read(self.root, self.sha, self.paths, router_fx=fx)
        second = FR.route_fresh_read(self.root, self.sha, self.paths, provider="gemini", router_fx=fx)
        self.assertEqual((first["provider"], first["model"]), ("Codex", B.READER_MODEL))
        self.assertEqual(second["provider"], "Gemini")
        self.assertTrue(second["model"].startswith("gemini-"))
        self.assertTrue(first["blind"] and second["blind"])

    def test_the_gemini_request_to_the_router_asks_for_gemini_and_a_blind_read_only_reader(self):
        seen = {}
        FR.route_fresh_read(self.root, self.sha, self.paths, provider="gemini",
                            router_fx={"router_binds": True, "skip_git_makers": True,
                                       "router_route": lambda req: seen.update(req) or open_route("Gemini", req["model"])})
        self.assertEqual(seen["provider_order"], "gemini")
        self.assertTrue(seen["model"].startswith("gemini-"))
        for key in ("blind_judge", "fresh_reader", "read_only", "keep_model"):
            self.assertTrue(seen[key], key)
        self.assertEqual(seen["kind"], "fresh_reader")


class RepairGoesToTheReader(Fixture):
    def dispatch(self, record):
        with patch.object(B, "repair_with_codex", return_value="CODEX") as codex, \
                patch("fresh_read_gemini.repair_with_gemini", return_value="GEMINI") as gemini:
            out = FR.repair_for(Path("."), Path("."), [record], hand=None)
        return out, codex.call_count, gemini.call_count

    def test_a_gemini_record_is_repaired_by_gemini(self):
        self.assertEqual(self.dispatch({"reader": {"provider": "Gemini", "model": "m"}}), ("GEMINI", 0, 1))

    def test_a_codex_record_and_an_old_record_are_repaired_by_codex(self):
        self.assertEqual(self.dispatch({"reader": {"provider": "Codex", "model": "m"}}), ("CODEX", 1, 0))
        self.assertEqual(self.dispatch({}), ("CODEX", 1, 0))

    def test_gemini_repair_resumes_the_sealed_session_and_checks_stamp_and_flag(self):
        import fresh_read_gemini as G
        import review_identity as RI

        self.assertEqual(RI.maker_marks({"ANTIGRAVITY_CONVERSATION_ID": "g-conv-1"})["session"], "g-conv-1")
        verdict = {"code.py": {"decision": "FIX", "case": "bad output", "repair": "fix output"}}
        seen = {}
        flag_next = [False]

        def runner(argv, **kw):
            seen["argv"], seen["kw"] = argv, kw
            fixed = "print('repaired by gemini')\n"
            (self.root / "code.py").write_text(fixed)
            paths = ["code.py"]
            if flag_next[0]:
                flag = self.root / "infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl"
                flag.parent.mkdir(parents=True, exist_ok=True)
                flag.write_text(json.dumps({
                    "path": "code.py", "event": "flag", "sha256": hashlib.sha256(fixed.encode()).hexdigest(),
                }) + "\n")
                paths.append(str(flag.relative_to(self.root)))
            self.git("add", *paths)
            self.git("commit", "-qm", "gemini repair", "-m", "Made-in-session: g-conv-1")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            reply = json.dumps({"conversation_id": "g-conv-1", "status": "SUCCESS", "response": landed})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        # First seal the finding via read_fix, then run the real repair_with_gemini.
        with self.assertRaises(B.CouldNotLook):
            B.read_fix(self.root, self.store, self.sha, self.paths,
                       lambda _: ("g-conv-1", verdict, {"provider": "Gemini", "model": "gemini-4-neon-high"}))
        with patch.object(G, "local_agy", return_value="/x/agy"), \
                patch.dict(os.environ, {"CLAUDE_SESSION_ID": "caller-claude", "RM_ROLE_UNIT": "rm-caller-1"}):
            # Without a published flag, finish_repair refuses the repair.
            with self.assertRaisesRegex(B.CouldNotLook, "missing a changed file or its published flag"):
                B.read_fix(self.root, self.store, self.sha, self.paths,
                           lambda _: self.fail("sealed finding must not be read again"),
                           repair=lambda recs: G.repair_with_gemini(self.root, self.store, recs, runner=runner))
            self.assertFalse(B.completed(self.store, self.sha, self.paths))
            # With the flag published, the same repair_with_gemini completes the read.
            flag_next[0] = True
            B.read_fix(self.root, self.store, self.sha, self.paths,
                       lambda _: self.fail("sealed finding must not be read again"),
                       repair=lambda recs: G.repair_with_gemini(self.root, self.store, recs, runner=runner))
        self.assertTrue(B.completed(self.store, self.sha, self.paths))
        argv, kw = seen["argv"], seen["kw"]
        self.assertEqual(argv[0], "/x/agy")
        self.assertEqual(argv[argv.index("--conversation") + 1], "g-conv-1")
        self.assertEqual(argv[argv.index("--model") + 1], "gemini-4-neon-high")
        prompt = [a for a in argv if a.startswith("--print=")][0]
        self.assertIn("Your judgment is sealed.", prompt)
        self.assertEqual(kw["cwd"], str(self.root))
        self.assertEqual(kw["env"]["ANTIGRAVITY_CONVERSATION_ID"], "g-conv-1")
        self.assertEqual(kw["env"]["RM_INLINE_READER_REPAIR"], "1")
        self.assertNotIn("CLAUDE_SESSION_ID", kw["env"])
        self.assertNotIn("RM_ROLE_UNIT", kw["env"])


class GeminiTransport(Fixture):
    PACKET = {"requested": ["code.py"], "inputs": {"code.py": []}, "files": {"code.py": "print('fixed')\n"}}

    def run_read(self, stdout, rc=0, stderr=""):
        import fresh_read_gemini as G
        seen = {}

        def runner(argv, **kw):
            seen["argv"], seen["kw"] = argv, kw
            cwd = kw.get("cwd")
            if cwd:
                seen["room"] = sorted(os.listdir(cwd))
                seen["packet"] = (Path(cwd) / "packet.json").read_text() if (Path(cwd) / "packet.json").exists() else None
            return subprocess.CompletedProcess(argv, rc, stdout, stderr)

        with tempfile.TemporaryDirectory() as t, patch.object(G, "local_agy", return_value="/x/agy"):
            try:
                out = G.read_with_gemini(Path(t), self.PACKET, runner=runner, model="gemini-4-neon-high")
            except B.CouldNotLook as error:
                out = error
        return out, seen

    def test_the_packet_goes_in_one_file_of_an_empty_room_and_the_brief_in_the_prompt(self):
        answer = json.dumps({"code.py": {"decision": "PASS"}})
        reply = json.dumps({"conversation_id": "c-1", "status": "SUCCESS", "response": answer, "num_turns": 1})
        out, seen = self.run_read(reply)
        self.assertEqual(out, ("c-1", {"code.py": {"decision": "PASS"}}))
        self.assertEqual(seen["room"], ["packet.json"], "the room holds the packet and nothing else")
        self.assertEqual(json.loads(seen["packet"]), self.PACKET)
        prompt = [a for a in seen["argv"] if a.startswith("--print=")][0]
        self.assertIn("independent fresh reader", prompt)
        self.assertNotIn("print('fixed')", prompt, "the file text travels in the packet file, not in the argument")
        self.assertIn("--output-format", seen["argv"])
        self.assertNotIn("--conversation", seen["argv"], "a read starts a new conversation")

    def test_a_fenced_answer_is_read(self):
        answer = "```json\n" + json.dumps({"code.py": {"decision": "PASS"}}) + "\n```"
        reply = json.dumps({"conversation_id": "c-2", "status": "SUCCESS", "response": answer})
        self.assertEqual(self.run_read(reply)[0][1], {"code.py": {"decision": "PASS"}})

    def test_a_failed_call_names_its_cause_never_an_empty_one(self):
        out, _ = self.run_read("", rc=1, stderr="quota exhausted for gemini")
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("quota exhausted for gemini", str(out))
        # an agy status other than SUCCESS is no result, even when its text happens to read as a verdict
        bad = json.dumps({"conversation_id": "c-3", "status": "ERROR",
                          "response": json.dumps({"code.py": {"decision": "PASS"}})})
        out, _ = self.run_read(bad)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("ERROR", str(out))

    def test_an_answer_that_is_no_json_object_is_could_not_look(self):
        reply = json.dumps({"conversation_id": "c-4", "status": "SUCCESS", "response": "I think it is fine."})
        out, _ = self.run_read(reply)
        self.assertIsInstance(out, B.CouldNotLook)

    def test_with_no_agy_here_the_read_goes_over_ssh_and_the_packet_travels_on_stdin(self):
        import fresh_read_gemini as G
        seen = {}

        def runner(argv, **kw):
            seen["argv"], seen["input"] = argv, kw.get("input")
            reply = json.dumps({"conversation_id": "c-5", "status": "SUCCESS",
                                "response": json.dumps({"code.py": {"decision": "PASS"}})})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with tempfile.TemporaryDirectory() as t, patch.object(G, "local_agy", return_value=None), \
                patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "someone@somewhere"}):
            out = G.read_with_gemini(Path(t), self.PACKET, runner=runner, model="gemini-4-neon-high")
        self.assertEqual(out[0], "c-5")
        self.assertEqual(seen["argv"][0], "ssh")
        self.assertIn("someone@somewhere", seen["argv"])
        self.assertEqual(json.loads(seen["input"]), self.PACKET)

    def test_no_agy_and_no_host_is_could_not_look_with_the_cause(self):
        import fresh_read_gemini as G
        with tempfile.TemporaryDirectory() as t, patch.object(G, "local_agy", return_value=None), \
                patch.object(G, "agy_host", return_value=None):
            with self.assertRaises(B.CouldNotLook) as raised:
                G.read_with_gemini(Path(t), self.PACKET, runner=lambda *a, **k: self.fail("nothing may run"),
                                   model="gemini-4-neon-high")
        self.assertIn("agy", str(raised.exception))

    def test_default_agy_host_and_model_follow_live_line_and_env(self):
        import fresh_read_gemini as G
        import gemini_lane as GL
        import live_line as LL

        with patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "", "FRESH_READER_GEMINI_MODEL": ""}):
            self.assertEqual(G.agy_host(), LL.HOSTS["archmagi"][1])
            self.assertEqual(G.reader_model(), GL.DEFAULT_MODEL)
        with patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "me@other",
                                     "FRESH_READER_GEMINI_MODEL": "gemini-4-carbon-high"}):
            self.assertEqual(G.agy_host(), "me@other")
            self.assertEqual(G.reader_model(), "gemini-4-carbon-high")

    def test_repair_with_no_local_agy_leaves_finding_sealed_and_resumes_where_agy_is(self):
        import fresh_read_gemini as G

        verdict = {"code.py": {"decision": "TEST GAP", "case": "missing check", "repair": "add check"}}
        with patch.object(G, "local_agy", return_value=None):
            with self.assertRaisesRegex(B.CouldNotLook, "needs agy in this clone's host"):
                B.read_fix(self.root, self.store, self.sha, self.paths,
                           lambda _: ("g-remote-1", verdict, {"provider": "Gemini", "model": "gemini-4-neon-high"}),
                           repair=lambda recs: G.repair_with_gemini(
                               self.root, self.store, recs, runner=lambda *a, **k: self.fail("no local agy")))
        self.assertFalse(B.completed(self.store, self.sha, self.paths))
        self.assertEqual(len(self.sealed()), 1, "the finding stays sealed while awaiting a host with agy")

        def local_runner(argv, **kw):
            (self.root / "selftest_code.py").write_text("assert True\n")
            self.git("add", "selftest_code.py")
            self.git("commit", "-qm", "cover gap", "-m", "Made-in-session: g-remote-1")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            reply = json.dumps({"conversation_id": "g-remote-1", "status": "SUCCESS", "response": landed})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with patch.object(G, "local_agy", return_value="/x/agy"):
            B.read_fix(self.root, self.store, self.sha, self.paths,
                       lambda _: self.fail("rerun on a host with agy must resume the sealed finding, not re-read"),
                       repair=lambda recs: G.repair_with_gemini(self.root, self.store, recs, runner=local_runner))
        self.assertTrue(B.completed(self.store, self.sha, self.paths))


class GeminiRepair(unittest.TestCase):
    RECORD = {"commit": "a" * 40, "session": "conv-7", "reader": {"provider": "Gemini", "model": "gemini-4-neon-medium"},
              "decisions": {"code.py": {"decision": "FIX", "case": "c", "repair": "r"}}}

    def repair(self, runner, agy="/x/agy", hand=None):
        import fresh_read_gemini as G
        calls = {}
        fixer_env = {"CLAUDE_SESSION_ID": "fixer", "CODEX_THREAD_ID": "fixer", "RM_DETACHED_UNIT": "rm-fixer",
                     "ANTIGRAVITY_CONVERSATION_ID": "fixer"}
        with patch.dict(os.environ, fixer_env), patch.object(G, "local_agy", return_value=agy), \
                patch.object(B, "check_stops", side_effect=lambda f, hand=None: calls.update(hand=hand)), \
                patch.object(B, "git", return_value="main"), \
                patch.object(B, "finish_repair", side_effect=lambda *a: calls.update(finish=a) or "REPAIRED"):
            try:
                out = G.repair_with_gemini(Path("/clone"), Path("/store"), [dict(self.RECORD)], hand=hand, runner=runner)
            except B.CouldNotLook as error:
                out = error
        return out, calls

    def test_the_repair_resumes_the_sealed_conversation_in_the_clone_as_a_distinct_maker(self):
        seen = {}

        def runner(argv, **kw):
            seen.update(argv=argv, kw=kw)
            reply = json.dumps({"conversation_id": "conv-7", "status": "SUCCESS", "response": "b" * 40})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        out, calls = self.repair(runner, hand="the order")
        self.assertEqual(out, "REPAIRED")
        argv = seen["argv"]
        self.assertEqual(argv[argv.index("--conversation") + 1], "conv-7")
        self.assertEqual(argv[argv.index("--model") + 1], "gemini-4-neon-medium", "the sealed reader's model continues")
        self.assertEqual(seen["kw"]["cwd"], "/clone")
        env = seen["kw"]["env"]
        self.assertEqual(env["ANTIGRAVITY_CONVERSATION_ID"], "conv-7", "the publish stamps the reader, not the fixer")
        for var in ("CLAUDE_SESSION_ID", "CODEX_THREAD_ID", "RM_DETACHED_UNIT"):
            self.assertNotIn(var, env, var + " is the fixer's own")
        self.assertEqual(env["RM_INLINE_READER_REPAIR"], "1")
        self.assertEqual(calls["hand"], "the order", "the Conductor's order reaches the stop check of the repair")
        self.assertEqual(calls["finish"][4], "conv-7", "the continued conversation id is what finish_repair checks")

    def test_with_no_agy_in_this_clones_host_the_repair_is_could_not_look_and_runs_nothing(self):
        out, _ = self.repair(lambda *a, **k: self.fail("nothing may run"), agy=None)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("agy", str(out))

    def test_a_hung_or_missing_agy_is_could_not_look_never_a_crash(self):
        def hung(argv, **kw):
            raise subprocess.TimeoutExpired(argv, 5)

        def missing(argv, **kw):
            raise FileNotFoundError("agy")

        for runner in (hung, missing):
            out, _ = self.repair(runner)
            self.assertIsInstance(out, B.CouldNotLook)
        import fresh_read_gemini as G
        for runner in (hung, missing):
            with tempfile.TemporaryDirectory() as t, patch.object(G, "local_agy", return_value="/x/agy"):
                with self.assertRaises(B.CouldNotLook):
                    G.read_with_gemini(Path(t), GeminiTransport.PACKET, runner=runner, model="gemini-4-neon-high")

    def test_an_error_object_as_the_response_of_a_failed_call_is_could_not_look_not_a_type_error(self):
        import fresh_read_gemini as G
        reply = json.dumps({"conversation_id": "c", "status": "ERROR", "response": {"error": "quota"}})
        with self.assertRaises(B.CouldNotLook) as raised:
            G.parse_reply(subprocess.CompletedProcess([], 0, reply, ""))
        self.assertIn("quota", str(raised.exception))


class GeminiChoices(unittest.TestCase):
    def test_the_model_is_the_named_one_else_the_gemini_lanes_default(self):
        import fresh_read_gemini as G
        import gemini_lane as GL
        with patch.dict(os.environ, {"FRESH_READER_GEMINI_MODEL": "gemini-4-carbon-low"}):
            self.assertEqual(G.reader_model(), "gemini-4-carbon-low")
        for blank in ("", "  "):
            with patch.dict(os.environ, {"FRESH_READER_GEMINI_MODEL": blank}):
                self.assertEqual(G.reader_model(), GL.DEFAULT_MODEL)
        with patch.dict(os.environ):
            os.environ.pop("FRESH_READER_GEMINI_MODEL", None)
            self.assertEqual(G.reader_model(), GL.DEFAULT_MODEL)

    def test_the_agy_host_is_the_named_one_else_the_archmagi_target_of_live_line(self):
        import fresh_read_gemini as G
        import live_line
        with patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "me@elsewhere"}):
            self.assertEqual(G.agy_host(), "me@elsewhere")
        with patch.dict(os.environ):
            os.environ.pop("RM_FRESH_READER_AGY_HOST", None)
            self.assertEqual(G.agy_host(), live_line.HOSTS["archmagi"][1])
            self.assertTrue(G.agy_host())


def main():
    return 0 if unittest.main(module=__name__, exit=False, verbosity=2).result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
