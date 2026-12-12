"""Render geometry checks; the owner and independent judge decide appearance."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parent))
import scene_options as scenes

class RoundTwoGeometry(unittest.TestCase):
    @staticmethod
    def fixture():
        base=Image.new("RGBA",(648,618),(100,100,100,255))
        d=ImageDraw.Draw(base)
        d.rectangle((0,312,69,332),fill=(220,120,40,255))
        d.rectangle((232,310,379,337),fill=(220,120,40,255))
        d.rectangle((538,312,647,332),fill=(220,120,40,255))
        pipe=Image.new("RGBA",(196,196))
        ImageDraw.Draw(pipe).rectangle((0,88,195,107),fill=(240,60,20,255))
        return base,pipe

    def render_fixture(self):
        base,pipe=self.fixture()
        with patch.object(scenes,"shot",return_value=base), patch.object(scenes,"pipe_tile",return_value=pipe):
            return base,scenes.pit_round_two()

    def test_pit_pipe_is_drawn_lower_and_old_crossing_is_removed(self):
        base,out=self.render_fixture()
        self.assertEqual(out.getpixel((300,322)),(100,100,100,255))
        self.assertNotEqual(out.getpixel((300,420)),base.getpixel((300,420)))
        self.assertGreater(out.getpixel((300,420))[0],out.getpixel((300,420))[1])
        self.assertEqual(out.getpixel((30,322)),base.getpixel((30,322)))
        self.assertEqual(out.getpixel((600,322)),base.getpixel((600,322)))

    def test_rendered_crossing_is_one_wall_depth_below_ground_collar(self):
        base,pipe=self.fixture()
        elbow=Image.new("RGBA",(114,71))
        d=ImageDraw.Draw(elbow)
        d.rectangle((0,0,85,20),fill=(220,120,40,255))
        d.rectangle((76,0,96,60),fill=(220,120,40,255))
        d.rectangle((64,55,112,64),fill=(80,200,240,255))
        with patch.object(scenes,"shot",return_value=base), patch.object(scenes,"pipe_tile",return_value=pipe), \
             patch.object(scenes,"render",return_value=elbow),patch.object(scenes,"quad",return_value=elbow), \
             patch.object(scenes,"piece_of",return_value=(elbow,10)):
            out=np.asarray(scenes.pit_round_two(True))
        collar_rows=np.nonzero(np.all(out[:,100:150,:3]==(80,200,240),axis=2))[0]
        self.assertGreater(len(collar_rows),0)
        ground_entry=float(np.median(collar_rows))
        pipe_rows=np.nonzero(out[:,300,0]>out[:,300,1]+40)[0]
        self.assertAlmostEqual(float(np.median(pipe_rows))-ground_entry,49,delta=2)

    def test_pockets_stay_inside_surface_rim_and_fit_pipe(self):
        base,out=self.render_fixture()
        for x0,x1 in ((220,232),(379,391)):
            self.assertTrue(np.array_equal(np.asarray(base)[:,x0:x1],np.asarray(out)[:,x0:x1]))
        for x0,y0,x1,y1 in scenes.rough_hole_bounds():
            self.assertGreaterEqual(x0,232)
            self.assertLessEqual(x1,379)
            self.assertLessEqual(x1-x0,19)
            self.assertLessEqual(y1-y0,30)
        self.assertGreater(scenes.PIT_PIPE_Y,scenes.COLLAR_ENTRY_Y+40)

    def test_pipe_disappears_behind_both_rough_wall_lips(self):
        _,out=self.render_fixture()
        # A continuous pipe is visible between cavities, but a rock lip occludes either cut end.
        center=out.getpixel((300,420))
        self.assertNotEqual(out.getpixel((scenes.PIT_RUN[0],420)),center)
        self.assertNotEqual(out.getpixel((scenes.PIT_RUN[1]-1,420)),center)
        left, right = scenes.rough_hole_bounds()
        span = np.asarray(out.crop((left[2], left[1], right[0], left[3])))
        pipe_columns = np.any(np.all(span == center, axis=2), axis=0)
        missing_columns = (np.flatnonzero(~pipe_columns) + left[2]).tolist()
        self.assertEqual(missing_columns, [], "Pipe interrupted between wall pockets")
        for box in scenes.rough_hole_bounds():
            crop=np.asarray(out.crop(box))[:,:,:3]
            self.assertGreater(np.ptp(crop.mean(axis=2)),20)

if __name__=="__main__": unittest.main()
