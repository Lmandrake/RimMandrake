#!/usr/bin/env python3
"""smother_claim: interruption between component scopes cannot leak the proof clock."""
import contextlib
import io
import selftest_leaningscrub as M

def main():
    bad=[]
    for phase in ('after_setup','before_claim'):
        game=M.Fake();t=M.TestContext(game,anchor=(100,100));raised=False;triggered=False
        original=M.V._comp
        @contextlib.contextmanager
        def component(context,name,**kw):
            nonlocal triggered
            if phase=='before_claim' and name=='smother_claims_stands':
                triggered=True;raise KeyboardInterrupt('between setup and claim')
            with original(context,name,**kw) as inner:yield inner
            if phase=='after_setup' and name=='smother_site_ready':
                triggered=True;raise KeyboardInterrupt('after setup component returned')
        M.V._comp=component
        try:
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):M.V.smother_chain(t)
        except KeyboardInterrupt:raised=True
        finally:M.V._comp=original
        if not triggered or not raised or game.proof_clock_scale!=1.0:bad.append((phase,triggered,raised,game.proof_clock_scale))
    print('smother proof clock worst=%d leaked/cancelled restores; limit=0; cases=2'%len(bad))
    for b in bad:print('FAIL',b)
    return int(bool(bad))
if __name__=='__main__':raise SystemExit(main())
