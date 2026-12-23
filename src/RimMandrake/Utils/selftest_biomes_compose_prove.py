#!/usr/bin/env python3
"""biomes_compose_prove.source_generates on a synthetic part. Offline; the bridge client is imported, never called.

The worldgen gate that the proof expects is the value that the game would load: a BiomeDef's own generatesNaturally,
else the nearest ParentName's (an abstract base in another file of the part), else the game's default, true.
Found 2026-12-23 on the first load of the joined biomes: six seabed floors whose base ships false read MISMATCH.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import biomes_compose as BC  # noqa: E402
import biomes_compose_prove as P  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" " + str(detail) if not cond else ""))
    if not cond:
        FAILS.append(name)


BASE = """<Defs>
  <BiomeDef Name="Base" Abstract="True"><generatesNaturally>false</generatesNaturally></BiomeDef>
  <BiomeDef Name="Middle" ParentName="Base" Abstract="True"><label>m</label></BiomeDef>
  <BiomeDef Name="MiddleTrue" ParentName="Base" Abstract="True"><generatesNaturally>true</generatesNaturally></BiomeDef>
  <BiomeDef Name="Loop" ParentName="Loop" Abstract="True"><label>l</label></BiomeDef>
  <BiomeDef Name="LoopA" ParentName="LoopB" Abstract="True"><label>a</label></BiomeDef>
  <BiomeDef Name="LoopB" ParentName="LoopA" Abstract="True"><label>b</label></BiomeDef>
</Defs>"""
KIDS = """<Defs>
  <BiomeDef ParentName="Base"><defName>FromBase</defName></BiomeDef>
  <BiomeDef ParentName="Middle"><defName>FromGrandparent</defName></BiomeDef>
  <BiomeDef ParentName="MiddleTrue"><defName>FromMiddleTrue</defName></BiomeDef>
  <BiomeDef ParentName="Base"><defName>OwnTrue</defName><generatesNaturally>true</generatesNaturally></BiomeDef>
  <BiomeDef><defName>OwnFalse</defName><generatesNaturally>false</generatesNaturally></BiomeDef>
  <BiomeDef><defName>Plain</defName></BiomeDef>
  <BiomeDef ParentName="SomeCoreBase"><defName>ForeignParent</defName></BiomeDef>
  <BiomeDef ParentName="Loop"><defName>LoopedParent</defName></BiomeDef>
  <BiomeDef ParentName="LoopA"><defName>TwoStepLoop</defName></BiomeDef>
</Defs>"""

with tempfile.TemporaryDirectory(prefix="st_biomes_prove_") as tmp:
    for rel, text in (("Defs/B/kids.xml", KIDS), ("Defs/Z/base.xml", BASE)):
        p = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    BC.entry_dir = lambda src, e: tmp
    for dn, want in (("FromBase", False), ("FromGrandparent", False), ("FromMiddleTrue", True), ("OwnTrue", True),
                     ("OwnFalse", False), ("Plain", True), ("ForeignParent", True), ("LoopedParent", True),
                     ("TwoStepLoop", True)):
        got = P.source_generates({"key": "x"}, dn)
        check("gate_%s" % dn, got is want, "got %s, want %s" % (got, want))

print("ALL PASS" if not FAILS else "FAILED: %s" % FAILS)
sys.exit(1 if FAILS else 0)
