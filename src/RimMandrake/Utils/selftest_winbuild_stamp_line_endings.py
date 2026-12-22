"""Generated metadata is portable text; copied DLLs remain exact binary bytes."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
from unittest.mock import patch
import winbuild as W


def t_copy_text_metadata_canonically():
    cases=0
    for newline,unchanged,newer in ((line,u,n) for line in (b'\r\n',b'\n')
                                   for u,n in ((False,False),(True,False),(True,True))):
        with tempfile.TemporaryDirectory(prefix='winbuild-stamp-lines-') as directory:
            root=Path(directory);repo=root/'repo';stage=root/'stage'
            relative=Path('src/Example/Assemblies/Example.dll')
            binary=b'MZ\r\n\x00\xff';stamp=newline.join((b'# project: Example/Source/project.csproj',b'# dll: original',b'abc Program.cs',b''))
            outputs=[]
            for suffix,data in (('',binary),('.srchash',stamp)):
                p=stage/str(relative);p=Path(str(p)+suffix);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);outputs.append(str(p))
            current=b'NEWER\r\n\x00' if newer else binary if unchanged else b'OLD DLL'
            current_stamp=newline.join((b'# dll: NEWER',b'def Other.cs',b'')) if newer else stamp if unchanged else b'# dll: OLD'+newline
            target=repo/relative;target.parent.mkdir(parents=True);target.write_bytes(current)
            Path(str(target)+'.srchash').write_bytes(current_stamp)
            original={p:W._sha256(p) for p in outputs} if unchanged else {}
            record={'outputs':[]}
            with patch.object(W,'ROOT',str(repo)):W._copy_back(outputs,str(stage),record,original)
            assert target.read_bytes()==(current if unchanged else binary),'binary output or newer peer was changed'
            # A pair this build did not change keeps its bytes (its line endings too): rewriting it strands an idle
            # clone with a stamp diff nobody lands (the pool alarm of 2026-12-15, two certificate-rerun clones).
            expected=current_stamp if unchanged else stamp.replace(b'\r\n',b'\n')
            assert Path(str(target)+'.srchash').read_bytes()==expected,'generated stamp format/value differs'
            assert len(record['outputs'])==2
            assert not list(target.parent.glob('*.winbuild-tmp.*')),'atomic temporary output leaked'
            cases+=1
    print(f'copy-back metadata worst=0 changed values/binary bytes/newer peers; limit=0; cases={cases}')


def t_failed_stamp_write_preserves_destination():
    with tempfile.TemporaryDirectory(prefix='winbuild-stamp-atomic-') as directory:
        root = Path(directory)
        stage = root / 'stage'
        repo = root / 'repo'
        stage.mkdir()
        repo.mkdir()
        staged_stamp = stage / 'Example.dll.srchash'
        target_stamp = repo / staged_stamp.name
        staged_stamp.write_bytes(b'# dll: NEW\r\n')
        original = b'# dll: OLD\n'
        target_stamp.write_bytes(original)
        failure = OSError('simulated partial stamp write')

        class PartialWriter:
            def __init__(self, output):
                self.output = output

            def write(self, data):
                self.output.write(data[:4])
                raise failure

        @contextmanager
        def open_with_partial_write(path, mode):
            with open(path, mode) as stream:
                yield PartialWriter(stream) if mode == 'wb' else stream

        with patch.object(W, 'ROOT', str(repo)), patch.object(W, 'open', open_with_partial_write, create=True):
            try:
                W._copy_back([str(staged_stamp)], str(stage), {'outputs': []})
            except OSError as exc:
                assert exc is failure
            else:
                raise AssertionError('simulated stamp write failure was not raised')

        assert target_stamp.read_bytes() == original, 'partial copy-back overwrote the previous stamp'


def t_rebuild_of_the_same_stamp_keeps_destination_line_endings():
    # A rebuild that wrote the stamp again is in outputs and not in staged_in. Where only the line endings differ
    # from the destination, a write leaves a diff no run lands (the seat clone alarm of 2026-12-22).
    with tempfile.TemporaryDirectory(prefix='winbuild-stamp-rebuilt-') as directory:
        root = Path(directory)
        stage = root / 'stage'
        repo = root / 'repo'
        stage.mkdir()
        repo.mkdir()
        staged_stamp = stage / 'Example.dll.srchash'
        target_stamp = repo / staged_stamp.name
        variants = (b'# dll: SAME\r\nabc Program.cs\r\n', b'# dll: SAME\nabc Program.cs\n')
        for staged in variants:
            staged_stamp.write_bytes(staged)
            for committed in variants:
                target_stamp.write_bytes(committed)
                record = {'outputs': []}
                with patch.object(W, 'ROOT', str(repo)):
                    W._copy_back([str(staged_stamp)], str(stage), record)
                assert target_stamp.read_bytes() == committed, 'same stamp was rewritten with other line endings'
                assert record['outputs'] == [staged_stamp.name]


def t_new_stamp_without_existing_destination_writes_lf():
    with tempfile.TemporaryDirectory(prefix='winbuild-stamp-new-') as directory:
        root = Path(directory)
        stage = root / 'stage'
        repo = root / 'repo'
        stage.mkdir()
        repo.mkdir()
        staged_stamp = stage / 'Example.dll.srchash'
        target_stamp = repo / staged_stamp.name
        staged_stamp.write_bytes(b'# dll: NEW\r\nabc Program.cs\r\n')
        record = {'outputs': []}
        with patch.object(W, 'ROOT', str(repo)):
            W._copy_back([str(staged_stamp)], str(stage), record)
        assert target_stamp.read_bytes() == b'# dll: NEW\nabc Program.cs\n', 'new stamp was not written with LF'
        assert record['outputs'] == [staged_stamp.name]


def main():
    t_rebuild_of_the_same_stamp_keeps_destination_line_endings()
    t_new_stamp_without_existing_destination_writes_lf()
    t_copy_text_metadata_canonically()
    t_failed_stamp_write_preserves_destination()
    return 0


if __name__=='__main__':raise SystemExit(main())
