#!/usr/bin/env python3
"""selftest_art_release_by_card.py — `art.py release` frees the owner's keep on a picture that left the game, on his
card or his words, and keeps the bytes (RIMMANDRAKE_INSTALL_CANON_REDRAWS_WOMP_RAT_RUNYIP_YSALAMIR_HIS_PICKS).

His card of 2026-11-28 replaced six kept pictures ("your two kept icons leave the game"). `art install --by-card`
put the new pictures in, but no verb released the keep on the old ones: `release_keeps` needs a sheet click,
`correct-keep` refuses a keep of his, and `purge --release-keep` deletes the bytes. Promise
release-frees-keep-of-a-retired-picture (design/specs/art-release-by-authority/boundary.md), on a disposable fixture.
"""
from __future__ import annotations

import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_art_release_by_card_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import contextlib
import io
import os
import sys
import tempfile
from io import BytesIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAILS = []
CARD = "Which womp rat front and back views should the game use? → New front and back (Recommended)"
AT = "2099-01-01T00:00:00Z"      # after every keep the fixture makes (its keeps are stamped now)


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def png(color):
    from PIL import Image
    b = BytesIO()
    Image.new("RGBA", (8, 8), color).save(b, "PNG")
    return b.getvalue()


def refused(fn, *a, **kw):
    import artledger as L
    try:
        fn(*a, **kw)
    except L.Refused as e:
        return str(e)
    except (TypeError, AttributeError) as e:   # the verb missing before the fix counts as a failure, not a crash
        return f"{type(e).__name__}: {e}"
    return None


def fixture():
    tmp = Path(tempfile.mkdtemp(prefix="art-release-card-"))
    os.environ["ARTSTORE"] = str(tmp / "store")
    os.environ["ART_LEDGER_DIR"] = str(tmp / "ledger")
    os.environ["ART_SRC_ROOT"] = str(tmp / "src")
    os.environ["ART_SEAT"] = "BUILD"
    (tmp / "ledger" / "events").mkdir(parents=True)
    (tmp / "src" / "RimStarWars" / "SWBestiary" / "Textures").mkdir(parents=True)
    return tmp


def run(argv):
    import art
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = art.main(argv)
    except SystemExit as e:
        rc = e.code
    return rc, out.getvalue() + err.getvalue()


def kept_live(L, color, name, ts="2026-11-01T18:19:00-0800"):
    """A picture he kept, installed at swanimals/<name>/<name>_south.png."""
    sha = L.store_put_bytes(png(color))
    L.install("SWBestiary", f"swanimals/{name}/{name}_south.png", sha, owner_said="keep this one")
    k = next(r for r in L.Index().protected(sha))
    if ts:
        L.append({**k, "id": f"keep-{name}-dated", "ts": ts})
    return sha


def releases(L, sha):
    return [e for e in L.read_events() if e.get("type") == "ruling" and e.get("verdict") == "release"
            and (e.get("target") or {}).get("sha") == sha]


def t_release_frees_keep_of_a_retired_picture():
    import artledger as L
    colors = iter([(i * 20, 30, 30, 255) for i in range(1, 12)])

    # live picture: refused (it has not left the game)
    s1 = kept_live(L, next(colors), "Rat")
    m = refused(lambda *a, **k: L.release(*a, **k), s1, by_card=CARD, decided_at=AT)
    check(m is not None and "live" in m, f"a kept picture still in the game is refused ({m})")
    check(L.Index().protected(s1), "…and keeps its keep")

    # replace it by card, then release the old one by card
    new = L.store_put_bytes(png(next(colors)))
    L.install("SWBestiary", "swanimals/Rat/Rat_south.png", new, by_card=CARD)
    check(L.Index().protected(s1), "an install by card leaves the displaced picture's keep active (the gap)")

    check(refused(lambda *a, **k: L.release(*a, **k), s1, decided_at=AT) is not None, "no owner authority: refused")
    check(refused(lambda *a, **k: L.release(*a, **k), s1, why="mine", decided_at=AT) is not None, "--why alone grants nothing: refused")
    for rul in ("RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS", "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM"):
        m = refused(lambda *a, **k: L.release(*a, **k), s1, per_ruling=rul, why="x", decided_at=AT)
        check(m is not None and "stays his" in m, f"a Conductor ruling alone does not release his keep ({rul[:20]})")
    check(refused(lambda *a, **k: L.release(*a, **k), s1, by_card=CARD) is not None, "no decision time: refused")
    check(refused(lambda *a, **k: L.release(*a, **k), s1, by_card=CARD, decided_at="tonight") is not None, "an unreadable decision time: refused")
    check(refused(lambda *a, **k: L.release(*a, **k), s1, by_card=CARD, decided_at="2026-10-01T00:00:00Z") is not None,
          "a keep newer than his decision is refused (the newest mark wins)")
    check(L.Index().protected(s1) and not releases(L, s1), "…every refusal wrote nothing")

    r = L.release(s1, by_card=CARD, decided_at=AT, why="brief step 4", dry_run=True)
    check(r.get("status") == "planned" and L.Index().protected(s1), "--dry-run plans and writes nothing")

    r = L.release(s1, by_card=CARD, decided_at=AT, why="brief step 4")
    idx = L.Index()
    rel = releases(L, s1)
    check(r.get("status") == "released" and not idx.protected(s1), f"release by card frees every keep ({r})")
    check(rel and all(e.get("by_card") == CARD and "said" not in e and e.get("by") == "owner"
                      and e.get("why") == "brief step 4" for e in rel),
          "each release carries by_card and why, no `said`, by the owner")
    check(L.store_has(s1) and not idx.is_purged(s1), "the bytes stay in the store; nothing is purged")
    check(s1 in L.archived_shas(idx), "the picture is recorded in the art archive (a bare purge refuses it)")
    check(idx.protected(new), "the new picture keeps its card keep")
    n = len(L.read_events())
    r2 = L.release(s1, by_card=CARD, decided_at=AT, why="brief step 4")
    check(r2.get("status") == "not-kept" and len(L.read_events()) == n, "a second call writes nothing")

    # words route
    s2 = kept_live(L, next(colors), "Lizard", ts=None)
    L.install("SWBestiary", "swanimals/Lizard/Lizard_south.png", L.store_put_bytes(png(next(colors))), by_card=CARD)
    r = L.release(s2, owner_said="let them go", decided_at="2099-01-01T00:00:00Z")
    rel = releases(L, s2)
    check(r.get("status") == "released" and rel and rel[0].get("said") == "let them go" and "by_card" not in rel[0],
          "--owner-said records `said` on the release")


def t_art_cli_release_refuses_and_frees():
    import artledger as L
    s = kept_live(L, (5, 200, 5, 255), "Cli")
    L.install("SWBestiary", "swanimals/Cli/Cli_south.png", L.store_put_bytes(png((5, 5, 200, 255))), by_card=CARD)
    rc, out = run(["release", s[:12], "--at", AT])
    check(rc == 2 and "REFUSED" in out, f"art.py release with no authority prints REFUSED, exit 2 (rc={rc})")
    rc, out = run(["release", s[:12], "--by-card", CARD, "--at", AT, "--why", "cli"])
    check(rc == 0 and not L.Index().protected(s), f"art.py release --by-card frees the keep (rc={rc}: {out[:160]})")


def main():
    sys.path.insert(0, str(HERE))
    fixture()
    t_release_frees_keep_of_a_retired_picture()
    t_art_cli_release_refuses_and_frees()
    print(f"\n{'FAIL' if FAILS else 'OK'}: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
