"""Stage an offline .NET project in writable temporary storage; keep the candidate read-only."""
import contextlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def run(repo, project, arguments=(), *, no_build=False, stage=None):
    sdk = os.environ.get('RM_NATIVE_DOTNET')
    if not sdk:
        raise SystemExit('RM_NATIVE_DOTNET is required for a native selftest')
    stage = stage or os.environ.get('RM_FLOWWORKS_NATIVE_STAGE')
    if no_build and not stage:
        raise SystemExit("Native --no-build requires the suite's RM_FLOWWORKS_NATIVE_STAGE")
    if stage and not os.path.isdir(stage):
        raise SystemExit('Native stage directory is missing (required by --no-build): ' + str(stage))
    context = contextlib.nullcontext(stage) if stage else tempfile.TemporaryDirectory(prefix='flowworks-native-')
    with context as room:
        tree = Path(room) / Path(project).stem
        copied = tree / os.path.relpath(project, repo)
        if no_build:
            if not copied.is_file():
                raise SystemExit('Native --no-build has no staged project at ' + str(copied))
        else:
            if tree.is_dir():
                shutil.rmtree(tree)
            for folder in ('src', 'design'):
                source = Path(repo) / folder
                if source.is_dir():
                    readonly = hasattr(os, 'statvfs') and bool(os.statvfs(repo).f_flag & os.ST_RDONLY)
                    def stage_file(src, dst):
                        return os.symlink(os.path.abspath(src), dst) if readonly else shutil.copy2(src, dst)
                    shutil.copytree(source, tree / folder, copy_function=stage_file,
                                    ignore=shutil.ignore_patterns('bin', 'obj', '__pycache__'))
        command = [sdk, 'run', '--project', str(copied), '-c', 'Release',
                   '-p:UseSharedCompilation=false', '-p:RestoreIgnoreFailedSources=true']
        if no_build:
            command.append('--no-build')
        if arguments:
            command += ['--', *arguments]
        return subprocess.run(command, capture_output=True, text=True, timeout=1200)
