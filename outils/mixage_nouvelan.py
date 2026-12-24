"""Prolonge la musique de l'inspiration à 30 s sur les temps et mixe les effets : temp/mix30s.wav, -14 LUFS."""
import json
import subprocess

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt

from mixage_voyage import bruit, impact
from selection import RACINE, TEMP

SR, FIN = 48000, 30.0
N = int(SR * FIN)
rng = np.random.default_rng(7)
# Extraits de la musique, en numéros d'impacts (None = début) : 21 impacts en sortie.
# Raccords choisis entre les impacts dont le spectre voisin est le plus proche.
CHEMIN = [(None, 1), (0, 5), (1, 7), (3, 7), (3, 7)]


def impacts(y):
    """Instants précis des 8 impacts de la musique (Librosa, résolution 1 ms)."""
    o = librosa.onset.onset_strength(y=y, sr=SR, hop_length=48, n_fft=1024)
    grille = [5.01 + 1.1764 * k for k in range(8)]
    return [(int((t - 0.06) * 1000) + int(o[int((t - 0.06) * 1000):int((t + 0.06) * 1000)].argmax())) / 1000 for t in grille]


def prolonger(mus, h):
    """Enchaîne les extraits ; fondu croisé de 60 ms juste avant l'impact, qui masque le raccord."""
    f, marge = int(0.06 * SR), int(0.02 * SR)
    pos = lambda k: int(h[k] * SR) - marge
    out, temps = mus[:0], []
    for i, (a, b) in enumerate(CHEMIN):
        debut = 0 if a is None else pos(a) - f
        fin = pos(b) if i < len(CHEMIN) - 1 else int((h[7] + 1.62) * SR)
        seg = mus[debut:fin].copy()
        base = len(out) if i == 0 else len(out) - f
        for k in range(8):  # l'impact de fin appartient à l'extrait suivant
            if (a is None or k >= a) and (k < b or (i == len(CHEMIN) - 1 and k == b)):
                temps.append((base + int(h[k] * SR) - debut) / SR)
        if i:
            r = np.linspace(0, np.pi / 2, f)[:, None]
            out[-f:] = out[-f:] * np.cos(r) + seg[:f] * np.sin(r)
            seg = seg[f:]
        out = np.concatenate([out, seg])
    return np.pad(out, ((0, max(0, N - len(out))), (0, 0)))[:N], temps


def filtre_etouffe(x, a, b, plein=0.0):
    """Passe-bas progressif de a à b (s), puis réouverture nette sur le drop."""
    t = np.arange(len(x)) / SR
    y = sosfiltfilt(butter(4, 420, fs=SR, output="sos"), x, axis=0)
    m = np.clip((t - a) / (0.75 * (b - a)), 0, 1) * (t < b - 0.004)
    m = np.convolve(m, np.ones(96) / 96, "same")[:, None] * (1 - plein)
    return x * (1 - m) + y * m * 1.25


def riser(duree):
    n = int(duree * SR)
    t = np.linspace(0, 1, n)
    x = bruit(duree, 250, 6500, 0.985)
    ton = np.sin(2 * np.pi * np.cumsum(110 * 4 ** t) / SR) * t ** 3 * np.minimum(1, (1 - t) * 60)
    return x + 0.25 * ton[:, None]


def mesurer(f, filtre=""):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(f), "-af", filtre + "loudnorm=I=-14:TP=-1.5:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    d = json.loads(r[r.rindex("{"):])
    return float(d["input_i"]), float(d["input_tp"])


def main():
    wav = TEMP / "musique30s_source.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(TEMP / "inspiration30s.mp4"), "-vn", "-ac", "2", "-ar", str(SR), str(wav)], check=True)
    src, _ = sf.read(wav)
    h = impacts(src.mean(1)[: 15 * SR])
    mus, temps = prolonger(src, h)
    sf.write(TEMP / "musique30s.wav", mus, SR)
    images = [round(t * 30) for t in temps]
    print("impacts source :", h, "\nimpacts sortie :", np.round(temps, 3).tolist(), "\nimages :", images)
    t = np.arange(N) / SR
    drop = temps[11]
    ref = np.sqrt((mus[: 28 * SR] ** 2).mean())
    mus = filtre_etouffe(mus, 3.9, temps[0])
    mus = filtre_etouffe(mus, temps[8], drop)
    sfx = np.zeros_like(mus)

    def poser(son, instant, gain):
        a = int(instant * SR)
        son = son[max(0, -a):]
        a = max(0, a)
        son = son[: N - a]
        sfx[a:a + len(son)] += son * gain * ref

    intro = [0.358, 1.493, 2.636]  # accents détectés dans l'introduction
    for x, g in zip(intro, (2.2, 2.2, 1.6)):
        poser(impact(0.9), x, g)
    poser(bruit(0.75, 2600, 350, 0.75), 3.37, 1.4)  # chute des lettres
    poser(riser(1.1), temps[0] - 1.1, 1.1)
    poser(riser(3.4), drop - 3.4, 1.9)
    for k, x in enumerate(temps):
        poser(impact(1.3 if k == 11 else 0.45), x, {0: 1.8, 11: 3.0}.get(k, 1.0))
    traine = bruit(1.8, 5000, 900, 0.02)  # retombée après le drop
    poser(traine, drop, 1.1)
    plans = json.loads((RACINE / "src/montage-nouvelan.json").read_text())
    for p in plans[1:]:
        if p["id"] not in ("happy",):
            poser(bruit(0.34, 700, 2600, 0.62), p["debut"] / 30 - 0.21, 0.7)
    fondu = lambda d, e: (np.clip((FIN - 0.03 - t) / d, 0, 1) ** e)[:, None]
    mix = mus * fondu(2.0, 1.3) + sfx * fondu(1.0, 1)
    brut = TEMP / "mix30s_brut.wav"
    sf.write(brut, mix * 0.5 / np.abs(mix).max(), SR, subtype="FLOAT")
    gain = -14 - mesurer(brut)[0]
    for _ in range(5):
        f = f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.8:attack=3:release=60:level=0,aresample={SR},"
        gain += -14 - mesurer(brut, f)[0]
    f = f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.8:attack=3:release=60:level=0,aresample={SR}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(brut), "-af", f, "-c:a", "pcm_s16le", str(TEMP / "mix30s.wav")], check=True)
    print("mix30s.wav : %.1f LUFS, crête %.1f dBTP" % mesurer(TEMP / "mix30s.wav"))


if __name__ == "__main__":
    main()
