#!/usr/bin/env python3
"""game.py: one headless game in the hands of one play: its mods, its list, its start, its bridge and its log.

The caller holds the game (`game_lock.py run <Game> -- ...`), so the environment names it. Bridge calls go through HanSolo's frozen
RimMandrake tools ($HANSOLO_RM_TOOLS): that client lets a raid through and refuses an advance past 10 game days in one stretch
(the user, 2026-12-25: "NEVER do a long wait like that."). A play never goes round that refusal.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import builds  # noqa: E402


class Fault(RuntimeError):
    """The game or the bridge did not do what was asked. A play that ends so is no reading of the mod."""


# budget: danger=a hung copy or shell holds the game for good; longest=28 min (the whole list with its pictures, Archmagi 2026-12-27)
CALL_S = 6 * 3600


# budget: danger=a dead bridge holds the game for good; a call that is longer by its nature names its own; no record of its run
BRIDGE_S = 120


def tools():
    """-> HanSolo's frozen tools folder: the environment's, else the one that HanSolo's own env script names."""
    p = os.environ.get("HANSOLO_RM_TOOLS")
    if not p:
        p = subprocess.run(["bash", "-c", "source %s/harness/archmagi_env.sh >/dev/null 2>&1; echo $HANSOLO_RM_TOOLS" % builds.HANSOLO],
                           capture_output=True, text=True, timeout=CALL_S).stdout.strip()
        if not p:
            raise Fault("COULD NOT LOOK: %s/harness/archmagi_env.sh gave no HANSOLO_RM_TOOLS" % builds.HANSOLO)
        os.environ["HANSOLO_RM_TOOLS"] = p
    return p


# One copy of each tool module in this process: the frozen tools', never this clone's beside them.
UTILS = os.path.join(tools(), "src", "RimMandrake", "Utils")
for _p in (os.path.join(os.path.dirname(UTILS), "rimflow"), UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import game_instance  # noqa: E402
import game_names  # noqa: E402

MARK = ".idle_play"                 # the file that names the build in a mod folder that this program put there
KEPT = "idle_play_before.json"      # beside ModsConfig.xml: the list as the first play of a hold found it


# The bridge of a game that runs under Windows answers only Windows' own loopback, so there python.exe holds the connection: one line of
# JSON in, one line out. It runs in the tools' folder, because python.exe opens no script by a \\\\wsl.localhost path.
CHILD = """
import json, os, sys
import rimbridge_client as rc
out = os.fdopen(os.dup(1), 'w', encoding='utf-8', newline='\\n')
os.dup2(2, 1)
rb = rc.RimBridge(*rc.resolve_endpoint())
rb.connect()
out.write('READY\\n'); out.flush()
for line in sys.stdin:
    q = json.loads(line)
    try:
        rb._set_call_timeout(q['timeout'])
        a = {'ok': rb.call(q['tool'], q['params'], False)}
    except Exception as e:
        a = {'fault': '%s: %s' % (type(e).__name__, e)}
    out.write(json.dumps(a) + '\\n'); out.flush()
"""


class Child:
    """rimbridge_client.RimBridge's two verbs over a python.exe child."""

    def __init__(self):
        self.p = subprocess.Popen(["python.exe", "-u", "-c", CHILD], cwd=UTILS, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        said = self.p.stdout.readline().strip()
        if said != "READY":
            raise Fault("python.exe did not reach the bridge: %s" % (said or "it ended with no word"))
        self.t = 60

    def _set_call_timeout(self, t):
        self.t = t

    def call(self, tool, params, _echo=False):
        self.p.stdin.write(json.dumps({"tool": tool, "params": params, "timeout": self.t}) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            raise Fault("the bridge's child ended at %s" % tool)
        a = json.loads(line)
        if "fault" in a:
            raise Fault("%s: %s" % (tool, a["fault"]))
        return a["ok"]

    def close(self):
        self.p.stdin.close()
        self.p.wait(30)


class Game:
    def __init__(self, name):
        self.name = name
        self.letter = game_names.letter(name)
        self.data = game_instance.data_dir(self.letter)
        self.mods = os.path.join(game_instance.game_dir(self.letter), "Mods")
        self.cfg = os.path.join(self.data, "Config", "ModsConfig.xml")
        # Beside the instances and on their disk: a rename puts a build in, and the copy to the laptop, which takes all of the game's own
        # folder, does not see it.
        self.room = os.path.join(os.path.dirname(os.path.dirname(self.data)), "idle_play", "games", name)
        self.rb = None
        self.far = bool(game_names.runs_on(name))

    # ---------------------------------------------------------------- mods and list
    def log(self):
        got = [p for p in (os.path.join(self.data, "Player.log"), os.path.join(self.data, "Logs", "Player.log")) if os.path.isfile(p)]
        return max(got, key=os.path.getmtime) if got else os.path.join(self.data, "Player.log")

    def active(self):
        r = ET.parse(self.cfg).getroot()
        return [li.text.strip().lower() for li in r.find("activeMods")]

    def put_list(self, pids):
        with open(self.cfg, encoding="utf-8") as fh:
            text = fh.read()
        kept, was = self.before()
        first = was["list"] if was and was.get("ours") == self.active() else text
        body = "<activeMods>\n" + "".join("    <li>%s</li>\n" % p for p in dict.fromkeys(pids)) + "  </activeMods>"
        text, n = re.subn(r"<activeMods>.*?</activeMods>", lambda _m: body, text, flags=re.S)
        if n != 1:
            raise Fault("%s has no <activeMods> list" % self.cfg)
        with open(kept, "w", encoding="utf-8") as fh:
            json.dump({"list": first, "ours": [p.lower() for p in dict.fromkeys(pids)], "at": time.time()}, fh)
        with open(self.cfg, "w", encoding="utf-8") as fh:
            fh.write(text)

    def before(self):
        """-> (the file that keeps the list of before the first play, what it holds, None). `ours` in it is the list that a play wrote:
        when another list stands in the game now, a lane died before it could give the list back and another run has written its own."""
        kept = os.path.join(os.path.dirname(self.cfg), KEPT)
        try:
            with open(kept, encoding="utf-8") as fh:
                return kept, json.load(fh)
        except (OSError, ValueError):
            return kept, None

    def put_mods(self, folders):
        """folders: {name in Mods: (source folder, tree)}. Each stands there whole. A folder of ours that this play does not use waits in
        this game's own room (a rename, no copy); another run's folder of the same name is kept aside."""
        aside, kept = os.path.join(self.room, "aside"), os.path.join(self.room, "kept")
        os.makedirs(kept, exist_ok=True)

        def tree_of(d):
            try:
                with open(os.path.join(d, MARK)) as fh:
                    return fh.read()
            except OSError:
                return None
        pids = {self.pid_of(src) for src, _t in folders.values()}
        for n in sorted(os.listdir(self.mods)):
            if n not in folders and tree_of(os.path.join(self.mods, n)) is None and self.pid_of(n) in pids:
                os.makedirs(aside, exist_ok=True)       # the same mod in a folder of another name: the game would load one of the two
                shutil.move(os.path.join(self.mods, n), os.path.join(aside, n))
                continue
            t = tree_of(os.path.join(self.mods, n))
            if t is not None and (n not in folders or folders[n][1] != t):
                there = os.path.join(kept, "%s@%s" % (n, t))
                shutil.rmtree(there, ignore_errors=True)
                os.rename(os.path.join(self.mods, n), there)
        for n, (src, tree) in folders.items():
            to = os.path.join(self.mods, n)
            if os.path.isdir(to):
                if tree_of(to) == tree:
                    continue
                os.makedirs(aside, exist_ok=True)
                shutil.rmtree(os.path.join(aside, n), ignore_errors=True)
                shutil.move(to, os.path.join(aside, n))
            waiting = os.path.join(kept, "%s@%s" % (n, tree))
            if tree_of(waiting) == tree:
                os.rename(waiting, to)
                continue
            p = subprocess.run(["rsync", "-rltO", src + "/", waiting + "/"], capture_output=True, text=True, timeout=CALL_S)
            if p.returncode:
                raise Fault("rsync of %s: %s" % (n, p.stderr[-300:]))
            with open(os.path.join(waiting, MARK), "w") as fh:
                fh.write(tree)                          # last: a copy cut short has no mark and is made again
            os.rename(waiting, to)
        self.thin(kept)

    def pid_of(self, n):
        try:
            with open(os.path.join(self.mods, n, "About", "About.xml"), "rb") as fh:
                return builds.read_about(fh.read())["pid"]
        except (OSError, ET.ParseError):
            return None

    def thin(self, kept, most=200):
        """The kept builds are small (their pictures are blank), and still only the newest `most` stay."""
        ds = sorted((os.path.join(kept, n) for n in os.listdir(kept)), key=os.path.getmtime, reverse=True)
        for d in ds[most:]:
            shutil.rmtree(d, ignore_errors=True)

    def restore(self):
        """The game as the first play found it: its list, the folders kept aside, and none of ours in its Mods."""
        self.put_mods({})
        aside = os.path.join(self.room, "aside")
        for n in os.listdir(aside) if os.path.isdir(aside) else []:
            if not os.path.exists(os.path.join(self.mods, n)):
                shutil.move(os.path.join(aside, n), os.path.join(self.mods, n))
        kept, was = self.before()
        if was and was.get("ours") == self.active():        # the ids, not the text: the game writes the file again in its own form
            with open(self.cfg, "w", encoding="utf-8") as fh:
                fh.write(was["list"])
        if os.path.exists(kept):
            os.remove(kept)

    # ---------------------------------------------------------------- start, stop
    def _gi(self, *args, timeout=CALL_S):
        p = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), *args], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()

    def up(self):
        t = time.time()
        rc, text = self._gi("launch", self.letter, "--wait")
        if rc:
            raise Fault("%s did not start: %s" % (self.name, text[-600:]))
        self.connect()
        return round(time.time() - t, 1)

    def down(self):
        if self.rb:
            try:
                self.rb.close()
            except Exception:  # noqa: BLE001 - the game goes away with it
                pass
            self.rb = None
        rc, text = self._gi("stop", "--instance", self.letter)
        if rc:
            raise Fault("%s did not stop: %s" % (self.name, text[-600:]))
        return rc, text

    # ---------------------------------------------------------------- bridge
    def connect(self):
        for k, v in game_instance.env(self.letter).items():
            os.environ[k] = v
        if not self.far:
            self.rb = Child()
            return
        import rimbridge_client as rc
        host, port, token = rc.resolve_endpoint()
        self.rb = rc.RimBridge(host, port, token)
        self.rb.connect()

    def call(self, tool, _timeout=BRIDGE_S, **params):
        self.rb._set_call_timeout(_timeout)
        out = self.rb.call(tool, params, False)
        if isinstance(out, dict) and out.get("content"):
            text = out["content"][0].get("text", "")
            try:
                return json.loads(text)
            except ValueError:
                return {"text": text}
        return out

    def sc(self, type_, method, args=None):
        p = {"type": type_, "method": method}
        if args is not None:
            p["args"] = args
        return self.call("jawa/static_call", **p)
