"""python suitsheet.py out.jpg Paragon [Bulwark ...]: the four preview renders of each suit, one suit per row."""
import sys
from PIL import Image
S = sys.argv[2:]
o = Image.new("RGB", (4 * 480, 675 * len(S)))
for j, s in enumerate(S):
    for i, v in enumerate(("front", "three_quarter", "back", "head")):
        o.paste(Image.open(f"SourceArt/Hero/Preview_{s}_{v}.png").convert("RGB").resize((480, 675)), (i * 480, j * 675))
o.save(sys.argv[1])
