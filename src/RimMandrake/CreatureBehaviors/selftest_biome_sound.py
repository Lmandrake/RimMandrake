#!/usr/bin/env python3
"""The numbers of a biome's sound, and the data of each biome that has it.

    python3 src/RimMandrake/CreatureBehaviors/selftest_biome_sound.py

Two halves. The rule: Source/Sound/RM_BiomeSoundKernel.cs is compiled whole and run with no game (Source/SelfTestBiomeSound).
The data: each BiomeDef that carries RM_BiomeSoundExtension names sounds that exist, and has no wind loop of the base game
left beside its own. What needs a map is proven live: prove_biome_sound_live.py. Exit 0 all pass; 1 a fault; 2 no dotnet here. Page: design/specs/2026-12-31-sources-and-acoustics/boundary.md.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
NAME = "RimMandrakeCreatureBehaviors.BiomeSound.SelfTest"
PROJECT = os.path.join(HERE, "Source", "SelfTestBiomeSound")
KERNEL = os.path.join(HERE, "Source", "Sound", "RM_BiomeSoundKernel.cs")
EXT = "RimMandrake.CreatureBehaviors.RM_BiomeSoundExtension"
VOICE = "RimMandrake.CreatureBehaviors.RM_VoiceExtension"
SOUND_TAGS = ("sound", "call", "alarm", "answer")
WIND_LOOPS = {"Ambient_Wind_Clear", "Ambient_Wind_Fog", "Ambient_Wind_Storm"}


def faults(roots):
    """-> one line for each fault in the sound data of these def files (parsed roots)"""
    sounds = {d.findtext("defName"): d for r in roots for d in r.iter("SoundDef")}
    out = []
    for r in roots:
        for d in list(r.iter("BiomeDef")) + list(r.iter("ThingDef")):
            who = d.findtext("defName") or d.get("Name") or "?"
            for li in d.findall("modExtensions/li"):
                if li.get("Class") not in (EXT, VOICE):
                    continue
                for e in li.iter():
                    if e.tag in SOUND_TAGS and (e.text or "").strip() and e.text.strip().startswith(("RM_", "RSW_", "RUT_")) \
                            and e.text.strip() not in sounds:
                        out.append("%s names the sound %s, which no def is" % (who, e.text.strip()))
                if li.get("Class") != EXT:
                    continue
                if d.findtext("noAmbientWind") != "true":
                    out.append("%s has its own wind and still lets the base game's high wind play (noAmbientWind)" % who)
                if li.findtext("stillAir") == "true" and any(v.findtext("wind") == "true" for v in li.findall("groundVoices/li")):
                    out.append("%s has still air and a voice of wind" % who)
                muted = {(m.text or "").strip() for m in li.findall("mutedWeatherSounds/li")}
                if not WIND_LOOPS <= muted:
                    out.append("%s leaves a wind loop of the base game beside its own: %s" % (who, ", ".join(sorted(WIND_LOOPS - muted))))
                for v in li.findall("groundVoices/li") + li.findall("unseen/li"):
                    s = sounds.get((v.findtext("sound") or "").strip())
                    if s is None:
                        continue
                    once = v.find("meanSeconds") is not None
                    if (s.findtext("sustain") == "true") == once:
                        out.append("%s: %s is %s, and its voice says the other" % (who, s.findtext("defName"), "one shot" if once else "a loop"))
    return out


def t_the_data_of_a_biome_is_whole():
    ext = "<modExtensions><li Class='%s'>%%s</li></modExtensions>" % EXT
    muted = "<mutedWeatherSounds>%s</mutedWeatherSounds>" % "".join("<li>%s</li>" % w for w in sorted(WIND_LOOPS))
    base = "<Defs><SoundDef><defName>RM_A</defName><sustain>true</sustain></SoundDef><BiomeDef><defName>B</defName>%s" + ext + "</BiomeDef></Defs>"
    good = base % ("<noAmbientWind>true</noAmbientWind>", muted + "<groundVoices><li><sound>RM_A</sound><wind>true</wind></li></groundVoices>")
    assert faults([ET.fromstring(good)]) == [], faults([ET.fromstring(good)])
    for name, bad in {
        "missing sound": good.replace("<sound>RM_A</sound>", "<sound>RM_Gone</sound>"),
        "still air with wind": good.replace("<groundVoices>", "<stillAir>true</stillAir><groundVoices>"),
        "high wind": good.replace("<noAmbientWind>true</noAmbientWind>", ""),
        "wind loop": good.replace("<li>Ambient_Wind_Fog</li>", ""),
        "a loop paced as one shot": good.replace("<wind>true</wind>", "<meanSeconds>9</meanSeconds>"),
    }.items():
        assert len(faults([ET.fromstring(bad)])) == 1, "the data check cannot see: " + name
    roots, have = [], 0
    for path in glob.glob(os.path.join(SRC, "*", "*", "Defs", "**", "*.xml"), recursive=True):
        with open(path, "rb") as f:
            text = f.read()
        if b"SoundDef" in text or b"RM_BiomeSoundExtension" in text or b"RM_VoiceExtension" in text:
            roots.append(ET.fromstring(text))
            have += len(re.findall(rb'<li Class="RimMandrake.CreatureBehaviors.RM_BiomeSoundExtension"', text))
    bad = faults(roots)
    for b in bad:
        print("FAIL data: " + b)
    if not have:
        print("FAIL data: no biome carries RM_BiomeSoundExtension")
    assert have and not bad, "%d fault(s), %d biomes with their own sound" % (len(bad), have)


class NoDotnet(Exception):
    pass


@lru_cache(maxsize=1)
def rule():
    """{case of the rule: passed}, from one build and one run of the kernel"""
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        raise NoDotnet("no dotnet on this machine, so the rule itself was not run")
    if not os.path.isfile(KERNEL):
        raise AssertionError("%s does not exist" % KERNEL)
    # WSL has no ICU package, and its runtime can be newer than the net8.0 of the project
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_ROLL_FORWARD="Major")
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "SelfTestBiomeSound")
        shutil.copytree(PROJECT, work, ignore=shutil.ignore_patterns("bin", "obj"))
        os.mkdir(os.path.join(tmp, "Sound"))
        shutil.copy(KERNEL, os.path.join(tmp, "Sound"))
        out = os.path.join(tmp, "out")
        b = subprocess.run([dotnet, "build", os.path.join(work, NAME + ".csproj"), "-o", out, "--nologo", "-v", "quiet",
                            "-nodeReuse:false", "--disable-build-servers"], capture_output=True, text=True, env=env)
        if b.returncode:
            raise AssertionError("the rule does not compile\n" + b.stdout + b.stderr)
        r = subprocess.run([dotnet, os.path.join(out, NAME + ".dll")], capture_output=True, text=True, env=env)
        said = {}
        for line in r.stdout.splitlines():
            if line.startswith(("PASS ", "FAIL ")):
                said[line[5:].split(": ")[0]] = line.startswith("PASS")
        assert r.returncode in (0, 1) and said, "the rule did not run: " + r.stdout + r.stderr
        return said


def holds(*begin):
    """each case of the rule whose name begins so has passed, and there is one for each beginning"""
    said = rule()
    for b in begin:
        hit = {n: ok for n, ok in said.items() if n.startswith(b)}
        assert hit, "the rule has no case `%s`" % b
        assert all(hit.values()), "FAILED: " + "; ".join(n for n, ok in hit.items() if not ok)


def t_near_is_plain():
    holds("inside the picture the distance is 0", "outside, the distance counts", "near is plain")


def t_far_takes_the_form_of_the_biome():
    holds("ten cells outside", "farther is duller", "farther is softer", "farther rings more", "at the far distance", "beyond it only",
          "loudness falls by", "a voice that carries", "half strength of the acoustics", "the engine's distance rule", "a sound too soft")


def t_a_beast_calls_in_its_hours():
    holds("a beast out of its hours", "nobody left, no call")


def t_the_near_ones_call_more():
    holds("the near ones call more often", "choosing from nobody")


def t_a_crowd_is_bearable():
    holds("many of a kind", "a crowd keeps to", "two calls never start together", "an alarm is heard also", "a hundred alarms", "time that runs back")


def t_liquid_follows_nearness():
    holds("no such ground", "half of the ground", "a liquid grows with nearness", "a big water")


def t_every_case_of_the_rule_passes():
    bad = [n for n, ok in rule().items() if not ok]
    assert not bad, "; ".join(bad)


def main():
    bad = blind = 0
    for test in (t_the_data_of_a_biome_is_whole, t_near_is_plain, t_far_takes_the_form_of_the_biome, t_a_beast_calls_in_its_hours,
                 t_the_near_ones_call_more, t_a_crowd_is_bearable, t_liquid_follows_nearness, t_every_case_of_the_rule_passes):
        try:
            test()
            print("PASS " + test.__name__)
        except NoDotnet as e:
            blind += 1
            print("UNMEASURED %s: %s" % (test.__name__, e))
        except AssertionError as e:
            bad += 1
            print("FAIL %s: %s" % (test.__name__, e))
    return 1 if bad else 2 if blind else 0


if __name__ == "__main__":
    sys.exit(main())
