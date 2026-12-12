"""Lossless failed-test diagnostics through the actual preflight log reader."""
import ast
import gzip
from pathlib import Path
import tempfile

SOURCE=Path(__file__).with_name('preflight_leaningscrub_stage2.py')


def t_plain_and_gzip_diagnostics_agree():
    tree=ast.parse(SOURCE.read_text())
    functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read_log_lines']
    assert functions, 'preflight decodes compressed offline logs as raw text'
    ns={'Path':Path,'gzip':gzip}
    exec(compile(ast.Module(body=functions,type_ignores=[]),str(SOURCE),'exec'),ns)
    read=ns['read_log_lines']
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        text='FAIL first diagnostic Ω\nZ12 detail\nlast line\n'
        plain=root/'old.txt';packed=root/'new.txt.gz'
        plain.write_text(text);packed.write_bytes(gzip.compress(text.encode(),mtime=0))
        assert read(plain)==read(packed)==text.splitlines()
        for name in (None,'',root/'absent.txt',root):assert read(name)==[],name
    # The real C16 consumer calls the reader, so the helper cannot be dead code.
    assert any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='read_log_lines'
               for n in ast.walk(tree))
    print('preflight log reader worst=0 lost diagnostic lines; limit=0; cases=6')


def main():
    t_plain_and_gzip_diagnostics_agree()
    return 0


if __name__=='__main__':
    raise SystemExit(main())
