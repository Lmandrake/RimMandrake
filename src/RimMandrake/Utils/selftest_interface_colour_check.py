#!/usr/bin/env python3
"""selftest_interface_colour_check.py - interface_colour_check.py goes red on each way a window of ours can hold a colour of
its own, and stays green on the skin's fallback, on a stated reason, on white, and on code that draws no interface.

Each case is one C# file in a throwaway tree; the real program runs on it.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "interface_colour_check.py")
PAGE = "design/specs/2026-12-31-jawa-interface/own_colours_owed.md"
FAILS = []
WINDOW = "using UnityEngine; using Verse;\nnamespace T {\n  public class Dialog_Yard : Window\n  {\n%s\n  }\n}\n"
DRAW = "    public override void DoWindowContents(Rect r)\n    {\n%s\n      Widgets.Label(r, \"x\");\n    }"
OWN = WINDOW % (DRAW % "      GUI.color = new Color(0.2f, 0.9f, 0.3f);")
# no Widgets, GUI or Listing_ here, and its own name is no window's name: only its base class makes it draw
ALERT = ("using UnityEngine; using RimWorld;\nnamespace T {\n  public class YardWarning : Alert\n  {\n"
         "    protected override Color BGColor => new Color(1f, 0f, 0f);\n  }\n}\n")


def check(name, ok, detail=""):
    print("%s  %s %s" % ("ok  " if ok else "FAIL", name, "" if ok else detail))
    if not ok:
        FAILS.append(name)


def git(root, *a):
    subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), check=True, capture_output=True)


def tree(files):
    root = tempfile.mkdtemp(prefix="interface_colour_")
    for rel, text in {PAGE: "# empty\n", **files}.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


def run(root, *args):
    r = subprocess.run([sys.executable, TOOL, "--root", root] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def one(text, rel="src/RimMandrake/Yard/Source/Yard.cs"):
    root = tree({rel: text})
    try:
        return run(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    field = "    static readonly %s;\n" + DRAW % ""
    for name, text in (
            ("a colour set in a window", OWN),
            ("a Color32 field of a window", WINDOW % (field % "Color32 Lamp = new Color32(200, 30, 30, 255)")),
            ("a ColorInt", WINDOW % (field % "Color Lamp = new ColorInt(200, 30, 30).ToColor")),
            ("a named colour of Unity", WINDOW % (DRAW % "      GUI.color = Color.gray;")),
            ("a colour of ColorLibrary", WINDOW % (DRAW % "      GUI.color = ColorLibrary.RedReadable;")),
            ("a colour from a hex text", WINDOW % (DRAW % "      GUI.color = GenColor.FromHex(\"7fa37f\");")),
            ("a static helper that draws with Widgets", OWN.replace("Dialog_Yard : Window", "YardParts")),
            ("a second colour beside a fallback on one line", WINDOW % (DRAW % "      GUI.color = on ? SkinHome.Colour(\"ink\", Color.white) : Color.red;")),
            ("a reason with no words", WINDOW % (DRAW % "      // SKIN_COLOUR_WHY:\n      GUI.color = Color.red;")),
            ("a class that only its base class makes a window", ALERT),
            ("a target-typed field", WINDOW % (field % "Color Lamp = new(0.2f, 0.9f, 0.3f)")),
            ("a target-typed property with an arrow", WINDOW % (field.replace("static readonly ", "") % "Color Lamp => new(0.2f, 0.9f, 0.3f)")),
            ("a target-typed value given to GUI.color", WINDOW % (DRAW % "      GUI.color = new(0.2f, 0.9f, 0.3f);"))):
        rc, out = one(text)
        check("red: " + name, rc == 1 and "Yard.cs:" in out and "REPAIR" in out, (rc, out))
    for name, text in (
            ("the fallback of the skin", WINDOW % (DRAW % "      GUI.color = SkinHome.Colour(\"ink\", new Color(0.9f, 0.9f, 0.8f));")),
            ("a fallback over two lines", WINDOW % (DRAW % "      GUI.color = SkinHome.Colour(\"ink\",\n        new Color(0.9f, 0.9f, 0.8f));")),
            ("white, which the game resets with", WINDOW % (DRAW % "      GUI.color = Color.white;")),
            ("a stated reason", WINDOW % (DRAW % "      // SKIN_COLOUR_WHY: the player picks this paint\n      GUI.color = Color.red;")),
            ("a target-typed fallback of the skin", WINDOW % (field % "Color Lamp = SkinHome.Colour(\"ink\", new(0.9f, 0.9f, 0.8f))")),
            ("a target-typed value that is no colour", WINDOW % (field % "Vector2 Scroll = new(0f, 0f)")),
            ("a colour in a comment", WINDOW % (DRAW % "      // it was new Color(1f, 0f, 0f)")),
            ("a light in the world, in a class that draws no interface", OWN.replace("Dialog_Yard : Window", "Lamp : ThingComp").replace("Widgets.Label(r, \"x\");", "").replace("GUI.color", "glow"))):
        rc, out = one(text)
        check("green: " + name, rc == 0, (rc, out))

    root = tree({"src/A/Source/A.cs": OWN})
    try:
        check("the page takes today's breaker", run(root, "--write-page")[0] == 0 and run(root)[0] == 0, run(root))
        p = os.path.join(root, "src/A/Source/A.cs")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(OWN.replace("GUI.color", "GUI.color = new Color(0.2f, 0.9f, 0.3f);\n      GUI.color"))
        rc, out = run(root)
        check("the same colour a second time in an owed file is red", rc == 1 and "1 red, 1 owed" in out, (rc, out))
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(WINDOW % (DRAW % ""))
        rc, out = run(root)
        check("a repaired line is reported and stops nothing", rc == 0 and "1 line(s) of the page are repaired" in out, (rc, out))
        os.remove(os.path.join(root, PAGE))
        check("no page: could not look, never green", run(root)[0] == 2, run(root))
    finally:
        shutil.rmtree(root, ignore_errors=True)

    root = tree({"src/Old/Source/Old.cs": OWN, "src/New/Source/New.cs": WINDOW % (DRAW % "")})
    try:
        rc, out = run(root, "--changed")
        check("--changed with no git: could not look, never green", rc == 2, (rc, out))
        git(root, "init", "-q", "-b", "main")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "x")
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
        rc, out = run(root, "--changed")
        check("--changed leaves a file alone that this clone did not change", rc == 0 and "0 file(s) read" in out, (rc, out))
        with open(os.path.join(root, "src/New/Source/New.cs"), "w", encoding="utf-8") as fh:
            fh.write(OWN)
        rc, out = run(root, "--changed")
        check("--changed reads an uncommitted change", rc == 1 and "New.cs" in out and "Old.cs" not in out, (rc, out))
        git(root, "commit", "-q", "-am", "y")
        rc, out = run(root, "--changed")
        check("--changed reads a commit that is not landed", rc == 1 and "New.cs" in out, (rc, out))
        for folder in ("tests", "Scenario", "selftest"):
            p = os.path.join(root, "src/Old/Source", folder, "Probe.cs")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(OWN)
        rc, out = run(root, "--changed")
        check("--changed skips the folders that the whole run skips", "New.cs" in out and "Probe.cs" not in out, (rc, out))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("interface_colour_check selftest: %s" % ("ALL OK" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
