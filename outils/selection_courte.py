"""Version courte de la réplique (17 s) : chaque scène ne passe qu'une fois, 1080p, trois nouveaux rushs.

Usage (dans l'ordre) : .venv/bin/python outils/selection_courte.py images [part/total] | son | assembler
Le début suit la référence jusqu'à l'image 289, puis saute 16 temps de musique (177 images) et reprend à son image 466.
"""
import subprocess
import sys

import cv2
import numpy as np

import selection_replique as sr
from selection_replique import FPS, RACINE, VOISINE, etalonner, mesurer
from replique_finition import BT709

L, H = 1920, 1080
RACCORD, SAUT, ACTIVES, REPRISE, TOTAL = 289, 177, 312, 336, 408  # REPRISE : impact final (image 585 de la référence)
T = RACINE / "node_modules/.cache/courte"
R = {**sr.R, "rue": RACINE / "rushs/copy_BA1E29FE-66B5-4536-B506-6A0E5A8216CC.mov",
     "feu": RACINE / "rushs/dji_export_20260101_154706_1767242826770_compose_0.mov",
     "plage": RACINE / "rushs/dji_mimo_20260216_180942_20260216180926_1771249417865_video_glamour.mov"}

# (première image, rush, départ s, flou %, angle, vif) ; vif : 0 = teintes de la référence, 1 = couleurs du rush
PLANS = [
    (0, "conduite", 14.35, 0, 0, 0), (4, "feu", 0.0, 0, 0, 1), (33, "coffre", 0.05, 0, 0, 0), (42, "cabine", 2.05, 0, 0, 0),
    (56, "mer", 0.10, 0, 0, 0), (71, "luna", 10.50, 0, 0, .6), (89, "volant", 0.0, 0, 0, .3), (105, "la", 0.30, 0, 0, .3),
    (113, "conduite", 7.40, 0, 0, .3), (120, "plage", 0.0, 0, 0, 1), (145, "volant", 3.20, 4, 0, 0), (150, "duo", 0.0, 0, 0, .3),
    (163, "station", 0.10, 0, 0, .4), (178, "cabine", 5.20, 0, 0, .2), (189, "miroir", 0.10, 0, 0, .4), (209, "feu", 4.24, 0, 0, 1),
    (228, "rue", 1.12, 0, 0, 1), (240, "coffre", 2.55, 0, 0, .5), (255, "conduite", 17.70, 0, 0, .3), (265, "masque", 2.30, 0, 0, .3),
    (277, "feu", 5.90, 0, 0, 1), (289, "station", 1.55, 0, 0, .4), (299, "cabine", 7.0, 0, 0, .7),
]
CADRE = {"rue": 1.05}  # léger recadrage : bande noire de l'effet d'ouverture du rush


def reference(n):
    return n if n < RACCORD else n + SAUT


def vivre(im):
    """Couleurs du rush : contraste doux, saturation, légère netteté."""
    x = im.astype(np.float32) / 255
    x = x + .18 * (x * x * (3 - 2 * x) - x)
    y = x @ np.array([.0722, .7152, .2126], np.float32)
    x = y[..., None] + 1.18 * (x - y[..., None])
    x += (.45 * (y - cv2.GaussianBlur(y, (0, 0), 1)))[..., None]
    return np.clip(x * 255 + .5, 0, 255).astype(np.uint8)


def images(part, total):
    T.mkdir(parents=True, exist_ok=True)
    cv2.setNumThreads(1)
    mesures = mesurer()
    for i, (a, rush, t, flou, angle, vif) in enumerate(PLANS):
        if i % total != part:
            continue
        b = PLANS[i + 1][0] if i + 1 < len(PLANS) else ACTIVES
        z = CADRE.get(rush, 1)
        lw, lh = round(L * z / 2) * 2, round(H * z / 2) * 2
        # un rush vertical est recadré en 16:9 au lieu d'être étiré
        vf = f"fps={FPS},crop=iw-32:ih-18,scale={lw}:{lh}:force_original_aspect_ratio=increase:flags=lanczos,crop={L}:{H}"
        brut = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-ss", str(t), "-i", str(R[rush]), "-map", "0:v:0", "-vf", vf,
                               "-frames:v", str(b - a), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
        ims = np.frombuffer(brut, np.uint8).reshape(-1, H, L, 3)
        assert len(ims) == b - a, f"{rush} {t} : {len(ims)} images sur {b - a}"
        for n, im in zip(range(a, b), ims):
            r = reference(n)
            v = vivre(im)
            if vif < 1:
                e = etalonner(im, mesures[VOISINE.get(r, r)], flou, angle, n)
                v = cv2.addWeighted(v, vif, e, 1 - vif, 0) if vif else e
            cv2.imwrite(str(T / f"{n:04d}.jpg"), v, [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])
        print(a, rush, flush=True)


def son():
    """Retire 16 temps puis le long silence, raccords ajustés sur la forme d'onde."""
    sr_ = 48000
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(RACINE / "temp/mix_replique.wav"), "-f", "f32le", "-ac", "2", "-ar", str(sr_), "-"],
                                     capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)
    im = sr_ // FPS
    a, f = RACCORD * im, int(.15 * sr_)
    # décalage (±25 ms) où les deux passages se ressemblent le plus
    m = y.mean(1)
    cible = m[a - f:a + f]
    notes = {d: float(np.corrcoef(cible, m[a + SAUT * im + d - f:a + SAUT * im + d + f])[0, 1]) for d in range(-1200, 1201, 4)}
    d = max(notes, key=notes.get)
    print(f"raccord : décalage {d / 48:.1f} ms, ressemblance {notes[d]:.2f}")
    sortie = np.zeros((TOTAL * im, 2), np.float32)

    def poser(debut, fin, source, entree, sortie_f):
        n = np.arange(debut, fin)
        g = np.ones(len(n), np.float32)
        if entree:
            g[:entree] *= np.sin(np.linspace(0, np.pi / 2, entree))
        if sortie_f:
            g[-sortie_f:] *= np.cos(np.linspace(0, np.pi / 2, sortie_f))
        src = np.clip(n + source, 0, len(y) - 1)
        sortie[debut:fin] += y[src] * g[:, None]

    c = int(.012 * sr_)
    poser(0, a + c, 0, 0, 2 * c)
    poser(a - c, REPRISE * im, SAUT * im + d, 2 * c, int(.9 * sr_))
    poser(REPRISE * im - im * 2, TOTAL * im, (585 - REPRISE) * im, im * 2, int(1.2 * sr_))
    brut = T / "son.f32"
    sortie.tofile(brut)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr_), "-ac", "2", "-i", str(brut), "-af", "alimiter=limit=0.84:level=0:attack=2:release=40",
                    "-c:a", "pcm_s24le", str(RACINE / "temp/mix_courte.wav")], check=True)


def assembler():
    d = RACINE / "temp/courte"
    d.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-framerate", str(FPS), "-i", str(T / "%04d.jpg"), "-frames:v", str(ACTIVES),
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-g", "6", "-bf", "0",
                    *BT709, str(d / "plaque.mp4")], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "images":
        images(*(map(int, sys.argv[2].split("/")) if len(sys.argv) > 2 else (0, 1)))
    else:
        {"son": son, "assembler": assembler}[sys.argv[1]]()
