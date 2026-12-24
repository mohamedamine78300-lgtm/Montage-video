"""Assemblage de la réplique : plaque étalonnée, médaillon final et bande-son (appelé par selection_replique.py assembler)."""
import subprocess

import cv2
import numpy as np

from selection_replique import ACTIVES, D, FPS, R, REF, T, TOTAL

BT709 = ["-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709"]


def medaillon():
    """Grande roue de Luna Park suivie au centre d'un disque, au ralenti sur les vraies images 60 i/s."""
    cap = cv2.VideoCapture(str(R["luna"]))
    images = []
    while len(images) < 110:
        images.append(cap.read()[1])
    x, y, c = 357, 246, 520  # roue dans la première image 1920x1080
    modele = cv2.cvtColor(images[0][y:y + c, x:x + c], cv2.COLOR_BGR2GRAY)
    pos = []
    for im in images:
        zone = cv2.cvtColor(im[y - 60:y + c + 60, max(0, x - 260):x + c + 120], cv2.COLOR_BGR2GRAY)
        _, _, _, (mx, my) = cv2.minMaxLoc(cv2.matchTemplate(zone, modele, cv2.TM_CCOEFF_NORMED))
        pos.append((mx + max(0, x - 260), my + y - 60))
    pos = np.array(pos, np.float32)
    t = np.arange(len(pos))
    fx, fy = (np.polyfit(t, pos[:, k], 3) for k in (0, 1))
    n = TOTAL - ACTIVES
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{c}x{c}", "-r", str(FPS), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "10", "-g", "12", *BT709, str(D / "medaillon.mp4")], stdin=subprocess.PIPE)
    for i in range(n):
        k = min(int(i * len(images) / n), len(images) - 1)
        m = np.float32([[1, 0, -np.polyval(fx, k)], [0, 1, -np.polyval(fy, k)]])
        im = cv2.warpAffine(images[k], m, (c, c), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        p.stdin.write(np.clip((im - 12) * 1.35, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    assert p.wait() == 0


def assembler():
    manque = [n for n in range(ACTIVES) if not (T / f"plan/{n:04d}.jpg").exists()]
    assert not manque, f"images manquantes : {manque}"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", "-framerate", str(FPS), "-i", str(T / "plan/%04d.jpg"),
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
                    "-x264-params", "rc-lookahead=8", "-g", "6", "-bf", "0", *BT709, str(D / "plaque.mp4")], check=True)
    medaillon()
    son()


def son():
    """Bande-son de la référence, musique et bruitages d'origine : même calage, -14 LUFS, crêtes sous -1 dB."""
    duree = TOTAL / FPS
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(REF), "-vn", "-af",
                    f"aresample=192000,volume=-0.4dB,alimiter=limit=0.84:attack=2:release=40:level=0,aresample=48000,apad,atrim=0:{duree},afade=t=out:st={duree - 2.2}:d=2.2",
                    "-c:a", "pcm_s24le", str(D.parent / "mix_replique.wav")], check=True)


if __name__ == "__main__":
    medaillon()
    son()
