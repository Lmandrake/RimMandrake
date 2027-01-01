#!/usr/bin/env python3
"""The floating creatures (RIMMANDRAKE_FLOATING_CREATURES_SLOWLY_BOB_AND_WANDER_OVER_A), offline. Two halves:
  1. THE LIST (python): each race that carries RM_FloatExtension stands in design/RimMandrake/floating_creatures.md with the
     same medium and a reason, each floater of that list carries it, and nothing the list leaves out does. A list or a scan
     that finds nothing fails.
  2. THE MOTION (C#): CreatureBehaviors/Source/SelfTestFloat/Program.cs over the production RM_FloatMotionMath.cs.
  3. THE SHADOW OF LARGE BEASTS (source): it gives way only where the floating code draws the shadow, and its settings group
     does not call itself a message.
Not covered: the Harmony hooks, the shadow picture and the click. They need the game.

    python3 src/RimMandrake/Utils/selftest_float_motion.py
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import winbuild  # noqa: E402

SELFTEST = os.path.join(REPO, "src", "RimMandrake", "CreatureBehaviors", "Source", "SelfTestFloat")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeCreatureBehaviors.Float.SelfTest.csproj")
LIST = os.path.join(REPO, "design", "RimMandrake", "floating_creatures.md")
GAIT_CS = os.path.join("src", "RimMandrake", "CreatureBehaviors", "Source", "RM_Gait.cs")
PATCH_DEF_RE = re.compile(r'ThingDef\[defName\s*=\s*["\']([^"\']+)["\']\]')
CS_COMMENT_RE = re.compile(r'@"(""|[^"])*"|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*[\s\S]*?\*/')


def listed(text):
    """{defName: medium}, and the defNames looked at and left out."""
    floats, out = {}, set()
    for m in re.finditer(r"^\| `(\w+)` \| (air|water|space|left out) \| (.+?) \|$", text, re.M):
        if m.group(2) == "left out":
            out.add(m.group(1))
        elif len(m.group(3).strip()) > 10:
            floats[m.group(1)] = m.group(2)
    return floats, out


def _patch_values(root_el):
    out = []
    for op in root_el.iter():
        xp = op.find("xpath")
        val = op.find("value")
        if xp is not None and val is not None and xp.text:
            out.append((xp.text.strip(), val))
    return out


def carried(root=REPO):
    found = {}
    for f in glob.glob(os.path.join(root, "src", "*", "*", "**", "*.xml"), recursive=True):
        with open(f, "rb") as fh:
            if b"RM_FloatExtension" not in fh.read():
                continue
        rel = os.path.relpath(f, root)
        doc = ET.parse(f).getroot()
        if doc.tag == "Patch":
            for xp, val in _patch_values(doc):
                for li in val.iter("li"):
                    if not (li.get("Class") or "").endswith(".RM_FloatExtension"):
                        continue
                    med = (li.findtext("medium") or "Air").strip().lower()
                    names = PATCH_DEF_RE.findall(xp)
                    if names:
                        for name in names:
                            found[name] = med
                    else:
                        found["(patch %s: %s)" % (rel, xp)] = med
        for d in doc.iter("ThingDef"):
            for li in d.findall("modExtensions/li"):
                if (li.get("Class") or "").endswith(".RM_FloatExtension"):
                    name = (d.findtext("defName") or "").strip()
                    if not name:
                        name = "(unnamed ThingDef %s in %s)" % (d.get("Name") or "?", rel)
                    found[name] = (li.findtext("medium") or "Air").strip().lower()
    return found


def check_list(root=REPO):
    list_path = os.path.join(root, "design", "RimMandrake", "floating_creatures.md")
    with open(list_path, encoding="utf-8") as fh:
        floats, out = listed(fh.read())
    have = carried(root)
    faults = []
    if len(floats) < 10 or not out:
        faults.append("the list reads %d floaters and %d left out: the table or its form is gone" % (len(floats), len(out)))
    for n in sorted(set(floats) | set(have)):
        if floats.get(n) != have.get(n):
            faults.append("%s: the list says %s, its def says %s" % (n, floats.get(n), have.get(n)))
    faults += ["%s is left out in the list and carries the extension" % n for n in sorted(out & set(have))]
    for f in faults:
        print("FAIL  " + f)
    if not faults:
        print("PASS  %d floaters, the same in the list and in the defs; %d looked at and left out" % (len(have), len(out)))
    return bool(faults)


def _strip_cs_comments(src):
    return CS_COMMENT_RE.sub(lambda m: "" if m.group(0).startswith(("//", "/*")) else m.group(0), src)


def _cs_method_body(src, name):
    m = re.search(r"\b(?:public|private|internal|protected)\b[^;{}=]*\b%s\s*\([^;{}]*\)\s*\{" % re.escape(name), src)
    if not m:
        return ""
    depth, k = 0, m.end() - 1
    while k < len(src):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[m.end() - 1:k + 1]
        k += 1
    return ""


def check_gait(root=REPO):
    """Water floaters only hover in water or on underwater maps; on dry ground they leave their body's tracks."""
    path = os.path.join(root, GAIT_CS)
    with open(path, encoding="utf-8") as fh:
        src = _strip_cs_comments(fh.read())
    by_body = _cs_method_body(src, "ByBody")
    rolls = _cs_method_body(src, "Rolls")
    faults = []
    if re.search(r"\bHasModExtension\s*<\s*RM_FloatExtension\s*>", by_body):
        faults.append("RM_Gait.ByBody treats every RM_FloatExtension as Hover (even Water floaters on dry land)")
    if not re.search(r"RM_FloatMedium\.Water", by_body):
        faults.append("RM_Gait.ByBody does not exclude RM_FloatMedium.Water from unconditional Hover")
    if not (re.search(r"RM_FloatMedium\.Water", rolls) and re.search(r"\bInWater\s*\(", rolls)
            and re.search(r"RM_GaitKind\.Hover", rolls)):
        faults.append("RM_Gait.Rolls does not hover Water floaters only when in water / on an underwater map")
    for f in faults:
        print("FAIL  " + f)
    if not faults:
        print("PASS  RM_Gait: Water floaters hover in water/underwater maps and leave body tracks on dry land")
    return bool(faults)


def check_large_shadow(root=REPO):
    """A large floater that the floating code does not draw (switch off, stranded water floater) keeps the large shadow."""
    source = os.path.join(root, "src", "RimMandrake", "CreatureBehaviors", "Source")

    def read(name):
        with open(os.path.join(source, name), encoding="utf-8") as fh:
            return _strip_cs_comments(fh.read())

    floating, large, mod = read("RM_Floating.cs"), read("RM_LargeShadowPatch.cs"), read("RM_CreatureBehaviorsMod.cs")
    prefix = _cs_method_body(large, "Prefix")
    decider = _cs_method_body(floating, "ShadowState")
    faults = []
    if "RM_Floating.OwnsShadow(pawn)" not in prefix or "RM_Floating.Floats(" in prefix:
        faults.append("RM_LargeShadowPatch.Prefix gives way by the race, not by whether the floating code draws this shadow")
    if not (re.search(r"\bTryExt\s*\(", decider) and re.search(r"\baloft\s*>\s*0f", decider)):
        faults.append("RM_Floating.ShadowState does not ask both the float switch (TryExt) and aloft > 0")
    if not (re.search(r"OwnsShadow\s*\(\s*Pawn pawn\s*\)\s*=>\s*ShadowState\(pawn,[^;]*!=\s*null", floating)
            and "ShadowState(" in _cs_method_body(floating, "ShadowPrefix")):
        faults.append("RM_Floating.OwnsShadow and ShadowPrefix do not share the one decider ShadowState")
    call = re.search(r'Group\(list, "Shadows of large beasts",[^\n]*', mod)
    who = re.search(r'noDefs:\s*"([^"]*)"', call.group(0)) if call else None
    if not who or "message" in who.group(1) or not re.search(r"keywords\.Length == 0 \? noDefs\b", _cs_method_body(mod, "Group")):
        faults.append("the settings group of the large shadows says it is used by a message")
    for f in faults:
        print("FAIL  " + f)
    if not faults:
        print("PASS  large shadows: give way only to a drawn floating shadow; the settings group names its animals")
    return bool(faults)


def main():
    bad = check_list()
    bad = check_gait() or bad
    bad = check_large_shadow() or bad
    rc, rec = winbuild.stage_build(CSPROJ, stage_name="CreatureBehaviorsFloatSelfTest",
                                   extra_dirs=[os.path.join(REPO, "src", "RimMandrake", "CreatureBehaviors", "Source")])
    if rc:
        print("selftest build FAILED")
        return rc
    exe = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeCreatureBehaviors.Float.SelfTest.dll"
    rc = winbuild.run_interop([winbuild.dotnet_exe(), exe], cwd="/mnt/d", timeout=None)
    return rc or int(bad)


if __name__ == "__main__":
    sys.exit(main())
