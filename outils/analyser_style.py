"""Analyse l'inspiration : genre, LUT la plus proche parmi celles du pack (ou sur mesure) et dosage des effets.

Usage : .venv/bin/python outils/analyser_style.py inspirations/x.mp4 [--rushs rushs/*.mov] [--genre vlog|epique|travel|rythme]
Produit analyse/style.json, analyse/style.jpg (rush brut / LUT retenue / inspiration) et, si aucune LUT ne convient, assets/luts/Sur_Mesure_<nom>.cube
"""
import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import luts
from analyser import rythme

RACINE = Path(__file__).resolve().parent.parent
SEUIL_SUR_MESURE = 1.0  # au-delà, le look est trop éloigné des LUTs du pack

# doses par genre : props des composants de src/effects
DOSES = {
    "vlog": dict(force_lut=0.7, halation=0.15, glow=0.12, flare=0.0, prisme=0.5, camera=0.6, sfx="whooshes légers, ducking sous la voix"),
    "travel": dict(force_lut=0.8, halation=0.35, glow=0.22, flare=0.15, prisme=0.6, camera=0.7, sfx="ambiance large, whooshes sur les mouvements"),
    "epique": dict(force_lut=0.9, halation=0.55, glow=0.3, flare=0.35, prisme=0.7, camera=0.5, sfx="risers, sub-bass drops, impacts espacés"),
    "rythme": dict(force_lut=0.85, halation=0.4, glow=0.2, flare=0.2, prisme=1.0, camera=0.9, sfx="impacts et whooshes sur chaque temps fort"),
}


def echantillon(video, nombre=48, cles=False):
    """Images réparties sur toute la durée, petites, bandes noires retirées. Renvoie (images RVB 0-1, durée).

    `cles` ne décode que les images clés : indispensable sur des rushs 4K de plusieurs minutes."""
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)], capture_output=True, text=True, check=True).stdout)
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *(["-skip_frame", "nokey"] if cles else []), "-i", str(video), "-map", "0:v:0", "-vf", f"fps={nombre / d:.5f},scale=256:256,setsar=1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(r, np.uint8).reshape(-1, 256, 256, 3) / 255
    # une bande noire reste noire sur (presque) toutes les images
    m = np.percentile(v.max(-1), 90, axis=0) > 0.09
    ys, xs = np.flatnonzero(m.mean(1) > 0.2), np.flatnonzero(m.mean(0) > 0.2)
    if len(ys) > 60 and len(xs) > 60:
        v = v[:, ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
    return v[v.mean((1, 2, 3)) > 0.02], d


def signature(px):
    """Résumé d'un look : tons, teinte des ombres/moyens/hautes lumières, saturation, verts."""
    lab = luts.vers_oklab(px)
    L, a, b = lab.T
    c = np.hypot(a, b)
    q = np.percentile(L, [5, 25, 50, 75, 95])
    zones = []
    for bas, haut in ((q[0], q[1]), (q[1], q[3]), (q[3], 1.01)):
        z = (L >= bas) & (L < haut)
        zones += [a[z].mean(), b[z].mean()] if z.any() else [0, 0]
    return np.r_[q / 0.10, np.array(zones) / 0.02, np.mean(c) / 0.03]


def distance(s, t):
    return float(np.sqrt(np.mean((s - t) ** 2)))


def sur_mesure(src, cible, nom, force=0.6):
    """LUT personnalisée : transfert de couleurs du rush vers l'inspiration, dosé, monotone et lissé."""
    from selection_couleur import transfert
    t, d, courbes = transfert(src, cible, force)
    g = luts.grille()
    x = np.clip(g @ (force * t + (1 - force) * np.eye(3)).T + force * d, 0, 1)
    k = np.linspace(0, 1, 33)
    y = np.stack([np.interp(x[:, i], k, force * courbes[i] + (1 - force) * k) for i in range(3)], -1)
    # garde-fou : une inspiration très noire ne doit pas enterrer les visages des rushs (-12 % au plus)
    poids = np.array([0.2126, 0.7152, 0.0722])
    y = np.clip(y * np.maximum(1, 0.88 * (g @ poids) / np.maximum(y @ poids, 1e-3)).clip(1, 4)[:, None], 0, 1)
    luts.ecrire(luts.LUTS / f"{nom}.cube", luts.adoucir(y, 1.0), nom)
    return luts.lire(luts.LUTS / f"{nom}.cube")


def genre(coupes_min, bpm, voix, lum, mouvement):
    if voix > 0.35:
        return "vlog", f"voix sur {voix:.0%} de la vidéo"
    if coupes_min > 45:
        return "rythme", f"{coupes_min:.0f} coupes/min, {bpm:.0f} BPM"
    if lum < 0.42 or coupes_min < 14:
        return "epique", f"image sombre ou plans longs (luminosité {lum:.2f}, {coupes_min:.0f} coupes/min)"
    return "travel", f"{coupes_min:.0f} coupes/min, images claires, sans voix"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inspiration", type=Path)
    ap.add_argument("--rushs", nargs="*", type=Path, default=None)
    ap.add_argument("--genre", choices=DOSES)
    a = ap.parse_args()
    from scenedetect import AdaptiveDetector, detect
    from sound_engine import segments_voix
    insp, duree = echantillon(a.inspiration)
    rushs = a.rushs if a.rushs is not None else [f for f in sorted((RACINE / "rushs").iterdir()) if f.suffix.lower() in (".mp4", ".mov", ".m4v")]
    if not rushs:
        raise SystemExit("aucun rush : la LUT se choisit en comparant les rushs étalonnés à l'inspiration")
    tir = np.random.default_rng(0)
    tirer = lambda v, n: v.reshape(-1, 3)[tir.integers(0, v.size // 3, n)]
    with ThreadPoolExecutor(2) as ex:
        extraits = list(ex.map(lambda f: echantillon(f, 12, cles=True)[0], rushs))
    src = np.concatenate([tirer(v, 40000 // len(rushs)) for v in extraits if len(v)])
    cible = tirer(insp, 40000)
    vise = signature(cible)

    tables = {n: luts.lire(luts.LUTS / f"{n}.cube") for n in luts.RECETTES}
    ecarts = {n: distance(signature(luts.appliquer(src, t)), vise) for n, t in tables.items()}
    ecarts_tries = sorted(ecarts.items(), key=lambda e: e[1])
    lut, ecart = ecarts_tries[0]
    table = tables[lut]
    if ecart > SEUIL_SUR_MESURE:
        nom = "Sur_Mesure_" + "".join(c for c in a.inspiration.stem if c.isalnum())[:16]
        t = sur_mesure(src, cible, nom)
        e = distance(signature(luts.appliquer(src, t)), vise)
        if e < 0.9 * ecart:  # sinon la LUT d'origine reste le choix le plus propre
            lut, table, ecart = nom, t, e
        else:
            (luts.LUTS / f"{nom}.cube").unlink()
    luts.publier()

    scenes = detect(str(a.inspiration), AdaptiveDetector(min_scene_len=6))
    coupes = max(0, len(scenes) - 1) / duree * 60
    voix = sum(f - d for d, f in segments_voix(a.inspiration)) / duree
    son = rythme(a.inspiration) or {"bpm_estime": 0}
    lum = float(luts.vers_oklab(cible)[:, 0].mean())
    mouv = float(np.abs(np.diff(insp, axis=0)).mean()) if len(insp) > 1 else 0
    g, pourquoi = genre(coupes, son["bpm_estime"], voix, lum, mouv)
    if a.genre:
        g, pourquoi = a.genre, "choisi à la main"
    res = {"inspiration": a.inspiration.name, "genre": g, "raison": pourquoi, "lut": lut, "ecart": round(ecart, 3),
           "ecarts": {k: round(v, 3) for k, v in ecarts_tries}, "effets": DOSES[g],
           "mesures": {"coupes_par_min": round(coupes, 1), "bpm": son["bpm_estime"], "part_voix": round(voix, 2), "luminosite": round(lum, 3)}}
    (RACINE / "analyse").mkdir(exist_ok=True)
    (RACINE / "analyse/style.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    r = cv2.resize(next(v[len(v) // 2] for v in extraits if len(v)), (640, 360))
    ins = cv2.resize(insp[len(insp) // 2], (640, 360))
    cv2.imwrite(str(RACINE / "analyse/style.jpg"), (np.hstack([r, luts.appliquer(r, table), ins])[..., ::-1] * 255).clip(0, 255).astype(np.uint8))
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
