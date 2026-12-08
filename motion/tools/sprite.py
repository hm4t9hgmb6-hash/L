"""Planche d'images du sac qui court, tirée du GIF d'origine.

    python3 sprite.py source.gif sortie.png sortie_petite.png

Toutes les images sont recadrées dans la même boîte, centrée sur le dessin, pour que le
personnage ne saute pas d'une image à l'autre. Le fond crème d'origine est gardé tel quel :
dans la page, le sac est toujours posé sur un aplat de la même couleur (#FFF1E0).
La version petite (réduite en Lanczos) sert là où le sac est affiché tout petit, pour éviter
le crénelage d'une grosse réduction faite par le navigateur.
"""
import sys
import numpy as np
from PIL import Image, ImageSequence

BG = np.array([255, 241, 224])


def main(src, out, out_small, small_h=138):
    im = Image.open(src)
    frames = [f.convert('RGB').copy() for f in ImageSequence.Iterator(im)]
    durs = [f.info.get('duration', im.info.get('duration')) for f in ImageSequence.Iterator(Image.open(src))]
    masks = [np.abs(np.asarray(f).astype(int) - BG).sum(2) > 24 for f in frames]
    ys, xs = np.where(np.any(masks, axis=0))
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    pad = 24
    hw, hh = int(np.ceil((x1 - x0) / 2 + pad)), int(np.ceil((y1 - y0) / 2 + pad))
    box = (int(round(cx - hw)), int(round(cy - hh)), int(round(cx + hw)), int(round(cy + hh)))
    fw, fh = box[2] - box[0], box[3] - box[1]
    # rayon du plus petit cercle centré qui contient le dessin, toutes images confondues
    r = 0.0
    for m in masks:
        yy, xx = np.where(m)
        r = max(r, float(np.sqrt((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2).max()))
    sheet = Image.new('RGB', (fw * len(frames), fh), tuple(BG))
    for i, f in enumerate(frames):
        sheet.paste(f.crop(box), (i * fw, 0))
    sheet.save(out, optimize=True)
    sw = round(fw * small_h / fh)
    small = Image.new('RGB', (sw * len(frames), small_h), tuple(BG))
    for i, f in enumerate(frames):
        small.paste(f.crop(box).resize((sw, small_h), Image.LANCZOS), (i * sw, 0))
    small.save(out_small, optimize=True)
    print(f'{len(frames)} images, durées {durs} ms')
    print(f'dessin : {x1 - x0}×{y1 - y0} px, boîte {fw}×{fh}, rayon englobant {r:.1f} px')
    print(f'petite : {sw}×{small_h} par image')


if __name__ == '__main__':
    main(*sys.argv[1:4])
