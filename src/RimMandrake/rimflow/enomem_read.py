"""Retry file reads that the Windows drive's 9p client refuses for lack of contiguous memory."""

import errno
import json
import time


# Three retries ride out short allocation failures (Designer sweep, 2026-12-02). The cap lets a
# lasting failure reach the caller instead of holding the dispatcher in a retry loop.
RETRY_DELAYS = (0.5, 1, 2)


def retry_read(read, *args, **kwargs):
    """Repeat an operation safe to start over. Propagate the last ENOMEM or any other error."""
    for delay in RETRY_DELAYS:
        try:
            return read(*args, **kwargs)
        except OSError as error:
            if error.errno != errno.ENOMEM:
                raise
            time.sleep(delay)
    return read(*args, **kwargs)


def read_file(path, reader, *, encoding="utf-8"):
    """Give the reader a new stream on each attempt, including after a partial read."""
    def read():
        with open(path, encoding=encoding) as stream:
            return reader(stream)

    return retry_read(read)


def read_json(path, *, encoding="utf-8"):
    return read_file(path, json.load, encoding=encoding)
