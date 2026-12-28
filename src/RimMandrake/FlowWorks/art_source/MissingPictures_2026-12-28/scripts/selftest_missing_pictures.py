"""Offline regressions for the art scripts, using disposable images and jobs."""
import glob
import importlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

HERE = Path(__file__).resolve().parent
SPRITE = Image.new('RGBA', (512, 512), (200, 150, 50, 255))


class ArtScripts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for source in HERE.iterdir():
            if source.suffix in ('.py', '.sh'):
                shutil.copy2(source, self.root)
        sys.path.insert(0, str(self.root))
        self.addCleanup(sys.path.remove, str(self.root))
        for name in ('finish', 'align', 'rows', 'rows2', 'rows7'):
            self.addCleanup(sys.modules.pop, name, None)

    def png(self, name, im=SPRITE):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        im.save(target)
        return target

    def run_python(self, script, *args):
        with patch.object(sys, 'argv', [script, *map(str, args)]):
            return runpy.run_path(str(self.root / script), run_name='__main__')

    def shell(self, script, *args):
        return subprocess.run(
            ['bash', str(self.root / script), *args], capture_output=True,
            text=True, env={**os.environ, 'PATH': f"{self.root}:{os.environ['PATH']}"}
        )

    def fake_python(self, body):
        exe = self.root / 'python3'
        exe.write_text('#!/bin/bash\n' + body)
        exe.chmod(0o755)

    def test_align_larger_reference(self):
        align = importlib.import_module('align')
        for name, box in [('old.png', (48, 30, 208, 230)), ('new.png', (68, 50, 188, 210))]:
            im = Image.new('RGBA', (256, 256))
            im.paste((100, 100, 100, 255), box)
            self.png(name, im)
        with patch.multiple(align, T=str(self.root) + '/', W=str(self.root) + '/'):
            align.one(['new.png'], 'old')
        with Image.open(self.root / 'new.png') as result:
            # Measure the solid silhouette, excluding the Lanczos fringe.
            box = result.getchannel('A').point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
        self.assertGreaterEqual(box[3] - box[1], 200)
        self.assertEqual(box[3], 230)

    def test_all_stops_after_align_fails(self):
        self.fake_python('echo "$1"; if [ "$1" = align.py ]; then exit 7; fi\n')
        result = self.shell('all.sh')
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.stdout.splitlines(), ['finish.py', 'fire.py', 'align.py'])

    def test_blue_without_sample_preserves_color(self):
        root = 'final/Textures/RimMandrake/FlowWorks/Machines/Modern/'
        target = self.png(root + 'RM_PipeAdapter_Chemfuel.png', Image.new('RGBA', (4, 4), (220, 120, 20, 255)))
        ref = self.png('pump.png', Image.new('RGBA', (4, 4), (80, 140, 200, 255)))
        with patch('PIL.Image.open', side_effect=self.redirect_pump(ref)):
            self.run_python('blue.py')
        self.assertEqual(Image.open(target).getpixel((0, 0)), (220, 120, 20, 255))

    def redirect_pump(self, ref):
        real_open = Image.open
        return lambda path, *a, **kw: real_open(ref if str(path).endswith('/RM_LiquidPump.png') else path, *a, **kw)

    def test_elbow_output_only(self):
        out = self.root / 'elbows.png'
        with patch('PIL.Image.open', return_value=SPRITE.copy()):
            self.run_python('elbow_look.py', out)
        self.assertTrue(out.is_file())

    def test_finish_residue_source_provenance_and_fallback(self):
        source = self.png('source.png')
        for override in (True, False):
            with self.subTest(override=override):
                def renders(path):
                    if 'fwpic_ResidueSkin_b_r3_source_' in path or (
                        override and 'fwpic_ResidueSkin_c_r2_source_' in path
                    ):
                        return [str(source)]
                    return []
                with patch.object(glob, 'glob', side_effect=renders):
                    self.run_python('finish.py')
                job = json.loads((self.root / 'final/index.json').read_text())['ResidueSkin_b']['job']
                self.assertEqual(job, 'fwpic_ResidueSkin_c_r2' if override else 'fwpic_ResidueSkin_b_r3')

    def test_fire_creates_preview_directory(self):
        for look in ('Industrial', 'Modern', 'Futuristic'):
            (self.root / 'final/Textures/RimMandrake/FlowWorks/Machines' / look).mkdir(parents=True)
        with patch('PIL.Image.open', side_effect=lambda *_: SPRITE.copy()):
            self.run_python('fire.py')
        self.assertTrue((self.root / 'judge/G1.png').is_file())

    def test_got_reports_no_finished_jobs(self):
        with patch.object(glob, 'glob', return_value=[]):
            with self.assertRaisesRegex(SystemExit, 'PoweredStill_Modern_r6'):
                self.run_python('got.py', self.root / 'got.png', 180, 1, 'PoweredStill_Modern_r6')

    def test_jsheet_fits_wrapped_zoom_bands(self):
        self.png('final/Textures/east.png', Image.new('RGBA', (192, 448), (255, 0, 0, 255)))
        (self.root / 'final/index.json').write_text(json.dumps({'east': {'file': 'east.png', 'cells': 1.5}}))
        out = self.root / 'judge.png'
        self.run_python('jsheet.py', out, 1, 180, *(['east'] * 4))
        with Image.open(out) as sheet:
            red = sum(pixel == (255, 0, 0) for pixel in sheet.crop((0, 800, 180, sheet.height)).getdata())
        self.assertEqual(red, 4 * (96 * 224 + 48 * 112))

    def queue(self, script):
        (self.root / 'boards').mkdir(exist_ok=True)
        opened = []
        def picture(path):
            opened.append(str(path))
            return SPRITE.copy()
        def renders(pattern):
            return [pattern.replace('*', 'fixture')]
        with patch('PIL.Image.open', side_effect=picture), patch.object(glob, 'glob', side_effect=renders):
            self.run_python(script)
        return opened

    def assert_oversize(self, script, *ids):
        self.queue(script)
        jobs = json.loads((self.root / f'{script[:-3]}_def.json').read_text())
        reasons = {job['id']: job.get('oversize_reason') for job in jobs}
        self.assertEqual([bool(reasons[f'fwpic_{i}']) for i in ids], [True] * len(ids))

    def test_rows_preserves_base_oversize_reasons(self):
        self.assert_oversize('rows.py', 'FueledStill_Modern', 'PumpingStation_Kludged')

    def test_rows2_uses_facing_width(self):
        self.queue('rows2.py')
        jobs = json.loads((self.root / 'rows2_def.json').read_text())
        widths = {job['id']: job['drawsize'] for job in jobs}
        self.assertEqual(widths['fwpic_IceMelter_Industrial_east'], 1.5)
        self.assertEqual(widths['fwpic_IceMelter_Industrial_north'], 3.5)

    def test_rows4_preserves_redraw_oversize_reasons(self):
        self.assert_oversize('rows4.py', 'PumpingStation_Kludged_r2', 'PumpingStation_Repaired_r2')

    def test_rows8_preserves_redraw_oversize_reason(self):
        self.assert_oversize('rows8.py', 'PumpingStation_Kludged_r3')

    def test_rows9_uses_a_predecessor(self):
        opened = self.queue('rows9.py')
        modern = [Path(path).parent.name for path in opened if '/fwpic_PoweredStill_Modern_r' in path]
        self.assertEqual(modern, ['fwpic_PoweredStill_Modern_r4'])

    def test_judge_does_not_print_stale_answer_on_failure(self):
        judge = self.root / 'judge'
        judge.mkdir()
        (judge / 'ask.md').write_text('Judge prompt\n')
        (judge / 'ans_G1.md').write_text('STALE ANSWER\n')
        self.fake_python('echo "judge failed"; exit 9\n')
        result = self.shell('runjudge.sh', 'G1', 'Still fire', 'G1')
        self.assertEqual(result.returncode, 9)
        self.assertNotIn('STALE ANSWER', result.stdout)

    def test_tint_creates_preview_directory(self):
        with patch('PIL.Image.open', side_effect=lambda *_: SPRITE.copy()):
            self.run_python('tint.py')
        self.assertTrue((self.root / 'judge/D2.png').is_file())


if __name__ == '__main__':
    unittest.main()
