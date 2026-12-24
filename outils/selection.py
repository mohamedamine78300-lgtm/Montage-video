"""Choisit, pour chaque plan de l'inspiration, la meilleure fenêtre de rush et son étalonnage.

Entrée : temp/inspiration.mp4 et temp/rushs/*.mp4 (30 i/s constant). Sortie : src/montage.json, temp/grain.png
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
TEMP = RACINE / "temp"
R = {i + 1: p for i, p in enumerate(sorted((TEMP / "rushs").glob("*.mp4")))}
ROUGE, NEUTRE = [0.6, 0.35, 0.05], [0.3, 0.59, 0.11]  # filtre rouge : ciels sombres et dramatiques

# (id, début, fin) mesurés sur l'inspiration, rush, zone de recherche en secondes, canaux N&B
PLANS = [
    ("silhouette", 0, 52, 2, (1.5, 9.9), NEUTRE),
    ("flash-roue", 52, 56, 1, (12.4, 13.6), ROUGE),
    ("visage-nuit", 56, 76, 2, (10.6, 12.4), ROUGE),
    ("profil-casque", 76, 99, 1, (24.4, 26.4), ROUGE),
    ("rafale", 99, 111, 1, (4.2, 6.8), ROUGE),
    ("reflet", 111, 124, 8, (0.9, 2.3), NEUTRE),
    ("conducteur", 124, 151, 5, (0.0, 6.0), ROUGE),
    ("fumee", 151, 172, 1, (28.4, 30.3), ROUGE),
    ("foule", 172, 208, 2, (13.0, 20.0), NEUTRE),
    ("volant-profil", 208, 221, 5, (10.8, 13.9), ROUGE),
    ("tableau-de-bord", 221, 248, 6, (0.0, 1.5), ROUGE),
    ("route", 248, 269, 1, (10.8, 12.0), ROUGE),
    ("station", 269, 306, 7, (1.1, 2.9), NEUTRE),
    ("boutique", 306, 318, 4, (0.5, 5.0), ROUGE),
    ("roue-arriere", 318, 368, 1, (13.8, 16.0), ROUGE),
    ("tunnel", 368, 402, 1, (26.4, 28.4), ROUGE),
    ("masque-final", 402, 472, 1, (0.0, 4.2), ROUGE),
]


def lire(p):
    cap, bgr = cv2.VideoCapture(str(p)), []
    while True:
        ok, f = cap.read()
        if not ok:
            return np.array(bgr)
        bgr.append(cv2.resize(f, (384, 216), interpolation=cv2.INTER_AREA))


def mesurer(v):
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in v]
    net = np.array([cv2.Laplacian(x, cv2.CV_64F).var() for x in g])
    d, mouv, corr = np.zeros((len(g), 2)), np.zeros(len(g)), np.ones(len(g))
    for i in range(1, len(g)):
        a, b = np.float32(g[i - 1]), np.float32(g[i])
        d[i] = cv2.phaseCorrelate(a, b)[0]
        mouv[i] = np.abs(a - b).mean()
        corr[i] = np.corrcoef(a.ravel(), b.ravel())[0, 1]
    # tremblement = variation brusque du déplacement de caméra (un mouvement régulier n'est pas pénalisé)
    trem = np.r_[0, np.minimum(np.hypot(*np.diff(d, axis=0).T), 20)]
    return {"net": net, "mouv": mouv, "trem": trem, "coupe": corr < 0.45}


def gris(v, poids):
    return np.clip(v[..., ::-1].astype(np.float32) @ np.float32(poids), 0, 255)


def courbe(src, cible):
    """Courbe de tons (17 points) rapprochant l'histogramme du rush de celui du plan d'inspiration."""
    q = np.linspace(0, 100, 101)
    s, c = np.percentile(src, q), np.percentile(cible, q)
    x = np.linspace(0, 255, 17)
    s = np.maximum.accumulate(s + np.arange(101) * 1e-3)
    y = np.interp(x, s, c)
    t = x / 255
    contraste = 255 * (t ** 1.5) * (1.6 - 0.6 * t)  # garde du détail et de vrais blancs
    y = 0.6 * y + 0.4 * np.minimum(contraste, 245)
    y = np.convolve(np.r_[y[0], y, y[-1]], [0.25, 0.5, 0.25], "valid")
    y[0] = 0
    return [round(float(v), 4) for v in np.maximum.accumulate(y) / 255]


def choisir(nom, n, t0, t1, m, pris):
    """Meilleure fenêtre de n images entre t0 et t1 (s) : nette, stable, dynamique, sans coupe ni réemploi."""
    debut, fin = round(t0 * 30), min(round(t1 * 30), len(pris))
    zone = slice(debut, fin)
    z = {k: (m[k] - m[k][zone].mean()) / (m[k][zone].std() + 1e-6) for k in ("net", "mouv", "trem")}
    cands = []
    for s in range(debut, fin - n + 1):
        f = slice(s, s + n)
        if m["coupe"][s + 1:s + n].any() or pris[f].any():
            continue
        cands.append((z["net"][f].mean() + 0.4 * z["mouv"][f].mean() - 0.8 * z["trem"][f].mean(), s))
    if not cands:
        raise SystemExit(f"{nom} : aucune fenêtre de {n} images sans coupe")
    score, s = max(cands)
    pris[s:s + n] = True
    print(f"{nom:16} {n:3} images  depuis {s}  score {score:+.2f}  ({len(cands)} candidats)", flush=True)
    return s


def main():
    ids = sorted({p[3] for p in PLANS})
    with ThreadPoolExecutor(2) as ex:
        vids = dict(zip(ids, ex.map(lambda i: lire(R[i]), ids)))
        mes = dict(zip(ids, ex.map(lambda i: mesurer(vids[i]), ids)))
    insp = lire(TEMP / "inspiration.mp4")
    pris = {i: np.zeros(len(vids[i]), bool) for i in ids}
    res = []
    for nom, a, b, r, (t0, t1), poids in PLANS:
        n = b - a
        s = choisir(nom, n, t0, t1, mes[r], pris[r])
        cible = cv2.cvtColor(insp[a:b].reshape(-1, 384, 3), cv2.COLOR_BGR2GRAY).reshape(-1, 216, 384)[:, :165]
        src = gris(vids[r][s:s + n], poids)
        res.append({"id": nom, "debut": a, "fin": b, "source": f"rushs/{R[r].name}", "depart": s,
                    "canaux": poids, "courbe": courbe(src, cible)})
    (RACINE / "src/montage.json").write_text(json.dumps(res, indent=1) + "\n")
    bruit = np.random.default_rng(7).normal(128, 42, (540, 960))
    cv2.imwrite(str(TEMP / "grain.png"), np.clip(cv2.GaussianBlur(bruit, (0, 0), 0.6) * 1.0, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    main()
