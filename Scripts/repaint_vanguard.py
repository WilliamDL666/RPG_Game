"""Repaints the Vanguard mech's swatch atlas to match the hero: gunmetal-navy hull, silver plates, metal finish.

  python E:/RPG/Scripts/repaint_vanguard.py
  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/reimport_vanguard_textures.py"

T_Vanguard_D / _ORM are 4x4 grids of swatches (blender_build_vtol.py). Each recoloured cell is scaled channel by
channel toward its new value, so the scratches and wear painted into it survive. Originals are kept as *_orig.png.
"""
import os
import shutil

import numpy as np
from PIL import Image

SRC = "E:/RPG/SourceArt/Vanguard"
# cell index (row-major, 4x4): (new base colour, roughness 0-255, metallic 0-255)
REPAINT = {
    7: ((34, 44, 62), 82, 205),     # white hull plates -> gunmetal navy
    12: ((168, 174, 182), 66, 235),  # light grey -> polished silver
    9: ((86, 96, 112), 96, 195),     # pale blue-grey -> mid gunmetal
    13: ((86, 96, 112), 96, 195),
}


def load(name):
    path = os.path.join(SRC, name + ".png")
    orig = os.path.join(SRC, name + "_orig.png")
    if not os.path.exists(orig):
        shutil.copy(path, orig)
    return np.asarray(Image.open(orig).convert("RGB")).astype(np.float32), path


base, base_path = load("T_Vanguard_D")
orm, orm_path = load("T_Vanguard_ORM")
cell = base.shape[0] // 4
for index, (color, rough, metal) in REPAINT.items():
    y, x = divmod(index, 4)
    sl = (slice(y * cell, (y + 1) * cell), slice(x * cell, (x + 1) * cell))
    centre = base[y * cell + cell // 2, x * cell + cell // 2]
    base[sl] = base[sl] * (np.array(color, np.float32) / np.maximum(centre, 1.0))
    oc = orm[y * cell + cell // 2, x * cell + cell // 2]
    orm[sl][..., 1] = orm[sl][..., 1] * (rough / max(oc[1], 1.0))
    orm[sl][..., 2] = orm[sl][..., 2] * (metal / max(oc[2], 1.0))
Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).save(base_path)
Image.fromarray(np.clip(orm, 0, 255).astype(np.uint8)).save(orm_path)
print("repainted cells", sorted(REPAINT))
