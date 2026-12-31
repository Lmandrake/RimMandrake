#!/usr/bin/env python3
"""The numbers of a biome's sound, and the data of each biome that has it.

    python3 src/RimMandrake/CreatureBehaviors/selftest_biome_sound.py

Two halves. The rule: Source/Sound/RM_BiomeSoundKernel.cs is compiled whole and run with no game (Source/SelfTestBiomeSound).
The data: each BiomeDef that carries RM_BiomeSoundExtension names sounds that exist, and has no wind loop of the base game
left beside its own. Page: design/specs/2026-12-31-sources-and-acoustics/boundary.md.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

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


def data_half():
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
    if have and not bad:
        print("PASS data: %d biomes with their own sound" % have)
    return bool(have) and not bad


def rule_half():
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        print("UNMEASURED: no dotnet on this machine, so the rule itself was not run")
        return None
    if not os.path.isfile(KERNEL):
        print("FAIL rule: %s does not exist" % KERNEL)
        return False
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
            print("FAIL rule: it does not compile\n" + b.stdout + b.stderr)
            return False
        r = subprocess.run([dotnet, os.path.join(out, NAME + ".dll")], capture_output=True, text=True, env=env)
        print(r.stdout + r.stderr, end="")
        return r.returncode == 0 and " passed" in r.stdout


if __name__ == "__main__":
    results = [data_half(), rule_half()]
    sys.exit(1 if False in results else 2 if None in results else 0)
