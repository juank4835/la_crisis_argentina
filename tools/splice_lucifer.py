#!/usr/bin/env python3
"""Reemplaza los 3 parlamentos de Lucifer en el audio del cap 3 por
versiones re-sintetizadas con la voz de Lucifer, usando splice_audio.py.

Ejecuta los splices en ORDEN INVERSO (el último primero) para que los
índices de los anteriores no se desplacen tras cada corte.

Variables de entorno:
  ELEVENLABS_API_KEY          (requerida)
  ELEVENLABS_VOICE_ID_LUCIFER (requerida) — voz para los parlamentos
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = "llegada-de-lucifer"
MP3 = ROOT / f"audio/{SLUG}.mp3"
ALIGN = ROOT / f"audio/{SLUG}.alignment.json"

# Los 3 parlamentos EXACTOS (tal cual los va narrar el TTS)
LUCIFER_QUOTES = [
    'Desde hoy, el único billete que vale en el barrio es el billete Lucifer. '
    'Se acabaron el billete Fortunato y el billete Aurelio. '
    'Y todo el mundo está obligado a recibir el mío.',

    'El precio de esperar ya no lo deciden los vecinos. Lo decido yo: 6 %.',

    'Y ustedes, don Fortunato y don Aurelio, tranquilos. Presten lo que quieran. '
    'Si un día la gente viene toda junta por sus ladrillos, yo imprimo billetes y los rescato. '
    'Eso sí, recuerden: solo pueden prestar mis billetes, porque el billete Fortunato '
    'y el billete Aurelio ahora son ilegales. ¡Muajajajá!',
]

# Voice settings opcional: un villano con más expresividad (style alto,
# stability más baja para que module más y no suene plano)
LUCIFER_VOICE_SETTINGS = {
    "stability": 0.40,
    "similarity_boost": 0.75,
    "style": 0.65,
    "use_speaker_boost": True,
}

PAD = 0.03  # segundos de respiro al cortar


def norm_word(s: str) -> str:
    """Sólo letras y dígitos, en minúsculas. Para matchear con el alignment."""
    return re.sub(r'[^\w]', '', s).lower()


def find_quote_in_alignment(quote: str, words):
    """Devuelve (start_idx, end_idx) exclusivo donde empieza y termina el quote."""
    target = [norm_word(w) for w in quote.split() if norm_word(w)]
    norm_w = [norm_word(w['t']) for w in words]
    n = len(target)
    for i in range(len(norm_w) - n + 1):
        if norm_w[i:i + n] == target:
            return i, i + n
    # Fallback: buscar solapamiento parcial (los primeros 5 y últimos 5 tokens)
    head = target[:5]; tail = target[-5:]
    for i in range(len(norm_w) - len(head) + 1):
        if norm_w[i:i + len(head)] == head:
            # buscar tail después de i+len(head)
            for j in range(i + len(head), len(norm_w) - len(tail) + 1):
                if norm_w[j:j + len(tail)] == tail:
                    return i, j + len(tail)
    raise SystemExit(f"No encontré el quote en el alignment:\n  target({n} palabras): {target[:8]}...{target[-5:]}")


def run_splice(plan: dict, voice_id_lucifer: str):
    plan_file = ROOT / "tools" / ".lucifer_plan.json"
    plan_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    env = os.environ.copy()
    env["ELEVENLABS_VOICE_ID"] = voice_id_lucifer
    result = subprocess.run(
        ["python3", str(ROOT / "tools" / "splice_audio.py"), str(plan_file)],
        env=env, capture_output=True, text=True,
    )
    plan_file.unlink()
    if result.returncode != 0:
        print(result.stdout); print(result.stderr, file=sys.stderr)
        raise SystemExit(f"splice_audio.py falló con código {result.returncode}")
    print(result.stdout)


def main():
    voice_id_lucifer = os.environ.get("ELEVENLABS_VOICE_ID_LUCIFER")
    if not voice_id_lucifer:
        raise SystemExit("Falta ELEVENLABS_VOICE_ID_LUCIFER")

    # Hacemos splice en orden INVERSO (último → primero).
    # Después de cada splice, mp3 y alignment se actualizan in-place.
    for idx in range(len(LUCIFER_QUOTES) - 1, -1, -1):
        quote = LUCIFER_QUOTES[idx]
        align_data = json.loads(ALIGN.read_text(encoding="utf-8"))
        words = align_data["words"]
        duration = align_data["duration_seconds"]

        start_idx, end_idx = find_quote_in_alignment(quote, words)
        cut_start = max(0.0, words[start_idx]["s"] - PAD)
        cut_end   = min(duration, words[end_idx - 1]["e"] + PAD)

        # Contexto para que el TTS respete prosodia
        prev_text = ' '.join(w['t'] for w in words[max(0, start_idx - 40):start_idx])
        next_text = ' '.join(w['t'] for w in words[end_idx:end_idx + 40])

        print(f"\n═══ Parlamento {idx + 1}/{len(LUCIFER_QUOTES)} ═══")
        print(f"  palabras {start_idx}–{end_idx} ({end_idx - start_idx} palabras)")
        print(f"  corte [{cut_start:.2f}s – {cut_end:.2f}s]")
        print(f"  primer token: {words[start_idx]['t']!r}")
        print(f"  último token: {words[end_idx - 1]['t']!r}")

        plan = {
            "in_mp3": str(MP3),
            "in_alignment": str(ALIGN),
            "out_mp3": str(MP3),            # in-place
            "out_alignment": str(ALIGN),
            "old_start_idx": start_idx,
            "old_end_idx": end_idx,
            "old_duration_seconds": duration,
            "cut_start_seconds": round(cut_start, 3),
            "cut_end_seconds": round(cut_end, 3),
            "new_fragment_text": quote,
            "previous_text": prev_text,
            "next_text": next_text,
            "voice_settings": LUCIFER_VOICE_SETTINGS,
        }
        run_splice(plan, voice_id_lucifer)

    print("\n✓ Los 3 parlamentos de Lucifer quedaron en el audio.")


if __name__ == "__main__":
    main()
