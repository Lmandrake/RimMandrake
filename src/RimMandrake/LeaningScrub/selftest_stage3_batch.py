"""Acceptance for sc_rollbug, sc_ruins, sc_camps, sc_route_observer and sc_scent.

The older FakeGame models pre-v2 scenes; each new scene has a separate scripted bridge
model here. Keeping the models separate does not exclude any existing scene or fault.
"""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
COMPONENTS = {
    'scene_rollbug': 'rollbug_autonomous_carrion_identity_and_consumption',
    'scene_ruins': 'ruins_characterization_only',
    'scene_camps': 'camps_characterization_only',
    'scene_route_observer': 'route_observer_reconstructs_and_rejects_corruption',
    'scene_scent': 'scent_autonomous_direction_and_controls',
}
SCENES = COMPONENTS.keys()


def main():
    tree=ast.parse((HERE/'validation.py').read_text())
    functions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    missing=SCENES-functions.keys()
    print(f'entry coverage worst={len(missing)} missing; limit=0; cases={len(SCENES)}; absent={sorted(missing)}',flush=True)
    if missing:return 1
    # Real suite registrations, rather than a function name that the driver can never reach.
    for name in SCENES:
        assert any(isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='chain'
                   and d.args and isinstance(d.args[0],ast.Constant) and d.args[0].value==name
                   for d in functions[name].decorator_list),name
    # Use the real loader from outside the mod directory: CLI-only sibling imports
    # can pass every standalone check yet make the landed bridge entries unrunnable.
    utils=HERE.parent/'Utils'
    expected = {name: [component] for name, component in COMPONENTS.items()}
    probe = f"""
import sys
sys.path[:0] = {[str(utils), str(utils/'modcheck')]!r}
from runner import load_validation
from suite import TestContext

expected = {expected!r}
actual = {{}}
for name, fn in load_validation({str(HERE)!r}).chains:
    if name in expected:
        context = TestContext(None, anchor=(0, 0))
        fn(context)
        actual[name] = [component.name for component in context.components]
assert actual == expected, (actual, expected)
"""
    with tempfile.TemporaryDirectory(prefix='leaningscrub-loader-') as tmp:
        p=subprocess.run([sys.executable,'-c',probe],cwd=tmp)
    if p.returncode:return 1
    for script in ('selftest_route_observer.py','selftest_check_injections.py',
                   'selftest_check_scent.py','selftest_check_rollbug.py'):
        p=subprocess.run([sys.executable,str(HERE/script)],cwd=HERE)
        if p.returncode:return 1
    p=subprocess.run([sys.executable,str(HERE/'validation.py'),'scene_route_observer'],cwd=HERE)
    if p.returncode:return 1
    print('stage3 batch worst=0 missing entries or undetected observation faults; limit=0; cases=5 deciders',flush=True)
    return 0


if __name__=='__main__':sys.exit(main())
