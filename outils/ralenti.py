"""Ralenti : images réelles d'abord, flux optique (minterpolate) seulement si nécessaire et si le rush est à 60 i/s ou plus.

Usage : .venv/bin/python outils/ralenti.py rushs/x.mov temp/x_ralenti.mp4 --depart 2.5 --duree 1.2 --vitesse 0.4
`--duree` est la durée prélevée dans le rush ; la sortie dure duree / vitesse, à 30 i/s.
"""
import argparse
import json
import subprocess
import sys
from fractions import Fraction


def cadence(f):
    """Cadence réelle. avg_frame_rate, car r_frame_rate est trompeur sur les fichiers à cadence variable (iPhone, DJI Fly)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "json", f], capture_output=True, text=True, check=True)
    return float(Fraction(json.loads(r.stdout)["streams"][0]["avg_frame_rate"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("sortie")
    ap.add_argument("--depart", type=float, default=0)
    ap.add_argument("--duree", type=float, required=True)
    ap.add_argument("--vitesse", type=float, default=0.5)
    a = ap.parse_args()
    if not 0.1 <= a.vitesse < 1:
        sys.exit("vitesse : entre 0.1 et 1 (exclu)")
    fps = cadence(a.source)
    if fps < 59:
        sys.exit(f"refusé : {a.source} est à {fps:.2f} i/s. Ralenti réservé aux rushs de 60 i/s et plus ; garder 100 %.")
    reelles = fps * a.vitesse
    # assez d'images réelles : aucune interpolation, donc aucun artefact
    if reelles >= 29.9:
        vf, mode = f"setpts=PTS/{a.vitesse},fps=30", "images réelles"
    else:
        # on interpole avant d'étirer : le flux optique compare des images proches
        vf = f"minterpolate=fps={30 / a.vitesse:.4f}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=fdiff,setpts=PTS/{a.vitesse},fps=30"
        mode = f"flux optique ({reelles:.0f} images réelles/s)"
    cadre = "scale=2208:1242:force_original_aspect_ratio=increase:flags=lanczos,crop=2208:1242"
    if reelles < 29.9:  # le flux optique est lent : 1080p suffit
        cadre = cadre.replace("2208", "1920").replace("1242", "1080")
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(a.depart), "-t", str(a.duree), "-i", a.source, "-an", "-vf", f"{cadre},{vf},setsar=1,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-g", "15", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", a.sortie], check=True)
    print(f"{a.sortie} : {fps:.0f} i/s à {a.vitesse:.0%}, {mode}")


if __name__ == "__main__":
    main()
