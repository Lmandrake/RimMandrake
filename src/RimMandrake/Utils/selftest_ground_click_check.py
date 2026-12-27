#!/usr/bin/env python3
"""selftest_ground_click_check.py - ground_click_check.py goes red on each way a mod can answer a click on bare ground,
and stays green on an order offered for a thing, on a stated reason, and on work that the player marked.

The first red cases are the code the user met on 2026-12-27 (Ignition's fire orders) and the four other shapes found in
our mods that day. Each case is a small mod in a throwaway tree; the real program runs on it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "ground_click_check.py")
FAILS = []

HEAD = "using RimWorld; using Verse;\nnamespace T {\n"
PROVIDER = HEAD + """    public class %s : FloatMenuOptionProvider
    {
        protected override bool Drafted => true;
%s
    }
}
"""
FIRE = PROVIDER % ("FireOrders", """        public override IEnumerable<FloatMenuOption> GetOptions(FloatMenuContext context)
        {
            IntVec3 cell = context.ClickedCell;
            if (!cell.InBounds(context.map)) yield break;
            yield return new FloatMenuOption("Throw a burning rag here", () => Go(cell));
        }""")
MILK = PROVIDER % ("DrinkMilk", """        protected override FloatMenuOption GetSingleOption(FloatMenuContext context)
            => Milk.OptionFor(context.FirstSelectedPawn, context.ClickedCell, context.map);""")
HELPER = PROVIDER % ("Hidden", """        protected override FloatMenuOption GetSingleOption(FloatMenuContext context)
        {
            foreach (Thing t in context.ClickedThings) if (t.Destroyed) return null;
            return Orders.Make(context);
        }""")
PLACE_TOO = PROVIDER % ("NearThing", """        public override IEnumerable<FloatMenuOption> GetOptions(FloatMenuContext context)
        {
            int near = context.ClickedThings.Count;
            IntVec3 c = context.ClickedCell;
            yield return new FloatMenuOption("Wet the ground here", () => Go(c, near));
        }""")
THING_ONLY = PROVIDER % ("Pry", """        // a comment that names GetOptions(FloatMenuContext context) { return context.ClickedCell; }
        protected override FloatMenuOption GetSingleOptionFor(Thing clickedThing, FloatMenuContext context)
        {
            return new FloatMenuOption("Pry { it", () => Go(context.ClickedCell));
        }""")
CLICKED_THINGS = PROVIDER % ("PryAll", """        public override IEnumerable<FloatMenuOption> GetOptions(FloatMenuContext context)
        {
            foreach (Thing t in context.ClickedThings) yield return new FloatMenuOption("Pry all of " + t.LabelShort, null);
        }""")
EMPTY = PROVIDER % ("Nothing", """        protected override FloatMenuOption GetSingleOption(FloatMenuContext context) { return null; }
        public override IEnumerable<FloatMenuOption> GetOptions(FloatMenuContext context) => base.GetOptions(context);""")
WHY = PROVIDER % ("OverWall", """        // GROUND_CLICK_WHY: it answers only on a wall, where nobody can walk
        protected override FloatMenuOption GetSingleOption(FloatMenuContext context)
        {
            return Wall(context.ClickedCell) ? new FloatMenuOption("Climb over", null) : null;
        }""")
NO_WHY = WHY.replace("it answers only on a wall, where nobody can walk", "")
OWN_BASE = HEAD + "    public abstract class MenuBase : FloatMenuOptionProvider { }\n}\n"
OWN_INTERMEDIATE = HEAD + "    public abstract class IntermediateMenu : MenuBase { }\n}\n"
OWN_CHILD = MILK.replace(": FloatMenuOptionProvider", ": MenuBase")
PATCH = HEAD + """    [HarmonyPatch(typeof(FloatMenuMakerMap), nameof(FloatMenuMakerMap.GetOptions))]
    public static class AddLine
    {
        public static void Postfix(List<FloatMenuOption> __result) { __result.Add(new FloatMenuOption("Sing here", null)); }
    }
}
"""
PATCH_NO_LINE = HEAD + """    [HarmonyPatch(typeof(FloatMenuOptionProvider_DraftedMove), "GetSingleOption")]
    public static class MoveTheClick
    {
        public static void Prefix(FloatMenuContext context) { Shift(context); }
    }
}
"""
WORK = HEAD + """    public class WorkGiver_Mop : WorkGiver_Scanner
    {
        public override IEnumerable<IntVec3> PotentialWorkCellsGlobal(Pawn pawn)
        {
            %s
        }
    }
}
"""
ANY_CELL = WORK % "return pawn.Map.AllCells;"
MARKED = WORK % ("foreach (Designation d in pawn.Map.designationManager.SpawnedDesignationsOfDef(D.Mop)) "
                 "yield return d.target.Cell;")


def check(ok, what, got=None):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)


def run(*args):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def mod(files):
    root = tempfile.mkdtemp(prefix="ground_click_")
    for rel, text in files.items():
        write(root, "mod/M/Source/" + rel, text)
    return root


def judged(files, *args):
    root = mod(files)
    try:
        return run(os.path.join(root, "mod"), *args)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_an_order_on_the_clicked_square_is_red():
    for what, files, name in (
            ("the fire orders of 2026-12-27 (GetOptions)", {"A.cs": FIRE}, "FireOrders"),
            ("a one-line GetSingleOption that hands the square to a helper", {"A.cs": MILK}, "DrinkMilk"),
            ("a look at the clicked things that then offers a line all the same", {"A.cs": HELPER}, "Hidden"),
            ("a count of the clicked things beside an order for the clicked square", {"A.cs": PLACE_TOO}, "NearThing"),
            ("a provider under a base class of ours in another file", {"A.cs": OWN_BASE, "B.cs": OWN_CHILD}, "DrinkMilk"),
            ("a provider under a keyword-free intermediate base in another file",
             {"A.cs": OWN_BASE, "B.cs": OWN_INTERMEDIATE, "C.cs": OWN_CHILD.replace(": MenuBase", ": IntermediateMenu")},
             "DrinkMilk"),
            ("a Harmony patch that adds a line to the whole menu", {"A.cs": PATCH}, "AddLine"),
            ("a work giver whose squares nobody marked", {"A.cs": ANY_CELL}, "WorkGiver_Mop"),
            ("a reason with no words", {"A.cs": NO_WHY}, "OverWall")):
        rc, out = judged(files)
        check(rc == 1 and name in out and "M/Source/" in out, "RED: " + what, (rc, out))


def t_an_order_on_a_thing_or_with_a_reason_is_green():
    for what, text in (("an order for the clicked thing", THING_ONLY), ("GetOptions over the clicked things", CLICKED_THINGS),
                       ("an override that offers nothing", EMPTY), ("a written reason", WHY),
                       ("a patch that adds no line", PATCH_NO_LINE), ("work on squares the player marked", MARKED)):
        rc, out = judged({"A.cs": text})
        check(rc == 0, "GREEN: " + what, (rc, out))
    rc, out = judged({"A.cs": WHY})
    check("nobody can walk" in out, "a reason is printed", out)
    rc, out = judged({"SelfTest/A.cs": FIRE, "obj/B.cs": FIRE})
    check(rc == 0, "GREEN: a self-test's own code and obj/", (rc, out))


def t_no_answer_is_not_a_pass():
    rc, out = run("/nonexistent/mod")
    check(rc == 2 and "COULD NOT LOOK" in out, "a folder that is not there reads COULD NOT LOOK", (rc, out))
    root = tempfile.mkdtemp(prefix="ground_click_")
    rc, out = run(root)
    shutil.rmtree(root, ignore_errors=True)
    check(rc == 0 and "0 C# file" in out, "an empty folder says that it read 0 files", (rc, out))


def t_a_debt_is_named_and_leaves_when_it_is_paid():
    root = tempfile.mkdtemp(prefix="ground_click_")
    try:
        write(root, "src/RimMandrake/M/Source/A.cs", FIRE)
        rows = [{"file": "M/Source/A.cs", "class": "FireOrders", "builder": "M", "offered": "Throw a burning rag here"}]
        owed = "src/RimMandrake/Utils/ground_click_owed.json"
        write(root, owed, json.dumps({"owed": rows}))
        rc, out = run("--root", root)
        check(rc == 0 and "OWED" in out and "FireOrders" in out, "the tree: a listed debt is printed, not refused", (rc, out))
        write(root, "src/RimMandrake/N/Source/A.cs", FIRE)
        rc, out = run("--root", root)
        check(rc == 1 and "N/Source/A.cs" in out, "the tree: the same class in another mod is red", (rc, out))
        os.remove(os.path.join(root, "src/RimMandrake/N/Source/A.cs"))
        write(root, "src/RimMandrake/M/Source/A.cs", THING_ONLY)
        rc, out = run("--root", root)
        check(rc == 1 and "REPAIR" in out and owed in out, "the tree: a paid debt still listed is red and names the repair", (rc, out))
        write(root, "src/RimMandrake/M/Source/A.cs", FIRE)
        copy = os.path.join(root, "src", "RimMandrake")
        rc, out = run(copy, "--root", root, "--builder", "Other")
        check(rc == 0 and "OWED" in out, "a run that carries a copy is not asked to mend another builder's file", (rc, out))
        rc, out = run(copy, "--root", root, "--builder", "M")
        check(rc == 1, "the builder that owes it reads red", (rc, out))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("t_"):
            fn()
    print("ground_click_check selftest: %s" % ("ALL OK" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
