#!/usr/bin/env python3
"""Mezcla una narración (voz) con una pista de música de fondo.

- La música se pone en bucle hasta cubrir toda la voz.
- Volumen de la música al 20 % (parámetro --volume).
- Fade-in al comienzo y fade-out al final (parámetro --fade, segundos).
- Duración final = duración de la voz (la música se recorta allí).
- Salida MP3 mono 128 kbps 44.1 kHz, igual formato que el pipeline de audio.

La duración NO cambia respecto a la voz original, así que cualquier
alignment.json generado con la voz sigue siendo válido tras el mix.

Uso:
  mix_music.py <voz.mp3> <musica.mp3> <salida.mp3>
               [--volume 0.20] [--fade 3]
"""
import argparse
import subprocess
import sys
from pathlib import Path


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ]).decode().strip()
    return float(out)


def mix(voice: Path, music: Path, out: Path, volume: float, fade: float) -> None:
    voice_dur = ffprobe_duration(voice)
    fade_out_start = max(0.0, voice_dur - fade)

    # [1:a] música: downmix a mono, volumen, fade in/out.
    # amix duration=first → la salida termina cuando acaba la voz.
    filt = (
        f"[1:a]aformat=channel_layouts=mono,"
        f"volume={volume},"
        f"afade=t=in:st=0:d={fade:.2f},"
        f"afade=t=out:st={fade_out_start:.3f}:d={fade:.2f}[bg];"
        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=0,"
        f"aformat=channel_layouts=mono[out]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(voice),
        "-stream_loop", "-1", "-i", str(music),
        "-filter_complex", filt,
        "-map", "[out]",
        "-t", f"{voice_dur:.3f}",
        "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", "-ac", "1",
        str(out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    out_dur = ffprobe_duration(out)
    size_kb = out.stat().st_size // 1024
    print(f"OK: {out} ({size_kb} KB, {out_dur:.1f}s, música al {int(volume*100)} %, fade {fade:.1f}s)")


def main() -> None:
    p = argparse.ArgumentParser(description="Mezcla voz + música de fondo")
    p.add_argument("voice", type=Path, help="MP3 de la narración")
    p.add_argument("music", type=Path, help="MP3 de la música de fondo")
    p.add_argument("out", type=Path, help="MP3 de salida")
    p.add_argument("--volume", type=float, default=0.20,
                   help="Volumen de la música (0.0–1.0), default 0.20")
    p.add_argument("--fade", type=float, default=3.0,
                   help="Duración de fade-in/out en segundos, default 3")
    a = p.parse_args()

    for f in (a.voice, a.music):
        if not f.exists():
            raise SystemExit(f"No existe: {f}")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    mix(a.voice, a.music, a.out, a.volume, a.fade)


if __name__ == "__main__":
    main()
