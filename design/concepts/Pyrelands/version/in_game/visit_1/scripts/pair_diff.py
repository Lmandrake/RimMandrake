"""Pixel difference of a blind pair's A and B (python.exe: PIL lives on Windows). Prints mean |A-B| per channel and the
count of pixels differing by more than 24 in any channel."""
import sys
from PIL import Image, ImageChops, ImageStat
for d in sys.argv[1:]:
    a = Image.open(d + "/A.png").convert("RGB"); b = Image.open(d + "/B.png").convert("RGB")
    df = ImageChops.difference(a, b); st = ImageStat.Stat(df)
    m = df.convert("L").point(lambda v: 255 if v > 24 else 0)
    print(d, a.size, "mean diff", [round(x, 1) for x in st.mean], "pixels >24:", m.histogram()[255])
