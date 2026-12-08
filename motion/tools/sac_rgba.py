"""Sac qui court sans son fond crème, pour le poser sur n'importe quel décor.

    python3 -I sac_rgba.py source.gif planche.png corps.png

- planche.png : les 10 images du GIF, détourées (RGBA), côte à côte.
- corps.png : le sac et ses anses seuls, sans les jambes (image 0) ; la page lui dessine
  des jambes animées, du même bleu nuit et du même trait.

Chaque pixel est démêlé en mélange de trois couleurs (crème du fond, orange, bleu nuit) par
moindres carrés. Le fond devient transparent ; les traits crème du sac (longs, étroits,
verticaux, sous le bord déchiré) restent opaques.
"""
import sys
import numpy as np
from PIL import Image, ImageSequence

BG = np.array([255, 241, 224], float)
OR = np.array([255, 106, 31], float)
NV = np.array([27, 42, 74], float)


def unmix(rgb):
    # poids (w_bg, w_or, w_nv) >= 0, somme 1, au plus près de la couleur observée
    A = np.stack([BG, OR, NV], 1)                      # 3×3
    Aa = np.vstack([A, 1000 * np.ones((1, 3))])        # contrainte de somme fortement pondérée
    P = np.linalg.pinv(Aa)
    flat = rgb.reshape(-1, 3)
    rhs = np.hstack([flat, 1000 * np.ones((flat.shape[0], 1))])
    w = rhs @ P.T
    w = np.clip(w, 0, None)
    w /= w.sum(1, keepdims=True) + 1e-9
    return w.reshape(rgb.shape[0], rgb.shape[1], 3)


def runs(mask, axis):
    # longueur de la plage de True qui contient chaque pixel, le long d'un axe
    m = mask if axis == 1 else mask.T
    out = np.zeros(m.shape, int)
    for i, row in enumerate(m):
        x = 0
        n = len(row)
        while x < n:
            if row[x]:
                x0 = x
                while x < n and row[x]:
                    x += 1
                out[i, x0:x] = x - x0
            else:
                x += 1
    return out if axis == 1 else out.T


def down_run(mask):
    # nombre de pixels True consécutifs à partir du pixel, vers le bas
    H, W = mask.shape
    out = np.zeros((H, W), int)
    for y in range(H - 1, -1, -1):
        out[y] = np.where(mask[y], (out[y + 1] if y + 1 < H else 0) + 1, 0)
    return out


def frame_rgba(rgb):
    w = unmix(rgb)
    bgw = w[..., 0]
    cream = bgw > 0.5
    hr = runs(cream, 1)
    dr = down_run(cream)
    # trait crème : plage horizontale étroite, longue plage vers le bas, et de l'orange de part et d'autre
    orange = w[..., 1] > 0.5
    H, W = cream.shape
    left = np.zeros_like(cream); right = np.zeros_like(cream)
    for k in range(1, 9):
        left[:, k:] |= orange[:, :-k]
        right[:, :-k] |= orange[:, k:]
    line = cream & (hr < 16) & (dr > 18) & left & right
    # on prolonge le trait vers le haut tant que le pixel reste crème et étroit
    for _ in range(14):
        up = np.zeros_like(line); up[:-1] = line[1:]
        line |= up & cream & (hr < 22)
    # puis on l'élargit à ses pixels de bord (mi-crème mi-orange) et à son bout arrondi
    loose = bgw > 0.04
    hrl = runs(loose, 1)
    for _ in range(26):
        g = line.copy()
        g[1:] |= line[:-1]           # vers le bas
        g[:, 1:] |= line[:, :-1]     # vers la droite
        g[:, :-1] |= line[:, 1:]     # vers la gauche
        line |= g & loose & (hrl < 20)
    alpha = 1 - bgw
    alpha[line] = 1.0
    # couleur sans le fond (dé-prémultipliée) ; les traits crème gardent leur crème
    a = np.clip(alpha, 1e-6, 1)[..., None]
    col = (rgb - (1 - alpha)[..., None] * BG) / a
    col[line] = rgb[line]
    col = np.clip(col, 0, 255)
    alpha = np.where(alpha < 0.02, 0, alpha)
    return np.dstack([col, alpha * 255]).astype(np.uint8), line


def body_only(rgba):
    # on retire tout ce qui dépasse sous le bord bas du sac (les jambes) ; le long du bord,
    # les pixels mi-orange mi-bleu deviennent un orange semi-transparent
    rgb, a = rgba[..., :3].astype(float), rgba[..., 3].astype(float) / 255
    orange = (np.abs(rgb - OR).sum(2) < 60) & (a > 0.8)
    ys, xs = np.where(orange)
    cols = range(xs.min() + 20, xs.max() - 20)
    bx = np.array([x for x in cols if (xs == x).any()])
    by = np.array([ys[xs == x].max() for x in bx])
    k, c = np.polyfit(bx, by, 1)
    H, W = a.shape
    yy, xx = np.mgrid[0:H, 0:W]
    below = yy > k * xx + c - 6
    # poids de l'orange dans un mélange orange / bleu nuit
    d = OR - NV
    w = np.clip(((rgb - NV) * d).sum(2) / (d * d).sum(), 0, 1)
    out = rgba.astype(float).copy()
    zone = below & (a > 0)
    out[zone, 3] = 255 * a[zone] * w[zone]
    out[zone, :3] = OR
    out[below & (yy > k * xx + c + 16)] = 0
    return out.astype(np.uint8), (k, c)


def main(src, out, out_body=None):
    frames = [np.asarray(f.convert('RGB')).astype(float) for f in ImageSequence.Iterator(Image.open(src))]
    res = [frame_rgba(f) for f in frames]
    alphas = [r[0][..., 3] > 8 for r in res]
    ys, xs = np.where(np.any(alphas, axis=0))
    pad = 6
    x0, x1, y0, y1 = xs.min() - pad, xs.max() + 1 + pad, ys.min() - pad, ys.max() + 1 + pad
    fw, fh = x1 - x0, y1 - y0
    sheet = Image.new('RGBA', (fw * len(res), fh), (0, 0, 0, 0))
    for i, (rgba, line) in enumerate(res):
        sheet.paste(Image.fromarray(rgba[y0:y1, x0:x1], 'RGBA'), (i * fw, 0))
        print(f'image {i}: {int(line.sum())} px de trait crème')
    sheet.save(out, optimize=True)
    print(f'{len(res)} images de {fw}×{fh} (boîte x {x0}-{x1}, y {y0}-{y1}) -> {out}')
    if out_body:
        body, (k, c) = body_only(res[0][0][y0:y1, x0:x1])
        Image.fromarray(body, 'RGBA').save(out_body, optimize=True)
        print(f'corps : bord bas y = {k:.4f}·x + {c:.1f} (repère de l\'image {fw}×{fh}) -> {out_body}')


if __name__ == '__main__':
    main(*sys.argv[1:4])
