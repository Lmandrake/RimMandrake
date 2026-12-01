"""Steam creation lag is not a game exit; use the declared process-start budget."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from northstar_driver import live_session as L

class Clock:
    def __init__(self): self.t=0
    def now(self): return self.t
    def sleep(self,n): self.t+=n

c=Clock()
with patch.object(L,'running',side_effect=lambda:c.t>=45):
    assert L.wait_for_process(180,c.now,c.sleep)
    assert c.t==45, c.t
print('PASS Steam may create its process after the old 20-second abort')
c=Clock()
with patch.object(L,'running',return_value=False):
    assert not L.wait_for_process(7,c.now,c.sleep)
    assert c.t==7, c.t
print('PASS process creation wait stops at its absolute budget')
c=Clock()
with patch.object(L,'running',return_value=True):
    assert L.wait_for_process(180,c.now,c.sleep)
    assert c.t==0
print('PASS an already-created process is immediately ready for the bridge wait')

with patch.object(L, "running", return_value=True), patch.object(L.game_instance, "stop", return_value=(1, "taskkill failed")), \
        patch.object(L.time, "sleep", side_effect=AssertionError("waited after a refused stop")):
    try:
        L.stop_game()
    except SystemExit as exc:
        assert "taskkill failed" in str(exc)
    else:
        raise AssertionError("stop failure passed")

cmd = ["--mod", "Fixture", "--tier", "fixture", "--plan", "fixture.py", "--deploy-mod", "Fixture"]
with patch.object(sys, "argv", ["live_session.py", *cmd]), patch.object(L, "own_hold", return_value=True), \
        patch.object(L, "stop_game"), patch.object(L.glob, "glob", return_value=["saved"]), \
        patch.object(L, "sh", side_effect=[(0, "held"), (0, "composed"), (1, "deploy failed")]), \
        patch.object(L, "launch_and_wait", side_effect=AssertionError("launched after failed deploy")):
    try:
        L.main()
    except SystemExit as exc:
        assert "deploy failed" in str(exc)
    else:
        raise AssertionError("failed deploy passed")
print("PASS stop and deploy failures cannot start a proof")
