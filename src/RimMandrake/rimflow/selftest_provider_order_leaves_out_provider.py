#!/usr/bin/env python3
"""Offline promises of RIMMANDRAKE_HAND_ON_CODE_TICKETS_WHEN_PROVIDER_OUT_OVER_A_DAY (standing_rulings.md §Any provider
can do any pipeline job): a provider mark that carries no words of the user is a preference. When its provider has no
room above its line and its reset is more than 24 hours away, the router places the ticket on its own merits and the
ticket's mark is lifted by a line the daily digest shows. A reservation (graphics, audio) and an order that carries the
user's words stay. A launch refused for machine load changes nothing.

The case is the one of 2026-12-13: 12 code tickets marked `provider=codex` at filing waited 5 days for Codex room while
two Claude accounts had over 95% left. No test reads the live ledger, the live meters or the control store."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")

import model  # noqa: E402
import selftest_work_router as T  # noqa: E402
import work_router as R  # noqa: E402

NOW = T.NOW
DAY = 86400
TWELVE = ["TICKET_%02d" % n for n in range(1, 13)]
RESERVATIONS = [dict(job="graphics", provider="codex", evidence="fixture: only Codex draws", date="2026-11-01")]


def snap(offers, codex_left=10, codex_line=20, codex_reset=NOW + 5 * DAY, stale=False, load_open=True):
    """The fixture snapshot of selftest_work_router with Codex at `codex_left` against `codex_line`."""
    s = T.snapshot(stale=stale, offers=offers)
    s["accounts"]["codex"].update(left=None if stale else codex_left, line=codex_line, reset=codex_reset)
    for host in s["machines"].values():
        host["load_open"] = load_open
    s["reservations"] = RESERVATIONS
    return s


def code_ticket(iid, user=False, **more):
    """A code ticket carrying a Codex mark, as the 12 did."""
    return dict(item=iid, provider_order="codex", codex_only=True, provider_user=user, **more)


# ---- the mark says what it is --------------------------------------------------------------------------------------

def _ev(n, **kw):
    return dict(ts="2026-12-13T09:%02d:00Z" % n, tsn=n, seat="BENCH", **kw)


def _world(*extra):
    evs = [_ev(1, event="file", id="T_ONE", title="a ticket", kind="task", target="v1", needs="offline", **{"for": "BENCH"})]
    return model.replay(evs + [_ev(2 + i, id="T_ONE", **e) for i, e in enumerate(extra)])


def t_a_mark_is_an_order_only_when_it_carries_his_words():
    w = _world(dict(event="provider", to="codex", reason="x"))
    assert w.items["T_ONE"].provider == "codex" and w.items["T_ONE"].provider_user is False, "a bare mark is a preference"
    w = _world(dict(event="provider", to="codex", reason="x", perRuling="SOME_RULING"))
    assert w.items["T_ONE"].provider_user is False, "a standing ruling is no word of his on this ticket"
    w = _world(dict(event="provider", to="codex", reason="x", ownerSaid="use Codex for this"))
    assert w.items["T_ONE"].provider_user is True, "his words make an order"
    w = _world(dict(event="provider", to="gemini", reason="x", byCard="card -> Gemini"))
    assert w.items["T_ONE"].provider_user is True, "his card makes an order"
    w = _world(dict(event="provider", to="codex", reason="x", ownerSaid="use Codex"),
               dict(event="provider", to="none", reason="lifted"))
    assert w.items["T_ONE"].provider is None and w.items["T_ONE"].provider_user is False, "lifting clears the order"
    w = _world(dict(event="provider", to="codex", reason="x", ownerSaid="use Codex"),
               dict(event="provider", to="codex", reason="again, no words"))
    assert w.items["T_ONE"].provider_user is False, "a later mark without his words is a preference again"


def t_a_filing_mark_follows_the_same_rule():
    ev = [_ev(1, event="file", id="T_ONE", title="a ticket", kind="task", target="v1", needs="offline", provider="codex",
              **{"for": "BENCH"}),
          _ev(2, event="file", id="T_TWO", title="a ticket", kind="task", target="v1", needs="offline", provider="codex",
              ownerSaid="Codex for this one", **{"for": "BENCH"})]
    w = model.replay(ev)
    assert w.items["T_ONE"].provider_user is False and w.items["T_TWO"].provider_user is True, (
        w.items["T_ONE"].provider_user, w.items["T_TWO"].provider_user)


def t_the_start_check_facts_carry_the_flag():
    import start_check as SC
    w = _world(dict(event="provider", to="codex", reason="x", ownerSaid="use Codex"))
    assert SC.facts(w.items, w.items["T_ONE"], NOW)["provider_user"] is True
    assert SC.facts({}, None, NOW)["provider_user"] is False


# ---- the router leaves a mark whose provider is out ----------------------------------------------------------------

def t_twelve_preference_tickets_move_when_codex_is_out_five_days():
    offers = [code_ticket(i) for i in TWELVE]
    rows = R.plan(snap(offers))
    assert len(rows) == 12, len(rows)
    for r in rows:
        assert r["provider"] in ("Claude", "Gemini"), "%s stayed on %r: %s" % (r["item"], r["provider"], r["why"])
        assert r.get("order_left", {}).get("from") == "codex", r
    # the same tickets with Codex room above its line stay with Codex
    rows = R.plan(snap(offers, codex_left=56, codex_line=0))
    assert all(r["provider"] == "Codex" and not r.get("order_left") for r in rows), rows


def t_a_provider_back_within_a_day_keeps_the_mark():
    rows = R.plan(snap([code_ticket("T_ONE")], codex_reset=NOW + 23 * DAY // 24))
    r, = rows
    assert r["provider"] is None and not r.get("order_left"), r
    assert "Codex" in r["why"], r["why"]


def t_an_unmeasured_meter_is_not_out():
    r, = R.plan(snap([code_ticket("T_ONE")], stale=True))
    assert r["provider"] is None and not r.get("order_left"), "an unread meter moved a ticket: %r" % (r,)


def t_an_order_with_his_words_stays():
    r, = R.plan(snap([code_ticket("T_ONE", user=True)]))
    assert r["provider"] is None and not r.get("order_left"), r
    assert "Codex" in r["why"], r["why"]


def t_a_picture_ticket_stays_with_codex():
    art = code_ticket("T_ART", picture=True, art=True)
    r, = R.plan(snap([art]))
    assert r["provider"] is None and not r.get("order_left"), "an art ticket left Codex: %r" % (r,)
    r, = R.plan(snap([dict(code_ticket("T_HOME"), home="game:art/dune")]))
    assert r["provider"] is None and not r.get("order_left"), r


def t_a_load_refusal_changes_nothing():
    # Codex has room above its line; the machines are over their load line. The mark stays, nobody leaves Codex.
    r, = R.plan(snap([code_ticket("T_ONE")], codex_left=56, codex_line=0, load_open=False))
    assert r["provider"] is None and not r.get("order_left"), r
    # Codex is out over 24h, AND all machines are over their load line: no provider can launch, so no mark is left or lifted.
    r, = R.plan(snap([code_ticket("T_ONE")], codex_left=10, codex_line=20, codex_reset=NOW + 5 * DAY, load_open=False))
    assert r["provider"] is None and not r.get("order_left"), r
    calls = []
    R.lift_left_orders([dict(item="T_ONE", provider=None, order_left={"from": "codex", "left": 10, "line": 20, "hours": 120.0})],
                       lift=lambda *a: (calls.append(a) or (0, "ok")), still_marked=lambda i, p: True)
    assert not calls, calls


def t_gemini_preference_moves_when_agy_is_out_and_audio_stays():
    s = snap([dict(item="T_GEM", provider_order="gemini", provider_user=False),
              dict(item="T_AUD", provider_order="gemini", provider_user=False, audio=True)],
             codex_left=56, codex_line=0)
    s["accounts"]["agy"] = dict(T.meter(5.0, reset=NOW + 5 * DAY), provider="Gemini", line=20.0, stale=False,
                                periods=[], session={})
    s["reservations"] = list(RESERVATIONS) + [dict(job="audio", provider="gemini", evidence="fixture: only Gemini hears",
                                                   date="2026-11-01")]
    rows = {r["item"]: r for r in R.plan(s)}
    assert rows["T_GEM"]["provider"] in ("Claude", "Codex") and rows["T_GEM"].get("order_left", {}).get("from") == "gemini", rows["T_GEM"]
    assert rows["T_AUD"]["provider"] is None and not rows["T_AUD"].get("order_left"), rows["T_AUD"]
    assert "audio" in rows["T_AUD"]["why"], rows["T_AUD"]["why"]
    # With agy above its line, the Gemini preference stays on Gemini.
    s["accounts"]["agy"]["left"] = 50.0
    s["offers"] = [dict(item="T_GEM", provider_order="gemini", provider_user=False)]
    r, = R.plan(s)
    assert r["provider"] == "Gemini" and not r.get("order_left"), r


def t_stated_model_and_climb_keep_their_mark():
    offers = [
        code_ticket("T_MODEL", model="gpt-6.2-sol", keep_model=True),
        code_ticket("T_CLIMB", climb={"at": NOW - 60, "step": "model", "to": "codex/gpt-6.2-sol/high", "why": "check failed"}),
    ]
    rows = {r["item"]: r for r in R.plan(snap(offers))}
    for iid in ("T_MODEL", "T_CLIMB"):
        assert rows[iid]["provider"] is None and not rows[iid].get("order_left"), (iid, rows[iid])


def t_a_bundle_with_one_user_order_keeps_its_order():
    members = [code_ticket("T_A"), code_ticket("T_B", user=True)]
    merged = R.merge_bundle_offer("home:x", members)
    assert merged["provider_user"] is True, merged
    r, = R.plan(snap([merged]))
    assert r["provider"] is None and not r.get("order_left"), r
    merged = R.merge_bundle_offer("home:x", [code_ticket("T_A"), code_ticket("T_B")])
    assert merged["provider_user"] is False
    r, = R.plan(snap([merged]))
    assert r["provider"] in ("Claude", "Gemini") and r["order_left"]["from"] == "codex", r


def t_a_lane_held_ticket_keeps_its_mark():
    r, = R.plan(snap([code_ticket("T_ONE", lane_hold="the Dispatch step starts it")]))
    assert not r.get("order_left"), r


# ---- the lift: one ledger line the digest shows --------------------------------------------------------------------

def t_the_lift_is_one_digest_line_per_ticket():
    calls = []

    def lift(iid, frm, why):
        calls.append((iid, frm, why))
        return 0, "ok"

    rows = R.plan(snap([code_ticket(i) for i in TWELVE[:3]]))
    done = R.lift_left_orders(rows, lift=lift, still_marked=lambda iid, prov: True)
    assert [c[0] for c in calls] == TWELVE[:3] and all(c[1] == "codex" for c in calls), calls
    assert all(c[2].startswith("delegated: technical: provider out:") for c in calls), calls
    assert len(done) == 3, done
    from contracts import blind     # the digest classes the line (a class outside its closed set reads "unclassified")
    assert blind.class_of(calls[0][2]) == "technical", blind.class_of(calls[0][2])
    # a ticket whose mark changed since the plan is not touched
    calls.clear()
    R.lift_left_orders(rows, lift=lift, still_marked=lambda iid, prov: False)
    assert not calls, calls
    # a row with no order_left is not touched
    R.lift_left_orders([dict(item="T", provider="Codex")], lift=lift, still_marked=lambda i, p: True)
    assert not calls, calls


def t_the_lift_command_is_the_ledger_provider_verb_with_a_delegated_why():
    argv = R.lift_argv("T_ONE", "codex", "delegated: technical: provider out: x")
    assert argv[argv.index("provider") + 1] == "T_ONE" and argv[argv.index("--to") + 1] == "none", argv
    assert argv[argv.index("--from") + 1] == "codex" and "--publish" in argv, argv
    assert argv[argv.index("--why") + 1].startswith("delegated:"), argv
    assert "--owner-said" not in argv and "--by-card" not in argv, "a program never speaks with his words"


def t_the_lift_through_the_real_verb_writes_one_delegated_event():
    """The real `rimflow provider ... --to none --from codex --why delegated:` on a temp ledger: the preference is
    lifted, the event carries the delegated why (the digest's mark) and none of his words; a ticket ordered with his
    words is never offered to the lift (the still-marked guard reads the ledger)."""
    import subprocess
    from unittest.mock import patch
    from selftest_start_check import Led
    led = Led()
    led.ok("file", "T_PREF", "--for", "BENCH", "--title", "a code ticket", "--provider", "codex", "--not-now",
           "independent: a selftest filing")
    led.ok("file", "T_HIS", "--for", "BENCH", "--title", "a ticket he ordered", "--not-now", "independent: a selftest filing")
    led.ok("provider", "T_HIS", "--to", "codex", "--reason", "his order", "--owner-said", "run it on Codex")
    w = led.world()
    assert w.items["T_PREF"].provider_user is False and w.items["T_HIS"].provider_user is True
    with patch.object(model, "replay_clone", return_value=w):
        assert R._still_a_preference("T_PREF", "codex") is True
        assert R._still_a_preference("T_HIS", "codex") is False, "his order was offered to the lift"
        assert R._still_a_preference("T_PREF", "gemini") is False, "a mark that changed was offered to the lift"
    why = "delegated: technical: provider out: codex has no room; a selftest"
    r = subprocess.run([a for a in R.lift_argv("T_PREF", "codex", why) if a != "--publish"],
                       cwd=os.path.join(HERE, "..", "..", ".."), env=led.env(), capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, (r.stdout + r.stderr)[-600:]
    evs = [e for e in led.events("T_PREF") if e.get("event") == "provider"]
    assert len(evs) == 1 and evs[0]["to"] == "none" and evs[0]["why"].startswith("delegated:"), evs
    assert not evs[0].get("ownerSaid") and not evs[0].get("byCard"), evs
    assert led.world().items["T_PREF"].provider is None


def t_plan_admit_lifts_left_orders_and_plain_plan_does_not():
    import contextlib
    import io
    import json
    from pathlib import Path
    import tempfile
    from unittest.mock import patch

    s = snap([code_ticket("T_ONE")])
    lifted = [dict(item="T_ONE", rc=0, text="ok", **{"from": "codex"})]
    with tempfile.TemporaryDirectory() as tmp, \
            patch.object(R, "collect", return_value=s), \
            patch.object(R.WS, "state_path", return_value=Path(tmp, "waiting_starts.json")), \
            patch.object(R, "lift_left_orders", return_value=lifted) as lift:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert R.main(["plan"]) == 0
        body = json.loads(out.getvalue())
        assert body["rows"][0].get("order_left", {}).get("from") == "codex", body
        assert "lifted" not in body, body
        lift.assert_not_called()

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert R.main(["plan", "--admit"]) == 0
        body = json.loads(out.getvalue())
        assert body.get("lifted") == lifted, body
        lift.assert_called_once()
        assert lift.call_args[0][0] == body["rows"], lift.call_args


def main():
    tests = (t_a_mark_is_an_order_only_when_it_carries_his_words, t_a_filing_mark_follows_the_same_rule,
             t_the_start_check_facts_carry_the_flag,
             t_twelve_preference_tickets_move_when_codex_is_out_five_days, t_a_provider_back_within_a_day_keeps_the_mark,
             t_an_unmeasured_meter_is_not_out, t_an_order_with_his_words_stays, t_a_picture_ticket_stays_with_codex,
             t_a_load_refusal_changes_nothing, t_gemini_preference_moves_when_agy_is_out_and_audio_stays,
             t_stated_model_and_climb_keep_their_mark, t_a_bundle_with_one_user_order_keeps_its_order,
             t_a_lane_held_ticket_keeps_its_mark, t_the_lift_is_one_digest_line_per_ticket,
             t_the_lift_command_is_the_ledger_provider_verb_with_a_delegated_why,
             t_the_lift_through_the_real_verb_writes_one_delegated_event,
             t_plan_admit_lifts_left_orders_and_plain_plan_does_not)
    for test in tests:
        test()
    print("provider order leaves an out provider: %d promises passed" % len(tests))


if __name__ == "__main__":
    main()
