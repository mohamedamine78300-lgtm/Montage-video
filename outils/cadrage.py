"""Cadrage intelligent : suit le visage (face, profil, incliné) et calcule un recadrage 16:9 sans à-coups.

Usage : .venv/bin/python outils/cadrage.py temp/rushs/x.mp4 --depart 0 --images 90 [--echelle 1.1] [--zone 0,0.5] [--sortie analyse/x_cadrage.json]
Sortie : {"echelle", "centres": [[x, y]…] (une par image), "visages": [{image, x, y, l, h}…] dans le cadre final}.
Un aperçu .jpg est écrit à côté : le REGARDER. Si le sujet est de dos, le visage suivi peut être celui d'un passant ;
`--zone` limite alors la recherche à une bande horizontale de l'image, ou bien on n'utilise pas le suivi.
À passer tel quel à <CadrageVisage trajectoire> et <CinematicTypography visages>.
"""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

RACINE = Path(__file__).resolve().parent.parent
MODELE = RACINE / "assets/modeles/yunet.onnx"
L, H = 640, 360


def lire(video, depart, images, fps=30):
    """Images 640x360 couvrant le cadre 16:9 (même recadrage central que objectFit: cover)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{depart / fps:.4f}", "-i", str(video), "-map", "0:v:0", "-frames:v", str(images),
                        "-vf", f"fps={fps},scale={L}:{H}:force_original_aspect_ratio=increase,crop={L}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, H, L, 3)


class Detecteur:
    """YuNet, relancé sur l'image éclaircie puis pivotée quand rien n'est trouvé (tête penchée ou couchée)."""

    def __init__(self, seuil=0.6):
        self.d = cv2.FaceDetectorYN.create(str(MODELE), "", (L, H), seuil)
        self.angle = 0

    def _passe(self, img, angle):
        m = cv2.getRotationMatrix2D((L / 2, H / 2), angle, 1)
        f = cv2.warpAffine(img, m, (L, H)) if angle else img
        _, r = self.d.detect(f)
        if r is None:
            return []
        inv, res = cv2.invertAffineTransform(m), []
        for q in r:
            pts = np.array([[q[0] + q[2] / 2, q[1] + q[3] / 2], *q[4:14].reshape(5, 2)]) @ inv[:, :2].T + inv[:, 2]
            oeil, nez = pts[1:3].mean(0), pts[3]
            # yaw approché : décalage du nez par rapport au milieu des yeux, rapporté à la taille du visage
            regard = float((nez - oeil)[0] / q[2]) if abs(angle) < 45 else 0.0
            res.append((pts[0][0], pts[0][1], float(q[2]), float(q[3]), float(q[-1]), regard))
        return res

    def __call__(self, img):
        r = self._passe(img, self.angle)
        if r:
            return r
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[..., 0] = cv2.createCLAHE(3.0, (8, 8)).apply(lab[..., 0])
        clair = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        for angle in (0, 30, -30, 60, -60, 90, -90):
            r = self._passe(clair, angle)
            if r:
                self.angle = angle  # l'image suivante commence par l'angle qui a marché
                return r
        self.angle = 0
        return []


def suivre(images, zone=(0, 1)):
    """Suit UNE personne : les détections sont reliées en pistes, on garde la plus présente et la plus grande.

    Renvoie [x, y, l, h, regard] par image, NaN quand le visage n'est pas vu."""
    det, pistes = Detecteur(), []
    for i, img in enumerate(images):
        libres = [q for q in det(img) if zone[0] <= q[0] / L <= zone[1]]
        for p in sorted(pistes, key=lambda p: -len(p)):
            j, q = p[-1]
            if not libres or i - j > 25:
                continue
            k = min(range(len(libres)), key=lambda k: np.hypot(libres[k][0] - q[0], libres[k][1] - q[1]))
            c = libres[k]
            # même personne : proche de la dernière position et de taille comparable
            if np.hypot(c[0] - q[0], c[1] - q[1]) < q[2] * (0.6 + 0.05 * (i - j)) and 0.6 < c[2] / q[2] < 1.7:
                p.append((i, c))
                libres.pop(k)
        pistes += [[(i, c)] for c in libres]
    res = np.full((len(images), 5), np.nan)
    if pistes:
        for i, q in max(pistes, key=lambda p: sum(np.sqrt(q[2] * q[3]) * q[4] for _, q in p)):
            res[i] = [q[0] / L, q[1] / H, q[2] / L, q[3] / H, q[5]]
    return res


def lisser(v, sigma):
    """Comble les trous, retire les pics isolés puis lisse : trajectoire de cadreur, sans tremblement."""
    i = np.arange(len(v))
    ok = np.isfinite(v)
    x = np.interp(i, i[ok], v[ok])
    if len(x) > 6:
        x = median_filter(x, 5, mode="nearest")
    return gaussian_filter1d(x, sigma, mode="nearest")


def cadrer(piste, echelle=1.08, sigma=12):
    n = len(piste)
    vus = np.isfinite(piste[:, 0])
    if vus.sum() < max(3, 0.12 * n):
        return {"echelle": 1.0, "centres": [[0.5, 0.5]] * n, "visages": [], "detection": round(float(vus.mean()), 3)}
    x, y, l, h = (lisser(piste[:, k], s) for k, s in ((0, sigma), (1, sigma), (2, sigma * 1.5), (3, sigma * 1.5)))
    echelle = min(echelle, 1.15, max(1.0, 0.62 / h.max()))  # gros plan : on ne resserre pas davantage
    regard = np.nanmedian(piste[:, 4])
    # une seule consigne par plan (pas de bascule gauche/droite) : l'espace libre est du côté du regard
    tiers = 0.5 if abs(regard) < 0.06 else (0.38 if regard > 0 else 0.62)
    d = 0.5 / echelle
    # sécurité : cheveux et menton restent dans le cadre, avec une marge
    mx, haut, bas = 0.75 * l + 0.02, 0.85 * h + 0.02, 0.65 * h + 0.02
    serrer = lambda c, a, b: np.where(a <= b, np.clip(c, a, b), (a + b) / 2)
    cx = serrer(x + (0.5 - tiers) / echelle, x + mx - d, x - mx + d)
    cy = serrer(y + (0.5 - 0.40) / echelle, y + bas - d, y - haut + d)
    # bornes de l'image, puis dernier lissage : les butées ne créent pas d'arrêt net (une moyenne reste dans les bornes)
    cx, cy = (gaussian_filter1d(np.clip(c, d, 1 - d), sigma * 0.7, mode="nearest") for c in (cx, cy))
    centres = [[round(float(a), 5), round(float(b), 5)] for a, b in zip(cx, cy)]
    visages = []
    for i in sorted({*range(0, n, 3), n - 1}):
        ex, ey = (x[i] - cx[i]) * echelle + 0.5, (y[i] - cy[i]) * echelle + 0.5
        visages.append({"image": i, "x": round(float(ex - l[i] * echelle / 2), 4), "y": round(float(ey - h[i] * echelle / 2), 4),
                        "l": round(float(l[i] * echelle), 4), "h": round(float(h[i] * echelle), 4)})
    return {"echelle": round(float(echelle), 4), "centres": centres, "visages": visages, "detection": round(float(vus.mean()), 3), "regard": round(float(regard), 3)}


def apercu(images, r, chemin):
    """Début, milieu et fin du plan recadré, visage encadré."""
    e, n, ligne = r["echelle"], len(images), []
    for i in (0, n // 2, n - 1):
        x, y = r["centres"][i]
        im = cv2.warpAffine(images[i], np.array([[e, 0, (0.5 - x * e) * L], [0, e, (0.5 - y * e) * H]]), (L, H))
        for b in sorted(r["visages"], key=lambda b: abs(b["image"] - i))[:1]:
            cv2.rectangle(im, (int(b["x"] * L), int(b["y"] * H)), (int((b["x"] + b["l"]) * L), int((b["y"] + b["h"]) * H)), (0, 255, 0), 2)
        ligne.append(im)
    cv2.imwrite(str(chemin), np.hstack(ligne))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--depart", type=int, default=0, help="première image (à 30 i/s)")
    ap.add_argument("--images", type=int, default=90)
    ap.add_argument("--echelle", type=float, default=1.08)
    ap.add_argument("--zone", default="0,1", help="bande horizontale où chercher, ex. 0.2,0.6")
    ap.add_argument("--sortie", type=Path)
    a = ap.parse_args()
    v = lire(a.video, a.depart, a.images)
    r = cadrer(suivre(v, [float(z) for z in a.zone.split(",")]), a.echelle)
    c = np.array(r["centres"])
    acc = np.abs(np.diff(c, 2, axis=0)).max() * 1920 if len(c) > 2 else 0
    print(f"{a.video.name} : visage sur {r['detection']:.0%} des images, zoom {r['echelle']}, à-coup max {acc:.2f} px/image²")
    out = a.sortie or RACINE / f"analyse/{a.video.stem}_{a.depart}_cadrage.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r))
    apercu(v, r, out.with_suffix(".jpg"))
    print(out, "et son aperçu .jpg")


if __name__ == "__main__":
    main()
