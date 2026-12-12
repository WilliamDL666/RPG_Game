"""Extracts only Content/NYC1950 from the 1950s NYC megapack zip into this project's Content folder."""
import os, zipfile, sys
ZIP = "E:/RPG/1950s NYC Environment Megapack ( Modular with Interiors and Characters).zip"
PRE = "1950s NYC Environment Megapack ( Modular with Interiors and Characters)/NYCEnvironmentMegapa/Content/NYC1950/"
OUT = "E:/RPG/Content/NYC1950/"
z = zipfile.ZipFile(ZIP)
members = [n for n in z.namelist() if n.startswith(PRE) and not n.endswith("/")]
for i, n in enumerate(members):
    dst = OUT + n[len(PRE):]
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with z.open(n) as src, open(dst, "wb") as f:
        while True:
            chunk = src.read(1 << 22)
            if not chunk:
                break
            f.write(chunk)
    if i % 400 == 0:
        print("%d/%d" % (i, len(members)), flush=True)
print("done %d files" % len(members))
