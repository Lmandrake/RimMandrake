"""Test the shipped observation wrapper, not a replacement Walking decision."""
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent

class Tap(unittest.TestCase):
    def test_draw_tap_has_no_rng_read_or_state_write(self):
        source=(HERE/'Source/RM_HomeWalkTap.cs').read_text()
        for forbidden in ('Rand.Value','Rand.Range','PushState','PopState','StateCompressed'):
            self.assertNotIn(forbidden,source)
        self.assertIn('original(probability)',source)
        self.assertIn('NativeDraw(float value)',source)
        self.assertIn('stand.ToArray()',source)

    def test_native_observer_taps_actual_getter_and_kernel(self):
        source=(HERE/'Source/RM_HomeRoutesObservation.cs').read_text()
        self.assertIn('PropertyGetter(typeof(Rand),"Value")',source)
        self.assertIn('nameof(RM_FormsKernel.Walk)',source)
        self.assertIn('MapGenerator.PlayerStartSpotValid',source)
        self.assertIn('Scribe_Values.Look',source)
        self.assertNotIn('TickSweep(',source)
        self.assertNotIn('GaleOnset(',source)

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tap))
    print('home native tap worst=%d broken promises; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
