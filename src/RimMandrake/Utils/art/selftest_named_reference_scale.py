#!/usr/bin/env python3
"""An explicitly named, sized facing comparison remains beside its installed column."""
import hashlib
import tempfile
from pathlib import Path
import art_sheet as A


def named_sized_facing_keeps_its_scale_panel():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        picture=root/'north.png';picture.write_bytes(b'visible facing bytes')
        kept=root/'kept_original.png';kept.write_bytes(picture.read_bytes())
        sha=hashlib.sha256(picture.read_bytes()).hexdigest()
        named={'path':'north.png','label':'NEW ACCEPTED swimming north','size':{'drawSize':[1,1],'source':'exact XML slot'}}
        unnamed={'path':'north.png','size':named['size']}
        unsized={'path':'north.png','label':named['label']}
        refs=[named,unnamed,unsized,'north.png','kept_original.png']
        previous=A.L.REPO_ROOT
        try:
            A.L.REPO_ROOT=root
            dropped=A._reference_dupes({'reference_textures':refs},[{'north':sha}])
        finally:
            A.L.REPO_ROOT=previous
        assert named not in dropped, 'an installed north still needs its explicitly named true-scale comparison'
        assert unnamed in dropped and unsized in dropped and 'north.png' in dropped, 'ordinary duplicate references still drop'
        assert 'kept_original.png' not in dropped, 'an old kept comparison remains visible'
    print('PASS named_sized_facing_keeps_its_scale_panel')


if __name__=='__main__':
    named_sized_facing_keeps_its_scale_panel()
