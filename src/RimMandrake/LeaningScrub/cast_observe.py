"""One bounded, autonomous phase of play, observed through the generic bridge cast taps."""
import json
import time
import uuid


def _ok(reply, what):
    if not isinstance(reply, dict) or reply.get('success') is not True:
        raise RuntimeError('%s unreadable: %r' % (what, reply))
    return reply


def observe(call, animal, driver, read_trace, *, limit, until=None, expected_end='limit'):
    """Runs the game to `until` (or the full `limit`) with `animal` bound; answers (rows, tick from, tick to).
    read_trace is the generic scene log reader."""
    import scene
    opened = _ok(call('jawa/session', action='open', driver=driver, overlay='none'), 'session open')
    request = uuid.uuid4().hex
    try:
        _ok(call('jawa/session', action='bind', driver=driver, bindings=json.dumps({'animal': animal})), 'session bind')
        # Without a predicate, stop only at the full phase boundary: the cast retains starts that begin and end
        # between bridge polls.
        until = until if until is not None else {'cmp': [{'p': 'game.tick'}, '==', -1]}
        reply = _ok(call('jawa/run_until', action='start', driver=driver, request=request,
                         until=json.dumps(until), limit=limit, speed='Ultrafast'), 'run_until')
        last_tick, changed = reply.get('tick'), time.monotonic()
        while reply.get('stage') != 'closed':
            time.sleep(scene.POLL_S)
            reply = _ok(call('jawa/run_until', action='status', driver=driver, request=request), 'run_until status')
            if reply.get('tick') != last_tick:
                last_tick, changed = reply.get('tick'), time.monotonic()
            elif time.monotonic() - changed > scene.STALL_S:
                raise RuntimeError('scene clock/writer stopped progressing')
        if reply.get('why') != expected_end:
            raise RuntimeError('autonomous phase ended %r' % reply)
        trace_at = time.monotonic()
        while True:
            rows = read_trace(opened.get('recordDir'), opened.get('writerSession'), reply['run'])
            if rows and rows[-1].get('rec') == 'close':
                break
            if time.monotonic() - trace_at > scene.CLOSE_RECORD_S:
                raise RuntimeError('closing scene trace record is unreadable')
            time.sleep(scene.POLL_S)
        return rows, reply.get('tickFrom'), reply.get('tick')
    finally:
        state = call('jawa/run_until', action='status', driver=driver, request=request)
        if isinstance(state, dict) and state.get('stage') not in (None, 'closed'):
            call('jawa/run_until', action='cancel', driver=driver, request=request)
        closed = _ok(call('jawa/session', action='close', driver=driver), 'session close')
        closing_at = time.monotonic()
        while closed.get('stage') == 'closing':
            if time.monotonic() - closing_at > scene.CLOSE_SESSION_S:
                raise RuntimeError('scene session writer did not close')
            time.sleep(scene.POLL_S)
            closed = _ok(call('jawa/session', action='state', driver=driver), 'session close state')
        if closed.get('stage') != 'closed':
            raise RuntimeError('scene session did not close: %r' % closed)
