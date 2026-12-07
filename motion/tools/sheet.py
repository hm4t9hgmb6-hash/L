"""Planche contact : une vignette par image, 4 colonnes (temps), une ligne par mesure."""
import sys, glob, os
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
th = int(sys.argv[4]) if len(sys.argv) > 4 else 340
files = sorted(glob.glob(os.path.join(src, '*.png')), key=lambda f: float(os.path.basename(f)[2:-4]))
im0 = Image.open(files[0]); tw = int(th * im0.width / im0.height)
rows = (len(files) + cols - 1) // cols
sheet = Image.new('RGB', (cols * (tw + 8) + 8, rows * (th + 30) + 8), (40, 36, 33))
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    t = float(os.path.basename(f)[2:-4])
    im = Image.open(f).convert('RGB').resize((tw, th), Image.LANCZOS)
    x, y = 8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + 30)
    sheet.paste(im, (x, y + 22))
    b = int(t // 0.5)
    d.text((x + 2, y + 4), f'{b // 4 + 1}.{b % 4 + 1}   t={t:.2f}s', fill=(240, 235, 228))
sheet.save(out)
print(out, sheet.size)
