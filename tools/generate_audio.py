#!/usr/bin/env python3
"""Genera audio + alignment para un capítulo desde cero.

Usa el endpoint /with-timestamps (igual que splice_audio.py), así
queda exactamente alineado con el resto del pipeline: spans karaoke
1:1 con el alignment, ffmpeg-concat consistente, mismo formato de
salida que el resto de los caps.

Uso (dos formas):
  generate_audio.py <texto.txt>  <out.mp3> [<out.alignment.json>]
  generate_audio.py <capítulo.html> <out.mp3>  <out.alignment.json>

Si la entrada es HTML, se extrae el texto narrable con extract_text.py
(mismo extractor que el resto del pipeline). Si es .txt, se usa tal cual.

Variables de entorno:
  ELEVENLABS_API_KEY        (requerida)
  ELEVENLABS_VOICE_ID       (requerida)
  ELEVENLABS_MODEL          (opcional, default eleven_multilingual_v2)
  ELEVENLABS_STABILITY      (opcional, default 0.65; baja para más variación)
  ELEVENLABS_SIMILARITY     (opcional, default 0.75)
  ELEVENLABS_STYLE          (opcional, default 0.20; alta para más dramático)
  ELEVENLABS_SPEAKER_BOOST  (opcional, default true)
  ELEVENLABS_SPEED          (opcional; 0.7-1.2, menos es más lento)
  ELEVENLABS_PARA_PAUSE     (opcional, default 0; segundos de silencio real que
                             se insertan entre párrafos — activa el modo
                             «párrafo por párrafo»: una llamada TTS por párrafo
                             con contexto prev/next y silencio concatenado por
                             ffmpeg. Útil para tono de cuento / leyenda cuando
                             el modelo no respeta bien los \\n\\n.)
  ELEVENLABS_WORKERS        (opcional, default 3; párrafos pedidos a la vez)
  ELEVENLABS_CACHE_DIR      (opcional; guarda cada respuesta para no volver a
                             gastar créditos si hay que rearmar el audio)

Clics entre párrafos: ElevenLabs a veces entrega un párrafo que arranca o
termina a todo volumen (sin ataque ni caída) y ese salto suena como un clic.
Por eso cada párrafo lleva un fundido muy corto en los bordes (FADE_IN /
FADE_OUT) y, si llega cortado a media voz, se vuelve a pedir (MAX_TOMAS).
"""
import array
import base64
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MAX_CHARS = 4500  # ElevenLabs eleven_multilingual_v2 acepta hasta ~5000
CTX_CHARS = 1000
FADE_IN = 0.012    # s; quita el clic sin comerse la primera consonante
FADE_OUT = 0.040   # s
MAX_TOMAS = 3      # intentos por párrafo si llega cortado a media voz
BORDE_DB = -35.0   # nivel de los 10 ms del borde desde el que se oye el corte


# Cómo se le escribe a la voz una palabra que en la página va distinta. El
# karaoke sigue mostrando la forma de la página. Una sola palabra por entrada.
PRONUNCIACION = {"Keynes": "Keins"}


def _cambiar(texto, pares):
    for a, b in pares:
        texto = re.sub(rf"\b{re.escape(a)}\b", b, texto)
    return texto


def a_voz(texto):
    # La raya o comilla de diálogo inicial hace que la voz arrastre la frase.
    texto = re.sub(r"^\s*[—»]\s*", "", texto)
    return _cambiar(texto, PRONUNCIACION.items())


def a_pagina(texto):
    return _cambiar(texto, [(v, k) for k, v in PRONUNCIACION.items()])


def split_text(text, limit=MAX_CHARS):
    """Parte por párrafos sin partir oraciones. Cada chunk ≤ limit."""
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        cand = (cur + "\n\n" + p) if cur else p
        if len(cand) <= limit:
            cur = cand
        else:
            if cur:
                chunks.append(cur)
            if len(p) <= limit:
                cur = p
            else:
                # Párrafo solo excede el límite: partir por oraciones
                buf = ""
                for tok in p.replace("? ", "?|S|").replace("! ", "!|S|").replace(". ", ".|S|").split("|S|"):
                    c2 = (buf + " " + tok) if buf else tok
                    if len(c2) <= limit:
                        buf = c2
                    else:
                        if buf:
                            chunks.append(buf)
                        buf = tok
                cur = buf
    if cur:
        chunks.append(cur)
    return chunks


def _env_float(name, default):
    v = os.environ.get(name)
    return float(v) if v is not None and v != "" else default


def _env_bool(name, default):
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    return v.strip().lower() not in ("0", "false", "no", "off")


def tts(text, voice_id, api_key, model, prev_text="", next_text="", toma=0, ajustes=None):
    text, prev_text, next_text = a_voz(text), a_voz(prev_text), a_voz(next_text)
    body = {
        "text": text,
        "model_id": model,
        "voice_settings": {
            "stability": _env_float("ELEVENLABS_STABILITY", 0.65),
            "similarity_boost": _env_float("ELEVENLABS_SIMILARITY", 0.75),
            "style": _env_float("ELEVENLABS_STYLE", 0.20),
            "use_speaker_boost": _env_bool("ELEVENLABS_SPEAKER_BOOST", True),
        },
    }
    if os.environ.get("ELEVENLABS_SPEED"):  # solo si se pide: así no cambia la clave de la caché
        body["voice_settings"]["speed"] = float(os.environ["ELEVENLABS_SPEED"])
    if ajustes:
        body["voice_settings"].update(ajustes)
    if prev_text:
        body["previous_text"] = prev_text[-CTX_CHARS:]
    if next_text:
        body["next_text"] = next_text[:CTX_CHARS]
    cache = None
    if os.environ.get("ELEVENLABS_CACHE_DIR"):
        clave = voice_id + json.dumps(body, sort_keys=True) + (f"#{toma}" if toma else "")
        cache = Path(os.environ["ELEVENLABS_CACHE_DIR"]) / (hashlib.sha1(clave.encode()).hexdigest() + ".json")
        if cache.exists():
            return json.loads(cache.read_text(encoding="utf-8"))
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    for intento in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(raw, encoding="utf-8")
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            msg = e.read().decode()
            if e.code == 429 and intento < 5:  # demasiadas peticiones a la vez
                time.sleep(2 * (intento + 1))
                continue
            raise RuntimeError(f"ElevenLabs error {e.code}: {msg}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if intento >= 3:  # la red sigue caída
                raise RuntimeError(f"Sin conexión con ElevenLabs: {e}")
            time.sleep(2 * (intento + 1))


def nivel_bordes(audio_mp3):
    """Nivel (dB) de los primeros y los últimos 10 ms del audio. Una toma
    limpia empieza y termina casi en silencio."""
    pcm = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", "44100", "pipe:1"],
        input=audio_mp3, stdout=subprocess.PIPE, check=True,
    ).stdout
    x = array.array("h", pcm[: len(pcm) // 2 * 2])

    def db(seg):
        r = math.sqrt(sum(v * v for v in seg) / max(1, len(seg))) / 32768
        return 20 * math.log10(max(r, 1e-6))

    return db(x[:441]), db(x[-441:])


def tts_limpio(text, *args, **kw):
    """Pide el párrafo y, si llega cortado a media voz, lo vuelve a pedir.
    Se queda con la toma de bordes más limpios."""
    mejor, mejor_db = None, None
    for toma in range(MAX_TOMAS):
        resp = tts(text, *args, toma=toma, **kw)
        ini, fin = nivel_bordes(base64.b64decode(resp["audio_base64"]))
        if a_voz(text)[:1] in "Nn":  # la «n» inicial siempre entra fuerte: no es un corte
            ini = -120.0
        if mejor is None or max(ini, fin) < mejor_db:
            mejor, mejor_db = resp, max(ini, fin)
        if mejor_db <= BORDE_DB:
            break
        print(f"  toma {toma + 1} cortada (inicio {ini:.0f} dB, final {fin:.0f} dB): {text[:40]!r}")
    return mejor


# El título se lee más ágil y sobrio que la narración: con los ajustes normales
# la voz arrastra «Capítulo» (alrededor de 1 s; dicho normal toma unos 0,65 s).
ES_TITULO = re.compile(r"Capítulo \d|(Prólogo|Epílogo)$")
AJUSTES_TITULO = {"stability": 0.6, "style": 0.25, "speed": 1.2}
TITULO_MAX = 0.70      # segundos para la primera palabra
TOMAS_TITULO = 10


def tts_titulo(text, *args, **kw):
    """Pide tomas del título hasta que la primera palabra salga ágil y con bordes limpios."""
    mejor, mejor_nota = None, None
    for toma in range(TOMAS_TITULO):
        resp = tts(text, *args, toma=toma, ajustes=AJUSTES_TITULO, **kw)
        a = resp["alignment"]
        w = chars_to_words(a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"])
        dura = w[0]["end"] - w[0]["start"]
        pausa = max((y["start"] - x["end"] for x, y in zip(w, w[1:])), default=0)
        borde = max(nivel_bordes(base64.b64decode(resp["audio_base64"])))
        nota = dura + (5 if borde > BORDE_DB else 0) + max(0, pausa - 0.35)
        if mejor is None or nota < mejor_nota:
            mejor, mejor_nota, dato = resp, nota, (toma, dura, w[-1]["end"] - w[0]["start"], borde)
        if mejor_nota <= TITULO_MAX:
            break
    print("  título: toma %d de %d, primera palabra %.2f s, total %.1f s, borde %.0f dB" % (dato[0], toma + 1, *dato[1:]))
    return mejor


def chars_to_words(characters, starts, ends):
    words, buf_c, buf_s, buf_e = [], [], [], []

    def flush():
        if not buf_c:
            return
        wt = a_pagina("".join(buf_c))
        if wt.strip():
            words.append({"text": wt, "start": buf_s[0], "end": buf_e[-1]})
        buf_c.clear(); buf_s.clear(); buf_e.clear()

    for ch, s, e in zip(characters, starts, ends):
        if ch.isspace() or ch == "\n":
            flush()
        else:
            buf_c.append(ch); buf_s.append(s); buf_e.append(e)
    flush()
    return words


def ffprobe_duration(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ]).decode().strip()
    return float(out)


def ffmpeg_normalize(src, dst):
    """Decodifica a WAV mono 44.1 kHz. Usamos WAV (PCM sin encoder delay) en
    todos los intermedios: si pusiéramos MP3, cada chunk arrastra ~25 ms de
    priming de libmp3lame, y al concatenar N chunks el karaoke se adelantaría
    N×25 ms respecto al audio real."""
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(src),
         "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "1", str(dst)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def ffmpeg_concat(parts, dst):
    """Concatena WAVs (precisos por PCM) y re-codifica una sola vez a MP3."""
    listfile = dst.parent / "concat.txt"
    abs_parts = [Path(p).resolve() for p in parts]
    listfile.write_text("\n".join(f"file '{p}'" for p in abs_parts) + "\n")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
             "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", "-ac", "1", str(dst)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    finally:
        if listfile.exists():
            listfile.unlink()


def ffmpeg_silence(duration, dst):
    """WAV mono de `duration` segundos de silencio, mismo sample rate/canales
    que los chunks normalizados para que la concatenación sea PCM-clean."""
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi",
         "-i", "anullsrc=channel_layout=mono:sample_rate=44100",
         "-t", f"{duration:.3f}",
         "-c:a", "pcm_s16le", str(dst)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def ffmpeg_trim_wav(src, dst, start, end):
    """Copia [start, end] segundos del WAV src al WAV dst (PCM, re-sample),
    con un fundido mínimo en los bordes para que el empalme no haga clic."""
    dur = end - start
    fades = (f"afade=t=in:st=0:d={FADE_IN}:curve=hsin,"
             f"afade=t=out:st={max(0.0, dur - FADE_OUT):.4f}:d={FADE_OUT}:curve=hsin")
    subprocess.run(
        ["ffmpeg", "-y",
         "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
         "-i", str(src), "-af", fades,
         "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "1", str(dst)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def split_paragraphs(text):
    """Devuelve lista de párrafos (separados por líneas en blanco)."""
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def split_hyphen(txt, s, e):
    """Parte un token en «-» (trade-off) o en «,» cuando separa dígitos (1,3):
    inject_word_spans usa \\w+ y rompe estos tokens en el HTML, así que acá
    los partimos también en el alignment, repartiendo el tiempo proporcional
    al número de caracteres de cada parte."""
    sep_re = re.compile(r'[-,]')
    if not sep_re.search(txt):
        return [(txt, s, e)]
    parts = [p for p in sep_re.split(txt) if p]
    if len(parts) < 2 or not all(re.search(r'\w', p) for p in parts):
        return [(txt, s, e)]
    total = sum(len(p) for p in parts)
    out, cur = [], s
    for p in parts:
        frac = len(p) / total
        nxt = cur + (e - s) * frac
        out.append((p, cur, nxt))
        cur = nxt
    return out


def main():
    if len(sys.argv) < 3:
        raise SystemExit(
            "uso:\n"
            "  generate_audio.py <texto.txt> <out.mp3> [<out.alignment.json>]\n"
            "  generate_audio.py <capítulo.html> <out.mp3> <out.alignment.json>"
        )
    in_path = Path(sys.argv[1])
    out_mp3 = Path(sys.argv[2])
    out_align = Path(sys.argv[3]) if len(sys.argv) >= 4 else None

    api_key = os.environ.get("ELEVENLABS_API_KEY")
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID")
    model = os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")
    if not api_key or not voice_id:
        raise SystemExit("Faltan ELEVENLABS_API_KEY o ELEVENLABS_VOICE_ID")

    # Lee texto narrable (mismo extractor que el pipeline)
    if in_path.suffix == ".html":
        text = subprocess.check_output(["python3", "tools/extract_text.py", str(in_path)]).decode().strip()
    else:
        text = in_path.read_text(encoding="utf-8").strip()

    para_pause = _env_float("ELEVENLABS_PARA_PAUSE", 0.0)
    para_mode = para_pause > 0.0

    if para_mode:
        chunks = split_paragraphs(text)
        print(f"Modo párrafo (pausa {para_pause:.2f}s). Texto: {len(text)} chars, "
              f"{len(chunks)} párrafo(s).")
    else:
        chunks = split_text(text)
        print(f"Texto: {len(text)} chars, {len(chunks)} chunk(s):")
        for i, c in enumerate(chunks, 1):
            print(f"  chunk {i}: {len(c)} chars")

    work = out_mp3.parent / ".gen_work"
    work.mkdir(parents=True, exist_ok=True)
    pieces, all_words, cum_offset = [], [], 0.0

    # Silencio reutilizable para separar párrafos (solo se genera una vez)
    silence_path = None
    if para_mode:
        silence_path = work / "silence.wav"
        ffmpeg_silence(para_pause, silence_path)

    def sintetizar(i):
        # En modo párrafo, prev/next usan hasta ~3 párrafos de contexto para
        # que la prosodia no se corte brusca entre párrafos aislados.
        if para_mode:
            prev_text = " ".join(chunks[max(0, i - 3):i])
            next_text = " ".join(chunks[i + 1:i + 4])
        else:
            prev_text = chunks[i - 1] if i > 0 else ""
            next_text = chunks[i + 1] if i + 1 < len(chunks) else ""
        pedir = tts_titulo if para_mode and i == 0 and ES_TITULO.match(chunks[0]) else tts_limpio
        return pedir(chunks[i], voice_id, api_key, model, prev_text=prev_text, next_text=next_text)

    label = "párrafo" if para_mode else "chunk"
    with ThreadPoolExecutor(int(_env_float("ELEVENLABS_WORKERS", 3))) as ex:
        respuestas = list(ex.map(sintetizar, range(len(chunks))))

    for i, ck in enumerate(chunks):
        print(f"\n[{i+1}/{len(chunks)}] {label} de {len(ck)} chars")
        resp = respuestas[i]
        audio = base64.b64decode(resp["audio_base64"])
        align = resp["alignment"]
        words = chars_to_words(
            align["characters"],
            align["character_start_times_seconds"],
            align["character_end_times_seconds"],
        )
        raw = work / f"chunk_{i:03d}.raw.mp3"
        nrm = work / f"chunk_{i:03d}.wav"
        raw.write_bytes(audio)
        ffmpeg_normalize(raw, nrm)
        dur = ffprobe_duration(nrm)

        # En modo párrafo, trimar silencio sobrante en los bordes:
        # ElevenLabs suele añadir 0.3-2 s de silencio al inicio/fin de cada
        # párrafo generado por separado. Sumado a la pausa controlada entre
        # párrafos, da la sensación de pausas demasiado largas.
        # Dejamos un pequeño margen (head_margin / tail_margin) para que la
        # voz no entre cortada.
        trim_shift = 0.0
        if para_mode and words:
            words_with_content = [w for w in words if re.search(r'\w', w["text"])]
            if words_with_content:
                HEAD_MARGIN = 0.08
                TAIL_MARGIN = 0.05
                trim_start = max(0.0, words_with_content[0]["start"] - HEAD_MARGIN)
                trim_end = min(dur, words_with_content[-1]["end"] + TAIL_MARGIN)
                # Siempre se pasa por aquí, aunque no haya nada que recortar:
                # los fundidos de los bordes son los que evitan el clic.
                trimmed = work / f"chunk_{i:03d}.trim.wav"
                ffmpeg_trim_wav(nrm, trimmed, trim_start, trim_end)
                nrm.unlink()
                nrm = trimmed
                dur = ffprobe_duration(nrm)
                trim_shift = trim_start
        pieces.append(nrm)

        for w in words:
            if not re.search(r'\w', w["text"]):
                continue
            for txt, s, e in split_hyphen(w["text"], w["start"], w["end"]):
                all_words.append({
                    "i": len(all_words),
                    "t": txt,
                    "s": round((s - trim_shift) + cum_offset, 3),
                    "e": round((e - trim_shift) + cum_offset, 3),
                })
        cum_offset += dur
        print(f"  {dur:.2f}s, palabras: {len(words)}, total: {cum_offset:.2f}s / {len(all_words)} palabras")

        # Silencio entre párrafos (no después del último)
        if para_mode and i < len(chunks) - 1:
            pieces.append(silence_path)
            cum_offset += para_pause

    ffmpeg_concat(pieces, out_mp3)
    final_dur = ffprobe_duration(out_mp3)

    if out_align:
        out = {
            "duration_seconds": final_dur,
            "word_count": len(all_words),
            "words": all_words,
        }
        out_align.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))

    # Limpieza
    for p in pieces:
        try: p.unlink()
        except: pass
    for stray in work.glob("*"):
        try: stray.unlink()
        except: pass
    try: work.rmdir()
    except: pass

    print()
    print(f"OK: {out_mp3} ({out_mp3.stat().st_size // 1024} KB, {final_dur:.1f}s)")
    if out_align:
        print(f"OK: {out_align} ({len(all_words)} palabras)")


if __name__ == "__main__":
    main()
