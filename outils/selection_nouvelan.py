"""Plans du montage « Nouvel An » (30 s) : extraits depuis les originaux 4K, étalonnage et suivi visage.

Sorties : temp/plans30s/<id>.mp4 (2208x1242, soit 1080p net jusqu'à 115 % de zoom) et src/montage-nouvelan.json
Usage : .venv/bin/python outils/selection_nouvelan.py [id ...]   (sans id : tous les plans)
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from selection import RACINE, TEMP
from selection_couleur import appliquer, transfert
from selection_voyage import lire, visage

SORTIE = TEMP / "plans30s"
RUSHS = {k: next((RACINE / "rushs").glob(f"*{k}*")) for k in
         ("053209", "213823", "0241", "0243", "0743", "0747", "0748")}
NUIT, NUIT_CHAUDE = (0, 95), (278, 310)  # plans nocturnes de l'inspiration servant de palette

# id, début, fin (images), rush, départ (images), recadrage natif (x, y, largeur), palette, force, luminosité, visage
PLANS = [
    ("ouverture", 0, 135, "053209", 165, (0, 0, 1), NUIT, 0.15, 1.0, False),
    ("harbour", 135, 185, "0241", 80, (0, 0, 1), NUIT, 0.15, 1.0, False),
    ("opera", 185, 221, "0748", 0, (0, 0, 1), NUIT, 0.15, 1.05, False),
    ("skyline", 221, 256, "213823", 132, (0, 0, 1), NUIT, 0.15, 1.05, False),
    ("dos", 256, 291, "053209", 54, (0, 0, 1), NUIT, 0.15, 1.2, False),
    ("feux", 291, 327, "0743", 150, (0, 0, 1), NUIT, 0.15, 1.1, False),
    ("pont", 327, 362, "0747", 225, (0, 0, 1), NUIT, 0.15, 1.05, False),
    ("electric", 362, 397, "0243", 40, (0.45, 0.08, 0.55), NUIT, 0.15, 1.1, False),
    ("ensemble", 397, 433, "213823", 62, (0.05, 0.05, 0.9), NUIT_CHAUDE, 0.15, 1.3, True),
    ("trois", 433, 468, "0241", 310, (0.42, 0.03, 0.58), NUIT, 0.15, 1.0, False),
    ("deux", 468, 503, "053209", 450, (0, 0, 1), NUIT, 0.15, 1.1, False),
    ("bleu", 503, 538, "0747", 300, (0, 0, 1), NUIT, 0.15, 1.05, False),
    ("happy", 538, 574, "0243", 366, (0, 0, 1), NUIT, 0.12, 1.0, False),
    ("new", 574, 609, "0747", 65, (0.3, 0.05, 0.7), NUIT, 0.15, 1.1, False),
    ("year", 609, 680, "0241", 215, (0, 0, 1), NUIT, 0.15, 1.0, False),
    ("orange", 680, 715, "0748", 225, (0, 0, 1), NUIT, 0.15, 1.05, False),
    ("foule", 715, 750, "213823", 202, (0, 0, 1), NUIT, 0.15, 1.1, False),
    ("magic", 750, 785, "0243", 170, (0.3, 0, 0.7), NUIT, 0.15, 1.0, False),
    ("onenight", 785, 821, "0743", 30, (0, 0, 1), NUIT, 0.15, 1.1, False),
    ("final", 821, 900, "0747", 383, (0, 0, 1), NUIT, 0.15, 1.05, False),
]


def extraire(p):
    nom, a, b, r, dep, (x, y, w) = p[:6]
    out = SORTIE / f"{nom}.mp4"
    clef = f"{r} {dep} {b - a} {x} {y} {w}"
    note = out.with_suffix(".txt")
    if out.exists() and note.exists() and note.read_text() == clef:
        return
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{dep / 30:.4f}", "-i", str(RUSHS[r]), "-map", "0:v:0", "-an",
                    "-vf", f"fps=30,crop=iw*{w}:ih*{w}:iw*{x}:ih*{y},scale=2208:1242:flags=lanczos,setsar=1,format=yuv420p",
                    "-frames:v", str(b - a + 2), "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-g", "15", str(out)], check=True)
    note.write_text(clef)


def main():
    SORTIE.mkdir(exist_ok=True)
    choix = [p for p in PLANS if not sys.argv[1:] or p[0] in sys.argv[1:]]
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(extraire, choix))
    insp = lire(TEMP / "inspiration30s.mp4", 0, 320, 496)
    res, ap = [], []
    ident, lum = np.linspace(0, 1, 33), np.array([0.2126, 0.7152, 0.0722])
    for nom, a, b, r, dep, _, (i0, i1), force, gain, suivi in choix:
        n = b - a
        v = lire(SORTIE / f"{nom}.mp4", 0, n, 960)
        g = [cv2.cvtColor(cv2.resize(f, (384, 216)), cv2.COLOR_BGR2GRAY).astype(float) for f in v]
        saut = max(np.abs(g[i] - g[i - 1]).mean() for i in range(1, n))
        cible = insp[i0:i1, 35:262, 40:462, ::-1].reshape(-1, 3)[::23] / 255.0
        t, d, c = transfert(v[::4, ::6, ::6, ::-1].reshape(-1, 3) / 255.0, cible, force)
        t, d = force * t + (1 - force) * np.eye(3), force * d
        # éclaircit les tons moyens sans brûler les feux d'artifice
        c = [np.clip(force * k + (1 - force) * ident, 0, 1) ** (1 / gain) for k in c]
        ms = 1.14 * np.eye(3) - 0.14 * np.outer(np.ones(3), lum)
        t, d = ms @ t, ms @ d
        print(f"{nom:10} {n} images, écart max {saut:.1f}")
        res.append({"id": nom, "debut": a, "fin": b, "source": f"plans30s/{nom}.mp4", "depart": 0,
                    "matrice": " ".join(f"{x:.4f}" for k in range(3) for x in (*t[k], 0, d[k])) + " 0 0 0 1 0",
                    "courbes": [" ".join(f"{x:.4f}" for x in k) for k in c],
                    "visage": visage(v) if suivi else None})
        ap.append(np.hstack([appliquer(v[i, ::3, ::3, ::-1] / 255.0, t, d, c) for i in (0, n // 2, n - 1)]))
    sortie = RACINE / "src/montage-nouvelan.json"
    if len(choix) < len(PLANS):  # mise à jour partielle : seuls les plans demandés changent
        neufs = {p["id"]: p for p in res}
        sortie.write_text(json.dumps([neufs.get(p["id"], p) for p in json.loads(sortie.read_text())], indent=1) + "\n")
        return
    sortie.write_text(json.dumps(res, indent=1) + "\n")
    pl = np.hstack([np.vstack(ap[:10]), np.vstack(ap[10:])])
    cv2.imwrite(str(RACINE / "analyse/etalonnage_nouvelan.jpg"), (pl[..., ::-1] * 255).astype(np.uint8))


if __name__ == "__main__":
    main()
