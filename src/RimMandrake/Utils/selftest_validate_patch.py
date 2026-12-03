#!/usr/bin/env python3
"""Selftest for validate_patch.py's xpath engine.

`VALIDATE_PATCH_NEEDS_SELFTEST_1` — *"validate_patch.py has no selftest, and the
same bug class has now shipped twice."*

🔴 THE BUG CLASS, AND IT REALLY DID SHIP TWICE.
RimWorld evaluates a patch xpath against the XmlDocument, whose CHILD is `<Defs>`,
so `Defs/ThingDef[...]` and `/Defs/ThingDef[...]` mean the same thing there.
lxml and ElementTree evaluate against the `<Defs>` ROOT ELEMENT, where a leading
`Defs` step means `Defs/Defs/...` and matches NOTHING.

  * 2026-08-21 — found in the **ElementPath** branch. 42 xpaths across this repo's
    own patches had been reporting a false 0.
  * 2026-08-22 — found again in the **lxml** branch, which had never been given
    the same treatment. Every xpath using `text()`, `contains()`, `starts-with()`,
    `not()`, an axis or a union takes that branch, and **25 of the 28 operations
    in `BodySizeIsReal.xml` read as dead** when they were all live.
  * 2026-09-05 (`VALIDATE_PATCH_XPATH_FALSENEG_1`) — a THIRD time, in
    `to_elementtree_xpath()`'s own translation: a predicate naming a NESTED
    path (`[genes/li="X"]`, or even the bare existence form `[genes/li]`) was
    neither substituted nor rejected, so it reached `root.findall()` unchanged
    and raised `SyntaxError: invalid predicate` — silently swallowed by
    `xpath_hits()`'s blanket `except Exception: continue` and reported as 0
    matches. `EggLayersLayEggs.xml`'s `genes/li="Outland_EggLayer"` guard read
    as dead when lxml's full XPath correctly matched all 19 real targets.

⚠️ **A false 0 is the worst possible output of this tool**, because it is
indistinguishable from a genuinely dead xpath — which is the one thing the
validator exists to tell apart. Both fixes were correct and neither was tested,
so the second was free to happen.

WHAT THIS TESTS, AND WHAT IT DELIBERATELY DOES NOT
--------------------------------------------------
It tests `count_matches()` directly, handing it documents built in memory. That
is the seam where the bug lived, and testing there needs no mod folders, no
`ModsConfig.xml` and no 8,700-file load set — so this runs in under a second and
can be run before every commit.

⛔ It does NOT test the load-set discovery, the def-file walker or the report
formatting. Those need a real install; this needs to stay cheap enough to run.

    python3 selftest_validate_patch.py
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Utils -> RimMandrake -> src -> repo root. Three levels, not two: getting this
# wrong made the import fail rather than silently test the wrong file, which is
# the good failure mode, but only because the guard below names the path.
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
_SCRIPTS = os.path.join(REPO, "skills", "rimworld-modding", "scripts")
if not os.path.isfile(os.path.join(_SCRIPTS, "validate_patch.py")):
    sys.exit("validate_patch.py is not at %s — the skill layout moved" % _SCRIPTS)
sys.path.insert(0, _SCRIPTS)

import validate_patch as V                                        # noqa: E402

PASS: list = []
FAIL: list = []


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as ex:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, ex))
    except Exception as ex:                                        # noqa: BLE001
        FAIL.append(name)
        print("ERROR %s\n        %s: %s" % (name, type(ex).__name__, ex))


# --------------------------------------------------------------------------
# One tiny Defs document, shaped like the real thing: a <Defs> root holding two
# XenotypeDefs, one of which carries the gene the collision-prone xpaths look for.
# --------------------------------------------------------------------------
SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<Defs>
  <XenotypeDef>
    <defName>RSW_RimMandrakeWookiee</defName>
    <label>Wookiee</label>
    <genes>
      <li>RSW_BodySizeGene_big</li>
      <li>RSW_lifespan_quad</li>
    </genes>
  </XenotypeDef>
  <XenotypeDef>
    <defName>RSW_RimMandrakeJawa</defName>
    <label>Jawa</label>
    <genes>
      <li>RSW_BodySizeGene_smaller</li>
    </genes>
  </XenotypeDef>
  <ThingDef>
    <defName>Gun_Autopistol</defName>
    <weaponTags><li>SimpleGun</li></weaponTags>
  </ThingDef>
</Defs>
"""


def docs():
    """The (path, root, mod) triples count_matches() consumes."""
    root = V.parse_def_doc_from_string(SAMPLE) if hasattr(V, "parse_def_doc_from_string") \
        else _parse(SAMPLE)
    return [("Xenotypes.xml", root, "Test Mod")]


def _parse(text):
    if getattr(V, "HAVE_LXML", False):
        from lxml import etree as LET
        return LET.fromstring(text.encode("utf-8"))
    import xml.etree.ElementTree as ET
    return ET.fromstring(text)


def n(xp):
    """-> hit count, asserting the expression was not refused as unsupported."""
    total, _where, _elems, _mods, unsupported = V.count_matches(xp, docs())
    assert not unsupported, (
        "count_matches refused %r as unsupported — it must either evaluate an "
        "expression or say so, and a refusal here means the test proves nothing" % xp)
    return total


# --------------------------------------------------------------------------
# 🔴 The regression itself: both spellings of the root step, in BOTH engines.
# --------------------------------------------------------------------------
def t_a_bare_Defs_step_matches_the_same_as_a_rooted_one():
    """`Defs/…` with no leading slash is as common in the wild as `/Defs/…`.

    This is the 2026-08-21 half of the bug: the ElementPath branch used to treat
    the bare form as `Defs/Defs/…`.
    """
    bare = n('Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee"]/genes')
    rooted = n('/Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee"]/genes')
    assert bare == rooted == 1, ("bare=%s rooted=%s; both must be 1" % (bare, rooted))


def t_a_text_predicate_matches_through_the_lxml_branch():
    """🔴 THE 2026-08-22 HALF, and the one that cost 25 of 28 operations.

    `text()` is on UNSUPPORTED_TOKENS, so this expression can only go through
    lxml — the branch that never stripped the leading `Defs` step.
    """
    if not getattr(V, "HAVE_LXML", False):
        return                       # no lxml: the branch under test cannot run
    bare = n('Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee"]/genes'
             '/li[text()="RSW_BodySizeGene_big"]')
    rooted = n('/Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee"]/genes'
               '/li[text()="RSW_BodySizeGene_big"]')
    assert bare == rooted == 1, (
        "a text() xpath must match the same whether or not the root step carries a "
        "leading slash. bare=%s rooted=%s. This is the exact shape that reported "
        "BodySizeIsReal.xml as 25/28 dead." % (bare, rooted))


def t_every_full_xpath_feature_takes_the_lxml_branch_and_still_matches():
    """The other expressions that force the lxml branch must be rebased too.

    ⚠️ Fixing only `text()` would have left `contains()`, `not()`, axes and unions
    reporting the same false 0 — the bug is the BRANCH, not the function.
    """
    if not getattr(V, "HAVE_LXML", False):
        return
    for xp in (
        'Defs/XenotypeDef[contains(defName, "Wookiee")]',
        'Defs/XenotypeDef[starts-with(defName, "RSW_RimMandrakeW")]',
        'Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee" or defName="NoSuchDef"]',
        'Defs/XenotypeDef[not(defName="RSW_RimMandrakeJawa")]',
    ):
        assert n(xp) == 1, "%r matched 0 — the lxml branch is not rebasing" % xp


def t_a_genuinely_dead_xpath_still_reports_zero():
    """🔑 The fix must not turn every miss into a hit.

    A validator that says everything matches is as useless as one that says
    nothing does, and it is the failure a careless rebase would cause.
    """
    assert n('Defs/XenotypeDef[defName="NoSuchXenotypeAnywhere"]/genes') == 0
    if getattr(V, "HAVE_LXML", False):
        assert n('Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee"]/genes'
                 '/li[text()="RimMandrake_BodySizeGene_NOPE"]') == 0


def t_a_double_slash_search_is_not_broken_by_the_rebase():
    """`//X` means "anywhere", and the rebase must leave it meaning that."""
    # Four: two genes on the Wookiee, one on the Jawa, one weaponTag.
    got = n('//li')
    assert got == 4, "//li should find all four <li>; got %s" % got


def t_the_two_engines_agree_on_the_expressions_both_can_evaluate():
    """🔑 The strongest available check, because it needs no expected number.

    An expression without a full-XPath token goes through ElementPath; the same
    expression forced through lxml must agree. They disagreed for a year on the
    leading step and nobody noticed, because nothing ever compared them.
    """
    if not getattr(V, "HAVE_LXML", False):
        return
    from lxml import etree as LET
    root = docs()[0][1]
    for xp in ('Defs/XenotypeDef[defName="RSW_RimMandrakeWookiee"]/genes',
               'Defs/XenotypeDef/genes/li',
               'Defs/ThingDef[defName="Gun_Autopistol"]/weaponTags'):
        et_path = V.to_elementtree_xpath(xp)
        assert et_path is not None, "%r should be ElementPath-translatable" % xp
        et_n = len(root.findall(et_path))
        lx_n = len(LET.XPath(V.rebase_for_root_element(xp))(root))
        assert et_n == lx_n, (
            "the two engines disagree on %r: ElementPath %d, lxml %d" % (xp, et_n, lx_n))


def t_rebase_leaves_a_non_Defs_absolute_path_alone():
    """Only the `Defs` root step is the document/element mismatch.

    ⛔ Stripping any leading step would silently change what an unusual xpath
    selects, which is a worse bug than the one being fixed.
    """
    for xp in ("/Something/Else", "//XenotypeDef", "XenotypeDef/genes"):
        assert V.rebase_for_root_element(xp).endswith(xp.lstrip("/")) or \
            V.rebase_for_root_element(xp) == "." + xp, \
            "rebase mangled %r into %r" % (xp, V.rebase_for_root_element(xp))


def t_a_nested_path_predicate_routes_to_lxml_not_a_false_zero():
    """🔴 THE 2026-09-05 HALF (VALIDATE_PATCH_XPATH_FALSENEG_1).

    `[genes/li="X"]` names a path, not a bare word, before the `=` - ElementPath
    cannot parse that AT ALL (confirmed against real Python ElementTree: it
    raises `SyntaxError: invalid predicate` for both quote styles, and even for
    the bare existence form with no comparison). `to_elementtree_xpath()` must
    refuse to translate it so `count_matches()` falls through to lxml's full
    XPath instead of handing ElementPath something that blows up and gets
    read as a silent 0.
    """
    assert V.to_elementtree_xpath('Defs/XenotypeDef[genes/li="RSW_BodySizeGene_big"]') is None, (
        "a nested-path predicate with a double-quoted comparison must not be "
        "translated to ElementPath")
    assert V.to_elementtree_xpath("Defs/XenotypeDef[genes/li='RSW_BodySizeGene_big']") is None, (
        "single-quoted makes no difference - ElementPath cannot parse a nested "
        "path predicate at all")
    assert V.to_elementtree_xpath('Defs/XenotypeDef[genes/li]') is None, (
        "the bare existence form (no comparison) must also be refused")
    if getattr(V, "HAVE_LXML", False):
        got = n('Defs/XenotypeDef[genes/li="RSW_BodySizeGene_big"]')
        assert got == 1, (
            "the nested-path predicate must reach lxml and match the real "
            "Wookiee xenotype; got %s (0 means the false-zero regressed)" % got)


def t_the_unsupported_token_list_still_routes_text_to_lxml():
    """A guard on the routing itself.

    If `text()` were ever dropped from UNSUPPORTED_TOKENS, ElementPath would be
    handed an expression it cannot evaluate and would answer 0 — the same false
    zero, arriving by a different road.
    """
    assert "text()" in V.UNSUPPORTED_TOKENS
    assert V.to_elementtree_xpath('Defs/X/li[text()="a"]') is None, (
        "an expression using text() must NOT be translated to ElementPath")


def t_an_unusable_live_dump_exits_2_unmeasured_not_0():
    """--live pointed at a folder with no dump (and --defnames at a missing file) printed ERROR and exited 0, so a
    caller chaining on the exit code read it as validated. It must exit 2; a clean run with a usable name list stays 0."""
    import contextlib
    import io
    import subprocess
    import tempfile
    script = os.path.join(_SCRIPTS, "validate_patch.py")
    with tempfile.TemporaryDirectory() as d:
        patch = os.path.join(d, "p.xml")
        with open(patch, "w", encoding="utf-8") as f:
            f.write("<Patch></Patch>")
        empty = os.path.join(d, "emptydump")
        os.makedirs(empty)
        names = os.path.join(d, "names.txt")
        with open(names, "w", encoding="utf-8") as f:
            f.write("Steel\n")
        def rc(*args):
            r = subprocess.run([sys.executable, script, patch, "--quiet"] + list(args),
                               capture_output=True, text=True, timeout=120)
            return r.returncode, r.stdout
        got, out = rc("--live", empty)
        assert got == 2 and "UNMEASURED" in out, "unusable --live dump must exit 2 UNMEASURED; got %s: %s" % (got, out[-300:])
        got, out = rc("--defnames", os.path.join(d, "missing.txt"))
        assert got == 2, "unreadable --defnames must exit 2; got %s: %s" % (got, out[-300:])
        got, out = rc("--defnames", names)
        assert got == 0, "a usable --defnames list on an empty patch stays 0; got %s: %s" % (got, out[-300:])


def t_defs_descendant_xpath_is_not_a_false_zero():
    """VALIDATE_PATCH_DESCENDANT_FIX_FALSE_ZERO: `/Defs//Tag` became the absolute `/Tag`
    (matches nothing) in BOTH the ElementPath and lxml branches."""
    for xp, want in (("/Defs//weaponTags", 1), ("Defs//li", 4)):
        got = n(xp)
        assert got == want, "%r matched %d, want %d (false zero)" % (xp, got, want)

    text_xpath = '/Defs//defName[text()="Gun_Autopistol"]'
    if V.HAVE_LXML:
        assert n(text_xpath) == 1
    else:
        assert V.count_matches(text_xpath, docs())[-1], (
            "text() must be reported as unsupported without lxml")
    p = V.to_elementtree_xpath("/Defs//weaponTags")
    assert p == ".//weaponTags", p
    assert V.rebase_for_root_element("/Defs//weaponTags") == ".//weaponTags"


def t_defs_descendant_xpath_selftest_runs_without_lxml():
    from unittest.mock import patch

    with patch.object(V, "HAVE_LXML", False):
        t_defs_descendant_xpath_is_not_a_false_zero()


CUSTOM_OP_PATCH = """<?xml version="1.0" encoding="utf-8"?>
<Patch>
  <Operation Class="PatchOperationFindMod">
    <mods><li>Vanilla Cooking Expanded</li></mods>
    <match Class="RimMandrake.StarWars.Cuisine.PatchOperation_CuisineSetting">
      <setting>reskinVceSealer</setting>
      <match Class="PatchOperationSequence">
        <operations>
          <li Class="PatchOperationReplace">
            <xpath>Defs/RecipeDef[defName="VCE_CanEggsTYPO"]/label</xpath>
            <value><label>x</label></value>
          </li>
        </operations>
      </match>
      <nomatch Class="PatchOperationReplace">
        <xpath>Defs/RecipeDef[defName="VCE_CanFishTYPO"]/label</xpath>
        <value><label>y</label></value>
      </nomatch>
    </match>
  </Operation>
  <Operation Class="My.CustomOp">
    <operations>
      <li Class="PatchOperationRemove"><xpath>Defs/ThingDef[defName="Nope"]</xpath></li>
    </operations>
  </Operation>
  <Operation Class="My.OpaqueOp"><foo/></Operation>
</Patch>
"""


def t_custom_patchoperation_branches_are_xpath_checked():
    """PATCHCHECK_CUSTOM_OPS_FIX_NEVER_DESCENDED: ops under a custom-Class op's
    match/nomatch/operations were never yielded, so a planted typo passed OK."""
    import xml.etree.ElementTree as ET
    f = V.Findings()
    ev = V.check_structure(ET.fromstring(CUSTOM_OP_PATCH.split("?>", 1)[1]), f)
    xps = [e[2] for e in ev]
    for want in ('Defs/RecipeDef[defName="VCE_CanEggsTYPO"]/label',
                 'Defs/RecipeDef[defName="VCE_CanFishTYPO"]/label',
                 'Defs/ThingDef[defName="Nope"]'):
        assert want in xps, "%r never reached live evaluation: %r" % (want, xps)
    # the custom op under a guard is guarded; one under nothing still warns
    assert any("Operation[2]" in w and "not wrapped" in w for w in f.warnings), f.warnings
    assert not any("Operation[1]" in w and "not wrapped" in w for w in f.warnings), f.warnings
    # a custom op with nothing the validator can read says UNMEASURED, not OK
    assert any("OpaqueOp" in w and "UNMEASURED" in w for w in f.warnings), f.warnings
    # and the typo really counts as a dead xpath against a dump
    assert n('Defs/RecipeDef[defName="VCE_CanEggsTYPO"]/label') == 0


def t_the_real_vce_sealer_patch_is_fully_descended():
    import xml.etree.ElementTree as ET
    real = os.path.join(REPO, "src", "RimStarWars", "Cuisine", "Patches",
                        "RSW_VceRationSealer.xml")
    raw = open(real, encoding="utf-8").read()
    f = V.Findings()
    ev = V.check_structure(ET.fromstring(raw.encode("utf-8")), f)
    want = raw.count("<xpath>")
    assert want >= 10 and len(ev) == want, "evaluated %d of %d xpaths" % (len(ev), want)


def t_defnames_without_defs_still_checks_defname_existence():
    """--defnames / --live without --defs printed 'defName existence IS checked'
    but never ran live.has() on any operation, returning exit 0 on nonexistent defNames."""
    import subprocess
    import tempfile
    import xml.etree.ElementTree as ET
    script = os.path.join(_SCRIPTS, "validate_patch.py")
    with tempfile.TemporaryDirectory() as d:
        names = os.path.join(d, "names.txt")
        with open(names, "w", encoding="utf-8") as fh:
            fh.write("Steel\nWoodLog\n")
        bad, bad_single = (os.path.join(d, name) for name in ("bad.xml", "bad_single.xml"))
        for path, quote in ((bad, '"'), (bad_single, "'")):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(
                    '<Patch><Operation Class="PatchOperationReplace">'
                    f'<xpath>Defs/ThingDef[defName={quote}NoSuchDef_Typo{quote}]/label</xpath>'
                    '<value><label>x</label></value></Operation></Patch>'
                )
        good = os.path.join(d, "good.xml")
        with open(good, "w", encoding="utf-8") as fh:
            fh.write(
                '<Patch><Operation Class="PatchOperationReplace">'
                '<xpath>Defs/ThingDef[defName="Steel"]/label</xpath>'
                '<value><label>x</label></value></Operation></Patch>'
            )
        abstract = os.path.join(d, "abstract.xml")
        with open(abstract, "w", encoding="utf-8") as fh:
            fh.write(
                '<Patch><Operation Class="PatchOperationReplace">'
                '<xpath>Defs/ThingDef[@Name="BaseThing"]/label</xpath>'
                '<value><label>x</label></value></Operation></Patch>'
            )

        optional = os.path.join(d, "optional.xml")
        xp = 'Defs/ThingDef[defName="OptionalFurniture"]/label'
        with open(optional, "w", encoding="utf-8") as fh:
            fh.write(
                '<Patch><Operation Class="PatchOperationConditional">'
                f'<xpath>{xp}</xpath><match Class="PatchOperationReplace"><xpath>{xp}</xpath>'
                '<value><label>x</label></value></match></Operation></Patch>'
            )

        def run_cli(patch_path, *extra):
            r = subprocess.run([sys.executable, script, patch_path] + list(extra),
                               capture_output=True, text=True, timeout=120)
            return r.returncode, r.stdout

        for missing_def_patch in (bad, bad_single):
            rc, out = run_cli(missing_def_patch, "--defnames", names)
            assert rc == 1 and "NoSuchDef_Typo" in out and "does not exist in the LIVE game" in out, (
                "missing defName with --defnames (no --defs) must exit 1 and name the def; got rc=%s:\n%s"
                % (rc, out[-400:]))
        rc, out = run_cli(good, "--defnames", names)
        assert rc == 0, "present defName with --defnames must exit 0; got rc=%s:\n%s" % (rc, out[-400:])
        rc, out = run_cli(abstract, "--defnames", names)
        assert rc == 0, "abstract @Name with --defnames must exit 0; got rc=%s:\n%s" % (rc, out[-400:])
        rc, out = run_cli(optional, "--defnames", names)
        assert rc == 0, "an absent optional def does not run its guarded patch: %s" % out[-700:]
        rc, out = run_cli(bad, "--defnames", os.path.join(d, "missing.txt"))
        assert rc == 2 and "defName existence IS checked" not in out, (
            "unloaded --defnames must exit 2 and not claim defName existence was checked; got rc=%s:\n%s"
            % (rc, out[-400:]))

    # Also check that check_live checks live defName existence even when count_matches marks an xpath unsupported
    live = V.LiveIndex()
    live.names = {"Steel"}
    live.loaded = True
    f = V.Findings()
    patch_root = ET.fromstring(
        '<Patch><Operation Class="PatchOperationReplace">'
        '<xpath>Defs/XenotypeDef[defName="NoSuchDef_Unsupported"]/genes/li[text()="Foo"]</xpath>'
        '<value><li>Bar</li></value></Operation></Patch>'
    )
    ev = V.check_structure(patch_root, f)
    saved_lxml = V.HAVE_LXML
    try:
        V.HAVE_LXML = False
        V.check_live(ev, docs(), f, live=live)
    finally:
        V.HAVE_LXML = saved_lxml
    assert any("NoSuchDef_Unsupported" in e and "does not exist in the LIVE game" in e for e in f.errors), (
        "check_live must still flag a nonexistent defName even when xpath matching is unsupported: %r" % (f.errors,))


if __name__ == "__main__":
    for k, v in sorted(globals().items()):
        if k.startswith("t_"):
            case(k[2:], v)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
