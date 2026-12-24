"""Plans, étalonnage et cadrage visage du montage « voyage » (inspiration3). Sortie : src/montage-voyage.json"""
import json

import cv2
import numpy as np

from selection import R, RACINE, TEMP
from selection_couleur import appliquer, transfert

# id, début, fin (images), rush, départ, plan d'inspiration servant de palette, force, visage suivi
PLANS = [
    ("ouverture", 0, 135, 2, 165, (0, 95), 0.15, False),
    ("wheelie", 135, 171, 1, 440, (136, 148), 0.4, False),
    ("masque", 171, 206, 1, 158, (207, 219), 0.45, True),
    ("foret", 206, 242, 6, 0, (384, 396), 0.4, False),
    ("groupe", 242, 277, 1, 230, (207, 219), 0.35, False),
    ("profil", 277, 312, 5, 40, (136, 148), 0.35, True),
    ("station", 312, 347, 7, 45, (278, 290), 0.2, False),
    ("boutique", 347, 382, 4, 12, (207, 219), 0.3, True),
    ("tunnel", 382, 419, 1, 736, (172, 184), 0.4, True),
    ("coucher", 419, 456, 8, 8, (313, 325), 0.6, False),
]


def lire(p, a, n, w):
    c = cv2.VideoCapture(str(p))
    c.set(cv2.CAP_PROP_POS_FRAMES, a)
    r = []
    for _ in range(n):
        ok, f = c.read()
        if not ok:
            raise SystemExit(f"{p.name} : pas assez d'images")
        r.append(cv2.resize(f, (w, w * f.shape[0] // f.shape[1]), interpolation=cv2.INTER_AREA))
    return np.array(r)


def visage(v):
    """Centre du plus grand visage crédible, interpolé et lissé, aux images 0, n/2 et n-1 : [[x...], [y...]]."""
    d = cv2.FaceDetectorYN.create(str(RACINE / "assets/modeles/yunet.onnx"), "", (v.shape[2], v.shape[1]), 0.5)
    t, pts = [], []
    for i, f in enumerate(v):
        _, r = d.detect(f)
        if r is None:
            continue
        x = max(r, key=lambda q: q[2] * q[3] * q[-1])
        t.append(i)
        pts.append([(x[0] + x[2] / 2) / v.shape[2], (x[1] + x[3] / 2) / v.shape[1]])
    pts = np.array(pts)
    k = min(2, len(t) - 1)
    res = []
    for axe in range(2):
        c = np.polyfit(t, pts[:, axe], k)
        for _ in range(3):  # écarte les fausses détections
            e = np.abs(np.polyval(c, t) - pts[:, axe])
            c = np.polyfit(t, pts[:, axe], k, w=1 / (0.02 + e))
        res.append(np.polyval(c, [0, (len(v) - 1) / 2, len(v) - 1]))
    print("   visage détecté sur", len(t), "/", len(v), "images :", np.round(res, 2).tolist())
    return np.round(np.array(res), 4).tolist()


def main():
    insp = lire(TEMP / "inspiration3.mp4", 0, 456, 496)
    res, ap = [], []
    for nom, a, b, r, dep, (i0, i1), force, suit in PLANS:
        n = b - a
        v = lire(R[r], dep, n, 960)
        g = [cv2.cvtColor(cv2.resize(f, (384, 216)), cv2.COLOR_BGR2GRAY).astype(float) for f in v]
        saut = max(np.abs(g[i] - g[i - 1]).mean() for i in range(1, n))
        cible = insp[i0:i1, 35:262, 40:462, ::-1].reshape(-1, 3)[::23] / 255.0  # hors cadre de l'écran filmé
        src = v[::4, ::6, ::6, ::-1].reshape(-1, 3) / 255.0
        t, d, c = transfert(src, cible, force)
        # la courbe reste proche de l'original : on ajoute l'ambiance sans dénaturer les peaux
        ident = np.linspace(0, 1, 33)
        t = force * t + (1 - force) * np.eye(3)
        d = force * d
        c = [force * k + (1 - force) * ident for k in c]
        sat, l = 1.14, np.array([0.2126, 0.7152, 0.0722])
        ms = sat * np.eye(3) + (1 - sat) * np.outer(np.ones(3), l)
        t, d = ms @ t, ms @ d
        print(f"{nom:10} {n} images, écart max {saut:.1f}")
        res.append({"id": nom, "debut": a, "fin": b, "source": f"rushs/{R[r].name}", "depart": dep,
                    "matrice": " ".join(f"{x:.4f}" for k in range(3) for x in (*t[k], 0, d[k])) + " 0 0 0 1 0",
                    "courbes": [" ".join(f"{x:.4f}" for x in k) for k in c],
                    "visage": visage(v) if suit else None})
        m = v[n // 2, ::3, ::3, ::-1] / 255.0
        ref = cv2.resize(insp[(i0 + i1) // 2, 35:262, 40:462], (320, 180))[..., ::-1] / 255.0
        ap.append(np.hstack([ref, m, appliquer(m, t, d, c)]))
    (RACINE / "src/montage-voyage.json").write_text(json.dumps(res, indent=1) + "\n")
    pl = np.hstack([np.vstack(ap[:5]), np.vstack(ap[5:])])
    cv2.imwrite(str(RACINE / "analyse/etalonnage_voyage.jpg"), (pl[..., ::-1] * 255).astype(np.uint8))


if __name__ == "__main__":
    main()
