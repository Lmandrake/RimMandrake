#!/usr/bin/env python3
"""A fresh read of a fix goes to Claude (`claude -p`) when Codex and Gemini cannot look.
Boundary page: design/specs/2026-12-01-fresh-read-beside-run/boundary.md (§when-codex-and-gemini-cannot-look-claude-reads,
§the-claude-reader-keeps-the-read-blind,
§the-claude-repair-resumes-the-claude-session). Item RIMMANDRAKE_ADD_CLAUDE_AS_THE_THIRD_FRESH_READER_SO_A.
Offline: a fixture git repo, fake readers, a fake `claude` runner.

The cases of the item:
  1. Codex and Gemini closed  -> the Claude route is asked and its verdict is sealed with provider Claude.
  2. Codex or Gemini open     -> Claude is never asked.
  3. all three closed         -> COULD NOT LOOK names the three causes, and nothing is sealed.
  4. the reader's call holds none of the maker's session text (a planted marker never appears in argv, env, room or prompt).
Beside them: the repair resumes the Claude session.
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
CODEX_SPENT = "Codex is over its leave line until 2026-12-18"
GEMINI_SPENT = "Gemini slots are full"
CLAUDE_SPENT = "Claude: no host has room on its plan account"
MARKER = "MAKER-SECRET-9f3a1c"
CLAUDE_MODEL = "sonnet"
# The maker's session variables that ./publish reads for its stamp: written out here, so a name dropped from the code fails.
MAKER_VARS = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_WORK_BUNDLE", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID",
              "CODEX_THREAD_ID", "ANTIGRAVITY_CONVERSATION_ID")


def launch_model(model):
    import role_launch as RL
    return RL.launch_model(model)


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
        self.git("commit", "-qm", "the fix: " + MARKER, "-m", "Made-in-session: " + MARKER + "-session")
        self.sha = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.sha)
        self.paths = ["code.py"]
        for name, value in (("record_store", self.store), ("check_stops", None)):
            p = patch.object(B, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        for target, name, value in ((B, "page_inputs", {"code.py": []}), (FR, "flag_kind", None)):
            p = patch.object(target, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        import fresh_read_claude as C
        for name, value in (("reader_model", CLAUDE_MODEL), ("claude_exe", "/x/claude"),
                            ("effort_args", ["--effort", "high"])):
            p = patch.object(C, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()


    def read(self, closed=None, reader_errors=None):
        """The real read_published. closed {provider: why}: the account plan reads NO; reader_errors {provider: why}: its
        call could not look. -> (rc or the CouldNotLook, accounts asked of the plan, providers that ran)."""
        import account_plan as AP
        closed, reader_errors, asked, ran = dict(closed or {}), dict(reader_errors or {}), [], []

        def plan(account):
            who = {"agy": "gemini"}.get(account, account)
            asked.append(who)
            return (AP.NO, closed[who]) if who in closed else (AP.OK, "open")

        def reader(packet, route):
            who = route["provider"].lower()
            ran.append(who)
            if who in reader_errors:
                raise B.CouldNotLook(reader_errors[who])
            return who + "-reader-session", {p: {"decision": "PASS"} for p in packet["requested"]}

        with patch.object(B, "published_sha", side_effect=lambda root, sha: sha), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                out = FR.read_published(self.root, self.sha, self.paths, router_fx={
                    "plan_answer": plan, "skip_git_makers": True, "reader": reader})
            except B.CouldNotLook as error:
                out = error
        return out, asked, ran

    def sealed(self):
        found = list((self.store / self.sha).glob("*.json"))
        return [json.loads(p.read_text()) for p in found if not p.name.endswith(".repair.json")]


class RouteCases(Fixture):
    def test_with_codex_and_gemini_closed_the_claude_route_is_asked_and_its_verdict_sealed(self):
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT, "gemini": GEMINI_SPENT})
        self.assertEqual(out, 0)
        self.assertEqual(ran, ["claude"], "the read must run on Claude, and only on Claude")
        self.assertEqual(asked, ["gemini", "codex"], "the order of asking is Gemini, Codex, then Claude")
        self.assertTrue(B.completed(self.store, self.sha, self.paths), "a Claude result must close the fix")
        record, = self.sealed()
        self.assertEqual(record["reader"], {"provider": "Claude", "model": CLAUDE_MODEL})
        self.assertEqual(record["session"], "claude-reader-session")

    def test_with_codex_open_and_gemini_closed_claude_is_not_asked(self):
        out, asked, ran = self.read(closed={"gemini": GEMINI_SPENT})
        self.assertEqual((out, ran), (0, ["codex"]))
        self.assertNotIn("claude", ran, "Claude is asked only when Codex and Gemini cannot read")

    def test_with_gemini_open_and_codex_closed_claude_is_not_asked(self):
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT})
        self.assertEqual((out, ran), (0, ["gemini"]))
        self.assertNotIn("claude", ran)

    def test_a_gemini_call_that_cannot_look_after_a_closed_codex_hands_the_read_to_claude(self):
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT}, reader_errors={"gemini": "agy signed out"})
        self.assertEqual(out, 0)
        self.assertEqual(ran, ["gemini", "claude"])
        record, = self.sealed()
        self.assertEqual(record["reader"]["provider"], "Claude")

    def test_with_all_three_closed_the_read_is_could_not_look_and_names_the_three_causes(self):
        out, asked, ran = self.read(closed={"codex": CODEX_SPENT, "gemini": GEMINI_SPENT},
                                    reader_errors={"claude": CLAUDE_SPENT})
        self.assertIsInstance(out, B.CouldNotLook)
        text = str(out)
        for cause in (CODEX_SPENT, GEMINI_SPENT, CLAUDE_SPENT):
            self.assertIn(cause, text)
        self.assertEqual(ran, ["claude"])
        self.assertEqual(self.sealed(), [])
        self.assertFalse(B.completed(self.store, self.sha, self.paths))

    def test_with_all_three_readers_failing_after_open_routes_the_three_causes_are_named(self):
        out, asked, ran = self.read(reader_errors={"codex": "usage limit of Codex", "gemini": "agy signed out",
                                                   "claude": "Claude usage limit reached"})
        self.assertIsInstance(out, B.CouldNotLook)
        for cause in ("usage limit of Codex", "agy signed out", "Claude usage limit reached"):
            self.assertIn(cause, str(out))
        self.assertEqual(self.sealed(), [])


    def test_an_unbound_route_still_obeys_the_accounts_leave_line(self):
        """The danger (SteveDesktop, 2026-12-13, 1:08 to 5:08 AM PST): the router does not bind there, the unbound route
        asked nobody, and 17 fresh reads ran on Codex while the account plan read `NO: codex has 1% left, at or under
        its 25% line`. With the router off, the plan's own answer for the reader's account decides the route."""
        asked = []

        def plan(account):
            asked.append(account)
            import account_plan as AP
            return {"codex": (AP.NO, "NO: codex has 1% left, at or under its 25% line"),
                    "agy": (AP.OK, "OK: agy has room")}.get(account, (AP.COULD_NOT_LOOK, "COULD NOT LOOK: no plan"))
        fx = {"plan_answer": plan}
        with self.assertRaises(B.CouldNotLook) as cm:
            FR.route_fresh_read(self.root, self.sha, self.paths, provider="codex", router_fx=fx)
        self.assertIn("25% line", str(cm.exception))
        self.assertIn("account plan", str(cm.exception))
        got = FR.route_fresh_read(self.root, self.sha, self.paths, provider="gemini", router_fx=fx)
        self.assertFalse(got["bound"])
        self.assertEqual(asked, ["codex", "agy"])
        # a plan that cannot be read is no verdict: the route stays open (codex_advice.gate's rule for Codex callers)
        fx2 = {"plan_answer": lambda account: (2, "COULD NOT LOOK: no plan file")}
        self.assertFalse(FR.route_fresh_read(self.root, self.sha, self.paths, provider="codex", router_fx=fx2)["bound"])

    def test_the_order_is_gemini_codex_claude(self):
        fx = {"plan_answer": lambda account: (0, "OK")}
        got = [FR.route_fresh_read(self.root, self.sha, self.paths, provider=p, router_fx=fx) for p in FR.PROVIDERS]
        self.assertEqual([r["provider"] for r in got], ["Gemini", "Codex", "Claude"])
        self.assertEqual(got[2]["model"], CLAUDE_MODEL)
        self.assertTrue(all(r["blind"] for r in got))


class ClaudeTransport(Fixture):
    PACKET = {"requested": ["code.py"], "inputs": {"code.py": []}, "files": {"code.py": "print('fixed')\n"}}

    def run_read(self, stdout, rc=0, stderr="", packet=None, env=None):
        import fresh_read_claude as C
        seen = {}

        def runner(argv, **kw):
            seen["argv"], seen["kw"] = argv, kw
            cwd = kw.get("cwd")
            seen["room"] = sorted(os.listdir(cwd)) if cwd else None
            return subprocess.CompletedProcess(argv, rc, stdout, stderr)

        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, env or {}):
            try:
                out = C.read_with_claude(Path(t), packet or self.PACKET, runner=runner, model=CLAUDE_MODEL)
            except B.CouldNotLook as error:
                out = error
        return out, seen

    @staticmethod
    def reply(answer, session="s-1", **extra):
        return json.dumps(dict({"type": "result", "subtype": "success", "is_error": False, "session_id": session,
                                "result": answer}, **extra))

    def test_the_read_is_one_tool_free_blind_call_with_the_packet_on_stdin(self):
        answer = json.dumps({"code.py": {"decision": "PASS"}})
        out, seen = self.run_read(self.reply(answer, "11111111-1111-1111-1111-111111111111"))
        self.assertEqual(out, ("11111111-1111-1111-1111-111111111111", {"code.py": {"decision": "PASS"}}))
        argv, kw = seen["argv"], seen["kw"]
        self.assertEqual(argv[:2], ["/x/claude", "-p"])
        self.assertEqual(argv[argv.index("--tools") + 1], "", "the blind read has no tool at all")
        self.assertEqual(argv[argv.index("--model") + 1], launch_model(CLAUDE_MODEL))
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "", "no project or user settings reach the read")
        self.assertIn("--strict-mcp-config", argv)
        self.assertEqual(argv[argv.index("--mcp-config") + 1], '{"mcpServers":{}}')
        self.assertIn("--disable-slash-commands", argv)
        for banned in ("--resume", "--continue", "--fork-session", "--add-dir", "--dangerously-skip-permissions"):
            self.assertNotIn(banned, argv, "a read starts a new, tool-free conversation: " + banned)
        sid = argv[argv.index("--session-id") + 1]
        self.assertRegex(sid, r"^[0-9a-f-]{36}$")
        self.assertEqual(seen["room"], [], "the room is empty: the packet travels on stdin")
        self.assertIn("independent fresh reader", kw["input"])
        self.assertEqual(json.loads(kw["input"].splitlines()[-1]), self.PACKET, "the last line is the packet")
        self.assertEqual(kw["env"]["CLAUDE_CODE_DISABLE_AUTO_MEMORY"], "1")
        self.assertEqual(kw["env"]["CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS"], "1")

    def test_a_fenced_answer_and_an_answer_with_words_around_it_are_read(self):
        verdict = {"code.py": {"decision": "PASS"}}
        fenced = "```json\n" + json.dumps(verdict) + "\n```"
        self.assertEqual(self.run_read(self.reply(fenced))[0][1], verdict)
        around = "Here is my verdict:\n" + json.dumps(verdict) + "\nDone."
        self.assertEqual(self.run_read(self.reply(around))[0][1], verdict)

    def test_the_prompt_argv_env_and_room_hold_none_of_the_makers_session_text(self):
        packet = B.build_packet(self.root, self.sha, self.paths)
        env = {"CLAUDE_SESSION_ID": MARKER + "-session", "CLAUDE_CODE_SESSION_ID": MARKER + "-code",
               "RM_ROLE_UNIT": MARKER + "-unit", "RM_DETACHED_UNIT": MARKER + "-detached",
               "ANTIGRAVITY_CONVERSATION_ID": MARKER + "-agy", "CODEX_THREAD_ID": MARKER + "-codex",
               "RM_WORK_BUNDLE": MARKER + "-bundle", "CODEX_SESSION_ID": MARKER + "-codex-session"}
        answer = json.dumps({"code.py": {"decision": "PASS"}})
        out, seen = self.run_read(self.reply(answer), packet=packet, env=env)
        self.assertEqual(out[1], {"code.py": {"decision": "PASS"}})
        everything = json.dumps([seen["argv"], seen["kw"].get("input"), seen["kw"].get("env"), seen["room"],
                                 seen["kw"].get("cwd")])
        self.assertNotIn(MARKER, everything, "no maker session, unit, commit message or trailer reaches the Claude reader")
        for key in env:
            self.assertNotIn(key, seen["kw"]["env"], key + " must not reach the reader")

    def test_a_failed_call_names_its_cause_never_an_empty_one(self):
        out, _ = self.run_read("", rc=1, stderr="Claude AI usage limit reached")
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("usage limit", str(out))
        limit = self.reply("You've hit your usage limit", is_error=True, subtype="error_during_execution")
        out, _ = self.run_read(limit)
        self.assertIsInstance(out, B.CouldNotLook)
        self.assertIn("usage limit", str(out))
        out, _ = self.run_read(limit, rc=1)
        self.assertIn("usage limit", str(out))

    def test_a_reply_that_is_no_json_or_has_no_session_or_no_verdict_is_could_not_look(self):
        for bad in ("not json at all", self.reply("I think it is fine."), json.dumps({"result": "{}", "is_error": False}),
                    self.reply("")):
            out, _ = self.run_read(bad)
            self.assertIsInstance(out, B.CouldNotLook, bad)

    def test_a_hung_or_missing_claude_is_could_not_look_with_its_cause(self):
        import fresh_read_claude as C

        def hang(argv, **kw):
            raise subprocess.TimeoutExpired(argv, 5)

        def missing(argv, **kw):
            raise FileNotFoundError("no claude")

        for runner, word in ((hang, "did not answer"), (missing, "could not start")):
            with tempfile.TemporaryDirectory() as t:
                with self.assertRaisesRegex(B.CouldNotLook, word):
                    C.read_with_claude(Path(t), self.PACKET, runner=runner, model=CLAUDE_MODEL)


    def test_the_reader_model_is_a_sonnet_class_role_of_the_store_never_a_name_in_code(self):
        import fresh_read_claude as C
        import control_settings as CS
        import role_models as RM
        self.assertEqual(C.ROLE, "fresh-reader-claude")
        self.assertEqual(CS.ROLE_SEEDS["fresh-reader-claude"][0], "sonnet")
        self.assertIn("fresh-reader-claude", RM.ROLES)
        self.assertEqual(RM.ROLES["fresh-reader-claude"]["provider"], "claude")
        src = Path(C.__file__).read_text()
        for named in ("lukas", "steven", "CLAUDE_CONFIG_DIR", "ANTHROPIC_"):
            self.assertNotIn(named, src.lower() if named.islower() else src, "no account or login is named in code: " + named)


class ClaudeRepair(Fixture):
    SESSION = "33333333-3333-3333-3333-333333333333"

    def seal(self, verdict):
        with self.assertRaises(B.CouldNotLook):
            B.read_fix(self.root, self.store, self.sha, self.paths,
                       lambda _: (self.SESSION, verdict, {"provider": "Claude", "model": CLAUDE_MODEL}))
        record, = [r for r in self.sealed()]
        return record

    def dispatch(self, record):
        import fresh_read_claude as C
        with patch.object(B, "repair_with_codex", return_value="CODEX") as codex, \
                patch.object(C, "repair_with_claude", return_value="CLAUDE") as claude:
            out = FR.repair_for(Path("."), Path("."), [record], hand=None)
        return out, codex.call_count, claude.call_count

    def test_a_claude_record_is_repaired_by_claude_and_the_others_keep_their_readers(self):
        self.assertEqual(self.dispatch({"reader": {"provider": "Claude", "model": "m"}}), ("CLAUDE", 0, 1))
        self.assertEqual(self.dispatch({"reader": {"provider": "Codex", "model": "m"}}), ("CODEX", 1, 0))
        self.assertEqual(self.dispatch({}), ("CODEX", 1, 0))

    def test_the_claude_repair_resumes_the_sealed_session_and_checks_stamp_and_flag(self):
        import fresh_read_claude as C
        verdict = {"code.py": {"decision": "FIX", "case": "bad output", "repair": "fix output"}}
        record = self.seal(verdict)
        seen = {}
        flag_next = [False]

        def runner(argv, **kw):
            seen["argv"], seen["kw"] = argv, kw
            fixed = "print('repaired by claude')\n"
            (self.root / "code.py").write_text(fixed)
            paths = ["code.py"]
            if flag_next[0]:
                flag = self.root / "infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl"
                flag.parent.mkdir(parents=True, exist_ok=True)
                flag.write_text(json.dumps({"path": "code.py", "event": "flag",
                                            "sha256": hashlib.sha256(fixed.encode()).hexdigest()}) + "\n")
                paths.append(str(flag.relative_to(self.root)))
            self.git("add", *paths)
            self.git("commit", "-qm", "claude repair", "-m", "Made-in-session: " + self.SESSION)
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            reply = json.dumps({"type": "result", "is_error": False, "session_id": self.SESSION, "result": landed})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        carried = []
        with patch("detached_helper.carry_session", side_effect=lambda s, c: carried.append((s, c)) or "/t.jsonl"), \
                patch("account_route.resume_env", side_effect=lambda env, t: dict(env, RM_TEST_RESUME_ON=str(t))), \
                patch.dict(os.environ, dict({v: MARKER + "-" + v for v in MAKER_VARS}, CLAUDE_SESSION_ID="caller-claude")):
            with self.assertRaisesRegex(B.CouldNotLook, "missing a changed file or its published flag"):
                B.read_fix(self.root, self.store, self.sha, self.paths,
                           lambda _: self.fail("a sealed finding must not be read again"),
                           repair=lambda recs: C.repair_with_claude(self.root, self.store, recs, runner=runner))
            self.assertFalse(B.completed(self.store, self.sha, self.paths))
            flag_next[0] = True
            B.read_fix(self.root, self.store, self.sha, self.paths,
                       lambda _: self.fail("a sealed finding must not be read again"),
                       repair=lambda recs: C.repair_with_claude(self.root, self.store, recs, runner=runner))
        self.assertTrue(B.completed(self.store, self.sha, self.paths))
        argv, kw = seen["argv"], seen["kw"]
        self.assertEqual(kw["env"]["RM_TEST_RESUME_ON"], "/t.jsonl",
                         "the repair launches with the environment of the sealed session's account")
        self.assertEqual(argv[:2], ["/x/claude", "-p"])
        self.assertEqual(argv[argv.index("--resume") + 1], self.SESSION)
        self.assertEqual(argv[argv.index("--model") + 1], launch_model(CLAUDE_MODEL))
        self.assertNotIn("--fork-session", argv)
        self.assertTrue("--tools" not in argv or argv[argv.index("--tools") + 1] != "",
                        "a repair session runs with tools, never --tools ''")
        self.assertEqual(carried[0], (self.SESSION, str(self.root)), "the sealed transcript is carried to the clone's folder")
        self.assertIn("Your judgment is sealed.", kw["input"])
        self.assertEqual(kw["cwd"], str(self.root))
        self.assertEqual(kw["env"]["CLAUDE_SESSION_ID"], self.SESSION, "./publish stamps the repair as the reader's")
        self.assertEqual(kw["env"]["RM_INLINE_READER_REPAIR"], "1")
        for var in MAKER_VARS:        # each one is planted in the caller's environment above
            self.assertNotIn(var, kw["env"], var)
        self.assertEqual(record["reader"]["provider"], "Claude")

    def test_the_repair_resumes_on_the_sealed_account_when_the_active_login_differs(self):
        import account_route as AR
        import fresh_read_claude as C

        record = self.seal({"code.py": {"decision": "TEST GAP", "case": "no check", "repair": "add one"}})
        home = Path(self.temp.name, ".claude")
        accounts = Path(self.temp.name, "accounts")
        owner = accounts / "reader"
        owner.mkdir(parents=True)
        home.mkdir()
        (accounts / "accounts.tsv").write_text("reader reader@example.test\nactive active@example.test\n")
        owner_uuid = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        login_json = home.parent / ".claude.json"
        login_json.write_text(json.dumps({"oauthAccount": {"emailAddress": "active@example.test"}}))
        (owner / ".claude.json").write_text(json.dumps({"oauthAccount": {
            "emailAddress": "reader@example.test", "accountUuid": owner_uuid,
        }}))
        for config in (home, owner):
            (config / ".credentials.json").write_text('{"claudeAiOauth":{"refreshToken":"fixture"}}')
        transcript = Path(self.temp.name, self.SESSION + ".jsonl")
        transcript.write_text(json.dumps({"type": "session-owner", "accountUuid": owner_uuid},
                                         separators=(",", ":")) + "\n")
        env = {"RM_ACCOUNTS_DIR": str(accounts), "RM_CLAUDE_HOME": str(home), "RM_CLAUDE_JSON": str(login_json),
               "RM_ACCOUNT_ROUTE_FILE": str(home.parent / "route.json"), "CLAUDE_CONFIG_DIR": str(home)}

        def runner(argv, **kw):
            self.assertIn("--resume", argv)
            self.assertEqual(argv[argv.index("--resume") + 1], self.SESSION)
            self.assertEqual(kw["env"]["CLAUDE_CONFIG_DIR"], str(owner))
            reply = json.dumps({"session_id": self.SESSION, "result": "WITHDRAWN code.py: already covered"})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with patch.dict(os.environ, env), patch("detached_helper.carry_session", return_value=transcript):
            AR.write_route("active", "selftest")
            self.assertEqual(AR.pick()["account"], "active")
            self.assertIsInstance(C.repair_with_claude(self.root, self.store, [record], runner=runner), B.Withdrawn)

    def test_a_sealed_session_whose_account_cannot_carry_a_run_is_repaired_by_a_fresh_session(self):
        import fresh_read_claude as C
        self.seal({"code.py": {"decision": "TEST GAP", "case": "no check of the output", "repair": "add one"}})
        seen = {}

        def runner(argv, **kw):
            seen["argv"], seen["kw"] = argv, kw
            mine = argv[argv.index("--session-id") + 1] if "--session-id" in argv else self.SESSION
            (self.root / "test_code.py").write_text("assert True\n")
            self.git("add", "test_code.py")
            self.git("commit", "-qm", "claude repair", "-m", "Made-in-session: " + mine)
            landed = self.git("rev-parse", "HEAD")
            self.git("update-ref", "refs/remotes/origin/main", landed)
            return subprocess.CompletedProcess(argv, 0, json.dumps(
                {"type": "result", "is_error": False, "session_id": mine, "result": landed}), "")

        said = io.StringIO()
        with patch("detached_helper.carry_session", return_value="/t.jsonl"), \
                patch("account_route.resume_env", return_value=None), contextlib.redirect_stderr(said):
            B.read_fix(self.root, self.store, self.sha, self.paths,
                       lambda _: self.fail("a sealed finding must not be read again"),
                       repair=lambda recs: C.repair_with_claude(self.root, self.store, recs, runner=runner))
        self.assertTrue(B.completed(self.store, self.sha, self.paths))
        argv, kw = seen["argv"], seen["kw"]
        self.assertNotIn("--resume", argv)
        mine = argv[argv.index("--session-id") + 1]
        self.assertNotEqual(mine, self.SESSION)
        self.assertEqual(kw["env"]["CLAUDE_SESSION_ID"], mine, "./publish stamps the repair with the session that made it")
        self.assertIn("This is a FRESH session", kw["input"])
        self.assertIn("no check of the output", kw["input"])
        self.assertIn("FRESH instead of --resume", said.getvalue())

    def test_a_sealed_session_with_no_transcript_here_leaves_the_finding_sealed(self):
        import fresh_read_claude as C
        record = self.seal({"code.py": {"decision": "TEST GAP", "case": "no check", "repair": "add one"}})
        with patch("detached_helper.carry_session", return_value=None):
            with self.assertRaisesRegex(B.CouldNotLook, "transcript"):
                C.repair_with_claude(self.root, self.store, [record],
                                     runner=lambda *a, **k: self.fail("nothing may run without the session"))
        self.assertFalse(B.completed(self.store, self.sha, self.paths))
        self.assertEqual(len(self.sealed()), 1)

    def test_a_repair_that_answers_with_another_session_is_refused(self):
        import fresh_read_claude as C
        record = self.seal({"code.py": {"decision": "FIX", "case": "c", "repair": "r"}})

        def runner(argv, **kw):
            reply = json.dumps({"type": "result", "is_error": False, "session_id": "other-session", "result": "x"})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with patch("detached_helper.carry_session", return_value="/t.jsonl"):
            with self.assertRaisesRegex(B.CouldNotLook, "sealed reader session"):
                C.repair_with_claude(self.root, self.store, [record], runner=runner)

    def test_the_claude_repair_forwards_hand_order_and_drops_reply_narration(self):
        import fresh_read_claude as C
        record = self.seal({"code.py": {"decision": "TEST GAP", "case": "c", "repair": "r"}})
        hands = []

        def runner(argv, **kw):
            text = "I checked the page.\nWITHDRAWN code.py: boundary promises the opposite\nDone."
            reply = json.dumps({"type": "result", "is_error": False, "session_id": self.SESSION, "result": text})
            return subprocess.CompletedProcess(argv, 0, reply, "")

        with patch("detached_helper.carry_session", return_value="/t.jsonl"), \
                patch("account_route.resume_env", side_effect=lambda env, t: dict(env)), \
                patch.object(B, "check_stops", side_effect=lambda f, hand=None: hands.append(hand) or None), \
                patch.object(C, "run_claude", side_effect=lambda _r, argv, _who, **kw: runner(argv, **kw)):
            out = FR.repair_for(self.root, self.store, [record], hand="owner ordered")
        self.assertEqual(hands, ["owner ordered"])
        self.assertIsInstance(out, B.Withdrawn)
        self.assertIn("boundary promises the opposite", out.reason)


if __name__ == "__main__":
    unittest.main()
