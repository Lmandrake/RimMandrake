"""Lossless failed-test diagnostics through the actual preflight log reader."""
import ast
import gzip
from pathlib import Path
import re
import tempfile
import time

SOURCE=Path(__file__).with_name('preflight_leaningscrub_stage2.py')


def t_plain_and_gzip_diagnostics_agree():
    source = SOURCE.read_text()
    tree = ast.parse(source)
    names = {'read_log_lines', 'R', 'check'}
    functions = [node for node in tree.body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in functions} == names
    start = source.index('# C16 built offline tests green today')
    end = source.index('# C17 inventory', start)
    block = ast.parse(source[start:end])
    block.body[:0] = functions
    run_check = compile(block, str(SOURCE), 'exec')

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        text = 'FAIL first diagnostic Ω\nZ12 detail\nlast line\n'
        plain = root / 'old.txt'
        packed = root / 'new.txt.gz'
        plain.write_text(text, encoding='utf-8')
        packed.write_bytes(gzip.compress(text.encode(), mtime=0))

        diagnostics = 'FAIL first diagnostic Ω | Z12 detail'
        fallback = 'recorded last line'
        for name, expected_lines, expected_detail in (
            (plain, text.splitlines(), diagnostics),
            (packed, text.splitlines(), diagnostics),
            (None, [], fallback),
            ('', [], fallback),
            (root / 'absent.txt', [], fallback),
            (root, [], fallback),
        ):
            runs_today = dict(result='FAIL', rc=1, log=name, last=fallback)
            checks = []
            ns = dict(Path=Path, gzip=gzip, re=re, time=time, checks=checks,
                      T={'T_WIND': dict(kind='offline', runs_today=runs_today)})
            exec(run_check, ns)
            assert ns['read_log_lines'](name) == expected_lines, name
            check, = checks
            assert check['verdict'] == 'refuse', name
            refusal, = check['refusals']
            assert refusal['evidence'] == f'today FAIL rc=1: {expected_detail}', refusal
    print('preflight log reader worst=0 lost diagnostic lines; limit=0; cases=6')


def main():
    t_plain_and_gzip_diagnostics_agree()
    return 0


if __name__=='__main__':
    raise SystemExit(main())
