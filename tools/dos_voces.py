#!/usr/bin/env python3
"""Une un capítulo contado por dos voces, cada una con su música.

Narradora (música A, como en los demás capítulos) → silencio → la música B
sola y suave (--intro segundos) → segunda voz. Al terminar la segunda voz la música B
crece y suena completa, hasta que la pista acaba sola.

Uso:
  dos_voces.py <a.wav> <a.json> <b.wav> <b.json> <musicaA> <musicaB> <salida.mp3> <salida.json>
               [--desde 0] [--hasta <fin de la pista>] [--silencio 1.5] [--intro 9.6]
"""
import argparse
import json
import subprocess

import numpy as np

SR = 44100


def leer(f, desde=0.0):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(desde), "-i", f, "-f", "f32le",
                          "-ac", "1", "-ar", str(SR), "pipe:1"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def nivel(x):
    """RMS de lo que es voz (ignora las pausas)."""
    e = np.sqrt((x[: len(x) // 441 * 441].reshape(-1, 441) ** 2).mean(1))
    return float(np.sqrt((e[e > .01] ** 2).mean()))


p = argparse.ArgumentParser()
p.add_argument("f", nargs=8)
p.add_argument("--desde", type=float, default=0)     # s de la música B por donde arranca
p.add_argument("--hasta", type=float)                  # s de la música B donde termina el capítulo; sin él, suena toda
p.add_argument("--silencio", type=float, default=1.5)
p.add_argument("--intro", type=float, default=9.6)       # s de música B sola antes de la segunda voz (un respiro de la melodía)
a = p.parse_args()
va, ja, vb, jb, ma, mb, out, outj = a.f
A, B, MA, MB = leer(va), leer(vb), leer(ma), leer(mb, a.desde)
B *= min(nivel(A) / nivel(B), 0.97 / np.abs(B).max())   # las dos voces al mismo volumen
s = lambda t: int(round(t * SR))
tm = len(A) / SR + a.silencio                    # arranca la música B
t0 = tm + a.intro                                # entra la segunda voz
dm = a.hasta - a.desde if a.hasta else len(MB) / SR
fin = tm + dm
voz, mus = np.zeros(s(fin), np.float32), np.zeros(s(fin), np.float32)
voz[:len(A)] = A
voz[s(t0):s(t0) + len(B)] = B

# Música A: 20 % con entrada de 3 s; se apaga con la última frase y deja silencio.
n = len(A) + s(.5)
x = np.resize(MA, n) * .20
x[:s(3)] *= np.linspace(0, 1, s(3))
x[-s(3):] *= np.linspace(1, 0, s(3))
mus[:n] = x
# Música B: entra sola y suave, acompaña por debajo de la voz (baja a medida que
# la pista crece, para no tapar las últimas frases) y al callar la voz sube para
# el final. Solo se apaga a mano si se corta antes de que la pista acabe.
n = min(len(mus) - s(tm), len(MB))
t, dv, i = np.arange(n) / SR, len(B) / SR, a.intro
g = np.interp(t, [0, 1.2, i - 1.5, i, i + dv * .25, i + dv * .6, i + dv, i + dv + 2,
                  n / SR - (2 if a.hasta else .05), n / SR],
              [0, .55, .55, .42, .34, .18, .16, .70, .70, 0])
mus[s(tm):s(tm) + n] = MB[:n] * g

# Misma escala que mix_music.py (amix deja cada pista a la mitad).
y = np.clip((voz + mus) / 2, -1, 1)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                "-c:a", "libmp3lame", "-b:a", "128k", out], input=y.astype("<f4").tobytes(), check=True)
wa, wb = json.load(open(ja))["words"], json.load(open(jb))["words"]
W = wa + [{"i": len(wa) + w["i"], "t": w["t"], "s": round(w["s"] + t0, 3), "e": round(w["e"] + t0, 3)} for w in wb]
json.dump({"duration_seconds": round(fin, 3), "word_count": len(W), "words": W},
          open(outj, "w"), ensure_ascii=False, separators=(",", ":"))
db = lambda q: 20 * np.log10(max(float(np.sqrt((q ** 2).mean())), 1e-6))
print(f"OK: {out} ({fin:.1f} s, música B en {tm:.2f} s, segunda voz en {t0:.2f} s)")
for k in range(0, int(fin - tm), 4):
    i, j = s(tm + k), s(min(tm + k + 4, fin))
    print("  +%2d s  voz %4.0f dB  música %4.0f dB" % (k, db(voz[i:j] / 2), db(mus[i:j] / 2)))
