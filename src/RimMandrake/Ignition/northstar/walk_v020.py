"""walk_v020.py -- what the Ignition 0.2.0 walk members share (walk_turn_north.py stages them beside the 0.1.0 stations).

The walk save is kept at clock +600 (walk_turn_north.EARLY_LOOK). A scene's act that comes after that tick never reaches
the save: the user plays the save forward himself. So each walk member stages its ground, and its triggers are in-game
fixtures timed to act just before the save (a DeclaredIgniter acts 300 ticks after it is placed: make_fixture_defs.py),
or the user starts them with Dev mode at the station. A walk member places no wind fixture of its own: the map has one
wind, the latest registered forcing wins it (Source/Game/Wind.cs), and the whole-fire station needs the turn north at
+1500 (RM_IgnitionFixture_WindScript_TurnNorth). A walk member decides no rows: the walk is not a test of any bar
(its readings are diagnostics in the run's readings.json).
"""
SAVE_AT = 600        # walk_turn_north.EARLY_LOOK["tick"]
IGNITER_DELAY = 300  # RM_IgnitionFixture_DeclaredIgniter: {"delay": 300, "dx": 1, "dz": 0}
LIGHT_AT = 590       # the fires the walk lights itself take 10 ticks before the save: he loads them burning


class Clock(object):
    """The member's own tick count, so each act is placed at an absolute walk tick."""

    def __init__(self, K, s):
        self.K, self.s, self.now = K, s, 0

    def to(self, tick):
        if tick > self.now:
            self.K.play(self.s, tick - self.now)
            self.now = tick
        return self.now
