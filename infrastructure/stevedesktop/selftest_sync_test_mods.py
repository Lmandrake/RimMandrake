#!/usr/bin/env python3
"""selftest_sync_test_mods.py - sync_test_mods.py never reads an unmeasured target or an absent source as 'same'.

Offline: no ssh (SSH is swapped for a local python stub), no Workshop, temp dirs only. DIRTY_CODE_REVIEW_STANDING_LOOP_1
wave 10 found: remote_tally read a failed ssh as an empty folder (0, 0); a missing local JawaBench tallied (0, 0) against an
absent target and printed 'same' with exit 0; wanted() grepped every <li> in the modlist, commented-out ones included.
STEVE_COMPANION_FIX_DLL_STALE_NO_PRIORITIES: the companion is this clone's FRESH build (embedded source hash ==
the sources at HEAD), staged in the worker inbox and compared by sha256, never by file count + byte total.
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sync_test_mods as S  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else " | %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def stub(code):
    return [sys.executable, "-c", code]


tmp = tempfile.mkdtemp(prefix="st_sync_test_mods_")
try:
    # wanted(): activeMods only, parsed, lowercased, deduplicated, ours and Ludeon dropped
    cfg = os.path.join(tmp, "ModsConfig.xml")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("<ModsConfigData><version>1.6</version><activeMods>"
                "<li>brrainz.harmony</li><li>ludeon.rimworld</li><li>mandrake.rm.x</li>"
                "<!-- <li>old.commented</li> --><li>Some.Mod</li><li>some.mod</li></activeMods>"
                "<knownExpansions><li>ludeon.rimworld.biotech</li><li>stray.known</li></knownExpansions></ModsConfigData>")
    w = S.wanted(cfg)
    check("wanted: activeMods third-party ids, lowercased, once", w == ["brrainz.harmony", "some.mod"], w)
    check("sanity: the real MINIMAL list yields ids", len(S.wanted()) > 0, S.wanted())
    import modset_builder as MB
    check("sync_ids: the mod that every tier loads is sent too (a tier without it is another list: 2026-11-24)",
          MB.CHERRY in S.sync_ids() and len(S.sync_ids()) == len(set(S.sync_ids())), S.sync_ids())

    # remote_tally(): a failed or garbled ssh is None, not (0, 0)
    S.SSH = stub("print('3 40')")
    check("sanity: a readable target tallies", S.remote_tally("/x") == (3, 40), S.remote_tally("/x"))
    S.SSH = stub("print('0 0')")
    check("an absent target folder is (0, 0)", S.remote_tally("/x") == (0, 0), S.remote_tally("/x"))
    S.SSH = stub("import sys; sys.exit(255)")
    check("ssh exit 255 is None (unread is not empty)", S.remote_tally("/x") is None, S.remote_tally("/x"))
    S.SSH = stub("print('Warning: something')")
    check("non-tally output is None", S.remote_tally("/x") is None, S.remote_tally("/x"))

    # remote_sha(): a sha, "" for absent, None for an unreadable or garbled target
    S.SSH = stub("print('%s')" % ("ab" * 32))
    check("sanity: a readable target file hashes", S.remote_sha("/x") == "ab" * 32, S.remote_sha("/x"))
    S.SSH = stub("print('absent')")
    check("an absent target file is ''", S.remote_sha("/x") == "", S.remote_sha("/x"))
    for code in ("import sys; sys.exit(255)", "print('Warning: something')"):
        S.SSH = stub(code)
        check("ssh failure / garble is None: %s" % code, S.remote_sha("/x") is None, S.remote_sha("/x"))

    # main(): the companion is this clone's FRESH build, compared by sha256; an absent or stale build, or an
    # unreadable target, exits 1 and pushes nothing
    mod = os.path.join(tmp, "ws", "123")
    os.makedirs(mod)
    with open(os.path.join(mod, "a.txt"), "w") as f:
        f.write("abc")
    S.ARTIFACT = os.path.join(tmp, "artifact")                 # no build here yet
    S.wanted = lambda path=None: ["some.mod"]
    S.sync_ids = S.wanted
    S.locate = lambda ids: {"some.mod": mod}
    pushed = []
    S.push = lambda *a: pushed.append(a)
    S.push_file = lambda *a: pushed.append(a)

    def run(remote, rsha, argv):
        S.remote_tally, S.remote_sha = remote, rsha
        sys.argv = ["sync_test_mods.py"] + argv
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = S.main()
        return rc, out.getvalue()

    mods_same = lambda p: (1, 3)
    rc, out = run(mods_same, lambda p: "", ["--apply"])
    check("a missing companion build is MISSING, exit 1, nothing pushed",
          rc == 1 and "MISSING JawaBench companion" in out and not any(S.CI.DLL_NAME in str(x) for x in pushed),
          (rc, out, pushed))
    dll = os.path.join(S.ARTIFACT, S.CI.DLL_NAME)
    S.CI.write_fixture(dll, "f" * 64)
    rc, out = run(mods_same, lambda p: "", ["--apply"])
    check("a STALE companion build (other sources) is refused, exit 1, nothing pushed",
          rc == 1 and "STALE JawaBench companion" in out and pushed == [], (rc, out, pushed))
    S.CI.write_fixture(dll, None)
    rc, out = run(mods_same, lambda p: "", ["--apply"])
    check("an UNSTAMPED (pre-stamp) build is refused, exit 1", rc == 1 and "UNSTAMPED JawaBench" in out, (rc, out))
    S.CI.write_fixture(dll, S.CI.srchash_at(S.REPO, "HEAD"))
    import hashlib
    sha = hashlib.sha256(open(dll, "rb").read()).hexdigest()
    rc, out = run(mods_same, lambda p: sha, [])
    check("sanity: a FRESH build already in the inbox, mods equal -> exit 0", rc == 0 and out.count("same") == 2
          and S.INBOX in out, (rc, out))
    same_size = "0" * 64                                       # the old trap: same size, different bytes
    rc, out = run(mods_same, lambda p: same_size if p.endswith(S.CI.DLL_NAME) else sha, [])
    check("a different companion in the inbox is 'copy' whatever its size", rc == 0 and "copy JawaBench" in out, (rc, out))
    state = {"n": 0}

    def after_push(p):
        state["n"] += 1
        return same_size if state["n"] == 1 else sha
    rc, out = run(mods_same, after_push, ["--apply"])
    check("--apply streams the FRESH build into the worker inbox and re-reads its sha",
          rc == 0 and pushed == [(dll, S.INBOX)] and " ok " in out, (rc, out, pushed))
    pushed.clear()
    rc, out = run(lambda p: None, lambda p: None, ["--apply"])
    check("an unreadable target is UNMEASURED, exit 1, nothing pushed",
          rc == 1 and out.count("UNMEASURED") == 2 and pushed == [], (rc, out, pushed))

    # site_saves (RIMMANDRAKE_ROUTE_PYRE_TESTQ_OFF_STEVE_NO_SITE_THERE): every registered save SteveDesktop lacks or holds
    # in another version is pushed and read back by sha256; one missing here or unread there exits 1
    import json
    sv = os.path.join(tmp, "saves")
    os.makedirs(sv)
    for n, body in (("A_site", b"aaaa"), ("B_site", b"bbbb")):
        with open(os.path.join(sv, n + ".rws"), "wb") as f:
            f.write(body)
    reg = os.path.join(tmp, "reg.json")
    with open(reg, "w") as f:
        json.dump({"a": {"save": "A_site"}, "b": {"save": "B_site"}, "c": {"save": "C_gone"}, "d": {"save": None}}, f)
    sha_a, sha_b = (hashlib.sha256(b).hexdigest() for b in (b"aaaa", b"bbbb"))
    there = {"A_site": sha_a, "B_site": ""}                    # A already there, B absent

    def rsha(p):
        return there.get(os.path.basename(p)[:-4])

    def pf(src, d):
        pushed.append((src, d))
        there[os.path.basename(src)[:-4]] = hashlib.sha256(open(src, "rb").read()).hexdigest()
    S.SAVES_WSL = "/steve/Saves"
    S.remote_sha, S.push_file = rsha, pf
    pushed.clear()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.site_saves(True, registry=reg, saves=sv)
    out = out.getvalue()
    check("site saves: the absent one is pushed and read back, the same one is not, the one missing here is named",
          rc == 1 and pushed == [(os.path.join(sv, "B_site.rws"), S.SAVES_WSL)] and "same site a" in out
          and "MISSING site c" in out and " ok " in out, (rc, out, pushed))
    with open(reg, "w") as f:
        json.dump({"a": {"save": "A_site"}, "b": {"save": "B_site"}}, f)
    pushed.clear()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.site_saves(True, registry=reg, saves=sv)
    check("site saves: all there -> exit 0, nothing pushed", rc == 0 and pushed == [], (rc, out.getvalue()))
    there["A_site"] = "0" * 64                                  # another version of A there
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.site_saves(False, registry=reg, saves=sv)
    check("site saves: another version there is 'copy'; the plan pushes nothing", rc == 0 and pushed == []
          and "copy site a" in out.getvalue(), (rc, out.getvalue()))
    S.SAVES_WSL = None
    S.SSH = stub("import sys; sys.exit(255)")                 # SteveDesktop's own env unread: could not look
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.site_saves(True, registry=reg, saves=sv)
    check("site saves: SteveDesktop's Saves folder unread is UNMEASURED, exit 1", rc == 1 and pushed == []
          and "UNMEASURED site saves" in out.getvalue(), (rc, out.getvalue()))
    S.SSH = stub("print('/mnt/c/Users/x/AppData/G')")
    check("site saves: the Saves folder is read from SteveDesktop's RM_GAME_USERDATA",
          S.remote_saves() == "/mnt/c/Users/x/AppData/G/Saves", S.remote_saves())
    S.SAVES_WSL = "/steve/Saves"
    S.remote_sha = lambda p: None
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.site_saves(True, registry=reg, saves=sv)
    check("site saves: an unread target is UNMEASURED, exit 1, nothing pushed", rc == 1 and pushed == []
          and out.getvalue().count("UNMEASURED") == 2, (rc, out.getvalue()))

    # def_settings(): ArchBig's def-shaping mod settings (Cherry Picker's removal list) reach the Config folder beside
    # each Steve game's Saves, compared by sha256 (RIMMANDRAKE_CHECK_STEVEDESKTOP_CHERRY_PICKER_SETTINGS_ARCHSMALL_HAD_NONE:
    # Steve1 and Steve2 held no Mod_3521312241_Mod_CherryPicker.xml, so they removed none of the campaign's defs)
    import game_instance as GI
    cp = GI.DEF_SHAPING_SETTINGS[0]
    src_cfg = os.path.join(tmp, "archbig_config")
    os.makedirs(src_cfg)
    with open(os.path.join(src_cfg, cp), "w") as f:
        f.write("<SettingsBlock>cuts</SettingsBlock>")
    want = S._sha256(os.path.join(src_cfg, cp))
    S.DEF_CONFIG_SRC = src_cfg
    check("on_target: SteveDesktop runs its target commands under bash (its sshd refuses itself), Archmagi over ssh",
          S.on_target() == (__import__("socket").gethostname().lower() == "stevedesktop"), S.on_target())
    S.SAVES_WSL = "/steve1/Saves"
    there = {}
    S.remote_sha = lambda p: there.get(p, "")
    pushed = []
    S.push_bytes = lambda data, d, n: (pushed.append((n, d)), there.__setitem__(d + "/" + n, want))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.def_settings(False, extra=["/steve2/Saves"])
    check("def settings: absent on both games -> plan exit 1, nothing pushed", rc == 1 and pushed == []
          and out.getvalue().count("copy") == 2, (rc, out.getvalue()))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.def_settings(True, extra=["/steve2/Saves"])
    check("def settings: --apply puts ArchBig's file in Steve1's and Steve2's Config -> exit 0",
          rc == 0 and sorted(d for _, d in pushed) == ["/steve1/Config", "/steve2/Config"], (rc, pushed, out.getvalue()))
    pushed.clear()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.def_settings(False, extra=["/steve2/Saves"])
    check("def settings: both hold ArchBig's file -> exit 0, nothing pushed", rc == 0 and pushed == [], (rc, out.getvalue()))
    there["/steve2/Config/" + cp] = "0" * 64                    # Steve2 holds another removal list
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.def_settings(False, extra=["/steve2/Saves"])
    check("def settings: another version on Steve2 is 'copy', plan exit 1", rc == 1 and "copy" in out.getvalue(),
          (rc, out.getvalue()))
    S.remote_sha = lambda p: None
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.def_settings(True, extra=["/steve2/Saves"])
    check("def settings: an unread target is UNMEASURED, exit 2, nothing pushed", rc == 2 and pushed == []
          and "UNMEASURED" in out.getvalue(), (rc, out.getvalue()))
    S.remote_sha = lambda p: there.get(p, "")
    S.DEF_CONFIG_SRC = os.path.join(tmp, "no_such_config")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = S.def_settings(True, extra=["/steve2/Saves"])
    check("def settings: ArchBig's file unread here is UNMEASURED, exit 2, never 'same'", rc == 2 and pushed == []
          and "UNMEASURED" in out.getvalue() and "same" not in out.getvalue(), (rc, out.getvalue()))
    S.DEF_CONFIG_SRC = src_cfg
    d1 = S.def_source_digest()
    with open(os.path.join(src_cfg, cp), "a") as f:
        f.write("more")
    check("def_source_digest moves when ArchBig's file changes (the tick copies again)", d1 and S.def_source_digest() != d1,
          (d1, S.def_source_digest()))
    S.DEF_CONFIG_SRC = os.path.join(tmp, "no_such_config")
    check("def_source_digest of an unread source is None, not a digest", S.def_source_digest() is None,
          S.def_source_digest())

    # Running on SteveDesktop (on_target() == True, DEF_CONFIG_SRC unset): even when Steve1's local Config already holds
    # an older copy of Cherry Picker settings, def_source() must fetch ArchBig's copy over ssh, never compare Steve1 to
    # its own stale file.
    local_steve1_cfg = os.path.join(tmp, "steve1_local_cfg")
    os.makedirs(local_steve1_cfg)
    stale_bytes = b"<SettingsBlock>stale_steve1</SettingsBlock>"
    fresh_bytes = b"<SettingsBlock>fresh_archbig</SettingsBlock>"
    with open(os.path.join(local_steve1_cfg, cp), "wb") as f:
        f.write(stale_bytes)
    stale_sha = hashlib.sha256(stale_bytes).hexdigest()
    fresh_sha = hashlib.sha256(fresh_bytes).hexdigest()
    real_on_target, real_fetch, real_a_cfg = S.on_target, S._fetch_archbig, GI.a_config_dir
    fetched = []
    try:
        S.DEF_CONFIG_SRC = None
        S.on_target = lambda: True
        GI.a_config_dir = lambda: local_steve1_cfg
        S._fetch_archbig = lambda w: (fetched.append(w), fresh_bytes)[1]
        src_rows = S.def_source()
        check("on_target: def_source fetches ArchBig over ssh even when Steve1 already holds a local copy",
              len(fetched) == 1 and src_rows == [(cp, fresh_bytes, "%s:%s" % (S.ARCHMAGI, fetched[0]))],
              (fetched, src_rows))
        there = {"/steve1/Config/" + cp: stale_sha, "/steve2/Config/" + cp: stale_sha}
        S.remote_sha = lambda p: there.get(p, "")
        pushed_data = []
        S.push_bytes = lambda data, d, n: (pushed_data.append((n, d, data)),
                                           there.__setitem__(d + "/" + n, hashlib.sha256(data).hexdigest()))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc_plan = S.def_settings(False, extra=["/steve2/Saves"])
        check("on_target: stale Steve1/Steve2 vs updated ArchBig exits 1 (differs), never 0 (same)",
              rc_plan == 1 and pushed_data == [], (rc_plan, out.getvalue()))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc_apply = S.def_settings(True, extra=["/steve2/Saves"])
        check("on_target: --apply pushes ArchBig's fresh bytes to both Steve1 and Steve2 -> exit 0",
              rc_apply == 0 and sorted((n, d) for n, d, _ in pushed_data) == [(cp, "/steve1/Config"), (cp, "/steve2/Config")]
              and all(data == fresh_bytes for _, _, data in pushed_data)
              and there["/steve1/Config/" + cp] == fresh_sha and there["/steve2/Config/" + cp] == fresh_sha,
              (rc_apply, pushed_data, there))
    finally:
        S.on_target, S._fetch_archbig, GI.a_config_dir = real_on_target, real_fetch, real_a_cfg
        S.DEF_CONFIG_SRC = src_cfg

    # site-saves-ship-when-the-registry-changes / steve-games-load-archbigs-def-set: the tick tries a failed --sites
    # copy again only on a nonzero exit, so --sites exits with the worse of the site-save copy and the def-settings copy
    real_site, real_def = S.site_saves, S.def_settings
    try:
        for site_rc, def_rc in ((0, 1), (1, 0), (0, 2), (0, 0)):
            S.site_saves = lambda apply, extra=(), _rc=site_rc: _rc
            S.def_settings = lambda apply, extra=(), _rc=def_rc: _rc
            sys.argv = ["sync_test_mods.py", "--sites", "--apply", "--also-saves", "/steve2/Saves"]
            with contextlib.redirect_stdout(io.StringIO()):
                rc = S.main()
            check("--sites exits %d when the site saves give %d and the def settings %d" % (
                max(site_rc, def_rc), site_rc, def_rc), rc == max(site_rc, def_rc), rc)
    finally:
        S.site_saves, S.def_settings = real_site, real_def
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("ALL PASS" if not FAILS else "FAILED: %s" % FAILS)
sys.exit(1 if FAILS else 0)
