"""One repair for a random cast colonist whose backstory disables what a scene needs.

A cast colonist's backstory can disable the skill or work type a scene needs (Steve1, 2026-12-13: ChildStar74 disabled
Hauling; another cast pawn had Plants disabled; the ripple observer had Hunting disabled). The scene needs an ordinary
worker, not that backstory: swap to two vanilla backstories that disable no work, retry once, and keep the swap as
evidence. A trait or gene lock survives the swap and stays a refusal.
"""
# Two vanilla backstories that disable no work type (measured on Steve1, 2026-12-13: Hauling readBack 1 after the swap).
ABLE=dict(childhood='UrbworldUrchin61',adulthood='Colonist97')


def disabled(tool,args,reply):
    if not isinstance(reply,dict) or reply.get('success') is not False:return False
    if tool=='jawa/set_pawn_skill':return 'TOTALLY DISABLED' in str(reply.get('message',''))
    if tool=='jawa/set_work_priority':return args.get('workType') in ((reply.get('details') or {}).get('disabledWorkTypes') or [])
    return False


def look(port,session,tool,args):
    """session._look(tool, **args), repaired once when the refusal is a disabled skill or work type; the swap is
    appended to port.capability_fixes."""
    reply=session._look(tool,**args)
    if not disabled(tool,args,reply):return reply
    pawn=args.get('pawn') or args.get('pawnId')
    story=session._look('jawa/set_pawn_backstory',pawn=pawn,**ABLE)
    retry=session._look(tool,**args)
    port.capability_fixes=getattr(port,'capability_fixes',[])+[dict(pawn=pawn,tool=tool,refused=reply,backstory=story,retry_success=retry.get('success') if isinstance(retry,dict) else None)]
    return retry
