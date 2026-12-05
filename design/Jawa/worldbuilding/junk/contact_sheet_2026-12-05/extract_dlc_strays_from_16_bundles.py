import UnityPy, sys, os
keys = ("rustedopencontainer", "ancienttoxifiergenerator", "ancientbandnode", "furniture/drape", "ancientsecuritycrate_")
for b in sys.argv[2:]:
    env = UnityPy.load(b)
    for path, obj in env.container.items():
        if obj.type.name == "Texture2D" and any(k in path.lower() for k in keys):
            d = obj.read()
            d.image.save(os.path.join(sys.argv[1], os.path.splitext(os.path.basename(path))[0] + ".png")); print(path)
