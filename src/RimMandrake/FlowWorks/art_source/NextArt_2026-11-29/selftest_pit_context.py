#!/usr/bin/env python3
"""A kept pit context covers the same 3x4 cells as edge-tell options, using 12 one-cell tiles."""
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import g3_render as R


def main():
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'cover.png'
        tile=Image.new('RGBA',(8,8),(180,20,20,255))
        for x in range(3,5):
            for y in range(3,5):tile.putpixel((x,y),(20,20,180,255))
        tile.save(path)
        ground=lambda kind,w,h: Image.new('RGBA',(w*R.PPC,h*R.PPC),(70,60,50,255))
        human=lambda: (Image.new('RGBA',(1,1),(0,0,0,0)),1,0)
        with patch.object(R,'ground',ground),patch.object(R,'human',human):
            shown=R.pit_panel('soil',None,cover=path)
            assert shown.size==(5*R.PPC,6*R.PPC)
            for x in range(1,4):
                for y in range(1,5):
                    c=shown.getpixel((round((x+.5)*R.PPC),round((y+.5)*R.PPC)))
                    assert c[2]>c[0],f'one-cell texture missing at{x},{y}: {c}'
            assert shown.getpixel((R.PPC//2,R.PPC//2))==(70,60,50,255)
            assert shown.getpixel((4*R.PPC+R.PPC//2,2*R.PPC))==(70,60,50,255)
            untouched=R.pit_panel('soil',None)
            assert untouched.getpixel((2*R.PPC,2*R.PPC))==(70,60,50,255)

            # Restore the expected footprint so any spill into the margins is visible.
            footprint = (R.PPC, R.PPC, 4 * R.PPC, 5 * R.PPC)
            shown.paste(untouched.crop(footprint), footprint)
            assert shown == untouched, "cover extends outside the 3x4 region"
    print('PASS kept region uses 12 original one-cell tiles; ordinary uncovered scene stays unchanged')
    return 0


if __name__=='__main__':raise SystemExit(main())
