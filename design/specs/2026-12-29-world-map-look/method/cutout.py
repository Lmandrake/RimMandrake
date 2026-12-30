"""cutout.py: the real alpha of a drawn sheet; a ground that came back near one flat colour is cut away from the border inwards"""
import cv2, numpy as np
def alpha_of(path):
    a = cv2.imread(path, -1); rgb = a[..., :3].astype(np.float32)
    al = (a[..., 3] if a.shape[2] == 4 else np.full(a.shape[:2], 255, np.uint8)).astype(np.float32)
    c = np.array([al[4, 4], al[4, -5], al[-5, 4], al[-5, -5]])
    if c.max() > 20:
        bg = np.median(np.stack([rgb[4, 4], rgb[4, -5], rgb[-5, 4], rgb[-5, -5]]), 0); near = (np.abs(rgb-bg).max(-1) < 34).astype(np.uint8)
        _, l, _, _ = cv2.connectedComponentsWithStats(near, connectivity=4); edge = set(np.unique(np.r_[l[0], l[-1], l[:, 0], l[:, -1]]))-{0}
        fg = 1-np.isin(l, list(edge)).astype(np.uint8); fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); fg = cv2.erode(fg, np.ones((5, 5), np.uint8)).astype(np.float32)
        al = np.clip((cv2.GaussianBlur(fg, (0, 0), 3)*255-90)*1.6, 0, 255); f = (fg > 0).astype(np.float32)
        num = cv2.GaussianBlur(rgb*f[..., None], (0, 0), 6); den = cv2.GaussianBlur(f, (0, 0), 6)[..., None]; rgb = np.where(f[..., None] > 0, rgb, num/np.maximum(den, 1e-3))
    return np.dstack([np.clip(rgb, 0, 255), al])
