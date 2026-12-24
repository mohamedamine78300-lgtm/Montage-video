"""Moteur sonore du studio : bruitages synthétisés, détection de voix, ducking et mixage à -14 LUFS.

  .venv/bin/python outils/sound_engine.py banque                      bruitages types dans temp/sfx/
  .venv/bin/python outils/sound_engine.py voix rushs/*.mov            y a-t-il une vraie voix ? (Silero VAD)
  .venv/bin/python outils/sound_engine.py mixer mix.json temp/mix.wav

mix.json (temps en secondes, gains en dB ; tout est facultatif sauf `duree`) :
{
  "duree": 30, "graine": 7,
  "musique": {"fichier": "temp/musique.wav", "gain": 0, "etouffer": [[10.2, 12.0]]},
  "rushs": [{"fichier": "rushs/vlog.mov", "depart": 4.5, "duree": 3, "t": 6, "gain": 0}],
  "sfx": [{"type": "whoosh", "t": 4.5}, {"type": "riser", "t": 12.0, "duree": 2.5}, {"type": "sub_drop", "t": 12.0, "gain": 2}],
  "ambiance": {"type": "ville", "gain": -30},
  "ducking": -10, "fondu": 2.0
}
`t` est l'instant musical : pic d'un whoosh, fin d'un riser, attaque d'un impact ou d'un sub_drop.
Un rush n'est gardé que si une voix y est détectée ("voix": "toujours" ou "jamais" pour forcer).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfilt, sosfiltfilt

RACINE = Path(__file__).resolve().parent.parent
VAD = RACINE / "assets/modeles/silero_vad.onnx"
SR = 48000
db = lambda x: 10 ** (x / 20)


# ---------- synthèse ----------

def filtre(x, f, genre, ordre=2):
    f = np.clip(f, 15, SR / 2 - 500)
    return sosfilt(butter(ordre, f, genre, fs=SR, output="sos"), x, axis=0)


def normer(x):
    return x / max(np.abs(x).max(), 1e-9)


def balayage(x, freq, largeur=1.4, blocs=40):
    """Passe-bande dont la fréquence centrale suit `freq(0..1)`, par fondu entre filtres fixes (sans clic)."""
    y, pos = np.zeros_like(x), np.linspace(0, blocs - 1, len(x))
    for b in range(blocs):
        a, z = np.searchsorted(pos, [b - 1, b + 1])
        d = max(0, a - SR // 10)  # le filtre démarre un peu avant pour être stabilisé
        f = freq(b / (blocs - 1))
        s = filtre(x[d:z], [f / largeur, f * largeur], "band")[a - d:]
        y[a:z] += s * (1 - np.abs(pos[a:z] - b))[:, None]
    return y


def elargir(x, retard=0.011):
    """Stéréo large mais compatible mono : côtés décorrélés au-dessus de 180 Hz seulement."""
    m = x.mean(1)
    d = int(retard * SR)
    cote = filtre(np.r_[np.zeros(d), m[:-d]] if len(m) > d else m * 0, 180, "high")
    return np.stack([x[:, 0] + 0.35 * cote, x[:, 1] - 0.35 * cote], 1)


def reverbe(x, rng, duree=1.2, dose=0.25, clair=5000):
    from scipy.signal import fftconvolve
    n = int(duree * SR)
    t = np.arange(n) / SR
    ri = filtre(rng.standard_normal((n, 2)), [180, clair], "band") * np.exp(-t * 6.9 / duree)[:, None]
    ri /= np.sqrt((ri ** 2).sum(0))
    h = np.stack([fftconvolve(x[:, k], ri[:, k]) for k in range(2)], 1)
    return np.pad(x, ((0, len(h) - len(x)), (0, 0))) + dose * h


def whoosh(rng, duree=0.7, grave=140, aigu=2400, pic=0.6, sens=1):
    """Passage d'air profond : souffle filtré, corps grave et panoramique. Renvoie (son, instant du pic)."""
    n = int(duree * SR)
    u = np.linspace(0, 1, n)
    env = np.where(u < pic, (u / pic) ** 2.4, np.clip((1 - u) / (1 - pic), 0, 1) ** 1.9)
    monte = lambda v: grave * (aigu / grave) ** (1 - abs(v - pic) / max(pic, 1 - pic))
    air = normer(balayage(rng.standard_normal((n, 2)), monte))
    corps = normer(balayage(rng.standard_normal((n, 2)), lambda v: 0.28 * monte(v) + 45, 1.6))
    x = (air * 0.55 + corps * 0.75) * env[:, None]
    p = sens * np.tanh((u - pic) * 5) * 0.6
    x *= np.stack([np.sqrt((1 - p) / 2), np.sqrt((1 + p) / 2)], 1) * np.sqrt(2)
    return normer(reverbe(elargir(x), rng, 0.8, 0.18)), pic * duree


def riser(rng, duree=2.5):
    """Montée de tension : bruit qui s'ouvre, nappe désaccordée d'une octave et pulsation qui accélère. Coupée net à la fin."""
    n = int(duree * SR)
    u = np.linspace(0, 1, n)
    souffle = normer(balayage(rng.standard_normal((n, 2)), lambda v: 220 * 32 ** v, 1.7))
    ton = np.zeros((n, 2))
    for k, ecart in enumerate((-0.006, 0.0, 0.007)):
        ph = 2 * np.pi * np.cumsum(98 * 2 ** (u ** 1.5) * (1 + ecart)) / SR
        v = sum(np.sin(h * ph) / h for h in (1, 2, 3, 4))
        ton += v[:, None] * ([1, 0.5] if k == 0 else [0.75, 0.75] if k == 1 else [0.5, 1])
    puls = 1 - 0.45 * u * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(3 * 4 ** u) / SR))
    x = (souffle * 0.7 + normer(ton) * 0.4) * (u ** 2.2 * puls)[:, None]
    x *= np.minimum(1, (duree - u * duree) / 0.012)[:, None]
    return normer(elargir(x)), duree


def sub_drop(rng, duree=1.8, haut=95, bas=32):
    """Chute de sub-basse. Un peu de saturation crée des harmoniques audibles sur un téléphone."""
    t = np.arange(int(duree * SR)) / SR
    x = np.sin(2 * np.pi * np.cumsum(bas + (haut - bas) * np.exp(-t * 4.5)) / SR)
    x = 0.8 * x + 0.35 * np.tanh(2.5 * x)
    x *= np.minimum(1, t / 0.003) * np.exp(-t * 2.4) * np.minimum(1, (duree - t) / 0.15)
    return normer(np.repeat(x[:, None], 2, 1)), 0.0


def impact(rng, duree=1.4):
    """Coup de cinéma : claquement, corps grave et queue de salle."""
    t = np.arange(int(0.6 * SR)) / SR
    corps = np.sin(2 * np.pi * np.cumsum(46 + 85 * np.exp(-t * 26)) / SR) * np.exp(-t * 8)
    clac = filtre(rng.standard_normal((len(t), 2)), [300, 3800], "band") * np.exp(-t * 60)[:, None]
    x = (normer(corps)[:, None] + 0.35 * normer(clac)) * np.minimum(1, t / 0.0015)[:, None]
    y = reverbe(x, rng, duree, 0.3, 2600)[: int(duree * SR)]
    return normer(y * np.minimum(1, np.arange(len(y))[::-1] / (0.1 * SR))[:, None]), 0.0


AMBIANCES = {"ville": ((90, 700), 0.13, 0.35), "vent": ((160, 900), 0.22, 0.6), "mer": ((180, 2600), 0.11, 0.8), "salle": ((70, 380), 0.05, 0.1)}


def ambiance(rng, duree=10, type="ville"):
    """Nappe stéréo large : deux canaux indépendants, volume qui ondule lentement."""
    (a, b), vit, prof = AMBIANCES[type]
    n = int(duree * SR)
    x = filtre(rng.standard_normal((n, 2)), [a, b], "band", 1)
    lent = lambda: np.interp(np.arange(n) / SR, np.arange(0, duree + 2 / vit, 1 / vit), rng.random(len(np.arange(0, duree + 2 / vit, 1 / vit))))
    x *= 1 - prof * np.stack([lent(), lent()], 1)
    f = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (min(1.0, duree / 4) * SR))
    return normer(x * f[:, None]), 0.0


SONS = {"whoosh": whoosh, "riser": riser, "sub_drop": sub_drop, "impact": impact, "ambiance": ambiance}
NIVEAUX = {"whoosh": -9, "riser": -10, "sub_drop": -4, "impact": -5}  # crête, par rapport à une musique à -14 LUFS


# ---------- lecture et voix ----------

def lire(fichier, sr=SR, canaux=2, depart=0, duree=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", str(depart), *(["-t", str(duree)] if duree else []), "-i", str(fichier),
                        "-map", "0:a:0", "-ac", str(canaux), "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if r.returncode:
        if b"matches no streams" in r.stderr:
            return np.zeros((0, canaux))
        raise RuntimeError(f"{fichier} : {r.stderr.decode().strip()}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, canaux).astype(float)


_session = None


def probabilites_voix(mono16k):
    """Probabilité de parole par bloc de 32 ms (Silero VAD v5, 16 kHz)."""
    global _session
    if _session is None:
        import onnxruntime as ort
        ort.set_default_logger_severity(3)
        o = ort.SessionOptions()
        o.inter_op_num_threads = o.intra_op_num_threads = 1
        _session = ort.InferenceSession(str(VAD), o, providers=["CPUExecutionProvider"])
    x = np.pad(mono16k, (64, -len(mono16k) % 512)).astype(np.float32)
    etat, p = np.zeros((2, 1, 128), np.float32), []
    for i in range(64, len(x), 512):
        s, etat = _session.run(None, {"input": x[None, i - 64:i + 512], "state": etat, "sr": np.array(16000, np.int64)})
        p.append(float(s[0, 0]))
    return np.array(p)


def segments_voix(fichier, depart=0, duree=None, seuil=0.5, minimum=0.25, trou=0.4):
    """Passages parlés [(début, fin)], en secondes depuis `depart`."""
    x = lire(fichier, 16000, 1, depart, duree)[:, 0]
    if not len(x):
        return []
    res = []
    for i in np.flatnonzero(probabilites_voix(x) > seuil):
        a, b = i * 0.032, (i + 1) * 0.032
        if res and a - res[-1][1] < trou:
            res[-1][1] = b
        else:
            res.append([a, b])
    return [(round(float(a), 2), round(float(b), 2)) for a, b in res if b - a >= minimum]


def nettoyer_voix(x):
    """Coupe le grondement (vent, moteur) et réduit le souffle sans abîmer la voix."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                        "highpass=f=90,afftdn=nr=10:nf=-40:tn=1,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=120:makeup=1",
                        "-f", "f32le", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float)[: len(x)]
    return np.pad(y, ((0, len(x) - len(y)), (0, 0)))


# ---------- mixage ----------

def etouffer(x, a, b):
    """Passe-bas progressif de a à b, puis réouverture nette sur le drop en b."""
    t = np.arange(len(x)) / SR
    m = np.clip((t - a) / (0.75 * (b - a)), 0, 1) * (t < b - 0.003)
    m = uniform_filter1d(m, 96)[:, None]
    return x * (1 - m) + sosfiltfilt(butter(4, 420, fs=SR, output="sos"), x, axis=0) * m * 1.2


def courbe_ducking(n, segments, creux):
    """Gain de la musique : baisse 150 ms avant la voix, remonte en douceur ~0,5 s après."""
    pas = SR // 200
    c = np.zeros(n // pas + 2)
    for a, b in segments:
        c[max(0, int((a - 0.15) * 200)): int((b + 0.25) * 200) + 1] = 1
    c = uniform_filter1d(maximum_filter1d(c, 9), 41, mode="nearest")
    return db(creux * np.interp(np.arange(n) / pas, np.arange(len(c)), c))


def mesurer(fichier, filtres=""):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(fichier), "-af", filtres + "loudnorm=I=-14:TP=-1.5:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, check=True).stderr
    d = json.loads(r[r.rindex("{"):])
    return float(d["input_i"]), float(d["input_tp"])


def niveler(x, cible):
    """Amène un signal à `cible` LUFS (approximation RMS pondérée, suffisante avant le réglage final)."""
    y = filtre(x, 80, "high")
    blocs = [np.mean(y[i:i + SR // 2] ** 2) for i in range(0, max(1, len(y) - SR // 2 + 1), SR // 4)]
    fort = [b for b in blocs if b > 0.1 * max(blocs)]
    return x * db(cible) / max(np.sqrt(np.mean(fort)), 1e-6)


def finaliser(brut, sortie, lufs=-14):
    gain = lufs - mesurer(brut)[0]
    chaine = lambda g: f"volume={g:.2f}dB,aresample=192000,alimiter=limit=0.8:attack=3:release=60:level=0,aresample={SR}"
    for _ in range(4):
        i, _tp = mesurer(brut, chaine(gain) + ",")
        if abs(i - lufs) < 0.1:
            break
        gain += lufs - i
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(brut), "-af", chaine(gain), "-c:a", "pcm_s16le", str(sortie)], check=True)
    return mesurer(sortie)


def mixer(spec, sortie):
    n = int(spec["duree"] * SR)
    rng = np.random.default_rng(spec.get("graine", 7))
    lit, voix, sfx, parles = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2)), []

    def poser(piste, son, t, gain):
        a = round(t * SR)
        son, a = son[max(0, -a):], max(0, a)
        son = son[: max(0, n - a)]
        piste[a:a + len(son)] += son * db(gain)

    m = spec.get("musique")
    if m:
        x = lire(RACINE / m["fichier"], depart=m.get("depart", 0), duree=spec["duree"])
        if len(x) < n - SR // 10:
            print(f"attention : la musique dure {len(x) / SR:.1f} s pour {spec['duree']} s (à prolonger sur les temps)", file=sys.stderr)
        x = niveler(x, -16)
        for a, b in m.get("etouffer", []):
            x = etouffer(x, a, b)
        poser(lit, x, 0, m.get("gain", 0))
    for r in spec.get("rushs", []):
        f, mode = RACINE / r["fichier"], r.get("voix", "auto")
        seg = segments_voix(f, r.get("depart", 0), r["duree"]) if mode != "jamais" else []
        if mode == "toujours" and not seg:
            seg = [(0, r["duree"])]
        if not seg:
            print(f"{f.name} à {r['t']} s : pas de voix, son coupé")
            continue
        x = lire(f, depart=r.get("depart", 0), duree=r["duree"])
        x = niveler(nettoyer_voix(x), -15)
        k = min(int(0.04 * SR), len(x) // 2)  # micro-fondus : aucune coupe audible
        x[:k] *= np.linspace(0, 1, k)[:, None]
        x[-k:] *= np.linspace(1, 0, k)[:, None]
        poser(voix, x, r["t"], r.get("gain", 0))
        parles += [(r["t"] + a, r["t"] + b) for a, b in seg]
        print(f"{f.name} à {r['t']} s : voix {seg}, musique baissée")
    for i, s in enumerate(spec.get("sfx", [])):
        opts = {k: v for k, v in s.items() if k not in ("type", "t", "gain")}
        if s["type"] == "whoosh":
            opts.setdefault("sens", 1 if i % 2 else -1)
        son, repere = SONS[s["type"]](rng, **opts)
        poser(sfx, son, s["t"] - repere, NIVEAUX[s["type"]] + s.get("gain", 0))
    if spec.get("ambiance"):
        a = spec["ambiance"]
        poser(lit, ambiance(rng, spec["duree"], a.get("type", "ville"))[0], 0, a.get("gain", -30))

    duck = courbe_ducking(n, parles, spec.get("ducking", -10))[:, None]
    mix = lit * duck + voix + sfx * np.sqrt(duck)
    reste = (n - np.arange(n)) / SR
    mix *= (np.clip((reste - 0.03) / max(spec.get("fondu", 2.0), 0.05), 0, 1) ** 1.3)[:, None]
    sortie = Path(sortie)
    brut = sortie.with_name(sortie.stem + "_brut.wav")
    sf.write(brut, 0.5 * normer(mix), SR, subtype="FLOAT")
    i, tp = finaliser(brut, sortie)
    brut.unlink()
    print(f"{sortie} : {i:.1f} LUFS, crête {tp:.1f} dBTP")
    return i, tp


def main():
    ap = argparse.ArgumentParser(description="Moteur sonore du studio.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("banque")
    v = sp.add_parser("voix")
    v.add_argument("fichiers", nargs="+", type=Path)
    m = sp.add_parser("mixer")
    m.add_argument("spec", type=Path)
    m.add_argument("sortie", type=Path)
    a = ap.parse_args()
    if a.cmd == "banque":
        d = RACINE / "temp/sfx"
        d.mkdir(parents=True, exist_ok=True)
        for nom, f in SONS.items():
            for suffixe, opts in ([(f"_{k}", {"type": k}) for k in AMBIANCES] if nom == "ambiance" else [("", {})]):
                son, _ = f(np.random.default_rng(1), **opts)
                sf.write(d / f"{nom}{suffixe}.wav", son * db(-3), SR, subtype="PCM_24")
        print(f"{len(list(d.glob('*.wav')))} bruitages dans {d}")
    elif a.cmd == "voix":
        for f in a.fichiers:
            print(f"{f.name} : {segments_voix(f) or 'pas de voix'}")
    else:
        mixer(json.loads(a.spec.read_text()), a.sortie)


if __name__ == "__main__":
    main()
