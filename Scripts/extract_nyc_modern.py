"""Extracts the modern New York City pack (NewYorkCity folder) into Content, as the pack's own note says: unchanged."""
import os, zipfile
ZIP = "E:/RPG/New York City.zip"
OUT = "E:/RPG/Content/"
z = zipfile.ZipFile(ZIP)
members = [i for i in z.infolist() if i.filename.startswith("NewYorkCity/") and not i.filename.endswith("/")]
done = 0
for i, info in enumerate(members):
    dst = OUT + info.filename
    if os.path.exists(dst) and os.path.getsize(dst) == info.file_size:
        continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with z.open(info) as src, open(dst, "wb") as f:
        while True:
            chunk = src.read(1 << 22)
            if not chunk:
                break
            f.write(chunk)
    done += 1
    if i % 100 == 0:
        print("%d/%d" % (i, len(members)), flush=True)
print("done: %d written, %d total" % (done, len(members)))
