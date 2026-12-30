"""Real temporary Git repos: staged deletions, and merge=union files whose mode upstream changed, across clone moves."""
import contextlib
from contextlib import contextmanager
import io
import os
from pathlib import Path
import subprocess
import tempfile
import time
from unittest.mock import patch
import seat_sync as S
import publish as P

DELETED=['art/old%d.png'%i for i in range(5)]+['art/space name.png','art/[literal].png','art/tab\tname.png','art/line\nbreak.png']
PEER=b'peer\xff\x00binary bytes\n'


def git(root,*args,check=True):
    r=subprocess.run(['git','-C',str(root),*args],capture_output=True,env=dict(os.environ,GIT_CONFIG_GLOBAL='/dev/null',GIT_OPTIONAL_LOCKS='0'))
    if check:assert r.returncode==0,r.stderr.decode(errors='replace')
    return r.stdout


def text(root,*args):return git(root,*args).decode().strip()


def write(root,path,data):
    p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)


@contextmanager
def fixture(sparse_index=False,carry=False,changed_delete=False,upstream_delete=False):
    with tempfile.TemporaryDirectory(prefix='sync-sparse-delete-') as tmp:
        root=Path(tmp);git(root,'init','-q','-b','main');git(root,'config','user.name','sync sparse test');git(root,'config','user.email','sync@example.invalid');git(root,'config','core.hooksPath','/dev/null')
        for path in DELETED+['source/included.bin','art/omitted.png','source/peer.txt','source/blob.bin','source/held.txt','source/gate.txt','source/carry.txt']:
            write(root,path,b'alpha\nmiddle\nomega\n' if path=='source/carry.txt' else b'original\x00\xff\n' if path.startswith('art/') else b'original\n')
        git(root,'add','--all');git(root,'commit','-qm','seed');head=text(root,'rev-parse','HEAD')
        write(root,'source/gate.txt',b'published gate change\n')
        if carry:write(root,'source/carry.txt',b'upstream\nmiddle\nomega\n')
        if changed_delete:write(root,DELETED[0],b'upstream changed deleted art\x00\xff')
        if upstream_delete:git(root,'rm','--',DELETED[0])
        git(root,'add','--all');git(root,'commit','-qm','unrelated upstream unit');target=text(root,'rev-parse','HEAD')
        git(root,'checkout','-q','-b','seat',head)
        git(root,'sparse-checkout','init','--cone',*(['--sparse-index'] if sparse_index else []));git(root,'sparse-checkout','set','source')
        omitted=text(root,'rev-parse','HEAD:art/omitted.png')
        git(root,'rm','-q','--sparse','--',*DELETED)
        write(root,'source/peer.txt',b'peer text stays unstaged\n');write(root,'source/blob.bin',PEER);write(root,'source/held.txt',b'held verified pointer bytes\n')
        if carry:write(root,'source/carry.txt',b'alpha\nmiddle\npeer carry\n')
        yield root,head,target,omitted


def assert_kept(root,target,omitted,*,carry=False,upstream_delete=False):
    assert text(root,'rev-parse','HEAD')==target,'branch failed to reach unrelated target'
    assert (root/'source/gate.txt').read_bytes()==b'published gate change\n'
    staged=set(git(root,'diff','--cached','--name-only','-z','--diff-filter=D').decode().split('\0'))-{''}
    expected=set(DELETED)-({DELETED[0]} if upstream_delete else set())
    assert staged==expected,('staged deletions lost',expected-staged,staged-expected)
    staged_paths=set(git(root,'diff','--cached','--name-only','-z').decode().split('\0'))-{''}
    assert staged_paths==expected,('unexpected staged paths',staged_paths-expected)
    for path in DELETED:assert not (root/path).exists(),path
    assert (root/'source/peer.txt').read_bytes()==b'peer text stays unstaged\n'
    assert (root/'source/blob.bin').read_bytes()==PEER,'binary peer bytes changed'
    assert (root/'source/held.txt').read_bytes()==b'held verified pointer bytes\n'
    assert text(root,'rev-parse','HEAD:art/omitted.png')==omitted
    assert not (root/'art/omitted.png').exists(),'unrelated sparse entry materialized'
    assert git(root,'ls-files','-t','--','art/omitted.png').startswith(b'S '),'unrelated sparse omission flag changed'
    if carry:assert (root/'source/carry.txt').read_bytes()==b'upstream\nmiddle\npeer carry\n'


def t_sparse_deletion_survives_reset_keep():
    for sparse_index in (False,True):
        with fixture(sparse_index) as (root,head,target,omitted):
            S.reset_keep(S.Git(str(root)),head,target);assert_kept(root,target,omitted)


def t_sparse_deletion_survives_merge_and_protection():
    for sparse_index in (False,True):
        for protected in ((),('source/held.txt',)):
            with fixture(sparse_index,carry=True) as (root,head,target,omitted):
                S.reset_merging(S.Git(str(root)),head,target,protected=protected);assert_kept(root,target,omitted,carry=True)
    with fixture(upstream_delete=True) as (root,head,target,omitted):
        S.reset_merging(S.Git(str(root)),head,target);assert_kept(root,target,omitted,upstream_delete=True)


def t_sparse_deletion_survives_publish_move():
    with fixture(carry=True) as (root,head,target,omitted):
        P._move_branch(str(root),head,target);assert_kept(root,target,omitted,carry=True)


def t_changed_deleted_path_refuses():
    with fixture(changed_delete=True) as (root,head,target,omitted):
        before=git(root,'diff','--cached','--binary');index=git(root,'ls-files','--stage','-z')
        try:S.reset_merging(S.Git(str(root)),head,target)
        except S.Refused:pass
        else:raise AssertionError('changed upstream content silently replaced a staged deletion')
        assert text(root,'rev-parse','HEAD')==head
        assert git(root,'diff','--cached','--binary')==before and git(root,'ls-files','--stage','-z')==index
        assert (root/'source/blob.bin').read_bytes()==PEER


def t_concurrent_staged_binary_is_never_overwritten():
    with fixture() as (root,head,target,_):
        peer=b'new staged peer binary\x00\xff'
        blob=subprocess.run(['git','-C',str(root),'hash-object','-w','--stdin'],input=peer,capture_output=True,check=True).stdout.decode().strip()
        real=S._run_lock_retry;injected=[]
        def competing(g,*args,**kw):
            if not injected and (args[:2]==('update-index','--force-remove') or args[:2]==('apply','--cached')):
                injected.append(True);git(root,'update-index','--add','--cacheinfo','100644,'+blob+','+DELETED[0])
            return real(g,*args,**kw)
        with patch.object(S,'_run_lock_retry',competing):
            try:S.reset_keep(S.Git(str(root)),head,target)
            except S.Refused:pass
            else:raise AssertionError('restoration ignored a concurrent staged replacement')
        assert injected
        assert text(root,'rev-parse',':'+DELETED[0])==blob,'restoring deletion destroyed newly-staged peer bytes'
        assert (root/'source/blob.bin').read_bytes()==PEER
        rescued=text(root,'for-each-ref','--format=%(refname)','refs/rm-index-rescued/').splitlines()
        assert len(rescued)==1,'captured deletion intent has no rescue ref'
        for path in DELETED:assert not git(root,'ls-tree',rescued[0],'--',path),'original deletion missing from rescue tree'


def t_included_cached_delete_and_refused_move_keep_index_intent():
    with fixture() as (root,head,target,omitted):
        original=(root/'source/included.bin').read_bytes()
        git(root,'rm','--cached','--','source/included.bin')
        S.reset_keep(S.Git(str(root)),head,target)
        assert (root/'source/included.bin').read_bytes()==original
        assert 'source/included.bin' in git(root,'diff','--cached','--name-only','-z','--diff-filter=D').decode().split('\0')
        assert set(DELETED)<=set(git(root,'diff','--cached','--name-only','-z','--diff-filter=D').decode().split('\0'))
    with fixture() as (root,head,target,omitted):
        def failed(*args,**kwargs):raise S.Refused('injected move refusal')
        before=git(root,'diff','--cached','--binary')
        with patch.object(S,'_reset_worktree_moved',failed):
            try:S.reset_keep(S.Git(str(root)),head,target)
            except S.Refused as ex:assert 'injected move refusal' in str(ex)
            else:raise AssertionError('injected refusal ignored')
        assert text(root,'rev-parse','HEAD')==head
        assert git(root,'diff','--cached','--binary')==before


SHARD='sound/samples.jsonl'


@contextmanager
def mode_fixture(target_bytes):
    """A seat at a 100755 merge=union file; origin/main holds `target_bytes` there at 100644."""
    with tempfile.TemporaryDirectory(prefix='sync-union-mode-') as tmp:
        root=Path(tmp);git(root,'init','-q','-b','main');git(root,'config','user.name','sync mode test');git(root,'config','user.email','sync@example.invalid');git(root,'config','core.hooksPath','/dev/null');git(root,'config','core.fileMode','true')
        write(root,'.gitattributes',b'*.jsonl merge=union\n');write(root,SHARD,b'a\nc\n');(root/SHARD).chmod(0o755)
        git(root,'add','--all');git(root,'commit','-qm','seed');head=text(root,'rev-parse','HEAD')
        write(root,SHARD,target_bytes);(root/SHARD).chmod(0o644)
        git(root,'commit','-qam','rewrite and mode');target=text(root,'rev-parse','HEAD')
        git(root,'update-ref','refs/remotes/origin/main',target);git(root,'reset','-q','--keep',head)
        assert text(root,'ls-tree',head,'--',SHARD).startswith('100755') and text(root,'ls-tree',target,'--',SHARD).startswith('100644')
        assert (root/SHARD).stat().st_mode&0o100,'fixture: the seat file is not executable'
        yield root,head,target


def sync(root):
    out=io.StringIO()
    with contextlib.redirect_stdout(out):rc=S.main(['--repo',str(root),'--no-fetch'])
    return rc,out.getvalue()


def t_clean_union_file_takes_upstreams_mode():
    for target_bytes in (b'a\nb\nc\n',b'a\nc\n'):                # bytes and mode; the mode alone
        with mode_fixture(target_bytes) as (root,head,target):
            rc,out=sync(root)
            assert rc==0 and text(root,'rev-parse','HEAD')==target,out
            assert (root/SHARD).read_bytes()==target_bytes and not (root/SHARD).stat().st_mode&0o111
            assert git(root,'status','--porcelain')==b'',git(root,'status','--porcelain')


def t_unlanded_append_under_a_mode_change_is_kept():
    ours=b'a\nc\nunlanded\n'
    for target_bytes in (b'a\nb\nc\n',b'a\nc\n'):                    # bytes and mode; the mode alone
        for staged in (False,True):
            with mode_fixture(target_bytes) as (root,head,target):
                write(root,SHARD,ours)
                if staged:git(root,'add','--',SHARD)
                index=git(root,'ls-files','--stage','-z')
                rc,out=sync(root)
                assert rc==1 and 'REFUSED' in out and SHARD in out,out
                assert text(root,'rev-parse','HEAD')==head and git(root,'ls-files','--stage','-z')==index
                assert (root/SHARD).read_bytes()==ours and (root/SHARD).stat().st_mode&0o100
        with mode_fixture(target_bytes) as (root,head,target):       # the append lands after the last look for dirt
            index=git(root,'ls-files','--stage','-z')
            real=S._run_lock_retry
            def late(g,*args,**kw):
                if args[:1]==('reset',):write(root,SHARD,ours)
                return real(g,*args,**kw)
            with patch.object(S,'_run_lock_retry',late):
                try:S.reset_merging(S.Git(str(root)),head,target)
                except S.Refused:pass
                else:raise AssertionError('the move replaced a file that had just gained an append')
            assert text(root,'rev-parse','HEAD')==head and git(root,'ls-files','--stage','-z')==index
            assert (root/SHARD).read_bytes()==ours and (root/SHARD).stat().st_mode&0o100


def main():
    failures=[];started=time.monotonic()
    for fn in (t_sparse_deletion_survives_reset_keep,t_sparse_deletion_survives_merge_and_protection,t_sparse_deletion_survives_publish_move,t_changed_deleted_path_refuses,t_concurrent_staged_binary_is_never_overwritten,t_included_cached_delete_and_refused_move_keep_index_intent,
               t_clean_union_file_takes_upstreams_mode,t_unlanded_append_under_a_mode_change_is_kept):
        try:fn();print('PASS '+fn.__name__)
        except Exception as ex:failures.append(fn.__name__);print('FAIL '+fn.__name__+': '+repr(ex))
    print('sparse sync worst=%d lost/refused cases; limit=0; cases=20; seconds=%.2f'%(len(failures),time.monotonic()-started))
    return bool(failures)

if __name__=='__main__':raise SystemExit(main())
