"""Reject a test's attempt to open a fleet setting or the live control database."""
import os
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

# This hook can run against a check tree on a different revision from the runner. It takes the list of settings from
# the runner's copy and leaves no module and no path of it behind: a test in the checked tree must import its own
# settings_source, never the runner's (whose SOURCE names the runner's tree, so its redirect to fixtures would miss).
_RIMFLOW = str(Path(__file__).resolve().parents[2] / "rimflow")
_ADDED = _RIMFLOW not in sys.path
if _ADDED:
    sys.path.append(_RIMFLOW)
try:
    from settings_source import SETTINGS  # noqa: E402
finally:
    if _ADDED:
        sys.path.remove(_RIMFLOW)
    for _name in ("settings_source", "test_process"):
        sys.modules.pop(_name, None)

REPORT = "RM_TEST_LIVE_SETTINGS_REPORT"
STATE = Path.home() / ".local/state/rimmandrake"
LIVE_FILES = ("control/control.db", "control/control.db-wal", "control/control.db-shm", "account_plan/plan.json")


def install(root, report):
    root = Path(root).resolve()
    fleet_paths = {str(root / "src/RimMandrake" / relative) for relative in SETTINGS}
    live_paths = fleet_paths | {str(STATE / path) for path in LIVE_FILES}
    live_paths |= {os.path.realpath(path) for path in live_paths}
    basenames = {os.path.basename(path) for path in live_paths}

    def check(path, cwd=None):
        if not isinstance(path, (str, bytes, os.PathLike)):
            return
        path = os.fsdecode(path)
        if path.startswith("file:"):
            path = unquote(urlsplit(path).path)
        if cwd:  # a relative name resolves as the process cwd does: os.getcwd() costs most of an unmatched open
            path = os.path.join(cwd, path)
        if os.path.basename(path) not in basenames and not os.path.islink(path):
            return
        resolved = os.path.realpath(path)
        if resolved in live_paths:
            message = f"FAIL live settings read: {resolved}. Name a test fixture."
            with open(report, "a", encoding="utf-8") as stream:
                stream.write(message + "\n")
            raise RuntimeError(message)

    def audit(event, args):
        if event in {"open", "sqlite3.connect"}:
            check(args[0])
        elif event == "subprocess.Popen":
            executable, argv, cwd, _env = args
            if not isinstance(argv, (list, tuple)) or not isinstance(executable, (str, bytes, os.PathLike)):
                return
            program = os.path.basename(os.fsdecode(executable))
            if program in {"cat", "cp", "cmp", "diff", "head", "tail", "sha256sum", "sqlite3"}:
                for arg in argv[1:]:
                    check(arg, cwd)
            if program == "git" and "show" in argv:
                git_tree = Path(cwd or os.getcwd())
                for index, arg in enumerate(argv[:-1]):
                    if arg == "-C":
                        git_tree /= os.fsdecode(argv[index + 1])
                if git_tree.resolve() == root:
                    for arg in argv:
                        if isinstance(arg, str) and ":" in arg:
                            check(root / arg.split(":", 1)[1])

    sys.addaudithook(audit)
