"""Sélection des rushs et transfert de couleurs pour le montage nocturne en couleur.

Entrée : temp/inspiration2.mp4 et temp/rushs/*.mp4 (30 i/s constant). Sortie : src/montage-couleur.json
Étalonnage par plan : matrice 3x3 + décalage (Monge-Kantorovich : égalise moyenne et covariance RVB),
puis une courbe par canal. Les deux s'appliquent telles quelles en filtre SVG dans Remotion.
"""
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from selection import R, RACINE, TEMP, choisir, lire, mesurer

# (id, début, fin) mesurés sur l'inspiration, rush, zone de recherche (s)
PLANS = [
    ("nuit", 0, 122, 2, (1.5, 10.4)),
    ("masque-yeux", 122, 144, 1, (1.9, 4.2)),
    ("visage-orange", 144, 149, 2, (10.9, 12.3)),
    ("boutique", 149, 164, 4, (0.4, 5.0)),
    ("ciel-violet", 164, 189, 2, (13.0, 20.0)),
    ("station", 189, 204, 7, (1.1, 2.9)),
    ("masque", 204, 229, 1, (4.4, 6.7)),
    ("masque-bouche", 229, 248, 1, (1.9, 4.6)),
    ("profil-casque", 248, 254, 1, (24.5, 26.3)),
    ("telephones", 254, 268, 3, (0.0, 2.03)),
    ("conducteur", 268, 293, 5, (0.0, 6.0)),
    ("tunnel", 293, 306, 1, (12.4, 13.6)),
    ("roue-arriere", 306, 320, 1, (14.2, 15.9)),
    ("tableau-de-bord", 320, 332, 6, (0.0, 1.5)),
    ("reflet-final", 332, 393, 8, (0.0, 2.3)),
]
FORCE = 0.92  # 1 = correspondance statistique totale
# moins de force = on garde davantage les couleurs d'origine (orange du maillot, silhouette lisible)
FORCES = {"nuit": 0.6, "visage-orange": 0.45, "tableau-de-bord": 0.8, "reflet-final": 0.8, "roue-arriere": 0.25}
# palette empruntée à un autre plan de l'inspiration quand celle du plan jure avec le rush
PALETTES = {"roue-arriere": (164, 189)}


def racine(m, inverse=False):
    v, u = np.linalg.eigh(m)
    v = np.sqrt(np.maximum(v, 1e-9))
    return (u * (1 / v if inverse else v)) @ u.T


def transfert(src, cible, force):
    ms, mc = src.mean(0), cible.mean(0)
    cs, cc = np.cov(src.T) + np.eye(3) * 2e-4, np.cov(cible.T) + np.eye(3) * 1e-6
    a, ai = racine(cs), racine(cs, True)
    t = ai @ racine(a @ cc @ a) @ ai
    t = force * t + (1 - force) * np.eye(3) * np.sqrt(np.trace(cc) / np.trace(cs))
    b = mc - t @ ms
    x = np.clip(src @ t.T + b, 0, 1)
    q, g = np.r_[0, np.linspace(1, 99, 50), 100], np.linspace(0, 1, 33)
    courbes = []
    for k in range(3):
        s = np.maximum.accumulate(np.percentile(x[:, k], q) + np.arange(len(q)) * 1e-6)
        y = 0.75 * np.interp(g, s, np.percentile(cible[:, k], q)) + 0.25 * g
        y = np.convolve(np.r_[y[0], y, y[-1]], [0.25, 0.5, 0.25], "valid")
        courbes.append(np.maximum.accumulate(np.clip(y, 0, 1)))
    return t, b, courbes


def appliquer(img, t, b, courbes):
    x = np.clip(img @ t.T + b, 0, 1)
    g = np.linspace(0, 1, 33)
    return np.stack([np.interp(x[..., k], g, courbes[k]) for k in range(3)], -1)


def main():
    ids = sorted({p[3] for p in PLANS})
    with ThreadPoolExecutor(2) as ex:
        vids = dict(zip(ids, ex.map(lambda i: lire(R[i]), ids)))
        mes = dict(zip(ids, ex.map(lambda i: mesurer(vids[i]), ids)))
    insp = lire(TEMP / "inspiration2.mp4")
    pris = {i: np.zeros(len(vids[i]), bool) for i in ids}
    res, apercu = [], []
    for nom, a, b, r, (t0, t1) in PLANS:
        n = b - a
        s = choisir(nom, n, t0, t1, mes[r], pris[r])
        # on mesure hors des fondus au noir et hors des filigranes TikTok (haut gauche, bas droite)
        i0, i1 = (a + 25 if a == 0 else a), (375 if b == 393 else b)
        i0, i1 = PALETTES.get(nom, (i0, i1))
        cible = insp[i0:i1, 40:, :325, ::-1].reshape(-1, 3)[::7] / 255.0
        src = vids[r][s:s + n, ..., ::-1].reshape(-1, 3)[::11] / 255.0
        t, d, c = transfert(src, cible, FORCES.get(nom, FORCE))
        matrice = " ".join(f"{v:.4f}" for k in range(3) for v in (*t[k], 0, d[k])) + " 0 0 0 1 0"
        res.append({"id": nom, "debut": a, "fin": b, "source": f"rushs/{R[r].name}", "depart": s,
                    "matrice": matrice, "courbes": [" ".join(f"{v:.4f}" for v in k) for k in c]})
        m = vids[r][s + n // 2, ..., ::-1] / 255.0
        apercu.append(np.hstack([insp[(i0 + i1) // 2][..., ::-1] / 255.0, m, appliquer(m, t, d, c)]))
    (RACINE / "src/montage-couleur.json").write_text(json.dumps(res, indent=1) + "\n")
    return apercu


if __name__ == "__main__":
    import cv2

    ap = main() + [np.zeros((216, 1152, 3))]
    moitie = len(ap) // 2
    planche = np.hstack([np.vstack(ap[:moitie]), np.vstack(ap[moitie:])])
    cv2.imwrite(str(TEMP / "apercu_etalonnage.jpg"), (planche[..., ::-1] * 255).astype(np.uint8))
