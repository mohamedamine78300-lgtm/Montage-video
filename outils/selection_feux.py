"""Montage « Feux » : plans calés sur les accords de l'inspiration, étalonnés et accentués en 4K native.

Usage : .venv/bin/python outils/selection_feux.py [plans à refaire]   -> temp/feux4k/*.mp4, temp/musique_feux.wav, src/montage-feux.json
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

import etalonner

RACINE = Path(__file__).resolve().parent.parent
FIN = 618  # 20,6 s : juste avant le jingle TikTok (20,72 s)
# attaques d'accords mesurées (s) ; une coupe tous les deux accords
COUPES = [0, 2.783, 4.838, 6.905, 8.771, 10.617, 12.344, 13.941, 15.62, 17.229, 18.788]
# id, début du nom du rush, départ (s), gamma d'exposition
PLANS = [
    ("ouverture", "copy_DA52", 0.0, 1.12),
    ("autoroute", "dji_fly_20251231_230840", 1.0, 0.98),
    ("spectateur", "dji_export_20260101_053209", 1.6, 1.08),
    ("arche", "dji_fly_20251231_231706", 6.9, 0.88),
    ("opera", "dji_fly_20251231_231620", 6.0, 1.0),
    ("bouquet", "dji_export_20260101_154706", 0.0, 0.97),
    ("couple", "dji_export_20260101_213823", 0.0, 1.22),
    ("bleu", "0c756568", 1.6, 1.15),
    ("lasers", "dji_fly_20251231_231706", 3.7, 1.02),
    ("foule", "dji_export_20260101_213823", 4.4, 0.97),
    ("final", "dji_fly_20250101_000938", 15.9, 1.12),
]


def extraire(p):
    src = next((RACINE / "rushs").glob(p["rush"] + "*"))
    etalonner.extraire(src, RACINE / f"temp/feux4k/{p['id']}.mp4", p["depart_s"], p["fin"] - p["debut"] + 2, p["gamma"])


def main():
    bornes = [round(t * 30) for t in COUPES] + [FIN]
    plans = [{"id": i, "rush": r, "depart_s": d, "gamma": g, "debut": bornes[k], "fin": bornes[k + 1]} for k, (i, r, d, g) in enumerate(PLANS)]
    with ThreadPoolExecutor(1) as ex:  # un seul plan 4K en 16 bits à la fois : à deux, 8 Go de mémoire ne suffisent pas
        list(ex.map(extraire, [p for p in plans if len(sys.argv) < 2 or p["id"] in sys.argv[1:]]))
    (RACINE / "src/montage-feux.json").write_text(json.dumps(plans, indent=2))
    insp = next((RACINE / "inspirations").glob("v1c044g50000db0updnog*.mp4"))
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(insp), "-t", str(FIN / 30 + 0.05), "-ac", "2", "-ar", "48000", "-f", "f32le", "-"],
                                     capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)
    # souffle continu entre 300 et 520 Hz dans la source, sans aucune note : on le retire
    x = sosfiltfilt(butter(4, [270, 580], "bandstop", fs=48000, output="sos"), x, axis=0)
    sf.write(RACINE / "temp/musique_feux.wav", x, 48000, subtype="FLOAT")


if __name__ == "__main__":
    main()
