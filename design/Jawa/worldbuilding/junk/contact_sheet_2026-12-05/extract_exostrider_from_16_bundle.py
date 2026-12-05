import UnityPy, sys, os
env = UnityPy.load(sys.argv[1])
n = 0
for path, obj in env.container.items():
    if "exostrider" in path.lower() and obj.type.name == "Texture2D":
        d = obj.read()
        out = os.path.join(sys.argv[2], os.path.splitext(os.path.basename(path))[0] + ".png")
        d.image.save(out); n += 1; print(path, d.image.size)
print("extracted", n)
