#!/usr/bin/env python3
"""Construye el libro «El reino de los ladrillos de papel»
desde /Users/juank4835/Downloads/Crisis argentina.md.

Sin audio ni karaoke. Solo lectura, tema sepia/oscuro/claro.
Genera: index.html + un .html por capítulo.
"""
import html as html_lib
import re
from pathlib import Path

SOURCE_MD = Path("/Users/juank4835/Downloads/Crisis argentina.md")
NARRATED_MD = Path("/Users/juank4835/Downloads/bodega-narrada.md")
OUT = Path(__file__).resolve().parent.parent

BOOK_TITLE = "El reino de los ladrillos de papel"
BOOK_SUBTITLE = "La historia de cómo un reino entero perdió su libertad sin darse cuenta"
BOOK_KICKER = "Lectura narrada en diez capítulos"
BOOK_AUTHOR = "Juan Camilo · 19-dic-2026"

# Slug -> (num, título corto para índice/nav)
CHAPTERS = [
    ("barrio-sin-dinero",     1, "El reino de los ladrillos"),
    ("billetes-honestos",     2, "Los billetes honestos"),
    ("llegada-de-lucifer",    3, "La llegada de Lucifer"),
    ("llegada-kirchner",      4, "La llegada de Keynes"),
    ("caida-kirchner",        5, "La caída de Keynes"),
    ("llegada-milei",         6, "La llegada de Mises"),
    ("miedo-vuelva-kirchner", 7, "El miedo a que vuelva Keynes"),
    ("escoja-su-dinero",      8, "El día que el reino escoja su dinero"),
    ("moneda-del-norte",      9, "La moneda del norte"),
    ("dos-mundos",           10, "Los dos mundos"),
]

# Todos los capítulos se cuentan desde la versión narrada de leyenda.
NARRATED_CAPS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}

# El h1 incluye «Capítulo N: » para que la voz lo anuncie. El short_title
# sigue en el índice y en la nav; el h1 es el que sintetiza ElevenLabs y el
# que inject_word_spans envuelve con spans de karaoke.
NARRATED_H1 = {
    "barrio-sin-dinero":     "Capítulo 1: el reino de los ladrillos",
    "billetes-honestos":     "Capítulo 2: los billetes honestos",
    "llegada-de-lucifer":    "Capítulo 3: la llegada de Lucifer",
    "llegada-kirchner":      'Capítulo 4: la llegada de Keynes el "Generoso"',
    "caida-kirchner":        'Capítulo 5: la caída de Keynes el "Generoso"',
    "llegada-milei":         'Capítulo 6: la llegada de Mises el Austero, "el que promete cerrar el grifo"',
    "miedo-vuelva-kirchner": 'Capítulo 7: el miedo a que vuelva Keynes el "Generoso"',
    "escoja-su-dinero":      "Capítulo 8: el día que el reino escoja su dinero",
    "moneda-del-norte":      "Capítulo 9: la moneda del norte",
    "dos-mundos":            "Capítulo 10: los dos mundos",
}

# Prólogo y Epílogo: páginas especiales (sin número) antes y después de los
# capítulos. Texto siempre tomado del MD narrado.
PROLOGO_SLUG = "prologo"
PROLOGO_TITLE = "Prólogo"
EPILOGO_SLUG = "epilogo"
EPILOGO_TITLE = "Epílogo"

# Todos los slugs tienen narración en esta versión del libro.
CHAPTERS_WITH_AUDIO = (
    {"prologo", "epilogo"} | {slug for slug, _, _ in CHAPTERS}
)

PILL_DIR = Path(__file__).resolve().parent / "audio_pill"


def audio_assets(slug: str):
    """Devuelve dict con los fragmentos HTML/CSS/JS del player ya
    personalizados para el slug dado, o None si el cap no tiene audio."""
    if slug not in CHAPTERS_WITH_AUDIO:
        return None
    pill_html = (PILL_DIR / "pill.html").read_text(encoding="utf-8")
    pill_css  = (PILL_DIR / "pill.css").read_text(encoding="utf-8")
    pill_js   = (PILL_DIR / "pill.js").read_text(encoding="utf-8")
    karaoke   = (PILL_DIR / "karaoke.js").read_text(encoding="utf-8")
    for s in (pill_html, pill_js, karaoke):
        pass
    # Reemplazar los placeholders estáticos del esqueleto original
    def sub(blob):
        blob = blob.replace("audio/tres-regimenes.mp3", f"audio/{slug}.mp3")
        blob = blob.replace("audio/tres-regimenes.alignment.json",
                            f"audio/{slug}.alignment.json")
        blob = blob.replace('data-storage-key="tres-regimenes"',
                            f'data-storage-key="la-crisis:{slug}"')
        return blob
    return {
        "html": sub(pill_html),
        "css":  pill_css,
        "js":   sub(pill_js),
        "karaoke_js": sub(karaoke),
    }


# ---------- Markdown → HTML parser (acotado a lo que trae el libro) ----------

def esc(s: str) -> str:
    return html_lib.escape(s, quote=False)


_BOLD_RE   = re.compile(r"\*\*(.+?)\*\*")
_ITAL_RE   = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_LINK_RE   = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_H3_RE     = re.compile(r"^###\s+(.+)$")
_H4_RE     = re.compile(r"^####\s+(.+)$")  # por si acaso
_HR_RE     = re.compile(r"^---+\s*$")
_LI_RE     = re.compile(r"^-\s+(.+)$")
_BQ_RE     = re.compile(r"^>\s?(.*)$")
_BLABEL_RE = re.compile(r"^\*\*([^*]+)\*\*\s*$")


def inline(text: str) -> str:
    """Convierte **bold** → <strong>, *italic* → <em>, [a](b) → <a>."""
    out = esc(text)
    out = _LINK_RE.sub(lambda m: f'<a href="{esc(m.group(2))}" target="_blank" rel="noopener">{esc(m.group(1))}</a>', text)
    # Re-escape non-link text while preserving our generated tags
    # Simplificación: aplicamos escape primero y luego restituimos inline marks
    out = esc(text)
    # Links (post-escape): buscar [texto](url) ya escapado
    def _link(m):
        label = m.group(1)
        url = m.group(2)
        return f'<a href="{url}" target="_blank" rel="noopener">{label}</a>'
    out = re.sub(r"\[([^\]]+?)\]\(([^)\s]+)\)", _link, out)
    out = _BOLD_RE.sub(r"<strong>\1</strong>", out)
    out = _ITAL_RE.sub(r"<em>\1</em>", out)
    # Entidades auxiliares
    out = out.replace("§", "§")
    return out


# Recolector global: los ítems de leyenda de cada capítulo
GLOSSARY = []  # lista de (num_cap, título_cap, [(term, def), ...])

_LEYENDA_RE = re.compile(r"^Leyenda(?:\s*\(.*\))?\s*$", re.IGNORECASE)
_TERM_RE    = re.compile(r"^\*\*([^*]+?)\*\*\s*=\s*(.+)$")


def extract_and_strip_leyenda(blocks, num, title):
    """Si hay un bloque bold-head «Leyenda» seguido de una lista, lo saca
    de `blocks` y lo registra en GLOSSARY. Devuelve la lista sin leyenda."""
    out = []
    i = 0
    captured = False
    while i < len(blocks):
        kind, data = blocks[i]
        if kind == "bold-head" and _LEYENDA_RE.match(data.strip()):
            # El siguiente bloque debería ser una lista
            if i + 1 < len(blocks) and blocks[i + 1][0] == "ul":
                pairs = []
                for it in blocks[i + 1][1]:
                    m = _TERM_RE.match(it.strip())
                    if m:
                        pairs.append((m.group(1).strip(), m.group(2).strip()))
                    else:
                        pairs.append(("", it.strip()))
                if pairs:
                    GLOSSARY.append((num, title, pairs))
                captured = True
                i += 2
                continue
        out.append(blocks[i])
        i += 1
    return out


def md_to_blocks(md: str):
    """Agrupa líneas en bloques semánticos (lista, blockquote, h3, hr, párrafo)."""
    lines = md.split("\n")
    i = 0
    blocks = []
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1; continue
        if _HR_RE.match(line):
            blocks.append(("hr", None))
            i += 1; continue
        m = _H3_RE.match(line)
        if m:
            blocks.append(("h3", m.group(1).strip()))
            i += 1; continue
        if _LI_RE.match(line):
            items = []
            while i < len(lines) and _LI_RE.match(lines[i]):
                items.append(_LI_RE.match(lines[i]).group(1))
                i += 1
                # Continuaciones con indentación simple (dos espacios)
                while i < len(lines) and lines[i].startswith("  ") and not _LI_RE.match(lines[i].lstrip()):
                    items[-1] += " " + lines[i].strip()
                    i += 1
            blocks.append(("ul", items))
            continue
        if _BQ_RE.match(line):
            buf = []
            while i < len(lines) and _BQ_RE.match(lines[i]):
                buf.append(_BQ_RE.match(lines[i]).group(1))
                i += 1
            blocks.append(("blockquote", "\n".join(buf).strip()))
            continue
        bm = _BLABEL_RE.match(line.strip())
        if bm:
            # Encabezado inline tipo **Leyenda** en una sola línea
            blocks.append(("bold-head", bm.group(1).strip()))
            i += 1; continue
        # Párrafo: agrupar hasta línea en blanco
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not (
            _LI_RE.match(lines[i]) or _H3_RE.match(lines[i]) or _BQ_RE.match(lines[i])
            or _HR_RE.match(lines[i]) or _BLABEL_RE.match(lines[i].strip())
        ):
            buf.append(lines[i])
            i += 1
        blocks.append(("p", " ".join(b.strip() for b in buf)))
    return blocks


def render_blocks(blocks, first_lead=False) -> str:
    html = []
    first_para_seen = False
    for kind, data in blocks:
        if kind == "p":
            txt = inline(data)
            cls = ""
            if first_lead and not first_para_seen:
                cls = ' class="lead"'
                first_para_seen = True
            # Respaldo / Argentina marker: el párrafo que empieza con «Respaldo:» va como note
            if txt.lower().startswith("<strong>respaldo:</strong>"):
                html.append(f'<p class="note">{txt}</p>')
            else:
                html.append(f"<p{cls}>{txt}</p>")
        elif kind == "ul":
            html.append("<ul>")
            for it in data:
                html.append(f"<li>{inline(it)}</li>")
            html.append("</ul>")
        elif kind == "h3":
            html.append(f'<h2 class="section-subtitle">{inline(data)}</h2>')
        elif kind == "hr":
            html.append('<hr class="divider">')
        elif kind == "blockquote":
            cls = "warning" if data.lstrip().startswith("⚠️") else "pull-quote"
            if cls == "warning":
                cleaned = data.lstrip("⚠️").lstrip()
                html.append(f'<blockquote class="warning"><p>{inline(cleaned)}</p></blockquote>')
            else:
                html.append(f'<blockquote class="pull-quote"><p>{inline(data)}</p></blockquote>')
        elif kind == "bold-head":
            html.append(f'<h3 class="mini-head">{inline(data)}</h3>')
    return "\n".join(html)


# ---------- Skeleton HTML ----------

BASE_STYLE = """
:root {
  --bg: #1c1c1c;
  --surface: #262626;
  --ink: #ebe9e4;
  --ink-soft: #9a988f;
  --rule: #3a3a38;
  --verde: #FF7A18;
  --font-body: 'Iowan Old Style', 'Palatino Linotype', Palatino, 'Book Antiqua', Georgia, serif;
}
:root[data-theme="sepia"]{ --bg:#f3ead6; --surface:#e9dcc0; --ink:#2f2718; --ink-soft:#6e6048; --rule:#d6c9ab; }
:root[data-theme="claro"]{ --bg:#fbf9f5; --surface:#eeeae3; --ink:#1a1916; --ink-soft:#5d584f; --rule:#e2ddd3; }

* { box-sizing: border-box; margin: 0; padding: 0; }
html { font-size: 19px; -webkit-font-smoothing: antialiased; }
body {
  background: var(--bg); color: var(--ink);
  font-family: var(--font-body); line-height: 1.7;
}
.page { max-width: 720px; margin: 0 auto; padding: 4.5rem 1.5rem 7rem; }

/* Portada / cabecera de capítulo */
.chapter-eyebrow {
  font-size: 0.78rem; letter-spacing: 0.22em; text-transform: uppercase;
  color: var(--verde); text-align: center; margin-bottom: 1.4rem;
}
.chapter-title {
  font-size: 2.3rem; font-weight: 400; line-height: 1.15;
  letter-spacing: -0.012em; text-align: center; margin-bottom: 0.8rem;
}
.chapter-subtitle {
  font-size: 1rem; font-style: italic; color: var(--ink-soft);
  text-align: center; max-width: 34rem; margin: 0 auto 2.6rem;
}
.ornament { text-align: center; color: var(--verde); letter-spacing: 0.5em; margin: 2rem 0 3rem; }

/* Prosa */
.prose p { margin-bottom: 1.1rem; font-size: calc(1.05rem * var(--letra, 1)); overflow-wrap: break-word; }
.prose p.lead::first-letter {
  font-size: calc(3.2rem * var(--letra, 1)); float: left; line-height: 0.9; padding: 0.25rem 0.7rem 0 0;
  font-weight: 400; color: var(--verde);
}
.prose h2.section-subtitle {
  font-family: var(--font-body); font-weight: 400;
  font-size: 1.3rem; letter-spacing: 0.01em;
  color: var(--ink); margin: 3rem 0 1rem;
  padding-bottom: 0.5rem; border-bottom: 1px solid var(--rule);
}
.prose h3.mini-head {
  font-family: var(--font-body); font-weight: 400;
  font-size: 0.85rem; letter-spacing: 0.14em; text-transform: uppercase;
  color: var(--verde); margin: 2rem 0 0.9rem;
}
.prose ul { list-style: none; padding-left: 0; margin: 1rem 0 1.6rem; }
.prose ul li {
  position: relative; padding-left: 1.5rem; margin-bottom: 0.6rem; line-height: 1.65;
}
.prose ul li::before {
  content: '·'; position: absolute; left: 0.4rem; top: -0.1em;
  color: var(--verde); font-weight: 700; font-size: 1.4em;
}
.prose a { color: var(--ink); text-decoration: none; border-bottom: 1px solid var(--rule); }
.prose a:hover { border-bottom-color: var(--verde); }

.prose .pull-quote {
  margin: 2rem 0; padding: 0.3rem 0 0.3rem 1.4rem;
  border-left: 2px solid var(--rule);
}
.prose .pull-quote p { font-style: italic; margin: 0; color: var(--ink); }
.prose blockquote.warning {
  margin: 2rem 0; padding: 1.1rem 1.3rem;
  background: var(--surface); border-left: 3px solid var(--verde); border-radius: 4px;
}
.prose blockquote.warning p { margin: 0; font-size: 0.98rem; }
.prose hr.divider {
  border: none; height: 1px; background: var(--rule); margin: 2.4rem 0;
}
.prose p.note {
  font-size: 0.85rem; color: var(--ink-soft); font-style: italic;
  border-top: 1px dashed var(--rule); padding-top: 0.9rem; margin-top: 2rem;
}

/* Nav entre capítulos */
.nav-foot {
  display: grid; grid-template-columns: 1fr auto 1fr; gap: 1rem;
  align-items: center;
  margin-top: 5rem; padding-top: 2rem; border-top: 1px solid var(--rule);
  font-size: 0.86rem;
}
.nav-foot a { color: var(--ink-soft); text-decoration: none; transition: color 0.15s; }
.nav-foot a:hover {
  color: var(--ink);
  text-decoration: underline;
  text-decoration-color: var(--verde);
  text-decoration-thickness: 1px;
  text-underline-offset: 4px;
}
.nav-foot .prev { text-align: left; }
.nav-foot .idx { text-align: center; }
.nav-foot .next { text-align: right; }

/* Opciones de lectura: botón «Aa» con tamaño de letra y tema */
.lectura { position: fixed; right: calc(1.25rem + 6px); bottom: 16px; z-index: 200; }
.lectura-btn {
  display: block; width: 44px; height: 44px; border-radius: 50%; padding: 0;
  background: var(--surface); border: 1px solid var(--rule); color: var(--ink);
  font-family: var(--font-body); font-size: 19px; line-height: 1; cursor: pointer;
  box-shadow: 0 4px 16px -6px rgba(0,0,0,0.4);
}
.lectura-panel {
  position: absolute; right: 0; bottom: 54px; width: 250px; padding: 12px;
  background: var(--surface); border: 1px solid var(--rule); border-radius: 18px;
  box-shadow: 0 12px 32px -10px rgba(0,0,0,0.5);
}
.lectura-panel[hidden] { display: none; }
.lectura-fila { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.lectura-fila button {
  flex: 1; height: 46px; border-radius: 14px; border: 1px solid var(--rule); cursor: pointer;
  background: var(--bg); color: var(--ink); font-family: var(--font-body); line-height: 1;
}
.lectura-fila button[data-letra="-1"] { font-size: 16px; }
.lectura-fila button[data-letra="1"] { font-size: 25px; }
.lectura-fila button:disabled { opacity: 0.35; cursor: default; }
.lectura-nivel { min-width: 56px; text-align: center; font-size: 15px; color: var(--ink-soft); font-variant-numeric: tabular-nums; }
.theme-switch { display: flex; gap: 4px; }
.theme-switch button {
  flex: 1; height: 40px; background: transparent; border: none; color: var(--ink-soft);
  padding: 0; border-radius: 14px; font-family: var(--font-body);
  font-size: 15px; cursor: pointer; letter-spacing: 0.02em;
}
.theme-switch button.active { background: var(--verde); color: #fff; }

@media (max-width: 640px) {
  html { font-size: 17px; }
  .page { padding: 3rem 1.1rem 9.5rem; }   /* aire para que los botones flotantes no tapen la navegación */
  .chapter-title { font-size: 1.9rem; }
  .chapter-eyebrow { font-size: 0.86rem; letter-spacing: 0.16em; }
  .chapter-subtitle { font-size: 1.2rem; }
  .prose p { font-size: calc(1.3rem * var(--letra, 1)); line-height: 1.6; }   /* ~22 px: lectura cómoda en el celular */
  .lectura { right: calc(0.9rem + 6px); }
  .nav-foot { font-size: 1rem; }
}

/* ===== Botón flotante «Leyenda» + modal ===== */
.leyenda-btn {
  position: fixed; left: 16px; bottom: 16px; z-index: 200;
  display: inline-flex; align-items: center; gap: 0.4rem;
  padding: 0.5rem 0.9rem 0.5rem 0.7rem;
  background: var(--surface); color: var(--ink-soft);
  border: 1px solid var(--rule); border-radius: 22px;
  font-family: var(--font-body); font-size: 0.82rem;
  cursor: pointer; box-shadow: 0 4px 16px -6px rgba(0,0,0,0.4);
  transition: color 0.15s, border-color 0.15s;
}
.leyenda-btn:hover { color: var(--ink); border-color: var(--ink-soft); }
.leyenda-btn svg { width: 18px; height: 18px; flex: 0 0 auto; }

/* El atributo [hidden] debe ganarle a los display: flex/block de abajo */
.leyenda-overlay[hidden], .leyenda-modal[hidden] { display: none !important; }

.leyenda-overlay {
  position: fixed; inset: 0; z-index: 300;
  background: rgba(0,0,0,0.5);
  backdrop-filter: blur(2px);
}
.leyenda-modal {
  position: fixed; z-index: 310;
  top: 50%; left: 50%; transform: translate(-50%, -50%);
  width: calc(100% - 2rem); max-width: 560px;
  max-height: 80vh; display: flex; flex-direction: column;
  background: var(--bg); color: var(--ink);
  border: 1px solid var(--rule); border-radius: 14px;
  box-shadow: 0 20px 60px -10px rgba(0,0,0,0.5);
  font-family: var(--font-body);
}
.leyenda-modal header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 1.2rem 1.4rem 0.9rem;
  border-bottom: 1px solid var(--rule);
}
.leyenda-modal h2 {
  font-size: 1.05rem; font-weight: 400; letter-spacing: 0.02em;
  color: var(--ink);
}
.leyenda-close {
  background: transparent; border: none; color: var(--ink-soft);
  font-size: 1.6rem; line-height: 1; cursor: pointer;
  width: 32px; height: 32px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  transition: color 0.15s, background 0.15s;
}
.leyenda-close:hover { color: var(--ink); background: var(--surface); }
.leyenda-body {
  padding: 0.3rem 1.4rem 1.4rem;
  overflow-y: auto;
}
.g-section { margin-top: 1.4rem; }
.g-section h3 {
  display: flex; align-items: center; gap: 0.7rem;
  font-size: 0.74rem; letter-spacing: 0.18em; text-transform: uppercase;
  color: var(--ink-soft); font-weight: 400;
  padding-bottom: 0.4rem; margin-bottom: 0.7rem;
  border-bottom: 1px solid var(--rule);
}
.g-section.current h3 { color: var(--verde); border-bottom-color: var(--verde); }
.g-section .g-num {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 1.4rem; height: 1.4rem;
  border: 1px solid currentColor; border-radius: 50%;
  font-size: 0.7rem; letter-spacing: 0;
}
.g-section dl { margin: 0; padding: 0; }
.g-row {
  display: grid; grid-template-columns: 11rem 1fr; gap: 0.8rem;
  padding: 0.35rem 0; font-size: 0.92rem; line-height: 1.5;
}
.g-row dt { font-weight: 600; color: var(--ink); }
.g-row dd { color: var(--ink); margin: 0; }

@media (max-width: 560px) {
  .g-row { grid-template-columns: 1fr; gap: 0.1rem; }
  .g-row dd { color: var(--ink-soft); }
  .leyenda-btn span { display: none; }
  .leyenda-btn { padding: 0.55rem; }
}

/* En capítulos con audio, subir el switcher de tema para no chocar con la pill */
body.has-audio .lectura { bottom: calc(16px + 68px); }

/* ===== Spans de karaoke (narración cap 1) ===== */
.prose .w { cursor: pointer; transition: color 0.25s ease, background-color 0.15s ease; border-radius: 2px; }
.prose .w.leida  { color: var(--ink-soft); opacity: 0.85; }
.prose .w.activa { background-color: rgba(255,122,24,0.18); color: var(--verde); padding: 0 0.12em; transition: none; }
.prose .w.activa.hl { box-shadow: inset 0 -1.5px 0 rgba(255,122,24,0.95); }
.prose .w.leida.hl  { opacity: 1; }
body.karaoke-off .prose .w { cursor: text; }
body.karaoke-off .prose .w.leida,
body.karaoke-off .prose .w.activa { color: inherit; background-color: transparent; opacity: 1; padding: 0; }
"""

THEME_INIT_SCRIPT = (
    "<script>(function(){try{"
    "var d=document.documentElement;"
    "var t=localStorage.getItem('ui:theme')||'sepia';"
    "if(t!=='oscuro')d.setAttribute('data-theme',t);"
    "var f=parseFloat(localStorage.getItem('bodega:letra'));if(!(f>=0.8&&f<=2))f=matchMedia('(max-width: 640px)').matches?1.3:1;d.style.setProperty('--letra',f);"
    "}catch(e){}})();</script>"
)

THEME_SWITCHER = """
<div class="lectura">
  <div class="lectura-panel" id="lectura-panel" role="group" aria-label="Opciones de lectura" hidden>
    <div class="lectura-fila">
      <button type="button" data-letra="-1" aria-label="Letra más pequeña">A−</button>
      <span class="lectura-nivel" aria-live="polite">100 %</span>
      <button type="button" data-letra="1" aria-label="Letra más grande">A+</button>
    </div>
    <div class="theme-switch" role="group" aria-label="Tema">
      <button type="button" data-theme-set="oscuro">Oscuro</button>
      <button type="button" data-theme-set="sepia">Sepia</button>
      <button type="button" data-theme-set="claro">Claro</button>
    </div>
  </div>
  <button type="button" class="lectura-btn" aria-expanded="false" aria-controls="lectura-panel" aria-label="Tamaño de letra y tema" title="Tamaño de letra y tema">Aa</button>
</div>
<script>
(function(){
  var btns = document.querySelectorAll('[data-theme-set]');
  function sync(){
    var cur = localStorage.getItem('ui:theme') || 'sepia';
    btns.forEach(function(b){ b.classList.toggle('active', b.dataset.themeSet === cur); });
  }
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      var t = b.dataset.themeSet;
      try { localStorage.setItem('ui:theme', t); } catch(e){}
      if (t === 'oscuro') document.documentElement.removeAttribute('data-theme');
      else document.documentElement.setAttribute('data-theme', t);
      sync();
    });
  });
  sync();
})();
</script>
<script>
(function(){
  // Tamaño de letra: se guarda en este navegador y vale para todo el libro.
  var NIVELES = [0.85, 1, 1.15, 1.3, 1.5, 1.75], CLAVE = 'bodega:letra';
  var raiz = document.documentElement, caja = document.querySelector('.lectura');
  var btn = caja.querySelector('.lectura-btn'), panel = caja.querySelector('.lectura-panel');
  var nivel = caja.querySelector('.lectura-nivel'), botones = caja.querySelectorAll('[data-letra]');
  function guardado(){ try { return parseFloat(localStorage.getItem(CLAVE)); } catch(e){ return NaN; } }
  var i = NIVELES.indexOf(guardado()); if (i < 0) i = NIVELES.indexOf(matchMedia('(max-width: 640px)').matches ? 1.3 : 1);   // en celular arranca en 130 %
  function pintar(){
    raiz.style.setProperty('--letra', NIVELES[i]);
    nivel.textContent = Math.round(NIVELES[i] * 100) + ' %';
    botones[0].disabled = i === 0; botones[1].disabled = i === NIVELES.length - 1;
  }
  // Primer párrafo visible: al cambiar el tamaño se queda donde estaba.
  function ancla(){
    var ps = document.querySelectorAll('.prose p, .intro, .cap');
    for (var k = 0; k < ps.length; k++) if (ps[k].getBoundingClientRect().bottom > 60) return ps[k];
    return null;
  }
  botones.forEach(function(b){
    b.addEventListener('click', function(){
      var n = i + Number(b.dataset.letra); if (n < 0 || n >= NIVELES.length) return;
      var el = window.scrollY > 0 ? ancla() : null, y = el && el.getBoundingClientRect().top;
      i = n; pintar();
      try { localStorage.setItem(CLAVE, NIVELES[i]); } catch(e){}
      if (el) window.scrollBy(0, el.getBoundingClientRect().top - y);
    });
  });
  function abrir(si){ panel.hidden = !si; btn.setAttribute('aria-expanded', si); }
  btn.addEventListener('click', function(){ abrir(panel.hidden); });
  document.addEventListener('click', function(e){ if (!panel.hidden && !caja.contains(e.target)) abrir(false); });
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && !panel.hidden) { abrir(false); btn.focus(); } });
  pintar();
})();
</script>
"""


def build_glossary_modal_html(current_num=None) -> str:
    """Botón flotante + modal con todos los términos del libro agrupados por
    capítulo. `current_num` marca el capítulo actual (resalta su sección)."""
    if not GLOSSARY:
        return ""
    sections = []
    for (num, title, pairs) in sorted(GLOSSARY, key=lambda x: x[0]):
        cur_cls = " current" if num == current_num else ""
        rows = "\n".join(
            f'<div class="g-row"><dt>{esc(term)}</dt><dd>{esc(defn)}</dd></div>'
            for term, defn in pairs
        )
        sections.append(
            f'<section class="g-section{cur_cls}">'
            f'<h3><span class="g-num">{num}</span> {esc(title)}</h3>'
            f'<dl>\n{rows}\n</dl>'
            f'</section>'
        )
    body = "\n".join(sections)
    return f"""
<button class="leyenda-btn" type="button" aria-label="Leyenda del libro" aria-controls="leyenda-modal">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
       stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M3 5.5c3-.6 5.5-.6 9 0v13c-3.5-.6-6-.6-9 0zM12 5.5c3-.6 5.5-.6 9 0v13c-3.5-.6-6-.6-9 0z"/>
    <path d="M12 5.5V18.5"/>
  </svg>
  <span>Leyenda</span>
</button>
<div class="leyenda-overlay" hidden></div>
<aside class="leyenda-modal" id="leyenda-modal" role="dialog" aria-modal="true"
       aria-labelledby="leyenda-title" hidden>
  <header>
    <h2 id="leyenda-title">Leyenda del libro</h2>
    <button class="leyenda-close" type="button" aria-label="Cerrar">×</button>
  </header>
  <div class="leyenda-body">
{body}
  </div>
</aside>
<script>
(function(){{
  var btn = document.querySelector('.leyenda-btn');
  var modal = document.getElementById('leyenda-modal');
  var ov = document.querySelector('.leyenda-overlay');
  var close = document.querySelector('.leyenda-close');
  if (!btn || !modal) return;
  function open(){{
    modal.hidden = false; ov.hidden = false;
    document.body.style.overflow = 'hidden';
    setTimeout(function(){{ close.focus(); }}, 10);
    // Si hay sección marcada como current, hacer scroll a ella
    var cur = modal.querySelector('.g-section.current');
    if (cur) cur.scrollIntoView({{block:'start'}});
  }}
  function closeFn(){{
    modal.hidden = true; ov.hidden = true;
    document.body.style.overflow = '';
    btn.focus();
  }}
  btn.addEventListener('click', open);
  close.addEventListener('click', closeFn);
  ov.addEventListener('click', closeFn);
  document.addEventListener('keydown', function(e){{
    if (e.key === 'Escape' && !modal.hidden) closeFn();
  }});
}})();
</script>
"""


def page_html(title, body_html, modal_html="", audio=None):
    extra_css = f"\n{audio['css']}" if audio else ""
    pill_html = audio["html"] if audio else ""
    pill_scripts = (
        f'<script>{audio["js"]}</script>\n<script>{audio["karaoke_js"]}</script>'
        if audio else ""
    )
    body_class = ' class="has-audio"' if audio else ""
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
{THEME_INIT_SCRIPT}
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<style>{BASE_STYLE}{extra_css}</style>
</head>
<body{body_class}>
{body_html}
{pill_html}
{modal_html}
{THEME_SWITCHER}
{pill_scripts}
</body>
</html>
"""


def build_chapter(slug, num, short_title, blocks, prev_info, next_info,
                  eyebrow=None, current_num=None):
    """prev_info / next_info son None o (href, label).

    eyebrow: texto del chapter-eyebrow; por defecto «<título del libro> · Capítulo N».
    current_num: cap resaltado en el modal de leyenda; None para no resaltar.
    """
    # El primer párrafo queda con drop cap
    prose = render_blocks(blocks, first_lead=True)
    if num is None:
        full_title = short_title
        eyebrow_text = eyebrow or BOOK_TITLE
    else:
        full_title = f"Capítulo {num}: {short_title}"
        eyebrow_text = eyebrow or f"{BOOK_TITLE} · Capítulo {num}"

    # H1 narrado: el título que lee ElevenLabs y que aparece como <h1>. Puede
    # ser más largo que short_title (p. ej. "Capítulo 1: el barrio de los
    # ladrillos") para que la voz anuncie el número. Si no hay override, se
    # usa short_title.
    h1_title = NARRATED_H1.get(slug, short_title)

    prev_html = (
        f'<a class="prev" href="{prev_info[0]}">← {esc(prev_info[1])}</a>'
        if prev_info else '<span class="prev"></span>'
    )
    next_html = (
        f'<a class="next" href="{next_info[0]}">{esc(next_info[1])} →</a>'
        if next_info else '<span class="next"></span>'
    )

    body = f"""<div class="page">
  <div class="chapter-eyebrow">{esc(eyebrow_text)}</div>
  <h1 class="chapter-title">{esc(h1_title)}</h1>
  <div class="ornament">• • •</div>
  <div class="prose">
{prose}
  </div>
  <nav class="nav-foot">
    {prev_html}
    <a class="idx" href="index.html">Índice</a>
    {next_html}
  </nav>
</div>"""

    modal = build_glossary_modal_html(current_num=current_num if current_num is not None else num)
    audio = audio_assets(slug)
    return page_html(f"{full_title} — {BOOK_TITLE}", body, modal, audio=audio)


# ---------- Index ----------

INTRO_PARA = (
    "Versión narrada para escuchar. Detrás de la leyenda está la teoría austriaca del ciclo "
    "económico: cómo la tasa natural de interés surge como un orden espontáneo, del encuentro "
    "entre la preferencia temporal de quienes ahorran y lo que rinden las obras de quienes "
    "invierten; cómo la banca central y la reserva fraccionaria la reemplazan por una tasa "
    "artificial fijada desde un centro; y por qué esa diferencia produce el auge, la inflación "
    "y la recesión."
)


def build_index():
    rows = []
    for slug, num, title in CHAPTERS:
        rows.append(
            f'<div class="cap">'
            f'  <span class="num">{num}</span>'
            f'  <a class="titulo" href="{slug}.html">{esc(title)}</a>'
            f'</div>'
        )
    cap_html = "\n".join(rows)
    prologo_html = (
        f'<section class="bloque">'
        f'  <div class="bloque-tit">Antes de empezar</div>'
        f'  <div class="cap">'
        f'    <span class="num">·</span>'
        f'    <a class="titulo" href="{PROLOGO_SLUG}.html">{esc(PROLOGO_TITLE)}</a>'
        f'  </div>'
        f'</section>'
    )
    epilogo_html = (
        f'<section class="bloque">'
        f'  <div class="bloque-tit">Al cierre</div>'
        f'  <div class="cap">'
        f'    <span class="num">·</span>'
        f'    <a class="titulo" href="{EPILOGO_SLUG}.html">{esc(EPILOGO_TITLE)}</a>'
        f'  </div>'
        f'</section>'
    )

    body = f"""<div class="page">
  <header class="cover">
    <div class="chapter-eyebrow">{esc(BOOK_KICKER)}</div>
    <h1 class="chapter-title">{esc(BOOK_TITLE)}</h1>
    <p class="chapter-subtitle">{esc(BOOK_SUBTITLE)}</p>
    <p class="autor">{esc(BOOK_AUTHOR)}</p>
  </header>
  <div class="ornament">• • •</div>
  <p class="intro">{INTRO_PARA}</p>

  {prologo_html}

  <section class="bloque">
    <div class="bloque-tit">Capítulos</div>
{cap_html}
  </section>

  {epilogo_html}
</div>"""

    # CSS extra solo para el índice
    index_css = """
.cover { text-align: center; margin-bottom: 2rem; }
.cover .autor {
  margin-top: 1.4rem; font-size: 0.78rem; letter-spacing: 0.18em;
  text-transform: uppercase; color: var(--ink-soft);
}
.intro {
  font-size: calc(1rem * var(--letra, 1)); color: var(--ink-soft);
  border-left: 2px solid var(--rule); padding-left: 1.2rem;
  margin: 1rem 0 3.5rem; font-style: italic;
}
.bloque-tit {
  font-size: 0.78rem; letter-spacing: 0.2em; text-transform: uppercase;
  color: var(--ink-soft); border-bottom: 1px solid var(--rule);
  padding-bottom: 0.6rem; margin-bottom: 1.1rem;
}
.cap { display: flex; align-items: baseline; gap: 1rem; padding: 0.65rem 0; }
.cap .num {
  font-size: 0.85rem; color: var(--ink-soft); min-width: 1.6rem;
  font-variant-numeric: tabular-nums;
}
.cap a.titulo {
  color: var(--ink); text-decoration: none; font-size: calc(1.05rem * var(--letra, 1));
  border-bottom: 1px solid transparent; transition: border-color 0.2s;
}
.cap a.titulo:hover { border-bottom-color: var(--verde); }
@media (max-width: 640px) {
  .intro { font-size: calc(1.2rem * var(--letra, 1)); }
  .cover .autor, .bloque-tit { font-size: 0.86rem; letter-spacing: 0.14em; }
  .cap .num { font-size: 1rem; }
  .cap a.titulo { font-size: calc(1.3rem * var(--letra, 1)); }
}
"""
    modal = build_glossary_modal_html(current_num=None)
    full_html = page_html(BOOK_TITLE, body, modal).replace(
        "</style>", index_css + "</style>", 1
    )
    return full_html


# ---------- Driver ----------

def split_chapters(md: str):
    """Devuelve dict {num: cuerpo_md}."""
    parts = {}
    # Encabezados tipo '## Capítulo 1: ...' hasta siguiente '## '
    pattern = re.compile(r"^##\s+Cap[íi]tulo\s+(\d+)[^\n]*\n(.*?)(?=^##\s+Cap[íi]tulo\s+\d+|\Z)",
                         re.DOTALL | re.MULTILINE)
    for m in pattern.finditer(md):
        parts[int(m.group(1))] = m.group(2).strip()
    return parts


def split_narrated(md: str):
    """Extrae del MD narrado el Prólogo, los capítulos numerados y el Epílogo.

    Devuelve dict con claves:
      "prologo"    → cuerpo del Prólogo
      1, 2, 3, ... → cuerpo de cada capítulo numerado
      "epilogo"    → cuerpo del Epílogo
    """
    out = {}
    # Secciones delimitadas por '## <nombre>' hasta la siguiente '## ' o fin.
    pattern = re.compile(r"^##\s+([^\n]+)\n(.*?)(?=^##\s+|\Z)",
                         re.DOTALL | re.MULTILINE)
    for m in pattern.finditer(md):
        head = m.group(1).strip()
        body = m.group(2).strip()
        # El manuscrito separa secciones con '---'; no es parte del texto.
        body = re.sub(r"\n\s*-{3,}\s*\Z", "", body)
        low = head.lower()
        if low.startswith("prólogo") or low.startswith("prologo"):
            out["prologo"] = body
        elif low.startswith("epílogo") or low.startswith("epilogo"):
            out["epilogo"] = body
        else:
            mnum = re.match(r"cap[íi]tulo\s+(\d+)", low)
            if mnum:
                out[int(mnum.group(1))] = body
    return out


def main():
    # Fuente narrada (Prólogo + capítulos 1-10 + Epílogo)
    narrated = {}
    if NARRATED_MD.exists():
        narrated = split_narrated(NARRATED_MD.read_text(encoding="utf-8"))

    # Fuente original de Crisis argentina.md: la usamos solo como fallback para
    # capítulos NO listados en NARRATED_CAPS. En la versión narrada todos los
    # caps vienen del narrado; esto queda por compatibilidad.
    bodies = {}
    if SOURCE_MD.exists():
        bodies.update(split_chapters(SOURCE_MD.read_text(encoding="utf-8")))

    # Para capítulos listados en NARRATED_CAPS, el cuerpo viene del MD narrado.
    for num in NARRATED_CAPS:
        if num in narrated:
            bodies[num] = narrated[num]
        else:
            raise SystemExit(f"Falta cap {num} en {NARRATED_MD}")

    for (slug, num, title) in CHAPTERS:
        if num not in bodies:
            raise SystemExit(f"Falta cuerpo del cap {num} ({slug})")

    # Pasada 1: parse cada capítulo, extraer leyenda (puebla GLOSSARY)
    chapter_blocks = {}
    for (slug, num, title) in CHAPTERS:
        blocks = md_to_blocks(bodies[num])
        blocks = extract_and_strip_leyenda(blocks, num, title)
        chapter_blocks[num] = blocks

    # Prólogo y Epílogo
    prologo_blocks = md_to_blocks(narrated["prologo"]) if "prologo" in narrated else None
    epilogo_blocks = md_to_blocks(narrated["epilogo"]) if "epilogo" in narrated else None

    print(f"Leyenda recolectada: {len(GLOSSARY)} capítulos con términos, "
          f"{sum(len(p) for _,_,p in GLOSSARY)} términos en total")

    # Pasada 2: render pages
    (OUT / "index.html").write_text(build_index(), encoding="utf-8")
    print("index.html generado")

    # Prólogo
    if prologo_blocks is not None:
        nxt_prologo = (f"{CHAPTERS[0][0]}.html", CHAPTERS[0][2])
        prologo_page = build_chapter(
            PROLOGO_SLUG, None, PROLOGO_TITLE, prologo_blocks,
            prev_info=None, next_info=nxt_prologo,
            eyebrow=f"{BOOK_TITLE} · Prólogo",
            current_num=None,
        )
        (OUT / f"{PROLOGO_SLUG}.html").write_text(prologo_page, encoding="utf-8")
        print(f"{PROLOGO_SLUG}.html generado")

    for i, (slug, num, title) in enumerate(CHAPTERS):
        if i == 0:
            prev = (f"{PROLOGO_SLUG}.html", PROLOGO_TITLE) if prologo_blocks is not None else None
        else:
            prev = (f"{CHAPTERS[i-1][0]}.html", CHAPTERS[i-1][2])
        if i == len(CHAPTERS) - 1:
            nxt = (f"{EPILOGO_SLUG}.html", EPILOGO_TITLE) if epilogo_blocks is not None else None
        else:
            nxt = (f"{CHAPTERS[i+1][0]}.html", CHAPTERS[i+1][2])
        page = build_chapter(slug, num, title, chapter_blocks[num], prev, nxt)
        (OUT / f"{slug}.html").write_text(page, encoding="utf-8")
        print(f"cap {num}: {slug}.html generado")

    # Epílogo
    if epilogo_blocks is not None:
        prev_epilogo = (f"{CHAPTERS[-1][0]}.html", CHAPTERS[-1][2])
        epilogo_page = build_chapter(
            EPILOGO_SLUG, None, EPILOGO_TITLE, epilogo_blocks,
            prev_info=prev_epilogo, next_info=None,
            eyebrow=f"{BOOK_TITLE} · Epílogo",
            current_num=None,
        )
        (OUT / f"{EPILOGO_SLUG}.html").write_text(epilogo_page, encoding="utf-8")
        print(f"{EPILOGO_SLUG}.html generado")


if __name__ == "__main__":
    main()
