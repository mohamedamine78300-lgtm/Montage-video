"""Montage « Paris » : plans calés sur les temps de l'inspiration (132 BPM), étalonnés en 1440p pour un export 1080p.

Usage : .venv/bin/python outils/selection_paris.py [plans à refaire]   -> temp/paris/*.mp4, src/montage-paris.json
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import etalonner

RACINE = Path(__file__).resolve().parent.parent
FIN = 408  # 13,6 s : juste avant le jingle de fin (13,67 s)
DROP, TEMPS = 5.77, 0.4537  # attaque du drop et durée d'un temps, mesurées à Librosa
t = lambda k: DROP + k * TEMPS
# id, début du nom du rush, départ (s), gamma, coupe d'entrée (s), zoom [départ, arrivée], centre
PLANS = [
    ("louvre", "copy_98D1", 0.0, 1.1, 0, [1, 1.03], [0.5, 0.6]),
    ("regard", "copy_98D1", 8.2, 1.25, 4.26, [1.03, 1.07], [0.46, 0.55]),
    ("lustre", "copy_3DFD", 0.1, 1.15, t(0), [1.08, 1.02], [0.55, 0.5]),
    ("victoire", "copy_5A6F", 0.4, 1.12, t(1), [1.03, 1.08], [0.52, 0.45]),
    ("liberte", "copy_5A6F", 13.6, 1.2, t(2), [1.02, 1.07], [0.45, 0.5]),
    ("tour_jour", "copy_98D1", 12.8, 1.0, t(3), [1.1, 1.13], [0.5, 0.6]),
    ("arc", "copy_98D1", 13.2, 1.1, t(3.5), [1.02, 1.05], [0.5, 0.55]),
    ("danse", "dji_mimo_20260930", 1.15, 1.25, t(4), [1.04, 1.08], [0.45, 0.45]),
    ("coupole", "dji_mimo_20260930", 3.2, 1.2, t(6), [1.02, 1.07], [0.5, 0.45]),
    ("fresque", "copy_3DFD", 10.2, 1.18, t(7), [1.02, 1.07], [0.55, 0.45]),
    ("buste", "copy_5A6F", 11.2, 1.2, t(8), [1.04, 1.09], [0.7, 0.6]),
    ("plafond", "copy_1995", 8.2, 1.25, t(9), [1.1, 1.04], [0.5, 0.5]),
    ("panorama", "dji_mimo_20261014_192212", 4.2, 1.1, t(10), [1.02, 1.05], [0.5, 0.4]),
    ("rose", "copy_98D1", 15.45, 1.05, t(10.5), [1.02, 1.05], [0.5, 0.5]),
    ("crepuscule", "dji_mimo_20261014_191920", 6.0, 1.15, t(11), [1.05, 1.1], [0.52, 0.4]),
    ("escalier", "copy_98D1", 13.8, 1.05, t(12), [1.02, 1.08], [0.5, 0.55]),
    ("seine", "dji_export_20261004", 1.5, 1.25, t(13), [1.1, 1.13], [0.55, 0.45]),
    ("final", "temp_video_for_share", 2.4, 1.1, t(14), [1.08, 1.02], [0.47, 0.6]),
]


def extraire(p):
    src = next((RACINE / "rushs").glob(p["rush"] + "*"))
    etalonner.extraire(src, RACINE / f"temp/paris/{p['id']}.mp4", p["depart_s"], p["fin"] - p["debut"] + 1, p["gamma"], hauteur=1440)


bornes = [round(p[4] * 30) for p in PLANS] + [FIN]
plans = [{"id": i, "rush": r, "depart_s": d, "gamma": g, "debut": bornes[k], "fin": bornes[k + 1], "zoom": z, "centre": c} for k, (i, r, d, g, _, z, c) in enumerate(PLANS)]
with ThreadPoolExecutor(2) as ex:
    list(ex.map(extraire, [p for p in plans if len(sys.argv) < 2 or p["id"] in sys.argv[1:]]))
(RACINE / "src/montage-paris.json").write_text(json.dumps(plans, indent=2))
