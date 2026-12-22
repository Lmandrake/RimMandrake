PIL ImageDraw.floodfill does nothing and raises nothing on a read-only image (an image from Image.open or Image.fromarray); call .copy() first.
