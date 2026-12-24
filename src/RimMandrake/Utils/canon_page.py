#!/usr/bin/env python3
"""canon_page.py: the old name of truestore_page.py, for the briefs of runs that were launched before 2026-12-24.
Its last day stands in truestore_old_names.json."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from truestore_page import *  # noqa: E402,F401,F403
from truestore_page import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
