#!/usr/bin/env python3
"""Explicit sparse paths must land without staging omitted peers."""
import os
from pathlib import Path
import subprocess
import tempfile
import publish as P


def git(root,*args):
    result=subprocess.run(['git',*args],cwd=root,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    return result.stdout.strip()


def t_named_sparse_paths_commit():
    cache=Path.home()/'.cache/publish-selftest';cache.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        root=Path(tmp)
        git(root,'init','-q','-b','main')
        git(root,'config','user.name','sparse test');git(root,'config','user.email','sparse@example.invalid')
        git(root,'config','core.hooksPath','/dev/null')
        for name in ('source/code.txt','source/peer.txt','art/old.png','art/untouched.png'):
            file=root/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_text(name+'\n')
        git(root,'add','--','source','art');git(root,'commit','-qm','seed')
        original=git(root,'rev-parse','HEAD:art/untouched.png')
        git(root,'sparse-checkout','init','--cone');git(root,'sparse-checkout','set','source')
        assert not (root/'art/untouched.png').exists()
        git(root,'rm','--sparse','--','art/old.png')
        (root/'art').mkdir(exist_ok=True);(root/'art/new.png').write_text('moved artwork\n')
        (root/'source/peer.txt').write_text('peer remains staged\n');git(root,'add','--','source/peer.txt')
        staged_peer = git(root,'rev-parse',':source/peer.txt')
        sha=P.commit(str(root),['art/old.png','art/new.png'],'named artwork move\n')
        assert sha and git(root,'diff-tree','--no-commit-id','--name-only','-r',sha).splitlines()==['art/new.png','art/old.png']
        assert git(root,'rev-parse','HEAD:art/untouched.png')==original
        assert git(root,'show','HEAD:source/peer.txt')=='source/peer.txt'
        assert git(root,'diff','--cached','--name-only')=='source/peer.txt'
        assert git(root,'rev-parse',':source/peer.txt')==staged_peer, 'publication changed the staged peer contents'
        (root/'source/code.txt').write_text('ordinary edit\n')
        sha=P.commit(str(root),['source/code.txt'],'ordinary named edit\n')
        assert git(root,'diff-tree','--no-commit-id','--name-only','-r',sha)=='source/code.txt'
        assert git(root,'diff','--cached','--name-only')=='source/peer.txt'
        assert git(root,'rev-parse',':source/peer.txt')==staged_peer, 'publication changed the staged peer contents'
        (root/'art/second.png').write_text('second artwork\n')
        sha=P.commit(str(root),['art'],'named directory with omitted peer\n')
        assert git(root,'diff-tree','--no-commit-id','--name-only','-r',sha)=='art/second.png'
        assert git(root,'rev-parse',':source/peer.txt')==staged_peer, 'publication changed the staged peer contents'
        assert git(root,'rev-parse','HEAD:art/untouched.png')==original
        git(root,'rm','--sparse','--','art/new.png')
        sha=P.commit(str(root),['art/new.png'],'only a staged sparse deletion\n')
        assert git(root,'diff-tree','--no-commit-id','--name-only','-r',sha)=='art/new.png'
        assert git(root,'diff','--cached','--name-only')=='source/peer.txt'
        assert git(root,'rev-parse',':source/peer.txt')==staged_peer, 'publication changed the staged peer contents'
    print('named sparse publication worst=0 unintended or lost paths; limit=0; cases=12')


def main():
    t_named_sparse_paths_commit()
    return 0


if __name__=='__main__':raise SystemExit(main())
