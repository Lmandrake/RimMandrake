"""looks_colour.py: the mean colour of each biome in each look. Orbit reads it from the text of the drawing (drawtexts.LAND); this table changes single ones."""
import re
from drawtexts import LAND
OWN = {'Orbit': {'RM_LongShade': (136, 111, 82), 'RM_FloodedCanyon': (158, 108, 80), 'RUT_Umbra': (40, 50, 57), 'RM_WeepingStones': (160, 148, 127), 'RM_FeverWood': (64, 68, 40), 'RM_BlueDesert': (84, 126, 158),
 'RM_GelatinousSlime': (112, 121, 72), 'RM_Abyss': (47, 44, 53), 'RM_TheSump': (60, 48, 38), 'RM_Cauldron': (58, 68, 66), 'RM_Pyrelands': (140, 113, 68), 'RM_Miasma': (112, 107, 66), 'RM_RustCathedral': (110, 71, 53), 'RM_Webwork': (55, 74, 64), 'RM_TheRot': (146, 138, 148), 'RM_SleepingIce': (180, 178, 172)},
       'Relief': {'RM_Miasma': (112, 122, 62), 'RM_Greentide': (98, 136, 78), 'RM_Webwork': (66, 112, 104)}, 'Chart': {'RM_Webwork': (92, 124, 110)},
       'LowSun': {'RM_Contagion': (118, 52, 50), 'RM_TheRot': (142, 124, 126), 'RM_SleepingIce': (178, 168, 160)}}
PULL = {'Orbit': .75, 'LowSun': .75, 'Relief': .75, 'Chart': .75}
CALM = {'Orbit': (.8, 1.)}                                          # share of the drawing's colour strength and of its contrast that stays
CALM_ONE = {('Relief', 'RM_TheRot'): (.8, .7), ('Chart', 'RM_TheRot'): (.9, .8), ('Relief', 'RM_FeverWood'): (.9, 1.1), ('Relief', 'RM_Greentide'): (.75, .85), ('Relief', 'RM_Miasma'): (.9, .9), ('LowSun', 'RM_Greentide'): (.75, .8), ('LowSun', 'RM_Wastes'): (.9, .7), ('LowSun', 'RM_LeaningScrub'): (.9, .8), ('LowSun', 'RM_TheRot'): (.8, .65), ('LowSun', 'RM_SleepingIce'): (.7, .7), ('Orbit', 'RM_TheRot'): (.85, .68), ('LowSun', 'RM_Contagion'): (.8, .85), ('LowSun', 'RM_FloodedCanyon'): (.8, .85), ('Orbit', 'Hills'): (1., 1.35), ('Orbit', 'Mountains'): (1., 1.), ('Orbit', 'RM_RustCathedral'): (.8, .85), ('Orbit', 'RM_GelatinousSlime'): (.72, .8), ('Orbit', 'RM_BlueDesert'): (.8, .85), ('Orbit', 'RM_WeepingStones'): (.8, .85), ('Orbit', 'RM_LeaningScrub'): (.9, .8)}
KEEP = {'Orbit': {'RM_Greentide', 'RM_Contagion', 'RM_Stillsand', 'RM_Rockland'},
        'LowSun': {'Hills', 'Mountains'}}   # masters of the first trial that the live judge preferred (copied from ship/sat and ship/lowsun): finish_tex.py leaves them alone
WASH = {('Relief', 'RM_TheRot'): 3., ('Relief', 'RM_FeverWood'): 4., ('Relief', 'RM_Greentide'): 4., ('Relief', 'RM_Miasma'): 3.}   # px of blur over single crowns or caps: they stay as soft dabs of paint
def calm(look, n): return CALM_ONE.get((look, n), CALM.get(look, (1., 1.)))
def rgb(look, n):
    """the mean colour of a biome in a look: the colour of Orbit, seen in the light or in the paint of the look; None = no biome"""
    m = re.search(r'average colour about #(\w{6})', LAND.get(n, ''))
    if n in OWN.get(look, {}): return OWN[look][n]
    if not m: return None
    c = OWN['Orbit'].get(n) or tuple(int(m[1][i:i+2], 16) for i in (0, 2, 4))
    if look == 'Orbit': return c
    g = sum(c)/3; sat, paint, k, light = LIGHT[look]; return tuple(round(min(255, max(0, (g+(v-g)*sat)*l*(1-k)+p*k))) for v, l, p in zip(c, light, paint))
# colour strength, the paint or paper that shines through, its share, the light on each channel
LIGHT = {'LowSun': (1.05, (255, 170, 100), .02, (1.03, .95, .88)), 'Relief': (1.35, (244, 232, 210), .16, (1.02, 1., 1.)), 'Chart': (1.0, (222, 202, 160), .30, (1., .98, .92))}
def colour(look, n):
    """-> (r, g, b) or None, and the share of the way that the drawing moves to it"""
    c = rgb(look, n); return (None, 0) if c is None else (c, .9 if n in OWN.get(look, {}) else PULL[look])
