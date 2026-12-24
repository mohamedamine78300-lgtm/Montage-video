"""Mixe la musique de l'inspiration et des effets sonores synthétisés : temp/mix3.wav, -14 LUFS, crête < -1 dBTP."""
import json
import subprocess

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

from selection import RACINE, TEMP

SR, FIN = 48000, 15.2
rng = np.random.default_rng(3)


def bruit(duree, f0, f1, pic):
    """Whoosh : bruit filtré dont la fréquence glisse de f0 à f1, volume maximal à la fraction `pic`."""
    n = int(duree * SR)
    x = rng.standard_normal((n, 2))
    y, blocs = np.zeros_like(x), 24
    poids = np.linspace(0, blocs - 1, n)
    for b in range(blocs):
        f = f0 * (f1 / f0) ** (b / (blocs - 1))
        s = sosfilt(butter(2, [f * 0.6, f * 1.6], "band", fs=SR, output="sos"), x, axis=0)
        y += s * np.clip(1 - np.abs(poids - b), 0, 1)[:, None]
    t = np.linspace(0, 1, n)
    env = np.where(t < pic, (t / pic) ** 2, ((1 - t) / (1 - pic)) ** 1.6)
    y *= env[:, None]
    return y / np.abs(y).max()


def impact(duree=0.9):
    t = np.arange(int(duree * SR)) / SR
    phase = 2 * np.pi * np.cumsum(42 + 70 * np.exp(-t * 22)) / SR
    x = np.sin(phase) * np.exp(-t * 5.5)
    x += 0.25 * sosfilt(butter(2, 1800, fs=SR, output="sos"), rng.standard_normal(len(t))) * np.exp(-t * 45)
    x *= np.minimum(1, t / 0.002)
    return np.repeat((x / np.abs(x).max())[:, None], 2, 1)


def tic():
    t = np.arange(int(0.09 * SR)) / SR
    x = (np.sin(2 * np.pi * 1150 * t) + 0.5 * np.sin(2 * np.pi * 2300 * t)) * np.exp(-t * 75) * np.minimum(1, t / 0.001)
    return np.repeat((x / np.abs(x).max())[:, None], 2, 1)


def main():
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(TEMP / "musique3.m4a"), "-t", str(FIN), "-ar", str(SR),
                    str(TEMP / "musique3.wav")], check=True)
    mus, _ = sf.read(TEMP / "musique3.wav")
    n = int(FIN * SR)
    mus = np.pad(mus, ((0, max(0, n - len(mus))), (0, 0)))[:n]
    t = np.arange(n) / SR
    # coupe avant le jingle TikTok ; fondu progressif sur 1,3 s
    mus *= (np.clip((FIN - 0.05 - t) / 1.3, 0, 1) ** 1.2)[:, None]
    ref = np.sqrt((mus[: 13 * SR] ** 2).mean())
    sfx = np.zeros_like(mus)

    def poser(son, instant, gain):
        a = int(instant * SR)
        son = son[max(0, -a):]
        a = max(0, a)
        son = son[: n - a]
        sfx[a:a + len(son)] += son * gain * ref

    for i in range(6):
        poser(tic(), round(11 + i * 8.84) / 30, 0.8)
    poser(bruit(0.75, 2600, 350, 0.75), 3.37, 1.5)  # chute des lettres
    poser(bruit(0.7, 300, 3200, 0.9), 4.5 - 0.63, 1.3)  # montée vers la première coupe
    poser(impact(), 4.5, 2.2)
    plans = json.loads((RACINE / "src/montage-voyage.json").read_text())
    for p in plans[2:]:
        poser(bruit(0.34, 700, 2600, 0.62), p["debut"] / 30 - 0.21, 0.75)
    for k in range(9):  # l'inspiration a déjà un coup sur chaque titre : simple renfort grave
        poser(impact(0.4), 5.01 + k * 1.1775, 0.8)
    mix = mus + sfx * (np.clip((FIN - 0.05 - t) / 0.6, 0, 1))[:, None]
    brut = TEMP / "mix3_brut.wav"
    sf.write(brut, mix * 0.5 / np.abs(mix).max(), SR, subtype="FLOAT")

    def mesurer(f, filtre=""):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(f), "-af", filtre + "loudnorm=I=-14:TP=-1.5:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
        d = json.loads(r[r.rindex("{"):])
        return float(d["input_i"]), float(d["input_tp"])

    gain = -14 - mesurer(brut)[0]
    for _ in range(4):  # gain puis limiteur suréchantillonné, ajusté jusqu'à -14 LUFS
        f = f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.8:attack=3:release=60:level=0,aresample={SR},"
        i, tp = mesurer(brut, f)
        gain += -14 - i
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(brut), "-af", f[:-1], "-c:a", "pcm_s16le", str(TEMP / "mix3.wav")], check=True)
    i, tp = mesurer(TEMP / "mix3.wav")
    print(f"mix3.wav : {i} LUFS, crête {tp} dBTP, gain {gain:.1f} dB")


if __name__ == "__main__":
    main()
