"""findviews.py: where on the planet one look down shows the most biomes"""
import pickle, numpy as np
W = pickle.load(open('world.pkl', 'rb')); V = np.asarray(W['vec']); b = np.array(W['biome'], object); C = pickle.load(open('cam0.pkl', 'rb')); print(C)
sea = {'RM_TheScald', 'RM_TwilightSea', 'RM_GreySea', 'RM_TheChill'}; left = set(b)-sea-{'RM_FeverWood', 'RM_Greentide', 'RM_Contagion', 'RM_Webwork'}
for k in range(6):
    best = max(range(0, len(V), 7), key=lambda t: sum(min((b[V@V[t] > np.cos(.17)] == x).sum(), 25) for x in left)); m = V@V[best] > np.cos(.17); s = {x: int((b[m] == x).sum()) for x in left}; print(best, round(float(W['lat'][best]), 1), round(float(W['lon'][best]), 1), {x: n for x, n in s.items() if n}); left -= {x for x, n in s.items() if n >= 20}
    if not left: break
print('left', left)
