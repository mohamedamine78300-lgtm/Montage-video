"""Quatre variantes « Sydney » : plans étalonnés une seule fois dans temp/variantes/, puis quatre conducteurs calés sur les temps.

Usage : .venv/bin/python outils/selection_variantes.py [--plans] [--mix]   -> src/montage-variantes.json, temp/variantes/*.mp4, temp/mix_version_N.wav
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import etalonner

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "temp/variantes"
# temps détectés par Librosa dans l'inspiration (129 BPM)
TEMPS = [0, .53, .98, 1.39, 1.83, 2.28, 2.74, 3.23, 3.72, 4.18, 4.64, 5.11, 5.57, 6.04, 6.5, 6.97, 7.43, 7.87, 8.36, 8.82, 9.29, 9.75, 10.19, 10.66, 11.12, 11.59, 12.05, 12.52,
         12.96, 13.42, 13.89, 14.35, 14.81, 15.28, 15.74, 16.21, 16.67, 17.14, 17.6, 18.04, 18.46, 18.97, 19.44, 19.9, 20.34, 20.78, 21.27, 21.73, 22.2]


def t(k):
    i = int(k)
    return TEMPS[i] + (TEMPS[i + 1] - TEMPS[i]) * (k - i)


MOTO, MIX, COTE, FLY = "copy_2846", "copy_2AC0", "copy_BA1E", "dji_fly_20260412"
# id : rush, départ (s), durée de sortie (s), gamma, ralenti 50 % (60 i/s), recadrage avant étalonnage, centre du zoom
BARRES = "crop=iw:ih*0.93:0:ih*0.035,"  # bandes noires déjà dans le rush
POOL = {
    "masque1": (MOTO, 2.3, 2.2, .9, 0, "", (.45, .4)), "masque2": (MOTO, 4.55, 2.2, .88, 0, "", (.5, .45)),
    "meute": (MOTO, 6.9, 2.3, 1, 0, "", (.6, .5)), "meute2": (MOTO, 9.95, .85, .92, 0, "", (.4, .5)),
    "rouler": (MOTO, 10.93, 1.15, 1, 0, "", (.5, .5)), "wheel_mur": (MOTO, 12.2, 1.75, 1, 0, "", (.55, .45)),
    "wheel_dos": (MOTO, 14.05, 1.8, 1, 0, "", (.55, .45)), "ville_pan": (MOTO, 16.55, .6, 1, 0, "", (.5, .5)),
    "wheel_face": (MOTO, 17.33, 1.4, 1, 0, "", (.5, .5)), "rue": (MOTO, 18.95, 1.6, 1, 0, "", (.5, .6)),
    "rue_ville": (MOTO, 20.75, 1.5, 1, 0, "", (.5, .6)), "passe_rouge": (MOTO, 23.45, .9, 1, 0, "", (.6, .5)),
    "moto_noir": (MOTO, 24.5, 1.75, 1.1, 0, "", (.5, .4)), "wheel_mur2": (MOTO, 26.4, 2.05, 1, 0, "", (.6, .5)),
    "fumee": (MOTO, 28.6, 1.75, .95, 0, "", (.5, .5)), "baie": (MOTO, 30.5, 1.95, 1, 0, "", (.5, .6)),
    "canette": ("dji_mimo_20260216_2325", 0, 1.25, 1, 0, "", (.45, .5)), "porsche": ("dji_mimo_20260216_2325", 1.4, 1.45, 1, 0, "", (.5, .5)),
    "volant_main": ("dji_mimo_20260216_135756", 13.5, 3.0, 1.15, 0, "", (.45, .5)), "montre": ("dji_mimo_20260216_135756", 5.45, .65, 1.05, 0, "", (.5, .6)),
    "route_pov": ("dji_mimo_20260216_135854", 0, 2.8, 1.1, 1, "", (.5, .4)), "reflet": ("dji_mimo_20260217_1939", .85, 2.7, 1.1, 1, "", (.5, .5)),
    "pont_mer": (MIX, 5.9, .75, 1, 0, "", (.5, .5)), "pont_virage": (COTE, 12.53, 2.27, 1, 0, "", (.55, .5)),
    "baie_turq": (COTE, 8.6, 2.9, .95, 0, BARRES, (.5, .5)), "plage_haut": (COTE, 7.05, 1.4, .95, 0, BARRES, (.5, .5)),
    "buisson": (COTE, 14.95, 1.8, 1, 0, "", (.5, .5)), "prairie": (COTE, 16.85, 1.88, 1, 0, "", (.5, .5)),
    "opera": (MIX, 5.1, .65, 1.2, 0, "", (.5, .5)), "luna_drone": (COTE, 5.3, 1.65, 1.25, 0, "", (.6, .6)),
    "luna_face": (MIX, 8.0, .28, 1.1, 0, "", (.5, .5)), "feux_rose": (MIX, 4.45, .55, 1.15, 0, "", (.5, .5)),
    "feux": ("dji_export_20260101_0532", .9, 2.75, 1.15, 0, "", (.45, .5)),
    "roue": (FLY, .5, 2.6, 1.25, 1, "crop=iw:iw*9/16:0:ih*0.59,", (.5, .5)), "luna_incl": (FLY, 9.3, 2.4, 1.25, 1, "crop=iw:iw*9/16:0:ih*0.55,", (.5, .5)),
    "phones": ("dji_export_20260126", .3, 1.0, 1.1, 0, "", (.5, .4)), "casquette": ("dji_export_20260126", 1.35, .65, 1.1, 0, "", (.5, .4)),
    "boutique": ("dji_export_20260127", .4, 1.6, 1.05, 0, "", (.45, .4)), "selfie": ("dji_export_20260218", 0, .6, 1, 0, "", (.35, .35)),
    "casque": ("dji_export_20260218", 1.25, 1.1, 1, 0, "", (.55, .4)), "rire": ("dji_export_20260218", 5.0, 1.0, .95, 0, "", (.4, .35)),
    "lunettes": ("dji_mimo_20260217_2005", 0, 1.0, 1.25, 0, "crop=iw:iw*9/16:0:ih*0.45,", (.5, .5)),
    "coucher": ("IMG_2620", .1, 3.0, .92, 1, "", (.6, .5)),
}
T1 = [("SYD", 3), ("NEY", 5)]
# (plan, décalage dans le plan en s, durée en temps, transition d'entrée)
VERSIONS = {
    "1": {"titre": T1, "place": (.5, .3), "plans": [
        ("porsche", 0, 3, "brulure"), ("roue", 0, 4, "brulure"), ("masque1", 0, 2, "flash"), ("reflet", .9, 2, "cut"), ("wheel_mur", .4, 2, "brulure"), ("luna_incl", 0, 2, "cut"),
        ("phones", 0, 2, "flash"), ("volant_main", 0, 1, "cut"), ("montre", .1, 1, "cut"), ("pont_virage", 0, 2, "brulure"), ("fumee", 0, 2, "cut"), ("lunettes", 0, 2, "flash"),
        ("feux", .6, 3, "brulure"), ("boutique", 0, 2, "cut"), ("wheel_dos", .3, 2, "zoom"), ("baie_turq", 0, 2, "brulure"), ("selfie", .1, 1, "cut"), ("moto_noir", .3, 2, "flash"), ("coucher", 0, 4, "brulure")]},
    "2": {"titre": [("SYD", 3), ("NEY", 4)], "place": (.5, .22), "plans": [
        ("wheel_face", .4, 2, "zoom"), ("fumee", 0, 1, "zoom"), ("baie", 0, 3, "zoom"), ("masque1", .2, 1, "zoom"), ("wheel_mur", .5, 2, "whipD"), ("meute", 0, .5, "cut"), ("meute2", 0, .5, "cut"),
        ("moto_noir", .2, 1, "whipG"), ("rouler", 0, 1, "whipD"), ("wheel_dos", .3, 2, "zoom"), ("volant_main", 0, 1, "whipG"), ("route_pov", 0, 1, "cut"), ("montre", .1, .5, "cut"), ("casquette", 0, .5, "cut"),
        ("rue", .1, 1, "whipD"), ("wheel_mur2", 0, 2, "zoom"), ("masque2", 0, 1, "whipG"), ("passe_rouge", .2, 1, "cut"), ("ville_pan", 0, 1, "whipD"), ("porsche", .7, 1, "whipG"), ("canette", 0, .5, "cut"), ("phones", .2, .5, "cut"),
        ("pont_virage", .5, 1, "zoom"), ("lunettes", 0, 1, "zoom"), ("rue_ville", 0, 1, "whipG"), ("pont_mer", 0, 1, "whipD"), ("roue", 0, 1, "zoom"), ("luna_incl", 0, 1, "whipG"), ("selfie", .1, 1, "cut"), ("feux", .8, 4, "zoom")]},
    "3": {"titre": [], "place": (.5, .5), "large": True, "plans": [
        ("pont_virage", 0, 4, "cut"), ("baie_turq", 0, 4, "fondu"), ("route_pov", 0, 4, "fondu"), ("reflet", 0, 4, "fondu"), ("prairie", 0, 3, "fondu"), ("wheel_mur2", .2, 3, "cut"), ("wheel_dos", 0, 3, "cut"),
        ("buisson", 0, 3, "fondu"), ("coucher", 0, 5, "fondu"), ("roue", 0, 4, "fondu"), ("luna_incl", 0, 4, "fondu"), ("feux", .3, 5, "fondu")]},
    "4": {"titre": T1, "place": (.5, .3), "pellicule": True, "plans": [
        ("masque2", 0, 3, "film"), ("baie_turq", 0, 4, "film"), ("canette", .3, .25, "cut"), ("volant_main", 0, .25, "cut"), ("montre", .2, .25, "cut"), ("rouler", 0, .25, "cut"),
        ("selfie", .05, 1, "flash"), ("casque", 0, 2, "cut"), ("phones", 0, 2, "film"), ("meute", 0, .25, "cut"), ("passe_rouge", .3, .25, "cut"), ("rue", .2, .25, "cut"), ("lunettes", 0, .25, "cut"),
        ("wheel_face", 0, 3, "film"), ("porsche", .4, 2, "brulure"), ("boutique", 0, 3, "film"), ("moto_noir", .6, .25, "cut"), ("fumee", .4, .25, "cut"), ("rue_ville", 0, .25, "cut"), ("meute2", 0, .25, "cut"),
        ("reflet", .9, 2, "film"), ("volant_main", 1.2, 2, "cut"), ("pont_mer", 0, 1, "flash"), ("rire", 0, 2, "film"), ("wheel_dos", .2, 3, "brulure"), ("opera", 0, .25, "cut"), ("luna_face", 0, .25, "cut"), ("feux_rose", 0, .25, "cut"), ("luna_incl", 1, .25, "cut"),
        ("masque1", .3, 2, "film"), ("luna_drone", 0, 1, "cut"), ("roue", 0, 1, "film"), ("feux", .3, 4, "brulure")]},
}
FONDU = 10  # images de recouvrement
# halo léger (0,08) autour des seules hautes lumières, cuit dans le plan : le rendu Remotion en est bien plus rapide
HALO = ",format=gbrp,split[a][b];[b]scale=iw/8:-2:flags=area,lutrgb=r='max(val-229,0)*9':g='max(val-229,0)*7':b='max(val-229,0)*6',gblur=sigma=5[g0];[g0][a]scale2ref=flags=bilinear[g][a2];[a2][g]blend=all_mode=screen:all_opacity=0.1,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"


def extraire(nom):
    rush, depart, duree, gamma, lent, cadre, _ = POOL[nom]
    sortie = SORTIE / f"{nom}.mp4"
    if sortie.exists():
        return
    src = next((RACINE / "rushs").glob(rush + "*"))
    if lent:  # vraies images seulement : 60 i/s minimum
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.split("\n")[0].strip(",").split("/")
        assert int(r[0]) / int(r[1]) > 59, f"{src.name} : cadence insuffisante pour un ralenti"
    vf = cadre + ("setpts=2*PTS," if lent else "") + etalonner.chaine(gamma, hauteur=1242) + HALO
    tmp = SORTIE / f".{nom}.tmp.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", "-ss", str(depart), "-i", str(src), "-map", "0:v:0", "-vf", vf, "-frames:v", str(round(duree * 30)), "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-g", "10", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709", str(tmp)], check=True, cwd=RACINE)
    tmp.rename(sortie)
    print("prêt :", nom, flush=True)


def conducteur():
    res = {}
    for v, d in VERSIONS.items():
        k, plans, pris = 0, [], {}
        for i, (nom, dec, temps, trans) in enumerate(d["plans"]):
            a, b = round(t(k) * 30), round(t(k + temps) * 30)
            k += temps
            suivant = d["plans"][i + 1][3] if i + 1 < len(d["plans"]) else ""
            dep, fin = round(dec * 30), b + (FONDU if suivant == "fondu" else 0)
            dispo = round(POOL[nom][2] * 30)
            assert dep + fin - a <= dispo, f"version {v}, {nom} : {dep + fin - a} images demandées, {dispo} disponibles"
            for x, y in pris.setdefault(nom, []):
                assert dep >= y or dep + fin - a <= x, f"version {v}, {nom} : images réutilisées"
            pris[nom].append((dep, dep + fin - a))
            plans.append({"id": nom, "depart": dep, "debut": a, "fin": fin, "coupe": b, "transition": trans, "sortie": suivant, "zoom": [1.02, 1.07] if i % 2 else [1.07, 1.02], "centre": list(POOL[nom][6])})
        res[v] = {"duree": round(t(k) * 30), "titre": [{"texte": s, "image": round(t(n) * 30)} for s, n in d["titre"]], "place": list(d["place"]),
                  "large": d.get("large", False), "pellicule": d.get("pellicule", False), "plans": plans}
    (RACINE / "src/montage-variantes.json").write_text(json.dumps(res, indent=1))
    return res


def mixer(v, d):
    s = d["duree"] / 30
    sfx = [{"type": "impact", "t": x["image"] / 30, "gain": -2} for x in d["titre"]]
    for p in d["plans"][1:]:
        x = p["debut"] / 30
        if p["transition"] in ("whipG", "whipD", "film"):
            sfx.append({"type": "whoosh", "t": x, "gain": -5})
        elif p["transition"] in ("zoom", "brulure"):
            sfx.append({"type": "whoosh", "t": x, "gain": -7})
        elif p["transition"] == "fondu":
            sfx.append({"type": "whoosh", "t": x + .15, "gain": -11})
    dernier = d["plans"][-1]["debut"] / 30
    sfx += [{"type": "riser", "t": dernier, "duree": 1.8, "gain": -4}, {"type": "sub_drop", "t": dernier, "gain": -3}]
    f = RACINE / f"analyse/mix_version_{v}.json"
    f.write_text(json.dumps({"duree": s, "musique": {"fichier": "temp/musique_insp423.wav", "etouffer": [[dernier - .9, dernier]]}, "sfx": sfx, "fondu": 1.8}, indent=1))
    subprocess.run([sys.executable, str(RACINE / "outils/sound_engine.py"), "mixer", str(f), str(RACINE / f"temp/mix_version_{v}.wav")], check=True)


if __name__ == "__main__":
    SORTIE.mkdir(parents=True, exist_ok=True)
    versions = conducteur()
    print({v: (d["duree"], len(d["plans"])) for v, d in versions.items()}, flush=True)
    if "--mix" in sys.argv:
        for v, d in versions.items():
            mixer(v, d)
    if "--plans" in sys.argv:
        utiles = [n for n in POOL if any(p["id"] == n for d in versions.values() for p in d["plans"])]
        with ThreadPoolExecutor(2) as ex:
            list(ex.map(extraire, utiles))
