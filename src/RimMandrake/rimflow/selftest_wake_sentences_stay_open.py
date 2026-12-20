#!/usr/bin/env python3
"""selftest_wake_sentences_stay_open.py - a typed message of his has a home only when each order in it is on the ledger,
and a message with no home is printed at every wake until it is recorded or released.

Item RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT; page
design/specs/2026-12-14-list-open-direct-lines/boundary.md, promises 4 and 5 (each t_ function is one promise, by name).
Planted cases: a long message of which one sentence is recorded (the measured fault: 1% to 49% of its words on the
ledger); a message recorded whole, a question and a short fragment (they stay unprinted).
"""
import contextlib
import io
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import selftest_wake_words as WT  # noqa: E402  (its helpers: clone, said, u, transcript, wake; a temp dir of its own)
import wake_words as WW  # noqa: E402
import seat_restart as SR  # noqa: E402

T0, TMP = WT.T0, WT.TMP
ORDER_A = "Please move the SteveDesktop lane to run live games tonight"
ORDER_B = "Also draw the picture of the two of us before noon tomorrow"
LONG = "%s. %s. Thanks for the quick turn today." % (ORDER_A, ORDER_B)


def homeless(w):
    return "\n".join(w._homeless())


def t_one_recorded_sentence_does_not_hide_the_other_orders():
    c = WT.clone("sent", owner=[WT.said(T0 + 130, "ITEM_LANE", ORDER_A + ".")])
    old = WT.transcript(c, "old-sent", [WT.u(T0 + 100, LONG)])
    s = homeless(WT.wake(c, old_tx=old))
    assert LONG in s, "the message is printed whole: %s" % s
    assert 'NOT ON THE LEDGER: "%s."' % ORDER_B in s, s
    assert 'NOT ON THE LEDGER: "%s.' % ORDER_A not in s, "the recorded sentence is not named: %s" % s
    assert "1 with no home" in s, s
    c2 = WT.clone("sent2", owner=[WT.said(T0 + 130, "ITEM_ALL", LONG)])
    s2 = homeless(WT.wake(c2, old_tx=WT.transcript(c2, "old-sent2", [WT.u(T0 + 100, LONG)])))
    assert "looked: none" in s2 and LONG not in s2.split("looked: none", 1)[1], "a message recorded whole has a home: %s" % s2
    c3 = WT.clone("sent3", owner=[WT.said(T0 + 130, "ITEM_A", ORDER_A + "."), WT.said(T0 + 131, "ITEM_B", ORDER_B + ".")])
    s3 = homeless(WT.wake(c3, old_tx=WT.transcript(c3, "old-sent3", [WT.u(T0 + 100, LONG)])))
    assert "looked: none" in s3, "each order recorded on its own event is a home: %s" % s3


def t_a_question_and_a_fragment_need_no_record():
    c = WT.clone("quest")
    msg = "Is the lane running yet? Yes. Thanks."
    s = homeless(WT.wake(c, old_tx=WT.transcript(c, "old-q", [WT.u(T0 + 100, msg)])))
    assert "1 with no home" in s and msg in s, "no order sentence: the whole-message rule applies: %s" % s
    assert "NOT ON THE LEDGER" not in s, s
    c2 = WT.clone("quest2", owner=[WT.said(T0 + 130, "ITEM_L", ORDER_A + ".")])
    msg2 = "%s. Is that clear? Thanks." % ORDER_A
    s2 = homeless(WT.wake(c2, old_tx=WT.transcript(c2, "old-q2", [WT.u(T0 + 100, msg2)])))
    assert "looked: none" in s2, "the question and the fragment are no orders: %s" % s2


def answered(w):
    """The stamped window ended a turn, so the next wake reads from the stamp (not carried back)."""
    p = WW.stamp_path("BENCH", w.root)
    st = SR._read_json(p)
    st["tx"] = None
    SR._write_json(p, st)


def t_a_message_with_no_home_prints_at_every_wake_until_recorded():
    c = WT.clone("carry")
    old = WT.transcript(c, "old-carry", [WT.u(T0 + 100, LONG)])
    w1 = WT.wake(c, old_tx=old, me={"sessionId": "s1"}, now=T0 + 200)
    s1 = homeless(w1)
    assert "key " in s1 and LONG in s1, s1
    lines = [line.strip() for line in s1.splitlines()]
    for order in (ORDER_A, ORDER_B):
        assert 'NOT ON THE LEDGER: "%s."' % order in lines, s1
    assert w1.stamp(), "the wake stamped"
    answered(w1)
    w2 = WT.wake(c, old_tx=old, me={"sessionId": "s2"}, now=T0 + 90000)       # a day on: the message is before `since`
    s2 = homeless(w2)
    assert LONG in s2 and "printed again: not yet recorded since" in s2 and "1 of them from earlier wakes" in s2, s2
    w2.stamp()
    answered(w2)
    s3 = homeless(WT.wake(c, old_tx=old, me={"sessionId": "s3"}, now=T0 + 180000))
    assert LONG in s3, "printed at the third wake too, not once: %s" % s3
    # recorded now: a later --owner-said event holds both orders
    shard = os.path.join(c, WW.SHARDS, "OWNER.jsonl")
    with open(shard, "a") as f:
        f.write(__import__("json").dumps(WT.said(T0 + 170000, "ITEM_LATE", LONG)) + "\n")
    w4 = WT.wake(c, old_tx=old, me={"sessionId": "s4"}, now=T0 + 190000)
    s4 = homeless(w4)
    assert LONG not in s4, "a later --owner-said event records it: %s" % s4
    w4.stamp()
    assert WW.read_carry("BENCH", w4.root)["rows"] == [], "the recorded message left the carry"


def t_carry_survives_missing_transcripts():
    c = WT.clone("missing_tx")
    old = WT.transcript(c, "old-missing", [WT.u(T0 + 100, LONG)])
    first = WT.wake(c, old_tx=old, me={"sessionId": "first"}, now=T0 + 200)
    assert LONG in homeless(first) and first.stamp()
    answered(first)
    os.unlink(old)
    os.rmdir(os.path.dirname(old))

    def check_later(session, when, cause, path=None):
        wake = WT.wake(c, old_tx=path, me={"sessionId": session}, now=when)
        shown = homeless(wake)
        assert "UNMEASURED" in shown and cause in shown and LONG in shown, shown
        assert wake.stamp()
        answered(wake)

    check_later("missing-directory", T0 + 90000, "cannot be listed")
    os.makedirs(os.path.dirname(old))
    check_later("empty-directory", T0 + 90001, "no transcript")
    check_later("missing-file", T0 + 90002, old + ": unreadable", old)


def t_a_released_message_leaves_the_list_and_stays_out():
    c = WT.clone("rel")
    old = WT.transcript(c, "old-rel", [WT.u(T0 + 100, LONG)])
    w1 = WT.wake(c, old_tx=old, me={"sessionId": "s1"}, now=T0 + 200)
    s1 = homeless(w1)
    key = s1.split(" key ", 1)[1].split()[0]
    assert len(key.strip(":")) == 8 and w1.stamp(), "the wake stamped, and the key is 8 hex: %r" % key
    key = key.strip(":")
    answered(w1)
    done, unknown = WW.release("BENCH", [key], "a remark, no order", root=w1.root, now=T0 + 300)
    assert done == [key] and unknown == [], (done, unknown)
    w2 = WT.wake(c, old_tx=old, me={"sessionId": "s2"}, now=T0 + 90000)
    assert LONG not in homeless(w2), "released: not printed"
    w2.stamp()
    assert WW.read_carry("BENCH", w2.root)["released"][key]["why"] == "a remark, no order"
    # a release made before the message was ever carried holds as well
    c2 = WT.clone("rel2")
    old2 = WT.transcript(c2, "old-rel2", [WT.u(T0 + 100, LONG)])
    w = WT.wake(c2, old_tx=old2, now=T0 + 200)
    k2 = homeless(w).split(" key ", 1)[1].split()[0].strip(":")
    WW.release("BENCH", [k2], "", root=w.root)
    assert LONG not in homeless(WT.wake(c2, old_tx=old2, now=T0 + 300)), "a key released early stays released"


def t_a_carry_file_that_cannot_be_read_is_unmeasured_not_empty():
    c = WT.clone("badcarry")
    old = WT.transcript(c, "old-bc", [WT.u(T0 + 100, LONG)])
    w = WT.wake(c, old_tx=old, me={"sessionId": "s1"}, now=T0 + 200)
    os.makedirs(os.path.dirname(WW.carry_path("BENCH", w.root)), exist_ok=True)
    open(WW.carry_path("BENCH", w.root), "w").write("{not json")
    s = homeless(w)
    assert "UNMEASURED: the carry file" in s and LONG in s, s
    w.stamp()
    assert open(WW.carry_path("BENCH", w.root)).read() == "{not json", "an unreadable carry is never overwritten with a guess"


def t_the_release_command_writes_the_carry():
    WW.write_carry("BENCH", {"rows": [{"key": "abcd1234", "ts": 1, "text": "x"}], "released": {}})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = SR.main(["release-words", "abcd1234:", "--why", "no order", "--seat", "BENCH"])
    assert rc == 0 and "released 1 message(s): abcd1234" in out.getvalue(), out.getvalue()
    c = WW.read_carry("BENCH")
    assert c["rows"] == [] and c["released"]["abcd1234"]["why"] == "no order", c


def t_a_message_the_said_record_holds_is_not_printed_twice():
    held = [(T0 + 100, WW.norm(LONG)[:WW.HELD_PREFIX])]
    assert WW.held_by_said(held, T0 + 130, WW.norm(LONG)), "same words, seconds apart: held"
    assert WW.held_by_said(held, T0 + 130, WW.norm(LONG + " and a pasted block marker")), "a longer message opens alike"
    assert not WW.held_by_said(held, T0 + 130 + WW.HELD_WITHIN_S + 1, WW.norm(LONG)), "an entry far in time is not it"
    assert not WW.held_by_said(held, T0 + 130, WW.norm(ORDER_B + ". " + ORDER_A)), "other words are not held"
    assert not WW.held_by_said([], T0 + 130, WW.norm(LONG)) and not WW.held_by_said(held, None, WW.norm(LONG))
    # through the section: a captured message leaves the list; an unreadable said record says so and prints it
    c = WT.clone("said_held")
    old = WT.transcript(c, "old-sh", [WT.u(T0 + 100, LONG)])
    real = WW.said_words_held
    try:
        WW.said_words_held = lambda: (held, None)
        assert LONG not in homeless(WT.wake(c, old_tx=old)), "a captured message has its home in the said record"
        WW.said_words_held = lambda: ([], "the said record could not be read (OSError: x)")
        s2 = homeless(WT.wake(c, old_tx=old))
        assert LONG in s2 and "the said record could not be read" in s2, s2
    finally:
        WW.said_words_held = real


def main():
    failed = 0
    for t in (t_one_recorded_sentence_does_not_hide_the_other_orders, t_a_question_and_a_fragment_need_no_record,
         t_a_message_with_no_home_prints_at_every_wake_until_recorded,
         t_carry_survives_missing_transcripts, t_a_released_message_leaves_the_list_and_stays_out,
         t_a_carry_file_that_cannot_be_read_is_unmeasured_not_empty, t_the_release_command_writes_the_carry,
         t_a_message_the_said_record_holds_is_not_printed_twice):
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:900]))
    print("selftest_wake_sentences_stay_open: %s" % ("PASS" if not failed else "FAIL (%d)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
