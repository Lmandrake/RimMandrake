"""A rotation between lookup and open keeps cursors with their files."""
import builtins
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import wsl_export as export


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "samples.jsonl")
        old, new = '{"n":0}\n', '{"n":1}\n{"n":2}\n'
        Path(path).write_text(old)
        state = {}
        assert export.tail(path, state, "samples") == [{"n": 0}]

        with open(path, "a") as stream:
            stream.write('{"n":3}\n')

        def rotate(p, *args, **kwargs):
            if p == path and not os.path.exists(path + ".1"):
                os.rename(path, path + ".1")
                Path(path).write_text(new)
            return builtins.open(p, *args, **kwargs)

        with patch.object(export, "open", rotate, create=True):
            rows = export.tail(path, state, "samples")
        rows += export.tail(path, state, "samples")
        assert sorted(row["n"] for row in rows) == [1, 2, 3], rows


if __name__ == "__main__":
    main()
