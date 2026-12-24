"""Réplique d'une inspiration image par image : même découpage, étalonnage mesuré sur chaque image de la référence.

Usage (dans l'ordre) :
  .venv/bin/python outils/selection_replique.py extraire [part/total]   images natives -> node_modules/.cache/replique4k/brut/
  .venv/bin/python outils/selection_replique.py etalonner [part/total]  -> node_modules/.cache/replique4k/plan/  (--apercu : planches 480 px)
  .venv/bin/python outils/selection_replique.py assembler               -> temp/replique4k/plaque.mp4, medaillon.mp4, son
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
REF = RACINE / "inspirations/423bc97b9ffe4751bc8a77cf461f8e99.mp4"
D = RACINE / "temp/replique4k"
FPS, ACTIVES, TOTAL = 24, 489, 682
T = RACINE / "node_modules/.cache/replique4k"  # images intermédiaires, hors de temp/ que Remotion copie à chaque export
L, H = 3840, 2160
R = {k: RACINE / "rushs" / v for k, v in {
    "luna": "7e9c74a95e6547268414bb17506242e4.mov",
    "mer": "IMG_2620.mov",
    "masque": "copy_284603CA-2B34-4F8C-8D88-8019977E30CC.mov",
    "la": "dji_export_20260126_225300_1769428380668_compose_0.mov",
    "miroir": "dji_export_20260127_082431_1769462671771_compose_0.mov",
    "cabine": "dji_fly_20260216_041820_0394_1788339141926_video.mp4",
    "conduite": "dji_mimo_20260216_130130_20260216130111_1771282449601_video_glamour.mp4",
    "volant": "dji_mimo_20260216_135854_20260216135848_1771282664262_video_glamour.mp4",
    "coffre": "dji_mimo_20260216_140942_20260216140938_1771282684362_video_glamour.mp4",
    "station": "dji_mimo_20260216_232530_20260216232526_1771249394931_video_glamour.mp4",
    "duo": "dji_mimo_20260217_193814_20260217193807_1771374562525_video_glamour.mp4",
}.items()}

# (première image, rush, départ s, vitesse, flou de filé : longueur en % de la largeur, angle)
PLANS = [
    (0, "conduite", 14.35, 1, 0, 0), (2, "coffre", 0.55, 1, 0, 0), (4, "station", 1.55, 1, 0, 0),
    (33, "coffre", 1.60, 1, 0, 0), (37, "luna", 0.10, 1, 7, 0), (42, "cabine", 2.10, 1, 0, 0), (52, "cabine", 4.10, 1, 5, 75),
    (56, "mer", 0.10, 1, 0, 0), (71, "luna", 10.50, 1, 0, 0), (89, "volant", 0.00, 1, 0, 0), (100, "volant", 1.42, 1, 4, 8),
    (105, "la", 0.30, 1, 0, 0), (113, "conduite", 6.85, 1, 0, 0), (116, "masque", 0.05, 1, 0, 0), (120, "miroir", 3.90, 1, 0, 0),
    (145, "volant", 2.10, 1, 4, 0), (150, "duo", 0.90, 1, 0, 0), (151, "duo", 0.30, 1, 0, 0), (156, "duo", 1.00, 1, 0, 0),
    (163, "station", 0.25, 1, 0, 0), (165, "station", 0.85, 1, 4, 80), (170, "la", 0.75, 1, 0, 0),
    (178, "luna", 5.00, 1, 5, 5), (181, "cabine", 5.35, 1, 0, 0), (189, "miroir", 1.00, 1, 0, 0), (199, "conduite", 9.95, 1, 3, 25),
    (209, "cabine", 3.00, 1, 0, 0), (215, "cabine", 3.26, 1, 0, 0), (228, "coffre", 0.05, 1, 0, 0), (230, "coffre", 2.00, 1, 4, 80),
    (234, "masque", 0.40, 1, 0, 0), (240, "miroir", 1.85, 1, 0, 0), (255, "conduite", 12.10, 1, 0, 0),
    (265, "masque", 1.05, 1, 3, 85), (270, "masque", 2.05, 1, 0, 0), (277, "mer", 3.00, 1, 0, 0), (288, "luna", 0.50, 1, 0, 0),
    (299, "luna", 2.60, 1, 6, 0), (303, "conduite", 4.60, 1, 0, 0), (310, "station", 0.05, 1, 0, 0), (312, "la", 0.10, 1, 0, 0),
    (313, "conduite", 9.65, 1, 4, 60), (316, "volant", 0.50, 0.4, 0, 0), (346, "mer", 4.40, 1, 0, 0), (354, "volant", 3.20, 1, 4, 0),
    (359, "la", 1.20, 1, 0, 0), (365, "conduite", 13.00, 1, 0, 0), (370, "station", 0.42, 1, 0, 0), (377, "station", 1.10, 1, 4, 65),
    (382, "duo", 1.88, 1, 2, 20), (387, "duo", 1.32, 1, 0, 0), (399, "luna", 3.50, 1, 0, 0), (410, "cabine", 2.62, 1, 0, 0),
    (417, "conduite", 17.20, 1, 0, 0), (422, "conduite", 15.95, 1, 0, 0), (426, "conduite", 8.00, 1, 0, 0),
    (432, "cabine", 0.10, 1, 0, 0), (445, "miroir", 0.10, 1, 0, 0), (450, "luna", 1.40, 1, 7, 0), (453, "masque", 3.20, 1, 0, 0),
    (459, "la", 1.47, 1, 0, 0), (466, "conduite", 18.10, 1, 0, 0), (476, "cabine", 6.10, 1, 0, 0), (480, "cabine", 0.90, 1, 0, 0),
    (488, "luna", 13.00, 1, 0, 0),
]
# Images voilées par une brûlure ou un flash latéral (refait dans Remotion) : leur couleur se lit sur une image voisine.
VOISINE = {4: 6, 209: 210, 265: 266, 288: 287, 298: 297, 299: 300, 315: 313, 366: 368, 387: 388, 399: 401, 414: 413,
           416: 415, 421: 422, 432: 436, 442: 441, 466: 469, 488: 487}


def bornes():
    return [(*p, (PLANS[i + 1][0] if i + 1 < len(PLANS) else ACTIVES)) for i, p in enumerate(PLANS)]


def extraire(part, total):
    (T / "brut").mkdir(parents=True, exist_ok=True)
    for i, (a, rush, t, v, _, _, b) in enumerate(bornes()):
        if i % total != part or all((T / f"brut/{n:04d}.jpg").exists() for n in range(a, b)):
            continue
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "1", "-ss", str(t), "-i", str(R[rush]), "-map", "0:v:0", "-vf",
                        f"setpts=(PTS-STARTPTS)/{v},fps={FPS},crop=iw-32:ih-18,scale={L}:{H}:flags=lanczos", "-frames:v", str(b - a),
                        "-q:v", "1", "-qmin", "1", "-start_number", str(a), str(T / "brut/%04d.jpg")], check=True)
        manque = [n for n in range(a, b) if not (T / f"brut/{n:04d}.jpg").exists()]
        print(f"{a}-{b - 1} {rush}" + (f" MANQUE {manque}" if manque else ""), flush=True)


Q = np.array([0, 2, 10, 25, 50, 75, 90, 98, 100])


def mesurer():
    """Par image de la référence : quantiles de luminance et teinte (RVB - luminance) selon le niveau."""
    cap, mesures = cv2.VideoCapture(str(REF)), []
    for _ in range(ACTIVES):
        ok, im = cap.read()
        im = cv2.GaussianBlur(im, (0, 0), 1.2)[40:500, 60:660].astype(np.float32) / 255
        masque = np.ones(im.shape[:2], bool)
        masque[:80, 440:] = False  # filigrane de la référence
        masque[270:360, :110] = False
        masque[190:250, 200:400] = False
        px = im[masque]
        y = px @ np.array([.0722, .7152, .2126], np.float32)
        q = np.percentile(y, Q)
        rang = np.linspace(0, 1, 9)
        poids = np.exp(-((y[None] - rang[:, None]) / .09) ** 2)
        # repli vers la teinte moyenne aux niveaux absents de l'image
        moy = (px - y[:, None]).mean(0)
        teinte = (poids @ (px - y[:, None]) + 40 * moy) / (poids.sum(1)[:, None] + 40)
        mesures.append((q, teinte, float(np.abs(teinte).max())))
    return mesures


def noyau(longueur, angle):
    n = int(longueur) | 1
    k = np.zeros((n, n), np.float32)
    dx, dy = np.cos(np.radians(angle)) * n / 2, np.sin(np.radians(angle)) * n / 2
    cv2.line(k, (round(n / 2 - dx), round(n / 2 - dy)), (round(n / 2 + dx), round(n / 2 + dy)), 1, 1, cv2.LINE_AA)
    return k / k.sum()


def etalonner(im, mesure, flou, angle, graine, forme=.55):
    h, l = im.shape[:2]
    ref, teinte, force = mesure
    if flou:
        # filé en lumière : les points brillants laissent des traînées au lieu de s'éteindre
        k = noyau(l * flou / 100, angle)
        carre = (np.arange(256, dtype=np.float32) / 255) ** 3
        im = np.dstack([np.cbrt(np.clip(cv2.filter2D(carre[im[..., c]], -1, k, borderType=cv2.BORDER_REFLECT), 0, 1)) * 255 for c in range(3)]).astype(np.uint8)
    petit = cv2.resize(im, (320, 180), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    src = np.percentile(petit @ np.array([.0722, .7152, .2126], np.float32), Q)
    src = np.maximum.accumulate(src + np.arange(len(Q)) * 1e-4)
    ref = ref.copy()
    ref[7] = .5 * ref[7] + .5 * ref[8]  # petites lumières de nuit : garder un blanc franc
    ref[5:7] = .75 * ref[5:7] + .25 * ref[6:8]
    # entre l'histogramme exact de la référence et un simple recalage noir/blanc : le sujet reste lisible
    x = np.linspace(0, 1, 4096, dtype=np.float32)
    exact = np.interp(x, src, ref)
    simple = ref[1] + (ref[7] - ref[1]) * np.clip((x - src[1]) / max(src[7] - src[1], .05), 0, 1) ** 1.35
    courbe = forme * exact + (1 - forme) * simple
    courbe = cv2.GaussianBlur(np.maximum.accumulate(courbe).astype(np.float32).reshape(1, -1), (0, 0), 60, borderType=cv2.BORDER_REPLICATE)[0]
    table = np.stack([courbe + np.interp(courbe, np.linspace(0, 1, 9), teinte[:, c]) for c in range(3)], 1).astype(np.float32)
    couleur = 0.0 if force < .035 else .5  # noir et blanc : aucune couleur d'origine
    rng = np.random.default_rng(graine)
    grain = rng.normal(0, 1, (h // 4 + 1, l // 2 + 1)).astype(np.float32)
    sortie = np.empty_like(im)
    pas, marge = max(h // 8, 1), 12
    for y0 in range(0, h, pas):  # par bandes : peu de mémoire en 4K
        a, b = max(0, y0 - marge), min(h, y0 + pas + marge)
        bande = im[a:b].astype(np.float32) / 255
        y = bande @ np.array([.0722, .7152, .2126], np.float32)
        net = y if flou else np.clip(y + .55 * (y - cv2.GaussianBlur(y, (0, 0), l / 2400)), 0, 1)
        res = table[(net * 4095).astype(np.int32)]
        if couleur:
            gain = np.clip(courbe[(y * 4095).astype(np.int32)] / np.maximum(y, .06), 0, 1.3)
            res = res + couleur * gain[..., None] * (bande - y[..., None])
        d, f = y0 - a, y0 - a + min(pas, h - y0)
        g = cv2.resize(np.roll(grain, y0 * 7, 1)[: (f - d) // 2 + 1], (l, f - d), interpolation=cv2.INTER_LINEAR)
        sortie[y0:y0 + f - d] = np.clip((res[d:f] + .007 * g[..., None]) * 255 + .5, 0, 255).astype(np.uint8)
    return sortie


def lancer(part, total, apercu):
    mesures, dest = mesurer(), T / ("apercu" if apercu else "plan")
    dest.mkdir(exist_ok=True)
    for a, _, _, _, flou, angle, b in bornes():
        for n in range(a, b):
            if n % total != part:
                continue
            im = cv2.imread(str(T / f"brut/{n:04d}.jpg"), cv2.IMREAD_REDUCED_COLOR_8 if apercu else cv2.IMREAD_COLOR)
            im = etalonner(im, mesures[VOISINE.get(n, n)], flou, angle, n)
            cv2.imwrite(str(dest / f"{n:04d}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])
            if not apercu and n % 40 == part:
                print(n, flush=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[2:] if "/" in a]
    part, total = map(int, args[0].split("/")) if args else (0, 1)
    if sys.argv[1] == "extraire":
        extraire(part, total)
    elif sys.argv[1] == "etalonner":
        cv2.setNumThreads(1)
        lancer(part, total, "--apercu" in sys.argv)
    else:
        from replique_finition import assembler
        assembler()
