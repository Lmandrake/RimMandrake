"""Compose a judged Git commit through the actual deploy builder, without deployment.

Only shippable committed source files are materialized. Git batch output is
spooled to disk so a complete art payload never becomes one in-memory result.
Both temporary source and composed payload are removed when the caller exits.
"""
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import biomes_compose as C
import deploy_custom_mods as D
import time_budget


class CouldNotCompose(RuntimeError):
    pass


def _relative(value):
    if not isinstance(value,str) or not value or os.path.isabs(value) or any(p in ('','..','.') for p in value.replace('\\','/').split('/')):
        raise CouldNotCompose('unsafe committed composition path: '+str(value))
    return value


def manifest_for(root,commit,mod):
    """The committed active carrier of mod, or None if this commit does not compose it."""
    import judge_beside as J
    path='src/RimMandrake/Biomes.compose.json'
    tree=J._git(root,'ls-tree','-z',commit,'--',path)
    if J._is_blind(tree):raise CouldNotCompose(tree.cause)
    if not tree:return None
    try:
        manifest=J._commit_json(root,commit,path)
        entries=C.composed_entries(manifest)
        selected=any(e.get('key')==mod or e.get('source')==mod for e in entries)
        if not selected:return None
        _relative(manifest['target'])
        _relative(manifest['shell']['source'])
        pid=manifest['about']['packageId']
        if not isinstance(pid,str) or not pid.strip():raise ValueError('missing carrier packageId')
        for e in entries:
            _relative(e['source']);_relative(C.dest_rel(e))
    except (KeyError,TypeError,AttributeError,ValueError,C.ComposeError) as exc:
        raise CouldNotCompose('the committed composition manifest is unreadable: '+str(exc)) from exc
    return manifest


def _materialize(root,commit,manifest,destination):
    import judge_beside as J
    sources={e['source'] for e in C.composed_entries(manifest)}|{manifest['shell']['source']}
    scopes=['src/RimMandrake/'+source+'/' for source in sorted(sources)]
    blobs=J._payload_blobs(root,commit,'src/',scopes,D.shippable)
    if not blobs:raise CouldNotCompose('the commit has no composition source payload')
    batch=Path(destination).parent/'git-blobs.batch'
    ordered=sorted(blobs.items())
    with batch.open('wb') as output:
        result=subprocess.run(['git','-C',str(root),'cat-file','--batch'],
                              input=b''.join(blob+b'\n' for _,blob in ordered),stdout=output,stderr=subprocess.PIPE,
                              timeout=time_budget.CALL_S)
    if result.returncode:raise CouldNotCompose('the committed composition blobs could not be read: '+result.stderr.decode('utf-8','replace'))
    with batch.open('rb') as source:
        for rel,blob in ordered:
            header=source.readline().split()
            if len(header)!=3 or header[0]!=blob or header[1]!=b'blob':raise CouldNotCompose('a committed composition blob is unavailable: '+rel)
            try:size=int(header[2])
            except ValueError as exc:raise CouldNotCompose('a committed composition blob has no size') from exc
            if size<0:raise CouldNotCompose('a committed composition blob has an invalid size')
            target=Path(destination)/_relative(rel);target.parent.mkdir(parents=True,exist_ok=True)
            digest=hashlib.sha256() if len(blob)==64 else hashlib.sha1()
            digest.update(b'blob %d\0'%size)
            with target.open('wb') as output:
                left=size
                while left:
                    block=source.read(min(left,65536))
                    if not block:raise CouldNotCompose('a committed composition blob was cut: '+rel)
                    output.write(block);digest.update(block);left-=len(block)
            if digest.hexdigest().encode('ascii')!=blob:raise CouldNotCompose('a committed composition blob does not match its ID: '+rel)
            if source.read(1)!=b'\n':raise CouldNotCompose('a committed composition blob has no terminator')
    manifest_path=Path(destination)/C.MANIFEST_REL
    manifest_path.parent.mkdir(parents=True,exist_ok=True)
    manifest_path.write_text(json.dumps(manifest),encoding='utf-8')


@contextmanager
def payload(root,commit,mod,holds=(),manifest=None):
    manifest=manifest if manifest is not None else manifest_for(root,commit,mod)
    if manifest is None:raise CouldNotCompose('the judged commit does not compose '+mod)
    composed=None;source=None
    try:
        temporary=tempfile.TemporaryDirectory(prefix='judged-compose-',dir=C.scratch_dir())
    except (OSError,ValueError,TypeError) as exc:
        raise CouldNotCompose('the judged committed host could not be composed: '+str(exc)) from exc
    try:
        with temporary as temp_dir:
            try:
                source=Path(temp_dir)/'src';source.mkdir()
                _materialize(root,commit,manifest,source)
                target,composed,extra=C.build(str(source),D.tree,copy.deepcopy(list(holds)),log=lambda _:None)
                host={'folder':composed,'target':target,'pid':manifest['about']['packageId'],'holds':list(holds)+extra}
            except (OSError,ValueError,KeyError,TypeError,C.ComposeError,subprocess.SubprocessError) as exc:
                raise CouldNotCompose('the judged committed host could not be composed: '+str(exc)) from exc
            yield host
    finally:
        if source is not None:
            names={e['source'] for e in C.composed_entries(manifest)}|{manifest['shell']['source']}
            for name in names:D.forget(os.path.join(str(source),C.TIER_DIR,name))
        if composed:shutil.rmtree(os.path.dirname(composed),ignore_errors=True)
