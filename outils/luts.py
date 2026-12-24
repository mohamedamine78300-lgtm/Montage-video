"""Pack de LUTs 3D du studio : assets/luts/*.cube (33x33x33, ordre .cube standard : rouge le plus rapide).

Entrée attendue : image Rec.709 normale (ce que produisent DJI et iPhone hors D-Log/HLG).
Le regard est construit en OKLab : courbe de tons, saturation, virage ombres/hautes lumières, teintes ciblées,
puis compression de gamut (la chrominance baisse au lieu d'écrêter : pas de couleurs cassées).

Usage : .venv/bin/python outils/luts.py              (génère les 6 LUTs et les contrôle)
        .venv/bin/python outils/luts.py --apercu video.mp4 [seconde]   (planche analyse/apercu_luts.jpg)
"""
import argparse
import shutil
import subprocess
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
LUTS = RACINE / "assets/luts"
TAILLE = 33

M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
M1I, M2I = np.linalg.inv(M1), np.linalg.inv(M2)


def lineaire(v):
    return np.where(v <= 0.04045, v / 12.92, ((np.maximum(v, 0) + 0.055) / 1.055) ** 2.4)


def affichage(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - 0.055)


def vers_oklab(rgb):
    return np.cbrt(lineaire(rgb) @ M1.T) @ M2.T


def lab_vers_lineaire(lab):
    return ((lab @ M2I.T) ** 3) @ M1I.T


def lisse(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def vecteur(teinte, force):
    r = np.radians(teinte)
    return force * np.array([np.cos(r), np.sin(r)])


def ecart_teinte(h, centre):
    return (h - centre + 180) % 360 - 180


def regard(rgb, r):
    """Applique la recette `r` à des couleurs Rec.709 (…, 3) dans 0-1."""
    lin = lineaire(rgb) * 2 ** r.get("expo", 0) * np.array(r.get("balance", (1, 1, 1)))
    lab = np.cbrt(lin @ M1.T) @ M2.T
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    c, h = np.hypot(a, b), np.degrees(np.arctan2(b, a)) % 360

    # teintes ciblées : (centre, largeur, rotation, saturation, luminosité)
    presence = lisse(0.01, 0.06, c)
    sat = np.ones_like(L) * r.get("sat", 1)
    dh, dl = np.zeros_like(L), np.zeros_like(L)
    for centre, largeur, rot, s, lum in r.get("teintes", ()):
        w = np.exp(-0.5 * (ecart_teinte(h, centre) / largeur) ** 2) * presence
        dh += w * rot
        sat *= 1 + w * (s - 1)
        dl += w * lum * c
    # vibrance : renforce surtout les couleurs faibles, épargne la peau (teinte ~50-60°)
    peau = np.exp(-0.5 * (ecart_teinte(h, 55) / 22) ** 2)
    sat *= 1 + r.get("vibrance", 0) * np.exp(-((c / 0.12) ** 2)) * (1 - 0.7 * peau)
    # couleurs vives (vêtements, néons, feux) : seules les couleurs déjà franches montent. La peau, moins saturée,
    # reste sous le seuil, et la teinte chair est en plus exclue tant que la couleur n'est pas celle d'un textile
    if r.get("vives"):
        franc = lisse(0.08, 0.17, c) * (1 - 0.8 * peau * (1 - lisse(0.13, 0.19, c)))
        for centre, largeur, s in r["vives"]:
            sat *= 1 + (s - 1) * franc * np.exp(-0.5 * (ecart_teinte(h, centre) / largeur) ** 2)
    # saturation « soustractive » : comme en pellicule, les couleurs denses s'assombrissent
    L = L + dl - r.get("densite", 0) * c * lisse(0.15, 0.6, L)

    x, y = zip(*r["courbe"])
    L = courbe_douce(np.array(x), np.array(y), np.clip(L, 0, 1))
    c = c * sat * (1 - r.get("sat_ombres", 0) * (1 - lisse(0.08, 0.4, L))) * (1 - r.get("sat_hautes", 0) * lisse(0.75, 1, L))
    h = np.radians(h + dh)
    a, b = c * np.cos(h), c * np.sin(h)

    # virage partiel ; noir et blanc purs restent presque neutres
    wo = (1 - lisse(0.15, 0.6, L)) * lisse(0.0, 0.16, L)
    wh = lisse(0.45, 0.85, L) * (1 - 0.65 * lisse(0.9, 1, L))
    for w, v in ((wo, vecteur(*r.get("ombres", (0, 0)))), (wh, vecteur(*r.get("hautes", (0, 0))))):
        a, b = a + w * v[0], b + w * v[1]
    return gamut(np.stack([L, a, b], -1))


def courbe_douce(x, y, v):
    from scipy.interpolate import PchipInterpolator  # monotone : aucun dégradé inversé
    return PchipInterpolator(x, y)(v)


def gamut(lab):
    """Ramène la couleur dans le Rec.709 vers un gris de luminosité proche, avec un genou doux à l'approche du bord.

    Viser un gris moins extrême (et non la même luminosité) garde les jaunes et cyans vifs saturés."""
    L = lab[..., 0]
    ancre = np.stack([np.clip(0.5 * L + 0.3, 0, 1), np.zeros_like(L), np.zeros_like(L)], -1)
    point = lambda k: ancre + (lab - ancre) * k[..., None]
    dedans = lambda k: (lambda q: ((q > -1e-4) & (q < 1 + 1e-4)).all(-1))(lab_vers_lineaire(point(k)))
    bas, haut = np.zeros(L.shape), np.full(L.shape, 2.0)
    for _ in range(18):
        m = (bas + haut) / 2
        o = dedans(m)
        bas, haut = np.where(o, m, bas), np.where(o, haut, m)
    d = 1 / np.maximum(bas, 1e-3)  # distance relative au bord : 1 = pile dessus
    genou = 0.9
    doux = np.where(d > genou, genou + (1 - genou) * (1 - np.exp(-(d - genou) / (1 - genou))), d)
    # le genou ne s'applique qu'aux couleurs : blancs, noirs et gris ne bougent pas
    couleur = lisse(0.02, 0.08, np.hypot(lab[..., 1], lab[..., 2]))
    k = np.where(d > 1, 1 / d, 1) * (1 - couleur) + np.minimum(doux / d, 1) * couleur
    return np.clip(affichage(np.clip(lab_vers_lineaire(point(k)), 0, 1)), 0, 1)


# Teintes OKLab : peau/orange ~55, jaune ~105, vert ~140, cyan ~195, bleu ~255, magenta ~330
RECETTES = {
    "Kodak_2383_Cinema": dict(
        courbe=[(0, 0.115), (0.2, 0.2), (0.35, 0.318), (0.5, 0.475), (0.62, 0.62), (0.75, 0.775), (0.9, 0.915), (1, 0.972)],
        balance=(1.03, 1.0, 0.95), sat=1.04, densite=0.22, sat_ombres=0.25, sat_hautes=0.35,
        ombres=(215, 0.016), hautes=(82, 0.022),
        teintes=[(55, 24, 4, 1.08, 0.05), (140, 28, -9, 0.82, -0.12), (250, 30, -10, 0.92, -0.1)]),
    "Teal_Orange_Blockbuster": dict(
        courbe=[(0, 0.07), (0.2, 0.175), (0.35, 0.318), (0.5, 0.48), (0.62, 0.625), (0.75, 0.78), (0.9, 0.925), (1, 0.99)],
        sat=1.06, densite=0.1, sat_hautes=0.15,
        ombres=(207, 0.042), hautes=(68, 0.030),
        teintes=[(50, 28, 5, 1.14, 0.05), (110, 20, -14, 0.8, 0), (145, 26, 26, 0.68, -0.05), (255, 34, -32, 0.95, 0)]),
    "Clean_Vlog_Natural": dict(
        courbe=[(0, 0.005), (0.15, 0.142), (0.35, 0.37), (0.5, 0.54), (0.7, 0.75), (0.88, 0.915), (1, 1)],
        sat=1.04, vibrance=0.28, sat_hautes=0.1, hautes=(80, 0.004),
        teintes=[(55, 20, 0, 0.98, 0.06), (140, 25, 3, 1.05, 0.02), (250, 28, 0, 1.08, 0)]),
    "Moody_Dark_Travel": dict(
        expo=-0.18, courbe=[(0, 0.12), (0.2, 0.185), (0.35, 0.285), (0.5, 0.435), (0.7, 0.665), (0.88, 0.855), (1, 0.955)],
        sat=0.86, densite=0.18, sat_ombres=0.3, sat_hautes=0.25,
        ombres=(225, 0.018), hautes=(75, 0.012),
        teintes=[(55, 22, 2, 1.18, 0.05), (115, 22, -10, 0.62, -0.1), (145, 28, -8, 0.42, -0.2), (255, 30, -14, 0.8, -0.1)]),
    # look par défaut du studio : noirs propres, épaule douce (rien ne brûle), rouges et jaunes intenses, peau naturelle
    "Vif_Cinema_HD": dict(
        courbe=[(0, 0.012), (0.12, 0.095), (0.25, 0.225), (0.4, 0.4), (0.55, 0.575), (0.72, 0.75), (0.88, 0.89), (1, 0.98)],
        sat=1.05, vibrance=0.3, densite=0.05, sat_ombres=0.2, sat_hautes=0.08,
        ombres=(235, 0.005), hautes=(78, 0.006),
        teintes=[(55, 18, 0, 0.98, 0.04), (140, 26, -3, 0.95, -0.03)],
        vives=[(27, 18, 1.28), (100, 20, 1.28), (60, 14, 1.12), (255, 28, 1.18), (340, 24, 1.12)]),
    "Golden_Hour_Warm": dict(
        courbe=[(0, 0.09), (0.2, 0.2), (0.35, 0.345), (0.5, 0.515), (0.7, 0.735), (0.88, 0.905), (1, 0.985)],
        balance=(1.10, 1.0, 0.80), sat=1.07, densite=0.06, sat_hautes=0.1,
        ombres=(40, 0.010), hautes=(80, 0.034),
        teintes=[(60, 26, 3, 1.1, 0.04), (140, 28, -16, 0.85, 0), (190, 34, 24, 0.45, 0), (255, 32, 6, 0.75, 0)]),
}


def grille():
    g = np.linspace(0, 1, TAILLE)
    b, v, r = np.meshgrid(g, g, g, indexing="ij")  # le rouge varie le plus vite
    return np.stack([r, v, b], -1).reshape(-1, 3)


def adoucir(table, sigma=0.7):
    """Lisse l'écart à l'identité : supprime les cassures entre points voisins sans changer le regard."""
    from scipy.ndimage import gaussian_filter
    n = TAILLE
    ident = grille().reshape(n, n, n, 3)
    e = np.reshape(table, (n, n, n, 3)) - ident
    e = np.stack([gaussian_filter(e[..., k], sigma, mode="nearest") for k in range(3)], -1)
    return np.clip(ident + e, 0, 1).reshape(-1, 3)


def ecrire(chemin, valeurs, titre):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    lignes = [f'TITLE "{titre}"', f"LUT_3D_SIZE {TAILLE}", "DOMAIN_MIN 0.0 0.0 0.0", "DOMAIN_MAX 1.0 1.0 1.0"]
    lignes += [f"{r:.6f} {v:.6f} {b:.6f}" for r, v, b in valeurs]
    chemin.write_text("\n".join(lignes) + "\n")


def lire(chemin):
    """Table (33, 33, 33, 3) indexée [bleu, vert, rouge]."""
    d = [l.split() for l in Path(chemin).read_text().splitlines() if l[:1].isdigit() or l[:1] == "-"]
    n = round(len(d) ** (1 / 3))
    return np.array(d, float).reshape(n, n, n, 3)


def appliquer(img, table):
    """Applique une LUT à une image RVB 0-1 (interpolation trilinéaire)."""
    from scipy.ndimage import map_coordinates
    p = np.clip(np.asarray(img, float), 0, 1).reshape(-1, 3) * (len(table) - 1)
    return np.stack([map_coordinates(table[..., k], p[:, ::-1].T, order=1, mode="nearest") for k in range(3)], -1).reshape(np.shape(img))


def controler(nom, table):
    gris = np.linspace(0, 1, 256)[:, None].repeat(3, 1)
    y = appliquer(gris, table) @ [0.2126, 0.7152, 0.0722]
    saut = max(np.abs(np.diff(table, axis=k)).max() for k in range(3))
    assert np.isfinite(table).all() and table.min() >= 0 and table.max() <= 1, nom
    assert (np.diff(y) > -1e-6).all(), f"{nom} : dégradé de gris non monotone"
    assert saut < 0.16, f"{nom} : rupture de {saut:.3f} entre deux points"
    p = appliquer(np.array([0.78, 0.58, 0.47]), table)
    print(f"{nom:26} noir {y[0]:.3f}  gris {y[128]:.3f}  blanc {y[-1]:.3f}  saut max {saut:.3f}  peau {np.round(p, 2)}")


def publier():
    """Copie les LUTs dans temp/luts/, le dossier public de Remotion (voir useLut)."""
    d = RACINE / "temp/luts"
    d.mkdir(parents=True, exist_ok=True)
    for f in LUTS.glob("*.cube"):
        shutil.copy2(f, d / f.name)


def apercu(video, t):
    import cv2
    img = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf", "scale=640:360:force_original_aspect_ratio=increase,crop=640:360",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    img = np.frombuffer(img, np.uint8).reshape(360, 640, 3) / 255
    cases = []
    for nom, im in [("Original", img)] + [(f.stem, appliquer(img, lire(f))) for f in sorted(LUTS.glob("*.cube"))]:
        c = (im[..., ::-1] * 255).round().astype(np.uint8).copy()
        cv2.putText(c, nom, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(c, nom, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1, cv2.LINE_AA)
        cases.append(c)
    cases += [np.zeros_like(cases[0])] * (-len(cases) % 3)
    out = RACINE / "analyse/apercu_luts.jpg"
    out.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(out), np.vstack([np.hstack(cases[i:i + 3]) for i in range(0, len(cases), 3)]))
    print(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Génère et contrôle les LUTs du studio.")
    ap.add_argument("--apercu", type=Path)
    ap.add_argument("seconde", nargs="?", type=float, default=1)
    a = ap.parse_args()
    if a.apercu:
        apercu(a.apercu, a.seconde)
    else:
        for nom, recette in RECETTES.items():
            ecrire(LUTS / f"{nom}.cube", adoucir(regard(grille(), recette)), nom)
            controler(nom, lire(LUTS / f"{nom}.cube"))
        publier()
