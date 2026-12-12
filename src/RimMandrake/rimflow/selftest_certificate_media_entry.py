"""Proven Python entry media scope; no game, model, media read or hydration."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import judge_certificate as J

ROOT=Path(__file__).resolve().parents[3]
LS='src/RimMandrake/LeaningScrub/validation.py'
CASES=0


def script(extra='',route='return helper()',main=None):
    return ('import sys\n'
            'def helper():\n    return 0\n'
            'def route():\n    '+route+'\n'
            'def image():\n    return open("Textures/plant.png", "rb").read()\n'+extra+'\n'
            'if __name__ == "__main__":\n    '+(main or 'sys.exit({"route": route, "image": image}[sys.argv[1]]())')+'\n')


class MediaEntry(unittest.TestCase):
    def reads(self,source,entry='route',command=None,reads=(),file='probe.py',helpers=None):
        global CASES
        CASES+=1
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/file).write_text(source)
            for name,text in (helpers or {}).items():(Path(folder)/name).write_text(text)
            return J.test_reads_media(folder,dict(file=file,entry=entry,command=command or 'python3 '+file+(' '+entry if entry else ''),reads=list(reads)))

    def test_protocol_capture_names_are_data_only_in_proven_pure_assertions(self):
        global CASES
        file='src/RimMandrake/LeaningScrub/selftest_ripple_range.py'
        self.assertFalse(J.test_reads_media(str(ROOT),dict(file=file,command='python3 '+file,reads=['src/RimMandrake/LeaningScrub/ripple_protocol.py'])));CASES+=1
        source='import unittest\nimport checker as P\nclass Case(unittest.TestCase):\n    def test_data(self):\n        self.assertTrue(P.check(["native.png"]))\n'
        pure='def check(values):\n    return bool(values) and all(isinstance(v,str) for v in values)\n'
        self.assertFalse(self.reads(source,entry=None,reads=['checker.py'],helpers={'checker.py':pure}))
        for body in ('def check(values):\n    return open(values[0],"rb").read()\n',
                     'from pathlib import Path\ndef check(values):\n    return Path(values[0]).read_bytes()\n',
                     'from PIL import Image\ndef check(values):\n    return Image.open(values[0])\n',
                     'import glob\ndef check(values):\n    return glob.glob(values[0])\n',
                     'def check(values):\n    return True\nopen("Textures/startup.png","rb")\n'):
            self.assertTrue(self.reads(source,entry=None,reads=['checker.py'],helpers={'checker.py':body}))
        self.assertTrue(self.reads(source,entry=None,helpers={'checker.py':pure}),'undeclared helper is not proven pure')
        self.assertTrue(self.reads(source.replace('self.assertTrue(P.check(["native.png"]))','open(P.check(["native.png"])[0],"rb")'),entry=None,reads=['checker.py'],helpers={'checker.py':pure}))
        self.assertTrue(self.reads(source.replace('import unittest','import checker as unittest'),entry=None,reads=['checker.py'],helpers={'checker.py':pure}))
        annotated='def image():\n    return open("Textures/startup.png","rb")\ndef check(values: image()):\n    return bool(values)\n'
        self.assertTrue(self.reads(source,entry=None,reads=['checker.py'],helpers={'checker.py':annotated}))
        shadow='def bool(values):\n    return open(values[0],"rb").read()\ndef check(values):\n    return bool(values)\n'
        self.assertTrue(self.reads(source,entry=None,reads=['checker.py'],helpers={'checker.py':shadow}))

    def test_actual_route_and_economy_entry_guards_are_not_image_readers(self):
        global CASES
        table=json.loads((ROOT/'design/concepts/LeaningScrub/version/test_table.json').read_text())
        for identity in ('sc_route_observer','sc_economy_observer'):
            row=table['tests'][identity];self.assertEqual(row['file'],LS)
            self.assertFalse(J.test_reads_media(str(ROOT),row),identity);CASES+=1
            with patch.object(J,'_probe_clone_without_media',return_value=J.probe_result.value(True)):
                self.assertIsNone(J.clone_media_refusal(str(ROOT),'LeaningScrub',tt=table,only_ids={identity}));CASES+=1

    def test_literal_cli_selects_only_its_entry_and_helpers(self):
        self.assertFalse(self.reads(script()))
        self.assertTrue(self.reads(script(),entry='image'))
        self.assertTrue(self.reads(script(route='return image()')))
        self.assertTrue(self.reads(script(extra='def layer():\n    return image()\n',route='return layer()')))

    def test_startup_and_definition_headers_are_not_omitted(self):
        self.assertTrue(self.reads(script(extra='image()\n')))
        self.assertTrue(self.reads(script(extra='def unused(value=image()):\n    pass\n')))
        self.assertTrue(self.reads(script(extra='START = "Textures/startup.png"\n')))

    def test_explicit_reads_or_command_always_refuse_media(self):
        self.assertTrue(self.reads(script(),reads=['Textures']))
        self.assertTrue(self.reads(script(),reads=['some/image.png']))
        self.assertTrue(self.reads(script(),command='python3 probe.py route --file Sounds/tone.ogg'))

    def test_unknown_and_dynamic_selection_stays_whole_file(self):
        for source,entry,command in (
            (script(main='sys.exit(globals()[sys.argv[1]]())'),'route',None),
            (script(route='return globals()["image"]()'),'route',None),
            (script(),'absent',None),
            (script(),'route','python3 probe.py image'),
            (script(),'route','python3 probe.py route; echo harmless'),
            ('def broken(:\n    "Textures/x.png"','route',None),
        ):self.assertTrue(self.reads(source,entry,command))

    def test_real_suite_dispatch_shape_and_unknown_registry_mutation(self):
        source=(ROOT/LS).read_text();tree=ast.parse(source)
        dispatcher=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_run_offline')
        driver=ast.get_source_segment(source,dispatcher)
        fixture=('import sys\nfrom modcheck import Suite\nsuite=Suite("Probe")\n'
                 '@suite.chain("route", offline=True)\ndef route(t):\n    return 0\n'
                 '@suite.chain("image", offline=True)\ndef image(t):\n    return open("Textures/plant.png", "rb").read()\n'+driver+'\n'
                 'if __name__ == "__main__":\n    sys.exit(_run_offline(sys.argv[1] if len(sys.argv)>1 else "route"))\n')
        self.assertFalse(self.reads(fixture))
        self.assertTrue(self.reads(fixture,entry='image'))
        self.assertTrue(self.reads(fixture.replace('fn = dict(suite.chains).get(name)','fn = globals()[name]')))
        self.assertTrue(self.reads(fixture.replace('suite=Suite("Probe")','suite=Suite("Probe")\nsuite.chains=[("route", image)]')))
        self.assertTrue(self.reads(fixture.replace('@suite.chain("route", offline=True)','@suite.chain("route")')))
        self.assertTrue(self.reads(fixture.replace('@suite.chain("image", offline=True)','@suite.chain("route", offline=True)')))
        self.assertTrue(self.reads(fixture.replace('@suite.chain("image", offline=True)','@suite.chain(sys.argv[1], offline=True)')))

    def test_non_python_media_scan_is_unchanged(self):
        self.assertTrue(self.reads('echo Textures/plant.png\n',file='probe.sh',command='bash probe.sh route'))


def t_entry_media_scope():
    return unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(MediaEntry))


def main():
    result=t_entry_media_scope()
    print('entry media scope worst='+str(len(result.failures)+len(result.errors))+' wrong classifications; limit=0; cases='+str(CASES))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
