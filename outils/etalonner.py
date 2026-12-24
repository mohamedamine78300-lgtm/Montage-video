"""Étalonnage et piqué du studio, appliqués par FFmpeg sur le rush d'origine, ramené à 1440 px pour l'export 1080p.

Usage : .venv/bin/python outils/etalonner.py rushs/x.mov temp/<montage>/plan.mp4 --depart 4.4 --images 48 [--gamma 1.1] [--lut Vif_Cinema_HD] [--nettete 1] [--hauteur 1440]
Chaîne : débruitage léger -> exposition (gamma) -> LUT en 16 bits -> netteté (cas + unsharp sur la luminance).
La LUT est alors DANS le plan : ne pas remettre lutCinema dans Remotion.
"""
import argparse
import subprocess
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
LUT = "Vif_Cinema_HD"
HAUTEUR = 1440  # petit côté maximal : marge de recadrage pour un export 1080p (0 = définition native)


def chaine(gamma=1.0, lut=LUT, nettete=1.0, hauteur=HAUTEUR):
    f = ["fps=30", "crop=iw-32:ih-18",  # liseré clair au bord de certains rushs DJI
         *([f"scale='if(gt(iw,ih),-2,min(iw,{hauteur}))':'if(gt(iw,ih),min(ih,{hauteur}),-2)':flags=lanczos"] if hauteur else []),  # petit côté, rush horizontal ou vertical
         "format=yuv444p10le", "hqdn3d=1.5:1.2:4:4"]  # débruiter avant : sinon la netteté accentue le bruit
    if gamma != 1:
        f.append(f"eq=gamma={gamma}")
    f += ["format=gbrp16le", f"lut3d=assets/luts/{lut}.cube:interp=tetrahedral", "format=yuv444p10le"]
    if nettete:
        f += [f"cas={min(0.45 * nettete, 1):.3f}", f"unsharp=5:5:{0.45 * nettete:.3f}:5:5:0"]
    # matrice bt709 explicite au retour en YUV : pas de dérive des rouges
    return ",".join(f + ["scale=out_color_matrix=bt709:out_range=tv", "format=yuv420p"])


def extraire(src, sortie, depart, images, gamma=1.0, lut=LUT, nettete=1.0, hauteur=HAUTEUR):
    Path(sortie).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", "-filter_threads", "2", "-ss", str(depart), "-i", str(Path(src).resolve()), "-map", "0:v:0",
                    "-vf", chaine(gamma, lut, nettete, hauteur), "-frames:v", str(images), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-x264-params", "rc-lookahead=8",
                    "-g", "15", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709", str(Path(sortie).resolve())],
                   check=True, cwd=RACINE)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("rush", type=Path)
    ap.add_argument("sortie", type=Path)
    ap.add_argument("--depart", type=float, default=0)
    ap.add_argument("--images", type=int, required=True)
    ap.add_argument("--gamma", type=float, default=1)
    ap.add_argument("--lut", default=LUT)
    ap.add_argument("--nettete", type=float, default=1, help="0 = aucune, 1 = standard")
    ap.add_argument("--hauteur", type=int, default=HAUTEUR, help="petit côté maximal en pixels (0 = définition native, pour un export 4K)")
    a = ap.parse_args()
    extraire(a.rush, a.sortie, a.depart, a.images, a.gamma, a.lut, a.nettete, a.hauteur)
