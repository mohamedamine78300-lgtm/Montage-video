"""Analyse les plans d'une ou plusieurs vidéos.

Usage : .venv/bin/python outils/analyser.py inspirations/*.mp4
Produit dans analyse/ : <nom>.json (plans, rythme) et <nom>.jpg (planche contact).
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import librosa
import numpy as np
from scenedetect import AdaptiveDetector, detect

SORTIE = Path(__file__).resolve().parent.parent / "analyse"


def rythme(video):
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "son.wav"
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-map", "0:a:0",
                            "-ac", "1", "-ar", "22050", str(wav)], capture_output=True)
        if r.returncode or not wav.exists():
            return None
        y, sr = librosa.load(wav, sr=None)
    if len(y) < sr or np.abs(y).max() < 1e-3:
        return None
    tempo, temps = librosa.beat.beat_track(y=y, sr=sr, units="time")
    return {"bpm_estime": round(float(np.atleast_1d(tempo)[0]), 1),
            "temps_forts_s": [round(float(t), 3) for t in temps]}


def analyser(video, seuil):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("vidéo illisible")
    fps = cap.get(cv2.CAP_PROP_FPS)
    largeur, hauteur = (int(cap.get(p)) for p in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
    scenes = detect(str(video), AdaptiveDetector(adaptive_threshold=seuil, min_scene_len=max(1, round(fps * 0.2))))
    debuts = [s.frame_num for s, _ in scenes] or [0]

    mesures = [{"lum": [], "net": [], "mouv": []} for _ in debuts]
    vignettes = {}
    n, plan, prec = 0, 0, None
    while True:
        ok, img = cap.read()
        if not ok:
            break
        if plan + 1 < len(debuts) and n >= debuts[plan + 1]:
            plan, prec = plan + 1, None
        petit = cv2.resize(img, (320, max(2, round(320 * img.shape[0] / img.shape[1]))), interpolation=cv2.INTER_AREA)
        gris = cv2.cvtColor(petit, cv2.COLOR_BGR2GRAY)
        m = mesures[plan]
        m["lum"].append(float(gris.mean()))
        m["net"].append(float(cv2.Laplacian(gris, cv2.CV_64F).var()))
        if prec is not None:
            m["mouv"].append(float(cv2.absdiff(gris, prec).mean()))
        prec = gris
        fin = debuts[plan + 1] if plan + 1 < len(debuts) else None
        # image du milieu ; pour le dernier plan, dont la fin est inconnue, on se base sur la détection
        milieu = (debuts[plan] + (fin or (scenes[-1][1].frame_num if scenes else int(cap.get(cv2.CAP_PROP_FRAME_COUNT))))) // 2
        if plan not in vignettes or n <= milieu:
            vignettes[plan] = petit
        n += 1
    cap.release()
    if not n:
        raise RuntimeError("aucune image décodée")

    plans = []
    for i, d in enumerate(debuts):
        f = debuts[i + 1] if i + 1 < len(debuts) else n
        moy = lambda k: round(float(np.mean(mesures[i][k])), 1) if mesures[i][k] else 0.0
        plans.append({"plan": i + 1, "debut_s": round(d / fps, 3), "fin_s": round(f / fps, 3),
                      "duree_s": round((f - d) / fps, 3), "luminosite": moy("lum"),
                      "nettete": moy("net"), "mouvement": moy("mouv")})

    cases = []
    for i, p in enumerate(plans):
        case = cv2.copyMakeBorder(vignettes[i], 26, 4, 2, 2, cv2.BORDER_CONSTANT)
        cv2.putText(case, f"{p['plan']}  {p['debut_s']:.2f}s  ({p['duree_s']:.2f}s)", (6, 19),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cases.append(case)
    cols = min(4, len(cases))
    cases += [np.zeros_like(cases[0])] * (-len(cases) % cols)
    planche = np.vstack([np.hstack(cases[i:i + cols]) for i in range(0, len(cases), cols)])

    durees = [p["duree_s"] for p in plans]
    res = {"fichier": video.name, "largeur": largeur, "hauteur": hauteur, "fps": round(fps, 3),
           "duree_s": round(n / fps, 3), "nb_plans": len(plans),
           "duree_moyenne_plan_s": round(float(np.mean(durees)), 3),
           "duree_mediane_plan_s": round(float(np.median(durees)), 3),
           "rythme": rythme(video), "plans": plans}
    SORTIE.mkdir(exist_ok=True)
    (SORTIE / f"{video.stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    cv2.imwrite(str(SORTIE / f"{video.stem}.jpg"), planche)
    bpm = res["rythme"]["bpm_estime"] if res["rythme"] else "-"
    print(f"{video.name} : {len(plans)} plan(s), {res['duree_s']}s, médiane {res['duree_mediane_plan_s']}s, BPM {bpm}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Analyse les plans et le rythme de vidéos.")
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--seuil", type=float, default=3.0, help="plus bas = plus de coupes détectées (défaut 3)")
    a = ap.parse_args()
    erreurs = 0
    for v in a.videos:
        try:
            analyser(v, a.seuil)
        except Exception as e:
            erreurs += 1
            print(f"{v} : échec ({e})", file=sys.stderr)
    sys.exit(bool(erreurs))
