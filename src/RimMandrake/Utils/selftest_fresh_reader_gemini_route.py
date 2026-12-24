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
import shlex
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
import time_budget  # noqa: E402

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
        models = {"codex": B.READER_MODEL, "gemini": "gemini-4-neon-high", "claude": "sonnet"}

        def router(req):
            who = req["provider_order"]
            asked.append(who)
            if who in closed:
                return {"provider": None, "why": closed[who], "bound": True}
            return dict(open_route(who.capitalize(), req.get("model") or models[who]),
                        machine=getattr(self, "machine", "Host"))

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
        self.assertNotIn("machine", record["reader"], "a read on this machine names none")
        self.assertEqual(record["session"], "gemini-reader-session")

    def test_the_sealed_record_names_the_other_machine_that_read(self):
        import machine_route as MR
        self.machine = MR.STEVE
        with patch.object(MR, "this_machine", return_value=MR.ARCH):
            self.read(closed={"codex": CODEX_SPENT})
        record, = self.sealed()
        self.assertEqual(record["reader"], {"provider": "Gemini", "model": "gemini-4-neon-high", "machine": MR.STEVE})

    def test_the_sealed_record_omits_machine_when_the_route_names_this_machine(self):
        import machine_route as MR
        self.machine = MR.ARCH
        with patch.object(MR, "this_machine", return_value=MR.ARCH):
            self.read(closed={"codex": CODEX_SPENT})
        record, = self.sealed()
        self.assertEqual(record["reader"], {"provider": "Gemini", "model": "gemini-4-neon-high"})

    def test_with_gemini_spent_the_read_takes_the_codex_route(self):
        out, asked, ran = self.read(closed={"gemini": GEMINI_SPENT})
        self.assertEqual(out, 0)
        self.assertEqual(ran, ["codex"])
        self.assertNotIn("gemini", asked, "Gemini is asked only when Codex cannot read")
        record, = self.sealed()
        self.assertEqual(record["reader"], {"provider": "Codex", "model": B.READER_MODEL})

    def test_with_both_spent_the_read_is_could_not_look_and_names_both(self):
        # Claude, asked last, is closed too: this case is "no reader left" (the Claude cases: selftest_fresh_reader_claude_route.py)
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT, "gemini": GEMINI_SPENT, "claude": "Claude has no room"})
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
        out, asked, ran = self.read(reader_errors={"codex": "usage limit of Codex", "gemini": "agy signed out",
                                                   "claude": "Claude has no room"})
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
        self.assertEqual(prompt.splitlines()[0], "--print=Code check, repairs: code.py")
        self.assertTrue(prompt.splitlines()[1].startswith("Your judgment is sealed. Repair only your sealed findings now"))
        self.assertEqual(kw["cwd"], str(self.root))
        self.assertEqual(kw["env"]["ANTIGRAVITY_CONVERSATION_ID"], "g-conv-1")
        self.assertEqual(kw["env"]["RM_INLINE_READER_REPAIR"], "1")
        self.assertNotIn("CLAUDE_SESSION_ID", kw["env"])
        self.assertNotIn("RM_ROLE_UNIT", kw["env"])


class GeminiTransport(Fixture):
    PACKET = {"requested": ["code.py"], "inputs": {"code.py": []}, "files": {"code.py": "print('fixed')\n"}}

    def assert_blind_prompt(self, argv):
        prompt = next(arg for arg in argv if arg.startswith("--print="))
        self.assertIn("`packet.json`", prompt)
        self.assertIn("open no other file", prompt)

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
        self.assert_blind_prompt(seen["argv"])
        self.assertIn("independent fresh reader", prompt)
        self.assertNotIn("print('fixed')", prompt, "the file text travels in the packet file, not in the argument")
        self.assertIn("--output-format", seen["argv"])
        self.assertNotIn("--conversation", seen["argv"], "a read starts a new conversation")

    def test_the_read_begins_with_a_title_that_names_the_act_and_the_files(self):
        """Gemini's own list shows a conversation by its first line (the owner's question of 2026-12-22)."""
        import agy_transport
        import fresh_read_gemini as G
        reply = json.dumps({"conversation_id": "c-1", "status": "SUCCESS",
                            "response": json.dumps({"code.py": {"decision": "PASS"}})})
        packet = dict(self.PACKET, requested=["src/account_resets.py", "b.py", "c.py"])
        for limit in (agy_transport.ARG_PROMPT_MAX, 1000):          # whole in the argument, then spilled to the packet
            seen = []
            with tempfile.TemporaryDirectory() as t, patch.object(G, "local_agy", return_value="/x/agy"), \
                    patch.object(agy_transport, "ARG_PROMPT_MAX", limit):
                G.read_with_gemini(Path(t), packet, model="gemini-4-neon-high", runner=lambda argv, **kw: (
                    seen.append(argv), subprocess.CompletedProcess(argv, 0, reply, ""))[1])
            prompt = next(a for a in seen[0] if a.startswith("--print="))
            self.assertEqual(prompt.splitlines()[0], "--print=Code check, reading: account_resets.py and 2 more")
            self.assertGreater(len(prompt.splitlines()), 1, "the instructions follow the title")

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
        self.assert_blind_prompt(shlex.split(seen["argv"][-1]))
        self.assertEqual(json.loads(seen["input"]), self.PACKET)

    def test_a_read_routed_to_the_other_machine_runs_there_though_agy_is_here(self):
        """agy is on Archmagi and on Guardian (2026-12-23): the router's machine decides where the read runs."""
        import fresh_read_gemini as G
        import machine_route as MR
        reply = json.dumps({"conversation_id": "c-6", "status": "SUCCESS",
                            "response": json.dumps({"code.py": {"decision": "PASS"}})})

        def read(here, machine):
            argvs = []
            with tempfile.TemporaryDirectory() as t, patch.object(G, "local_agy", return_value="/x/agy"), \
                    patch.object(MR, "this_machine", return_value=here):
                out = B.read_sealed(Path(t), self.PACKET, provider="gemini", model="gemini-4-neon-high", machine=machine,
                                    runner=lambda argv, **kw: argvs.append(argv) or
                                    subprocess.CompletedProcess(argv, 0, reply, ""))
            self.assertEqual(out[0], "c-6")
            return argvs[0]

        argv = read(MR.ARCH, MR.STEVE)
        self.assertEqual(argv[0], "ssh")
        self.assertIn(MR.PROBE_TARGET[MR.STEVE], argv)
        self.assertIn(G.GUARDIAN_ROOM_BASE + "/rm-gemini-room-", argv[-1], "never on Guardian's hard disk")
        arch_argv = read(MR.STEVE, MR.ARCH)
        self.assertIn(MR.PROBE_TARGET[MR.ARCH], arch_argv)
        self.assertNotIn(G.GUARDIAN_ROOM_BASE, arch_argv[-1], "Archmagi uses its own room base, not Guardian's")
        for here, machine in ((MR.ARCH, MR.ARCH), (MR.STEVE, MR.STEVE), (MR.ARCH, None), (MR.STEVE, None),
                              (MR.ARCH, "Work Desktop")):
            self.assertEqual(read(here, machine)[0], "/x/agy", (here, machine))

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
        with patch.object(G, "local_agy", return_value=None), patch.object(G, "agy_host", return_value=None):
            with self.assertRaisesRegex(B.CouldNotLook, "no agy here and no host"):
                B.read_fix(self.root, self.store, self.sha, self.paths,
                           lambda _: ("g-remote-1", verdict, {"provider": "Gemini", "model": "gemini-4-neon-high"}),
                           repair=lambda recs: G.repair_with_gemini(
                               self.root, self.store, recs, runner=lambda *a, **k: self.fail("no local agy")))
        self.assertFalse(B.completed(self.store, self.sha, self.paths))
        self.assertEqual(len(self.sealed()), 1, "the finding stays sealed while no host has agy")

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

    def test_with_no_agy_here_and_no_host_the_repair_is_could_not_look_and_runs_nothing(self):
        import fresh_read_gemini as G
        with patch.object(G, "agy_host", return_value=None):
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

    def test_a_record_naming_this_machine_repairs_locally_when_agy_is_here(self):
        import machine_route as MR
        self.RECORD = dict(self.RECORD, reader={"provider": "Gemini", "model": "gemini-4-neon-high", "machine": MR.STEVE})
        seen = []

        def runner(argv, **kw):
            seen.append(argv)
            reply = json.dumps({"conversation_id": "conv-7", "status": "SUCCESS", "response": "b" * 40})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with patch.object(MR, "this_machine", return_value=MR.STEVE):
            out, _ = self.repair(runner, agy="/x/agy")
        self.assertEqual(out, "REPAIRED")
        self.assertEqual(seen[0][0], "/x/agy")


class GeminiPatchBack(unittest.TestCase):
    """The repair of a host with no local agy: agy works on its host in a throwaway checkout and the patch comes back."""
    SHA = "a" * 40
    RECORD = dict(GeminiRepair.RECORD, commit=SHA)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name, "clone")
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.net")
        self.git("config", "user.name", "T")
        (self.root / "code.py").write_text("print('one')\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        (self.root / "code.py").write_text("print('two')\n")
        self.patch = self.git("diff", "--binary")
        self.git("checkout", "-q", "code.py")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True)

    def remote_output(self, reply, patch, rc=0, err=""):
        return "\n===REPLY===\n%s\n===ERR===\n%s\n===RC %s===\n===PATCH===\n%s" % (reply, err, rc, patch)

    def run_repair(self, stdout, publish_stdout="PUBLISHED " + "c" * 40, publish_rc=0, ssh_rc=0):
        import fresh_read_gemini as G
        calls = []

        def runner(argv, **kw):
            calls.append((argv, kw))
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, ssh_rc, stdout, "ssh said no" if ssh_rc else "")
            if argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, publish_rc, publish_stdout, "")
            return subprocess.run(argv, **kw)

        finished = {}
        with patch.dict(os.environ, {"CLAUDE_SESSION_ID": "fixer"}), \
                patch.object(G, "local_agy", return_value=getattr(self, "agy", None)), \
                patch.object(G, "agy_host", return_value="someone@somewhere"), \
                patch.object(G, "agy_clone", return_value="/the/clone"), \
                patch.object(B, "check_stops", return_value=None), \
                patch.object(B, "finish_repair", side_effect=lambda *a: finished.update(args=a) or "REPAIRED"):
            try:
                out = G.repair_with_gemini(self.root, Path("/store"), [dict(self.RECORD)], runner=runner)
            except B.CouldNotLook as error:
                out = error
        return out, calls, finished

    def reply(self, text="PATCHED"):
        return json.dumps({"conversation_id": "conv-7", "status": "SUCCESS", "response": text})

    def test_the_agy_host_repairs_in_a_throwaway_checkout_of_the_sealed_sha_and_the_caller_lands_the_patch(self):
        out, calls, finished = self.run_repair(self.remote_output(self.reply(), self.patch))
        self.assertEqual(out, "REPAIRED")
        ssh = calls[0][0]
        self.assertEqual(ssh[0], "ssh")
        self.assertIn("someone@somewhere", ssh)
        script = ssh[-1]
        self.assertIn("--conversation conv-7", script, "the sealed conversation continues")
        self.assertIn("git checkout -q " + self.SHA, script, "the checkout is the sealed sha")
        self.assertIn("/the/clone", script)
        self.assertIn("Do not run ./publish", script, "the reader leaves the landing to the caller")
        publish, kw = next(c for c in calls if c[0][0] == "./publish")
        self.assertIn("code.py", publish)
        self.assertEqual((self.root / "code.py").read_text(), "print('two')\n", "the patch is applied in the caller's clone")
        self.assertEqual(kw["env"]["ANTIGRAVITY_CONVERSATION_ID"], "conv-7", "the publish stamps the reader")
        self.assertNotIn("CLAUDE_SESSION_ID", kw["env"])
        record_args = finished["args"]
        self.assertEqual(record_args[4], "conv-7")
        self.assertTrue(record_args[5].splitlines()[0] == "c" * 40, "the answer of the repair is the published sha")

    def test_a_read_that_ran_on_the_other_machine_is_repaired_there_though_agy_is_here(self):
        import fresh_read_gemini as G
        import machine_route as MR
        self.RECORD = dict(self.RECORD, packet_sha256="e" * 64,
                           reader={"provider": "Gemini", "model": "gemini-4-neon-high", "machine": MR.STEVE})
        self.agy = "/x/agy"
        with patch.object(MR, "this_machine", return_value=MR.ARCH):
            out, calls, _ = self.run_repair(self.remote_output(self.reply(), self.patch))
        self.assertEqual(out, "REPAIRED")
        self.assertEqual(calls[0][0][0], "ssh")
        self.assertIn(MR.PROBE_TARGET[MR.STEVE], calls[0][0])
        self.assertIn(G.GUARDIAN_ROOM_BASE + "/rm-gemini-room-", calls[0][0][-1])
        self.assertEqual((self.root / "code.py").read_text(), "print('two')\n")

    def test_a_temp_dir_the_reader_makes_on_the_agy_host_goes_with_the_room(self):
        # 2026-12-22: four 7.6 GB copies made with mktemp during a repair outlived it in /tmp.
        self.RECORD = dict(self.RECORD, commit=self.git("rev-parse", "HEAD").strip())
        self.git("branch", "-M", "main")
        self.git("remote", "add", "origin", str(self.root))
        _, calls, _ = self.run_repair(self.remote_output(self.reply("WITHDRAWN code.py: no fault"), ""))
        script = calls[0][0][-1].replace("/the/clone", str(self.root))
        home = Path(self.temp.name, "agyhome")
        fake = home / ".local" / "bin" / "agy"
        fake.parent.mkdir(parents=True)
        fake.write_text('#!/bin/sh\nmktemp -d > "$HOME/made"\necho "{}"\n')
        fake.chmod(0o755)
        env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        subprocess.run(["bash", "-c", script], env=dict(env, HOME=str(home)), capture_output=True, text=True,
                       timeout=time_budget.CALL_S)
        made = Path((home / "made").read_text().strip())
        self.addCleanup(lambda: made.exists() and made.rmdir())
        self.assertFalse(made.exists(), "%s outlived the repair" % made)

    def test_a_reader_that_withdraws_lands_nothing_and_its_lines_pass_through(self):
        text = "WITHDRAWN code.py: the page states the opposite"
        out, calls, finished = self.run_repair(self.remote_output(self.reply(text), ""))
        self.assertEqual(out, "REPAIRED")
        self.assertFalse([c for c in calls if c[0][0] == "./publish"])
        self.assertEqual(finished["args"][5], text)
        self.assertEqual((self.root / "code.py").read_text(), "print('one')\n")

    def test_a_failed_ssh_or_agy_or_publish_is_could_not_look_with_its_cause(self):
        out, _, _ = self.run_repair("", ssh_rc=255)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("ssh said no", str(out))
        out, _, _ = self.run_repair(self.remote_output("", "", rc=1, err="agy quota gone"))
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("agy quota gone", str(out))
        out, _, _ = self.run_repair(self.remote_output(self.reply(), self.patch, rc=1, err="agy died after replying"))
        self.assertIsInstance(out, B.CouldNotLook, "a non-zero agy status is no repair, whatever its reply says")
        self.assertIn("agy died after replying", str(out))
        out, _, _ = self.run_repair("no markers at all")
        self.assertIsInstance(out, B.CouldNotLook)
        out, calls, finished = self.run_repair(self.remote_output(self.reply(), self.patch), publish_stdout="REFUSED: red",
                                               publish_rc=1)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("REFUSED: red", str(out))
        self.assertFalse(finished, "a repair that did not land completes nothing")

    def test_a_patch_that_does_not_apply_is_could_not_look_and_publishes_nothing(self):
        (self.root / "code.py").write_text("print('someone else changed it')\n")
        out, calls, finished = self.run_repair(self.remote_output(self.reply(), self.patch))
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("does not apply", str(out))
        self.assertFalse([c for c in calls if c[0][0] == "./publish"])

    def _patch_from_base_then_main_moves(self, main_text):
        """A union-merged append-only flags file: the reader's patch is cut at the base (the sealed sha) and appends one
        line plus the code fix; main then moves on and appends `main_text` to the same file. -> the reader's patch."""
        (self.root / ".gitattributes").write_text("flags.jsonl merge=union\n")
        (self.root / "flags.jsonl").write_text('{"n": 1}\n')
        self.git("add", ".gitattributes", "flags.jsonl")
        self.git("commit", "-qm", "flags", "--", ".gitattributes", "flags.jsonl")
        base = self.git("rev-parse", "HEAD").strip()
        (self.root / "flags.jsonl").write_text('{"n": 1}\n{"reader": 1}\n')
        (self.root / "code.py").write_text("print('two')\n")
        self.git("add", "flags.jsonl", "code.py")
        reader_patch = self.git("diff", "--cached", "--binary", base)
        self.git("reset", "-q", "--hard", base)
        (self.root / "flags.jsonl").write_text(main_text)
        self.git("commit", "-qm", "main moves", "--", "flags.jsonl")
        return reader_patch

    def test_a_patch_cut_at_the_sealed_sha_lands_on_a_main_whose_append_only_file_moved_on(self):
        # LIVE 2026-12-09: the read of 201cbcdbd23c came back COULD NOT LOOK, "patch failed: ...flags/UNSEATED.jsonl:15",
        # because main had appended 7 flags to that union file since the sealed sha.
        reader_patch = self._patch_from_base_then_main_moves('{"n": 1}\n{"main": 1}\n')
        out, calls, finished = self.run_repair(self.remote_output(self.reply(), reader_patch))
        self.assertEqual(out, "REPAIRED", out)
        flags = (self.root / "flags.jsonl").read_text()
        self.assertIn('{"main": 1}', flags, "main's append is kept")
        self.assertIn('{"reader": 1}', flags, "the reader's append lands")
        self.assertNotIn("<<<<<<<", flags)
        self.assertEqual((self.root / "code.py").read_text(), "print('two')\n")
        publish, _ = next(c for c in calls if c[0][0] == "./publish")
        self.assertIn("flags.jsonl", publish)
        self.assertIn("code.py", publish)

    def test_a_three_way_conflict_is_could_not_look_and_leaves_the_clone_as_it_was(self):
        reader_patch = self._patch_from_base_then_main_moves('{"n": 1}\n{"main": 1}\n')
        self.git("rm", "-q", "--cached", ".gitattributes")       # no union: the two appends now conflict
        (self.root / ".gitattributes").unlink()
        self.git("commit", "-qm", "drop union", "--", ".gitattributes")
        out, calls, finished = self.run_repair(self.remote_output(self.reply(), reader_patch))
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("does not apply", str(out))
        self.assertFalse([c for c in calls if c[0][0] == "./publish"])
        self.assertEqual(self.git("status", "--porcelain"), "", "a failed merge leaves no marker and nothing staged")
        self.assertFalse(finished)

    def test_a_refused_publish_after_a_three_way_landing_restores_the_clone(self):
        reader_patch = self._patch_from_base_then_main_moves('{"n": 1}\n{"main": 1}\n')
        (self.root / "notes.txt").write_text("caller scratch\n")
        (self.root / "other.py").write_text("print('base')\n")
        self.git("add", "other.py")
        self.git("commit", "-qm", "add other")
        (self.root / "other.py").write_text("print('caller staged edit')\n")
        self.git("add", "other.py")
        staged = self.git("diff", "--cached", "--", "other.py")
        out, calls, finished = self.run_repair(self.remote_output(self.reply(), reader_patch),
                                               publish_stdout="REFUSED: red", publish_rc=1)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertEqual(self.git("diff", "--cached", "--", "other.py"), staged,
                         "rollback must preserve the caller's unrelated staged edit")
        self.assertEqual(self.git("status", "--porcelain"), "M  other.py\n?? notes.txt\n",
                         "rollback restores the patch paths and keeps the caller's files")
        out2, _, _ = self.run_repair(self.remote_output(self.reply(), reader_patch))
        self.assertEqual(out2, "REPAIRED", "a retry after the refused publish lands")

    def test_narration_around_the_contract_lines_of_a_repair_answer_is_dropped(self):
        import fresh_read_gemini as G
        sha = "d" * 40
        chatty = "I am verifying the tests now.\n" + sha + "\nWITHDRAWN code.py: the page says so\nDone."
        self.assertEqual(G.contract_lines(chatty), sha + "\nWITHDRAWN code.py: the page says so")
        self.assertEqual(G.contract_lines("BLOCKED: ./publish refused"), "BLOCKED: ./publish refused",
                         "with no contract line the answer stands whole, so the refusal is read")
        text = "narration\nWITHDRAWN code.py: gone"
        out, calls, finished = self.run_repair(self.remote_output(self.reply(text), ""))
        self.assertEqual(finished["args"][5], "WITHDRAWN code.py: gone")
        seen = {}

        def runner(argv, **kw):
            seen["argv"] = argv
            reply = json.dumps({"conversation_id": "conv-7", "status": "SUCCESS", "response": "ok, publishing\n" + sha})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        out, calls = GeminiRepair.repair(self, runner)
        self.assertEqual(calls["finish"][5], sha, "the local repair's answer is cut to its contract lines too")

    def test_the_remote_output_is_split_into_reply_error_status_and_patch(self):
        import fresh_read_gemini as G
        reply, err, rc, patch_text = G.split_remote(self.remote_output('{"a": 1}', "diff --git a b\n+x\n", rc=3, err="warn"))
        self.assertEqual((reply, err, rc), ('{"a": 1}', "warn", "3"))
        self.assertEqual(patch_text, "diff --git a b\n+x\n")
        with self.assertRaises(B.CouldNotLook):
            G.split_remote("===PATCH===\n===REPLY===\n")

    def test_split_remote_ignores_marker_strings_quoted_inside_reply_json(self):
        import fresh_read_gemini as G
        reply = self.reply("Fixed ===ERR=== and ===RC 0=== and ===PATCH=== handling.\nPATCHED")
        got_reply, got_err, got_rc, got_patch = G.split_remote(self.remote_output(reply, self.patch, rc=0, err="warn"))
        self.assertEqual((got_reply, got_err, got_rc, got_patch), (reply, "warn", "0", self.patch))
        out, calls, finished = self.run_repair(self.remote_output(reply, self.patch))
        self.assertEqual(out, "REPAIRED")
        self.assertEqual(finished["args"][5], "c" * 40)

    def test_land_patch_publishes_only_the_patches_paths_not_callers_dirty_or_untracked_files(self):
        (self.root / "other.py").write_text("print('base')\n")
        self.git("add", "other.py")
        self.git("commit", "-qm", "add other")
        (self.root / "other.py").write_text("print('caller wip')\n")
        (self.root / "notes.txt").write_text("caller scratch\n")
        out, calls, _ = self.run_repair(self.remote_output(self.reply(), self.patch))
        self.assertEqual(out, "REPAIRED")
        publish, _ = next(c for c in calls if c[0][0] == "./publish")
        self.assertIn("code.py", publish)
        self.assertNotIn("other.py", publish, "caller's dirty file must not be published as the reader's repair")
        self.assertNotIn("notes.txt", publish, "caller's untracked file must not be published as the reader's repair")

    def test_a_refused_publish_reverts_the_applied_patch_so_retry_can_apply(self):
        (self.root / "other.py").write_text("print('keep me')\n")
        self.git("add", "other.py")
        self.git("commit", "-qm", "add other")
        (self.root / "code.py").write_text("print('two')\n")
        (self.root / "new_test.py").write_text("assert True\n")
        self.git("add", "code.py", "new_test.py")
        patch_with_new = self.git("diff", "--cached", "--binary")
        self.git("reset", "-q", "--hard", "HEAD")
        (self.root / "other.py").write_text("print('caller wip')\n")
        out, _, finished = self.run_repair(self.remote_output(self.reply(), patch_with_new),
                                           publish_stdout="REFUSED: red", publish_rc=1)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertFalse(finished)
        self.assertEqual((self.root / "code.py").read_text(), "print('one')\n", "refused publish must revert tracked edits")
        self.assertFalse((self.root / "new_test.py").exists(), "refused publish must remove newly created patch files")
        self.assertEqual((self.root / "other.py").read_text(), "print('caller wip')\n", "rollback must keep caller edits")
        out2, calls2, _ = self.run_repair(self.remote_output(self.reply(), patch_with_new))
        self.assertEqual(out2, "REPAIRED", "a retry after refused publish must apply cleanly")
        publish, _ = next(c for c in calls2 if c[0][0] == "./publish")
        self.assertIn("code.py", publish)
        self.assertIn("new_test.py", publish)
        self.assertNotIn("other.py", publish)

    def test_a_blocked_or_withdrawn_answer_with_a_nonempty_patch_lands_nothing(self):
        for text in ("BLOCKED: tests failed on code.py", "WITHDRAWN code.py: boundary promises the opposite"):
            with self.subTest(text=text):
                out, calls, finished = self.run_repair(self.remote_output(self.reply(text), self.patch))
                self.assertEqual(out, "REPAIRED")
                self.assertFalse([c for c in calls if c[0][0] == "./publish"],
                                 "must not publish when reader did not answer PATCHED")
                self.assertEqual((self.root / "code.py").read_text(), "print('one')\n")
                self.assertEqual(finished["args"][5], text)
        partial = "Ran tests.\nPATCHED\nWITHDRAWN other.py: not a finding"
        out, calls, finished = self.run_repair(self.remote_output(self.reply(partial), self.patch))
        self.assertEqual(out, "REPAIRED")
        self.assertTrue([c for c in calls if c[0][0] == "./publish"])
        self.assertEqual(finished["args"][5], "c" * 40 + "\nWITHDRAWN other.py: not a finding")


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

    def test_the_agy_clone_is_the_named_one_else_the_clone_of_the_gemini_door_script(self):
        import fresh_read_gemini as G
        import gemini_worker as GW
        with patch.dict(os.environ, {"RM_FRESH_READER_AGY_CLONE": "/custom/clone"}):
            self.assertEqual(G.agy_clone(), "/custom/clone")
        for blank in ("", "  "):
            with patch.dict(os.environ, {"RM_FRESH_READER_AGY_CLONE": blank}):
                self.assertEqual(str(Path(G.agy_clone()) / "src/RimMandrake/Utils/work_desktop_door.sh"),
                                 GW.DEFAULT_DOOR_CMD[-1])
        with patch.dict(os.environ):
            os.environ.pop("RM_FRESH_READER_AGY_CLONE", None)
            self.assertEqual(str(Path(G.agy_clone()) / "src/RimMandrake/Utils/work_desktop_door.sh"),
                             GW.DEFAULT_DOOR_CMD[-1])


class NoDeadCode(unittest.TestCase):
    """Waste read 88 (2026-12-16): `import shutil` and `MARKS` were left unread when 9df214e5ec replaced split_remote's
    marker search, and the list of caller variables a repair drops was written out twice."""
    def setUp(self):
        import ast
        self.ast = ast
        self.tree = ast.parse(Path(RIMFLOW, "fresh_read_gemini.py").read_text(encoding="utf-8"))
        self.used = {n.id for n in ast.walk(self.tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}

    def test_every_import_and_module_constant_of_the_gemini_reader_is_read(self):
        ast = self.ast
        unread = []
        for node in self.tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                unread += [(a.asname or a.name).split(".")[0] for a in node.names
                           if (a.asname or a.name).split(".")[0] not in self.used]
            elif isinstance(node, ast.Assign):
                unread += [t.id for t in node.targets if isinstance(t, ast.Name) and t.id not in self.used]
        self.assertEqual(unread, [])

    def test_the_caller_variables_a_repair_drops_are_listed_once(self):
        ast = self.ast
        lists = [n for n in ast.walk(self.tree) if isinstance(n, ast.Tuple)
                 and any(isinstance(e, ast.Constant) and e.value == "RM_WORK_BUNDLE" for e in n.elts)]
        self.assertEqual(len(lists), 1)


class SealedCallers(Fixture):
    """Every sealed-Codex caller gets the Gemini route from fresh_read_beside itself:
    fresh_read_beside (read_sealed / repair_sealed), fresh_reader, tweak, and fast_add."""

    def test_fresh_read_beside_exposes_sealed_read_and_repair_for_codex_and_gemini(self):
        import fresh_read_gemini as G

        self.assertEqual(B.SEALED_PROVIDERS, ("codex", "gemini", "claude"))
        packet = {"requested": ["code.py"], "inputs": {"code.py": []}, "files": {"code.py": "print('fixed')\n"}}

        with patch.object(B, "read_with_codex", return_value=("cx-1", {"code.py": {"decision": "PASS"}})) as codex_r, \
                patch.object(G, "read_with_gemini", return_value=("gm-1", {"code.py": {"decision": "PASS"}})) as gemini_r:
            self.assertEqual(B.read_sealed(self.store, packet, provider="codex", brief="B", name="N")[0], "cx-1")
            self.assertEqual(B.read_sealed(self.store, packet, provider="gemini", brief="B", name="N", model="m-1")[0],
                             "gm-1")
            with self.assertRaisesRegex(B.CouldNotLook, "no sealed reader"):
                B.read_sealed(self.store, packet, provider="other")
        codex_r.assert_called_once_with(self.store, packet, brief="B", name="N")
        gemini_r.assert_called_once_with(self.store, packet, brief="B", name="N", model="m-1")

        with patch.object(B, "repair_with_codex", return_value="CX") as codex_rep, \
                patch.object(G, "repair_with_gemini", return_value="GM") as gemini_rep:
            self.assertEqual(B.repair_sealed(self.root, self.store, [{"reader": {"provider": "Gemini"}}], hand="h"), "GM")
            self.assertEqual(B.repair_sealed(self.root, self.store, [{"reader": {"provider": "Codex"}}], hand="h"), "CX")
            self.assertEqual(B.repair_sealed(self.root, self.store, [{}], hand="h"), "CX")
            with self.assertRaisesRegex(B.CouldNotLook, "no sealed record"):
                B.repair_sealed(self.root, self.store, [])
            with self.assertRaisesRegex(B.CouldNotLook, "no sealed repair"):
                B.repair_sealed(self.root, self.store, [{"reader": {"provider": "Other"}}])
        self.assertEqual(codex_rep.call_count, 2)
        gemini_rep.assert_called_once_with(self.root, self.store, [{"reader": {"provider": "Gemini"}}], hand="h")

        # End-to-end sealed read + sealed repair on Gemini through fresh_read_beside itself.
        verdict = {"code.py": {"decision": "FIX", "case": "wrong print", "repair": "fix print"}}

        def agy_runner(argv, **kw):
            if "--conversation" not in argv:
                reply = json.dumps({"conversation_id": "g-beside-1", "status": "SUCCESS",
                                    "response": json.dumps(verdict)})
                return subprocess.CompletedProcess(argv, 0, reply, "")
            fixed = "print('repaired via beside')\n"
            (self.root / "code.py").write_text(fixed)
            flag = self.root / "infrastructure/state/code_review/flags/UNSEATED.jsonl"
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.write_text(json.dumps({
                "path": "code.py", "event": "flag", "sha256": hashlib.sha256(fixed.encode()).hexdigest(),
            }) + "\n")
            self.git("add", "code.py", str(flag.relative_to(self.root)))
            self.git("commit", "-qm", "gemini beside repair", "-m", "Made-in-session: g-beside-1")
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            reply = json.dumps({"conversation_id": "g-beside-1", "status": "SUCCESS", "response": landed})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with patch.object(G, "local_agy", return_value="/x/agy"):
            B.read_fix(
                self.root, self.store, self.sha, self.paths,
                lambda pkt: (*B.read_sealed(self.store, pkt, provider="gemini", model="gemini-4-neon-high",
                                            runner=agy_runner),
                             {"provider": "Gemini", "model": "gemini-4-neon-high"}),
                repair=lambda recs: B.repair_sealed(self.root, self.store, recs, runner=agy_runner),
            )
        self.assertTrue(B.completed(self.store, self.sha, self.paths))
        rec, = self.sealed()
        self.assertEqual(rec["reader"], {"provider": "Gemini", "model": "gemini-4-neon-high"})

    def test_fresh_reader_caller_uses_beside_sealed_read_and_repair(self):
        packet = {"requested": ["code.py"], "inputs": {"code.py": []}, "files": {"code.py": "print('fixed')\n"}}
        with patch.object(B, "read_sealed", return_value=("s-1", {"code.py": {"decision": "PASS"}})) as read_s:
            out = FR.reader_call("gemini", packet, {"model": "gemini-4-neon-high", "machine": "SteveDesktop"}, self.store,
                                 "Fresh read: code.py")
        self.assertEqual(out[0], "s-1")
        read_s.assert_called_once_with(self.store, packet, provider="gemini", name="Fresh read: code.py",
                                       model="gemini-4-neon-high", machine="SteveDesktop")
        records = [{"reader": {"provider": "Gemini", "model": "gemini-4-neon-high"}}]
        with patch.object(B, "repair_sealed", return_value="REPAIRED") as rep_s:
            self.assertEqual(FR.repair_for(self.root, self.store, records, hand="order"), "REPAIRED")
        rep_s.assert_called_once_with(self.root, self.store, records, hand="order")

    def test_tweak_caller_uses_beside_sealed_gemini_route_for_snapshot_reads(self):
        import fresh_read_gemini as G
        import tweak as T

        snapshot = {"files": {"src/RimMandrake/Example/Defs/Rate.xml": "<Defs><Rate>3</Rate></Defs>"},
                    "checks": {"RATE": "assert True"}, "requested": ["src/RimMandrake/Example/Defs/Rate.xml"]}
        seen = {}

        def fake_agy(argv, **kw):
            seen["argv"] = argv
            cwd = kw.get("cwd")
            seen["room"] = sorted(os.listdir(cwd))
            seen["packet"] = json.loads((Path(cwd) / "packet.json").read_text())
            reply = json.dumps({"conversation_id": "g-tweak-1", "status": "SUCCESS",
                                "response": json.dumps({"decision": "pass"})})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        # When Codex is spent, pick_reader chooses Gemini and tweak.read_repair uses fresh_read_beside's Gemini route
        # (never read_with_codex and never raw tweak.reader_process).
        codex_spent = lambda p: (False, CODEX_SPENT) if p == "codex" else (True, f"yes: {p}")
        self.assertEqual(T.pick_reader("claude", allowed=codex_spent), "gemini")
        with patch.object(B, "read_with_codex", side_effect=AssertionError("called codex when gemini was picked")), \
                patch.object(T, "reader_process", side_effect=AssertionError("tweak bypassed fresh_read_beside for gemini")), \
                patch.object(G, "local_agy", return_value="/x/agy"), \
                patch.object(G, "run_agy", side_effect=lambda _r, argv, _who, **kw: fake_agy(argv, **kw)):
            verdict, receipt = T.read_repair(self.root, "gemini", snapshot)
        self.assertEqual(verdict, {"decision": "pass"})
        self.assertEqual(receipt["provider"], "gemini")
        self.assertTrue(B.sealed(receipt))
        self.assertEqual(seen["room"], ["packet.json"])
        self.assertEqual(seen["packet"], snapshot)
        base = {"schema": 1, "id": "rec1", "mod": "Example", "subject": "Tune",
                "paths": ["src/RimMandrake/Example/Defs/Rate.xml"], "offline": {}}
        self.assertTrue(T.valid_receipt({**base, "reads": ["codex", "gemini"], "fresh_read": receipt}, "Example", "rec1"))

    def test_fast_add_caller_accepts_a_gemini_sealed_read_and_repair(self):
        import fast_add as FA
        import fresh_read_gemini as G

        mod = "Example"
        cs_rel = f"src/RimMandrake/{mod}/Source/Behavior.cs"
        vdir = self.root / "design" / "concepts" / mod / "version"
        (vdir / "in_game").mkdir(parents=True)
        (self.root / cs_rel).parent.mkdir(parents=True)
        (self.root / cs_rel).write_text("class Behavior { int x = 1; }\n")
        (vdir / "locked_bars.json").write_text(json.dumps({"ids": ["B1"]}))
        (vdir / "test_table.json").write_text(json.dumps({"tests": {}}))
        self.git("add", ".")
        self.git("commit", "-qm", "fast add code fix")
        sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", sha)
        rec = {"id": "FA_1", "mod": mod, "parts": {"bar_id": "B1", "fix_sha": sha}}

        with patch.object(B, "page_inputs", return_value={cs_rel: []}):
            # Unread fix: fast_add sees no sealed read.
            self.assertFalse(FA._sealed_look(self.root, sha, mod))
            missing, _ = FA.parts(self.root, rec, tickets=lambda: {})
            self.assertTrue(any("MISSING fresh reader" in m for m in missing), missing)

            # Case 1: Codex spent -> fresh_reader seals PASS via Gemini -> fast_add accepts it.
            def router(req):
                if req["provider_order"] == "codex":
                    return {"provider": None, "why": CODEX_SPENT, "bound": True}
                return open_route("Gemini", req["model"])

            fx = {"router_binds": True, "router_route": router, "skip_git_makers": True,
                  "reader": lambda pkt, route: ("gm-fa-pass", {p: {"decision": "PASS"} for p in pkt["requested"]})}
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(FR.read_published(self.root, sha, [cs_rel], router_fx=fx), 0)
            self.assertTrue(FA._sealed_look(self.root, sha, mod))
            missing, _ = FA.parts(self.root, rec, tickets=lambda: {})
            self.assertFalse(any("MISSING fresh reader" in m for m in missing), missing)

            # Case 2: Gemini seals FIX on a second fix commit -> fast_add stays false until Gemini repairs it.
            (self.root / cs_rel).write_text("class Behavior { int x = 2; }\n")
            self.git("add", cs_rel)
            self.git("commit", "-qm", "second fast add fix")
            sha2 = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", sha2)
            rec2 = {"id": "FA_2", "mod": mod, "parts": {"bar_id": "B1", "fix_sha": sha2}}
            verdict = {cs_rel: {"decision": "FIX", "case": "x must be 3", "repair": "set x = 3"}}
            with self.assertRaises(B.CouldNotLook):
                B.read_fix(self.root, self.store, sha2, [cs_rel],
                           lambda _: ("gm-fa-fix", verdict, {"provider": "Gemini", "model": "gemini-4-neon-high"}))
            self.assertFalse(FA._sealed_look(self.root, sha2, mod), "unrepaired Gemini FIX must not satisfy fast_add")

            def repair_runner(argv, **kw):
                fixed = "class Behavior { int x = 3; }\n"
                (self.root / cs_rel).write_text(fixed)
                flag = self.root / "infrastructure/state/code_review/flags/UNSEATED.jsonl"
                flag.parent.mkdir(parents=True, exist_ok=True)
                flag.write_text(json.dumps({
                    "path": cs_rel, "event": "flag", "sha256": hashlib.sha256(fixed.encode()).hexdigest(),
                }) + "\n")
                self.git("add", cs_rel, str(flag.relative_to(self.root)))
                self.git("commit", "-qm", "gemini fast_add repair", "-m", "Made-in-session: gm-fa-fix")
                landed = self.git("rev-parse", "HEAD")
                self.git("update-ref", "refs/remotes/origin/main", landed)
                reply = json.dumps({"conversation_id": "gm-fa-fix", "status": "SUCCESS", "response": landed})
                return subprocess.CompletedProcess(argv, 0, reply, "")

            with patch.object(G, "local_agy", return_value="/x/agy"):
                B.read_fix(self.root, self.store, sha2, [cs_rel],
                           lambda _: self.fail("already sealed"),
                           repair=lambda recs: B.repair_sealed(self.root, self.store, recs, runner=repair_runner))
            self.assertTrue(FA._sealed_look(self.root, sha2, mod))
            missing2, _ = FA.parts(self.root, rec2, tickets=lambda: {})
            self.assertFalse(any("MISSING fresh reader" in m for m in missing2), missing2)



FAKE_AGY = r"""#!/usr/bin/env python3
# agy as measured on Archmagi 2026-12-19: a resumed conversation runs its commands in the directory where the
# conversation began; when that directory is gone the command fails "Command failed to run: <dir>: no such directory".
import json, os, re, sys, uuid
db_path = os.environ["FAKE_AGY_DB"]
db = json.load(open(db_path)) if os.path.exists(db_path) else {}
args = sys.argv[1:]
prompt = next(a[len("--print="):] for a in args if a.startswith("--print="))
conv = args[args.index("--conversation") + 1] if "--conversation" in args else None
if conv is None:
    conv = uuid.uuid4().hex
    db[conv] = os.getcwd()
    json.dump(db, open(db_path, "w"))
    resp = json.dumps({"code.py": {"decision": "TEST GAP", "case": "c", "repair": "r"}})
else:
    room = db[conv]
    if not os.path.isdir(room):
        resp = "Command failed to run: %s: no such directory." % room
    else:
        os.chdir(room)
        m = re.search(r"Your whole brief is in one file, because it is too long for this line: (\S+)", prompt)
        if m:
            db["brief_file"], db["first_line"] = m.group(1), prompt.splitlines()[0]
            json.dump(db, open(db_path, "w"))
            prompt = open(m.group(1)).read()
        repo = re.search(r"Repair only your sealed findings now in (\S+?)\.\n", prompt).group(1)
        if not os.path.isfile(os.path.join(repo, "code.py")):
            resp = "the repo %s does not exist here" % repo
        else:
            open(os.path.join(repo, "code.py"), "w").write("print('two')\n")
            resp = "PATCHED"
print(json.dumps({"conversation_id": conv, "status": "SUCCESS", "response": resp}))
"""


class GeminiRepairResumesWhereTheReadRan(unittest.TestCase):
    """RIMMANDRAKE_FIX_GEMINI_REPAIR_RESUME_LOST_ITS_ROOM. SteveDesktop 2026-12-19 10:36 PST: the Gemini repair over ssh
    resumed the sealed conversation, whose commands run in the read's room, and that room was gone ("Command failed to
    run: /tmp/tmp.hgx8OkOkT0: no such directory"); the prompt also named the caller's clone, which the agy host lacks.
    The real ssh scripts run here under bash against an agy that behaves as measured."""
    SHA = None

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.path.expanduser("~"), prefix=".rm-selftest-gemini-room-")
        self.addCleanup(self.temp.cleanup)
        t = Path(self.temp.name)
        self.bin, self.home, self.rooms = t / "bin", t / "home", t / "rooms"
        for d in (self.bin, self.home, self.rooms):
            d.mkdir()
        (self.bin / "agy").write_text(FAKE_AGY)
        (self.bin / "agy").chmod(0o755)
        self.db = t / "agy.json"
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL="/dev/null")
        bare, self.src, self.root = t / "bare.git", t / "src", t / "clone"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True, env=env)
        subprocess.run(["git", "clone", "-q", str(bare), str(self.src)], check=True, env=env)
        (self.src / "code.py").write_text("print('one')\n")
        for a in (["add", "code.py"], ["commit", "-qm", "base"], ["push", "-q", "origin", "HEAD:main"]):
            subprocess.run(["git", *a], cwd=self.src, check=True, env=env)
        subprocess.run(["git", "clone", "-q", str(bare), str(self.root)], check=True, env=env)
        self.SHA = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.src, text=True).strip()
        self.env = env

    def runner(self, argv, **kw):
        if argv[0] == "ssh":                             # the agy host is this machine; its HOME holds no real agy
            env = dict(self.env, HOME=str(self.home), FAKE_AGY_DB=str(self.db),
                       PATH="%s:%s" % (self.bin, os.environ["PATH"]))
            return subprocess.run(["bash", "-c", argv[-1]], env=env, cwd=str(self.home),
                                  **{k: v for k, v in kw.items() if k not in ("env", "cwd")})
        if argv[0] == str(self.bin / "agy"):
            env = dict(kw.get("env") or os.environ, FAKE_AGY_DB=str(self.db))
            return subprocess.run(argv, env=env, **{k: v for k, v in kw.items() if k != "env"})
        if argv[0] == "./publish":
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED " + "c" * 40, "")
        return subprocess.run(argv, **kw)

    def read_then_repair(self, prompt_pad=""):
        import fresh_read_gemini as G
        packet = {"commit": self.SHA, "files": {"code.py": "print('one')\n"}, "pad": prompt_pad}
        finished = {}
        with patch.object(G, "local_agy", return_value=None), \
                patch.object(G, "agy_host", return_value="someone@somewhere"), \
                patch.object(G, "agy_clone", return_value=str(self.src)), \
                patch.object(G, "ROOM_BASE", str(self.rooms), create=True), \
                patch.object(B, "check_stops", return_value=None), \
                patch.object(B, "finish_repair", side_effect=lambda *a: finished.update(args=a) or "REPAIRED"), \
                patch.dict(os.environ, {"CLAUDE_SESSION_ID": "fixer"}):
            session, verdict = G.read_with_gemini(Path(self.temp.name), packet, runner=self.runner,
                                                  model="gemini-4-neon-high")
            self.assertEqual(verdict["code.py"]["decision"], "TEST GAP")
            self.assertEqual(sorted(os.listdir(self.rooms)), [], "the read room must be gone before the repair starts")
            record = {"commit": self.SHA, "session": session, "packet_sha256": B.digest(packet),
                      "reader": {"provider": "Gemini", "model": "gemini-4-neon-high"}, "decisions": verdict}
            G.repair_with_gemini(self.root, Path(self.temp.name), [record], runner=self.runner)
        return finished

    def test_the_resumed_repair_finds_its_room_and_the_checkout_it_is_told_of(self):
        finished = self.read_then_repair()
        answer = finished["args"][5]
        self.assertNotIn("no such directory", answer)
        self.assertNotIn("does not exist here", answer)
        self.assertEqual(answer.splitlines()[0], "c" * 40, "the repair landed: %r" % answer)
        self.assertEqual((self.root / "code.py").read_text(), "print('two')\n")
        self.assertEqual(sorted(os.listdir(self.rooms)), [], "the rooms are removed after the read and the repair")

    def test_the_local_resumed_repair_recreates_the_read_room_under_the_store(self):
        import fresh_read_gemini as G
        packet = {"commit": self.SHA, "files": {"code.py": "print('one')\n"}}
        expected_room = G.room_path(self.rooms, B.digest(packet))
        finished = {}
        with patch.object(G, "local_agy", return_value=str(self.bin / "agy")), \
                patch.object(B, "check_stops", return_value=None), \
                patch.object(B, "finish_repair", side_effect=lambda *a: finished.update(args=a) or "REPAIRED"), \
                patch.dict(os.environ, {"CLAUDE_SESSION_ID": "fixer"}):
            session, verdict = G.read_with_gemini(self.rooms, packet, runner=self.runner,
                                                  model="gemini-4-neon-high")
            self.assertEqual(verdict["code.py"]["decision"], "TEST GAP")
            self.assertEqual(json.loads(self.db.read_text())[session], expected_room)
            self.assertEqual(sorted(os.listdir(self.rooms)), [], "the local read room must be gone after the read")
            record = {"commit": self.SHA, "session": session, "packet_sha256": B.digest(packet),
                      "reader": {"provider": "Gemini", "model": "gemini-4-neon-high"}, "decisions": verdict}
            G.repair_with_gemini(self.root, self.rooms, [record], runner=self.runner)
        answer = finished["args"][5]
        self.assertNotIn("no such directory", answer)
        self.assertEqual(answer, "PATCHED")
        self.assertEqual((self.root / "code.py").read_text(), "print('two')\n")
        self.assertEqual(sorted(os.listdir(self.rooms)), [], "the local repair room must be removed after the repair")

    def test_a_brief_too_long_for_the_line_is_found_from_the_room(self):
        import agy_transport
        with patch.object(agy_transport, "ARG_PROMPT_MAX", 1000):
            finished = self.read_then_repair()
        self.assertEqual(finished["args"][5].splitlines()[0], "c" * 40, finished["args"][5])
        brief_file = json.loads(self.db.read_text()).get("brief_file")
        self.assertTrue(brief_file and brief_file.endswith("/" + agy_transport.PROMPT_FILE),
                        "expected oversized brief to spill to a room file, got %r" % (brief_file,))
        self.assertEqual(json.loads(self.db.read_text())["first_line"], "Code check, repairs: code.py")


def main():
    return 0 if unittest.main(module=__name__, exit=False, verbosity=2).result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
