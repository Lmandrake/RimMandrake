#!/usr/bin/env python3
"""canon_sweep.py: the old name of truestore_sweep.py, for the unit rm-canon-sweep.service until it names the new file.
Its last day stands in truestore_old_names.json."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from truestore_sweep import *  # noqa: E402,F401,F403
from truestore_sweep import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
