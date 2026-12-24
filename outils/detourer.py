"""Détoure la silhouette du plan d'ouverture (rush 2) pour passer les titres derrière la tête.

Sortie : temp/devant3/NNN.webp (1920x1080 transparent, une image par image du plan).
Usage : .venv/bin/python outils/detourer.py
"""
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from selection import R, TEMP

DEPART, N = 165, 135
SORTIE = TEMP / "devant3"


def masque(f):
    p = cv2.resize(f, (480, 270), interpolation=cv2.INTER_AREA)
    m = np.full(p.shape[:2], cv2.GC_PR_BGD, np.uint8)
    m[:, :120] = m[:, 275:] = 0
    m[:70] = 0
    m[95:175, 180:235] = cv2.GC_PR_FGD
    m[110:150, 190:225] = 1
    m[180:, 165:240] = 1
    a, b = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.setRNGSeed(1)
    cv2.grabCut(p, m, None, a, b, 4, cv2.GC_INIT_WITH_MASK)
    k = ((m == 1) | (m == 3)).astype(np.uint8)
    _, lab, st, _ = cv2.connectedComponentsWithStats(k)
    return (lab == 1 + st[1:, 4].argmax()).astype(np.float32)


def lot(bornes):
    cv2.setNumThreads(1)
    a, b = bornes
    c = cv2.VideoCapture(str(R[2]))
    c.set(cv2.CAP_PROP_POS_FRAMES, DEPART + a - 1)
    im = [c.read()[1] for _ in range(a - 1, b + 1)]
    ms = [masque(f) for f in im]
    for i in range(a, b):
        j = i - a + 1
        m = np.median(ms[j - 1:j + 2], axis=0)  # stabilise le contour dans le temps
        m = cv2.GaussianBlur(cv2.resize(m, (1920, 1080), interpolation=cv2.INTER_CUBIC), (0, 0), 3)
        alpha = np.clip((m - 0.4) / 0.35, 0, 1)
        alpha[700:] = 0  # inutile sous l'horizon : les lettres n'y descendent pas
        alpha[620:700] *= np.linspace(1, 0, 80)[:, None]
        rgba = np.dstack([im[j], (alpha * 255).astype(np.uint8)])
        rgba[alpha == 0] = 0
        cv2.imwrite(str(SORTIE / f"{i:03d}.webp"), rgba, [cv2.IMWRITE_WEBP_QUALITY, 92])


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    pas = [(i, min(i + 34, N)) for i in range(0, N, 34)]
    with ProcessPoolExecutor(2) as ex:
        list(ex.map(lot, pas))
    print(len(list(SORTIE.glob("*.webp"))), "images détourées")
