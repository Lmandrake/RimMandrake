#!/usr/bin/env python3
"""A rejected sparse publication must retain the deletion needed by its retry."""
from pathlib import Path
import tempfile
import publish as P
from selftest_publish_sparse_paths import git


def t_refusal_keeps_sparse_deletions():
    cases=0
    for directory in (False,True):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            git(root,'init','-q','-b','main')
            git(root,'config','user.name','rollback test')
            git(root,'config','user.email','rollback@example.invalid')
            git(root,'config','core.hooksPath','/dev/null')
            for name,value in {'source/code.txt':b'code\n','source/peer.txt':b'old peer\n',
                               'art/old.png':b'\x89PNG\x00old','art/untouched.png':b'\x89PNG\x00peer'}.items():
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(value)
            git(root,'add','--all');git(root,'commit','-qm','seed')
            before=git(root,'rev-parse','HEAD')
            untouched=git(root,'rev-parse','HEAD:art/untouched.png')
            git(root,'sparse-checkout','init','--cone');git(root,'sparse-checkout','set','source')
            git(root,'rm','--sparse','--','art/old.png')
            (root/'art').mkdir(exist_ok=True);(root/'art/new.png').write_bytes(b'\x89PNG\x00new')
            (root/'source/peer.txt').write_bytes(b'peer staged intent\n')
            git(root,'add','--','source/peer.txt')
            peer=git(root,'rev-parse',':source/peer.txt')
            (root/'source/code.txt').write_bytes(b'unrelated unstaged bytes\n')
            named=['art'] if directory else ['art/old.png','art/new.png']
            for attempt in range(3):
                made=P.commit(str(root),named,'art move\n')
                assert made and 'undone' in P._undo(str(root),made,named)
                assert git(root,'rev-parse','HEAD')==before
                assert git(root,'diff','--cached','--name-only','--diff-filter=D')=='art/old.png', 'rollback lost sparse deletion'
                assert git(root,'rev-parse',':source/peer.txt')==peer
                assert git(root,'diff','--cached','--name-only').splitlines()==['art/old.png','source/peer.txt'], git(root,'diff','--cached','--name-status')
                assert (root/'source/code.txt').read_bytes()==b'unrelated unstaged bytes\n'
                assert (root/'art/new.png').read_bytes()==b'\x89PNG\x00new'
                assert not (root/'art/untouched.png').exists()
                assert git(root,'rev-parse','HEAD:art/untouched.png')==untouched
                cases+=1
            made=P.commit(str(root),named,'final retry\n')
            assert git(root,'diff-tree','--no-commit-id','--name-only','-r',made).splitlines()==['art/new.png','art/old.png']
            assert git(root,'rev-parse',':source/peer.txt')==peer
            cases+=1
    print(f'sparse rollback worst=0 lost paths or peer bytes; limit=0; cases={cases}')


def t_rollback_refuses_newer_head():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, 'init', '-q', '-b', 'main')
        git(root, 'config', 'user.name', 'rollback test')
        git(root, 'config', 'user.email', 'rollback@example.invalid')
        git(root, 'config', 'core.hooksPath', '/dev/null')
        path = root / 'art.png'
        path.write_bytes(b'old')
        git(root, 'add', '--', 'art.png')
        git(root, 'commit', '-qm', 'seed')
        path.write_bytes(b'replacement')
        made = P.commit(str(root), ['art.png'], 'refused replacement\n')
        assert made
        git(root, 'commit', '--allow-empty', '-qm', 'newer peer commit')
        newer = git(root, 'rev-parse', 'HEAD')
        path.write_bytes(b'staged peer art')
        git(root, 'add', '--', 'art.png')
        index = git(root, 'ls-files', '--stage')
        result = P._undo(str(root), made, ['art.png'])
        assert git(root, 'rev-parse', 'HEAD') == newer, 'rollback discarded a newer commit'
        assert git(root, 'ls-files', '--stage') == index, 'rollback changed the peer index'
        assert 'HEAD moved' in result, result


def main():
    t_refusal_keeps_sparse_deletions()
    t_rollback_refuses_newer_head()
    return 0


if __name__=='__main__':raise SystemExit(main())
