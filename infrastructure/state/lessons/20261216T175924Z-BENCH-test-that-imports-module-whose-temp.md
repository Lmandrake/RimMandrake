A test that imports a module whose temp root is made at import (tempfile.mkdtemp at module level) and removed only in __main__ leaves one folder per run; register the removal with atexit at creation (tick_sweep.py, 6 folders of 512 KB found 2026-12-16).
home: NONE
