#!/usr/bin/env python3
"""Construye el libro «La bodega de ladrillos: la crisis argentina»
desde /Users/juank4835/Downloads/Crisis argentina.md.

Sin audio ni karaoke. Solo lectura, tema sepia/oscuro/claro.
Genera: index.html + un .html por capítulo.
"""
import html as html_lib
import re
from pathlib import Path

SOURCE_MD = Path("/Users/juank4835/Downloads/Crisis argentina.md")
OUT = Path(__file__).resolve().parent.parent

BOOK_TITLE = "La bodega de ladrillos"
BOOK_SUBTITLE = "La crisis argentina contada para que cualquiera la entienda"
BOOK_KICKER = "Lectura en seis capítulos"
BOOK_AUTHOR = "Juan Camilo · 17-dic-2026"

# Slug -> (num, título corto para índice/nav)
CHAPTERS = [
    ("barrio-sin-dinero",   1, "Un barrio sin dinero, solo ladrillos"),
    ("billetes-honestos",   2, "Los billetes honestos"),
    ("llegada-de-lucifer",  3, "La llegada de Lucifer"),
    ("alcalde-kirchner",    4, "Lucifer le presta al alcalde Kirchner"),
    ("lo-que-no-se-ve",     5, "Lo que no se ve"),
    ("miedo-vuelva-lucifer", 6, "El miedo a que vuelva Lucifer"),
]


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
.prose p { margin-bottom: 1.1rem; font-size: 1.05rem; }
.prose p.lead::first-letter {
  font-size: 3.2rem; float: left; line-height: 0.9; padding: 0.25rem 0.7rem 0 0;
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
.nav-foot a { color: var(--ink-soft); text-decoration: none; border-bottom: 1px solid transparent;
  transition: color 0.15s, border-color 0.15s; }
.nav-foot a:hover { color: var(--ink); border-bottom-color: var(--verde); }
.nav-foot .prev { text-align: left; }
.nav-foot .idx { text-align: center; }
.nav-foot .next { text-align: right; }

/* Selector de tema flotante */
.theme-switch {
  position: fixed; right: 16px; bottom: 16px; z-index: 200;
  display: flex; gap: 0.3rem; padding: 0.3rem;
  background: var(--surface); border: 1px solid var(--rule); border-radius: 22px;
  box-shadow: 0 4px 16px -6px rgba(0,0,0,0.4);
}
.theme-switch button {
  background: transparent; border: none; color: var(--ink-soft);
  padding: 0.35rem 0.7rem; border-radius: 16px; font-family: var(--font-body);
  font-size: 0.78rem; cursor: pointer; letter-spacing: 0.02em;
}
.theme-switch button.active { background: var(--verde); color: #fff; }

@media (max-width: 640px) {
  html { font-size: 17px; }
  .page { padding: 3rem 1.1rem 5rem; }
  .chapter-title { font-size: 1.8rem; }
  .prose p.lead::first-letter { font-size: 2.5rem; }
}
"""

THEME_INIT_SCRIPT = (
    "<script>(function(){try{"
    "var d=document.documentElement;"
    "var t=localStorage.getItem('ui:theme')||'sepia';"
    "if(t!=='oscuro')d.setAttribute('data-theme',t);"
    "}catch(e){}})();</script>"
)

THEME_SWITCHER = """
<div class="theme-switch" role="group" aria-label="Tema">
  <button type="button" data-theme-set="oscuro">Oscuro</button>
  <button type="button" data-theme-set="sepia">Sepia</button>
  <button type="button" data-theme-set="claro">Claro</button>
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
"""


def page_html(title, body_html):
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
{THEME_INIT_SCRIPT}
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<style>{BASE_STYLE}</style>
</head>
<body>
{body_html}
{THEME_SWITCHER}
</body>
</html>
"""


def build_chapter(slug, num, short_title, md_body, prev_info, next_info):
    """prev_info / next_info son None o (href, label)."""
    blocks = md_to_blocks(md_body)
    # El primer párrafo queda con drop cap
    prose = render_blocks(blocks, first_lead=True)
    full_title = f"Capítulo {num}: {short_title}"

    prev_html = (
        f'<a class="prev" href="{prev_info[0]}">← {esc(prev_info[1])}</a>'
        if prev_info else '<span class="prev"></span>'
    )
    next_html = (
        f'<a class="next" href="{next_info[0]}">{esc(next_info[1])} →</a>'
        if next_info else '<span class="next"></span>'
    )

    body = f"""<div class="page">
  <div class="chapter-eyebrow">La bodega de ladrillos · Capítulo {num}</div>
  <h1 class="chapter-title">{esc(short_title)}</h1>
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

    return page_html(f"{full_title} — {BOOK_TITLE}", body)


# ---------- Index ----------

INTRO_PARA = (
    "Ejemplo armado con Juan Camilo para explicar las crisis en seis capítulos: sin dinero, "
    "billetes honestos, llega Lucifer, el alcalde Kirchner, lo que no se ve y el miedo a "
    "que vuelva Lucifer. Base en el libro <em>Principios de Economía</em> de Saifedean Ammous."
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

    body = f"""<div class="page">
  <header class="cover">
    <div class="chapter-eyebrow">{esc(BOOK_KICKER)}</div>
    <h1 class="chapter-title">{esc(BOOK_TITLE)}</h1>
    <p class="chapter-subtitle">{esc(BOOK_SUBTITLE)}</p>
    <p class="autor">{esc(BOOK_AUTHOR)}</p>
  </header>
  <div class="ornament">• • •</div>
  <p class="intro">{INTRO_PARA}</p>

  <section class="bloque">
    <div class="bloque-tit">Capítulos</div>
{cap_html}
  </section>
</div>"""

    # CSS extra solo para el índice
    index_css = """
.cover { text-align: center; margin-bottom: 2rem; }
.cover .autor {
  margin-top: 1.4rem; font-size: 0.78rem; letter-spacing: 0.18em;
  text-transform: uppercase; color: var(--ink-soft);
}
.intro {
  font-size: 1rem; color: var(--ink-soft);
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
  color: var(--ink); text-decoration: none; font-size: 1.05rem;
  border-bottom: 1px solid transparent; transition: border-color 0.2s;
}
.cap a.titulo:hover { border-bottom-color: var(--verde); }
"""
    full_html = page_html(BOOK_TITLE, body).replace(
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


def main():
    md = SOURCE_MD.read_text(encoding="utf-8")
    bodies = split_chapters(md)
    assert set(bodies.keys()) == {1, 2, 3, 4, 5, 6}, f"faltan capítulos: tengo {sorted(bodies.keys())}"

    # Index
    (OUT / "index.html").write_text(build_index(), encoding="utf-8")
    print("index.html generado")

    for i, (slug, num, title) in enumerate(CHAPTERS):
        prev = None if i == 0 else (f"{CHAPTERS[i-1][0]}.html", CHAPTERS[i-1][2])
        nxt  = None if i == len(CHAPTERS) - 1 else (f"{CHAPTERS[i+1][0]}.html", CHAPTERS[i+1][2])
        page = build_chapter(slug, num, title, bodies[num], prev, nxt)
        (OUT / f"{slug}.html").write_text(page, encoding="utf-8")
        print(f"cap {num}: {slug}.html generado")


if __name__ == "__main__":
    main()
