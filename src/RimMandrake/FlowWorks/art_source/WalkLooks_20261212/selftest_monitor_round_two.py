"""One reusable animation maps into every housing without drawing new frames."""
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import monitor_options as M

class SharedMonitorScreens(unittest.TestCase):
    def test_one_screen_animation_serves_every_body(self):
        # Identity matters: one shared pixel animation, not four hand-drawn substitutes.
        for state in ("normal", "undersupply", "oversupply", "warning"):
            screens=M.screen_bank(state,0.3)
            for look in range(4):
                im=M.console(look,state,0.3)
                for p,box in zip(screens,M.SCREEN_RECTS[look]):
                    x0,y0,x1,y1=box
                    expected=p.resize((x1-x0,y1-y0),M.Image.Resampling.LANCZOS)
                    self.assertTrue(np.array_equal(np.array(expected),np.array(im.crop(box))))

    def test_alarm_animation_changes_without_moving_machine(self):
        a=np.array(M.console(1,"warning",0.0)); b=np.array(M.console(1,"warning",0.8))
        changed=np.any(a!=b,axis=2)
        x0, y0, x1, y1 = M.SCREEN_RECTS[1][2]
        self.assertTrue(changed[y0:y1, x0:x1].any(), "The warning alarm must blink")
        inside=np.zeros(changed.shape,bool)
        for x0,y0,x1,y1 in M.SCREEN_RECTS[1]: inside[y0:y1,x0:x1]=True
        self.assertFalse(changed[~inside].any())

if __name__=="__main__": unittest.main()
