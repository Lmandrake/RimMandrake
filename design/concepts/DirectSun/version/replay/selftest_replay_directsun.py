"""Check that each simulated fix commits a build stamp for the bytes it changes."""
import hashlib
from pathlib import Path
import shutil
import unittest

import replay_directsun as replay


class ReplayBuildStampTest(unittest.TestCase):
    def test_fix_commits_matching_stamp(self):
        root, base = replay.build_repo(replay.table())
        self.addCleanup(shutil.rmtree, root)
        dll = replay.CB + "/Assemblies/RimMandrake.CreatureBehaviors.dll"
        stamp = dll + ".srchash"

        for n, (name, source) in enumerate(replay.FIXES, 1):
            with self.subTest(fix=name):
                replay.git(root, "checkout", "-q", "--detach", base)
                replay.edit(root, source, n)
                replay.git(root, "commit", "-qam", name)
                changed = replay.git(root, "diff", "--name-only", base, "HEAD").splitlines()
                self.assertIn(stamp, changed, "the build stamp must travel with the DLL")
                lines = replay.git(root, "show", "HEAD:" + stamp).splitlines()
                dll_hash = hashlib.sha256((Path(root) / dll).read_bytes()).hexdigest()
                self.assertIn("# dll: " + dll_hash, lines)
                if source.startswith(replay.S):
                    source_hash = hashlib.sha256((Path(root) / source).read_bytes()).hexdigest()
                    self.assertIn(source_hash + " " + source[len(replay.S):], lines)


if __name__ == "__main__":
    unittest.main()
