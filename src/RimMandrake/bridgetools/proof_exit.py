"""proof_exit.py - the one way a live proof says it could not look: an `UNMEASURED: <why>` line and exit 2.

A live proof's exit is its verdict: 0 PASS, 1 a FAIL of the product, 2 UNMEASURED. The SteveDesktop worker
(`infrastructure/stevedesktop/worker.py` `proof_verdict`) books exit 2 as UNMEASURED and exit 1 as FAIL. A proof that
exits 1 because it never reached the game (`raise SystemExit("UNMEASURED: ...")` exits 1) books a mod FAIL on a run
that measured nothing (bridge code review 2026-12-13, family-could-not-look-exits-one). Every proof that cannot look
calls `could_not_look`, connects through `connect`, or runs its main under `run`.

    could_not_look(why)          print "UNMEASURED: <why>" and exit 2
    connect(timeout=600.0)       a connected rimbridge_client.RimBridge, or exit 2 (no token, no route, refused)
    run(main)                    sys.exit(main()), with a bridge transport error that escapes main read as exit 2

selftest_proof_exit.py runs each proof that uses this with no bridge and reads exit 2.
"""
import os
import sys

UNMEASURED = 2
_UTILS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")


def could_not_look(why):
    """Print the UNMEASURED line and exit 2."""
    print("UNMEASURED: %s" % why, flush=True)
    raise SystemExit(UNMEASURED)


def _rb():
    if _UTILS not in sys.path:
        sys.path.insert(0, _UTILS)
    import rimbridge_client as rb
    return rb


def connect(timeout=600.0, host=None, port=None, token=None):
    """-> a connected RimBridge on the resolved endpoint; exit 2 when there is no token or the connect fails."""
    rb = _rb()
    try:
        # the bare call when nothing is given: callers' fakes of resolve_endpoint take no arguments
        host, port, token = (rb.resolve_endpoint() if host is None and port is None and token is None
                             else rb.resolve_endpoint(host, port, token))
    except OSError as e:          # an unreadable Player.log or token file: no endpoint was read
        could_not_look("the bridge endpoint could not be read: %s: %s" % (type(e).__name__, str(e)[:300]))
    if not token:
        could_not_look("no bridge token (no game is up, or it is still loading)")
    b = rb.RimBridge(host=host, port=port, token=token, timeout=timeout)
    try:
        b.connect()
    except (rb.RimBridgeError, OSError) as e:
        could_not_look("the bridge did not answer on %s:%s: %s: %s" % (host, port, type(e).__name__, str(e)[:300]))
    return b


def run(main):
    """Exit with main()'s code. A bridge transport error that escapes main is a reading that was never taken: exit 2."""
    rb = _rb()
    try:
        code = main()
    except (rb.RimBridgeTransportError, ConnectionError, TimeoutError) as e:
        could_not_look("the bridge stopped answering: %s: %s" % (type(e).__name__, str(e)[:300]))
    sys.exit(code)
