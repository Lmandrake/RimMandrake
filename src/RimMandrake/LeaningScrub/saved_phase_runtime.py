"""Explicit producer annotation; a saved reader always supplies its real hook."""
import contextlib


def phase(session, key):
    hook = getattr(session, '_saved_family_hook_owner', None)
    if hook is None:
        return contextlib.nullcontext()  # standalone native-protocol callers have no live acceptance path
    return hook.group(key)
