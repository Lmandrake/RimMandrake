"""looks_colour.py: the mean colour of each biome in each look. Orbit reads it from the text of the drawing (drawtexts.LAND); this table changes single ones."""
import re
from drawtexts import LAND
OWN = {'Orbit': {'RM_LongShade': (136, 111, 82), 'RM_FloodedCanyon': (158, 108, 80), 'RUT_Umbra': (40, 50, 57), 'RM_WeepingStones': (160, 148, 127), 'RM_FeverWood': (64, 68, 40), 'RM_BlueDesert': (84, 126, 158),
 'RM_GelatinousSlime': (112, 121, 72), 'RM_Abyss': (47, 44, 53), 'RM_TheSump': (60, 48, 38), 'RM_Cauldron': (58, 68, 66), 'RM_Pyrelands': (140, 113, 68), 'RM_Miasma': (112, 107, 66), 'RM_RustCathedral': (110, 71, 53), 'RM_Webwork': (55, 74, 64), 'RM_TheRot': (146, 138, 148), 'RM_SleepingIce': (180, 178, 172)}}
PULL = {'Orbit': .75}
CALM = {'Orbit': (.8, 1.)}                                          # share of the drawing's colour strength and of its contrast that stays
CALM_ONE = {('Orbit', 'Hills'): (1., 1.35), ('Orbit', 'Mountains'): (1., 1.), ('Orbit', 'RM_RustCathedral'): (.8, .85), ('Orbit', 'RM_TheRot'): (.85, .68), ('Orbit', 'RM_GelatinousSlime'): (.72, .8), ('Orbit', 'RM_BlueDesert'): (.8, .85), ('Orbit', 'RM_WeepingStones'): (.8, .85), ('Orbit', 'RM_LeaningScrub'): (.9, .8)}
KEEP = {'Orbit': {'RM_Greentide', 'RM_Contagion', 'RM_Stillsand', 'RM_Rockland'},
        'LowSun': {'RM_FeverWood', 'RM_Greentide', 'RM_Contagion', 'RM_Stillsand', 'RM_Rockland', 'Hills', 'Mountains'}}   # masters of the first trial, passed by the judge: finish_tex.py leaves them alone
def calm(look, n): return CALM_ONE.get((look, n), CALM.get(look, (1., 1.)))
def colour(look, n):
    """-> (r, g, b) or None, and the share of the way that the drawing moves to it"""
    if n in OWN.get(look, {}): return OWN[look][n], .9
    m = re.search(r'average colour about #(\w{6})', LAND.get(n, ''))
    if look != 'Orbit' or not m: return None, 0
    return tuple(int(m[1][i:i+2], 16) for i in (0, 2, 4)), PULL[look]
