#!/usr/bin/env python3
"""Build thevendingbusiness.com.

    python3 build.py            # the real site -> public/   (drafts left out)
    python3 build.py --drafts   # private preview -> preview-drafts/ (drafts included, marked)

Preview:

    python3 -m http.server --directory public 8000

then open http://127.0.0.1:8000

Content lives in content/:
  content/site.yaml            nav, sections, tools, site-wide settings
  content/articles/*.md        one file per video ("From the route")
  content/guides/              researched guides and operator questions, written by
                               other workers. Every content/guides/_index*.yaml is merged.
  content/pages/*.md|yaml      Start Here, About, Affiliate disclosure
  content/tools/*.yaml         tool page copy
"""
from __future__ import annotations

import datetime as _dt
import json
import html as htmlmod
import re
import shutil
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit(
        "This script needs PyYAML. Install it with:\n"
        "    pip install pyyaml\n"
        "then run python3 build.py again."
    )

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / "templates"
PARTIALS = ROOT / "partials"
CONTENT = ROOT / "content"
ASSETS = ROOT / "assets"

DRAFTS = "--drafts" in sys.argv
PUBLIC = ROOT / ("preview-drafts" if DRAFTS else "public")

WARNINGS: list[str] = []


def warn(msg: str) -> None:
    WARNINGS.append(msg)


def load_yaml(path: Path):
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


TAG = re.compile(r"\{%\s*(.*?)\s*%\}")
VAR = re.compile(r"\{\{\s*(.*?)\s*\}\}")


def resolve(expr: str, ctx: dict):
    expr = expr.strip()
    if expr in ("True", "False", "None"):
        return {"True": True, "False": False, "None": None}[expr]
    cur: object = ctx
    for part in expr.split("."):
        if cur is None:
            return None
        if isinstance(cur, dict):
            if part not in cur:
                return None
            cur = cur[part]
        elif isinstance(cur, (list, tuple)) and part.isdigit():
            cur = cur[int(part)]
        else:
            return None
    return cur


def eval_var(expr: str, ctx: dict) -> str:
    safe = False
    if expr.endswith("|safe"):
        safe = True
        expr = expr[: -len("|safe")].strip()
    val = resolve(expr, ctx)
    if val is None:
        return ""
    text = str(val)
    return text if safe else htmlmod.escape(text, quote=True)


def extract_block(src: str, body_start: int, kind: str):
    """Return (then_body, else_body, end_index). else_body is None for for-loops."""
    depth = 1
    pos = body_start
    else_pos = None
    else_end = None
    while True:
        m = TAG.search(src, pos)
        if not m:
            raise SyntaxError(f"Unclosed {{% {kind} %}} block")
        cmd = m.group(1).split()[0]
        if kind == "for":
            if cmd == "for":
                depth += 1
            elif cmd == "endfor":
                depth -= 1
                if depth == 0:
                    return src[body_start : m.start()], None, m.end()
        elif kind == "if":
            if cmd == "if":
                depth += 1
            elif cmd == "else" and depth == 1:
                else_pos = m.start()
                else_end = m.end()
            elif cmd == "endif":
                depth -= 1
                if depth == 0:
                    if else_pos is not None:
                        return (
                            src[body_start:else_pos],
                            src[else_end : m.start()],
                            m.end(),
                        )
                    return src[body_start : m.start()], "", m.end()
        pos = m.end()


def render(src: str, ctx: dict) -> str:
    out = []
    pos = 0
    while True:
        m_tag = TAG.search(src, pos)
        m_var = VAR.search(src, pos)
        if not m_tag and not m_var:
            out.append(src[pos:])
            break
        if m_var and (not m_tag or m_var.start() < m_tag.start()):
            out.append(src[pos : m_var.start()])
            out.append(eval_var(m_var.group(1), ctx))
            pos = m_var.end()
            continue
        out.append(src[pos : m_tag.start()])
        inner = m_tag.group(1).strip()
        if inner.startswith("include "):
            name = inner.split(" ", 1)[1].strip().strip("\"'")
            path = PARTIALS / name
            if not path.exists():
                path = TEMPLATES / name
            if not path.exists():
                raise FileNotFoundError(f"Template include not found: {name}")
            out.append(render(path.read_text(encoding="utf-8"), ctx))
            pos = m_tag.end()
        elif inner.startswith("for "):
            # {% for item in seq %}
            parts = inner.split()
            if len(parts) < 4 or parts[2] != "in":
                raise SyntaxError(f"Bad for tag: {inner}")
            var, seq_name = parts[1], parts[3]
            body, _, end = extract_block(src, m_tag.end(), "for")
            seq = resolve(seq_name, ctx) or []
            for item in seq:
                sub = dict(ctx)
                sub[var] = item
                out.append(render(body, sub))
            pos = end
        elif inner.startswith("if "):
            cond_expr = inner[3:].strip()
            then_body, else_body, end = extract_block(src, m_tag.end(), "if")
            chosen = then_body if resolve(cond_expr, ctx) else else_body
            out.append(render(chosen or "", ctx))
            pos = end
        elif inner in ("else", "endif", "endfor") or inner.startswith(
            ("else ", "endif ", "endfor ")
        ):
            raise SyntaxError(f"Unexpected tag: {inner}")
        else:
            raise SyntaxError(f"Unknown tag: {inner}")
    return "".join(out)


def render_template(name: str, ctx: dict) -> str:
    src = (TEMPLATES / name).read_text(encoding="utf-8")
    return render(src, ctx)



# ---------------------------------------------------------------------------
# Markdown (a small, forgiving subset) with site link syntax
# ---------------------------------------------------------------------------
#   [text](article:slug)  [text](guide:slug)  [text](tool:slug)
#   [text](section:slug)  [text](page:start-here)  [text](affiliate:costco)
#   [[takeaway]] [[different]] [[checklist]] on their own line place those boxes.

INLINE_TOKEN = re.compile(
    r"!\[(?P<ialt>[^\]]*)\]\((?P<isrc>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|\[(?P<text>[^\]]+)\]\((?P<href>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|<(?P<auto>https?://[^>\s]+)>"
)
BARE_URL = re.compile(r"(?<![\"'=/])(https?://[^\s<]+[^\s<.,;:!?)\]'\"])")


def esc(s: str) -> str:
    return htmlmod.escape(s, quote=True)


def slugify(text: str) -> str:
    s = re.sub(r"<[^>]+>", "", text).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def fmt_text(raw: str, autolink: bool = True) -> str:
    """Escape plain text and apply **bold**, *italic*, `code`, bare URLs."""
    s = esc(raw)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    if autolink:
        s = BARE_URL.sub(lambda m: f'<a href="{m.group(1)}" rel="noopener">{m.group(1)}</a>', s)
    return s


class Linker:
    """Resolves site link targets for one output page."""

    def __init__(self, rel: str, registry: dict, page_label: str):
        self.rel = rel
        self.reg = registry
        self.page_label = page_label
        self.used_affiliate = False

    def link(self, text_html: str, target: str) -> str:
        if ":" in target and not target.startswith(("http:", "https:", "mailto:", "tel:")):
            kind, _, slug = target.partition(":")
            slug, _, frag = slug.partition("#")
            frag = f"#{frag}" if frag else ""
            if kind == "affiliate":
                self.used_affiliate = True
                return (
                    f'<span class="aff" data-affiliate="TODO" data-merchant="{esc(slug)}" '
                    f'title="Affiliate link placeholder (not live)">{text_html}</span>'
                )
            href, state = self.reg["resolve"](kind, slug)
            if href is None:
                if state == "draft":
                    return f'<span class="pending-link" title="Not published yet">{text_html}</span>'
                warn(f"{self.page_label}: link target not found: {target}")
                return f'<span class="pending-link">{text_html}</span>'
            return f'<a href="{self.rel}{href}{frag}">{text_html}</a>'
        if target.startswith(("http://", "https://")):
            return f'<a href="{esc(target)}" rel="noopener">{text_html}</a>'
        return f'<a href="{esc(target)}">{text_html}</a>'

    def inline(self, raw: str) -> str:
        out = []
        pos = 0
        for m in INLINE_TOKEN.finditer(raw):
            out.append(fmt_text(raw[pos : m.start()]))
            if m.group("isrc") is not None:
                src = m.group("isrc")
                if src.startswith("asset:"):
                    src = f"{self.rel}assets/{src[6:]}"
                out.append(f'<img src="{esc(src)}" alt="{esc(m.group("ialt"))}" loading="lazy">')
            elif m.group("href") is not None:
                text_html = fmt_text(m.group("text"), autolink=False)
                out.append(self.link(text_html, m.group("href")))
            else:
                u = m.group("auto")
                out.append(f'<a href="{esc(u)}" rel="noopener">{esc(u)}</a>')
            pos = m.end()
        out.append(fmt_text(raw[pos:]))
        return "".join(out)


LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
HTML_BLOCK = re.compile(r"^\s*<(div|figure|iframe|table|details|aside|section|p|ul|ol|blockquote|h[1-6]|hr|br|img|video|span|a)\b", re.I)


def parse_list(lines: list[str], i: int, linker: Linker):
    m = LIST_RE.match(lines[i])
    base_indent = len(m.group(1))
    ordered = m.group(2)[0].isdigit()
    items: list[list] = []  # [text, children_html]
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            # blank: continue list only if next non-blank is a list item at same indent
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                m2 = LIST_RE.match(lines[j])
                if m2 and len(m2.group(1)) >= base_indent:
                    i = j
                    continue
            break
        m = LIST_RE.match(line)
        if m:
            indent = len(m.group(1))
            if indent < base_indent:
                break
            if indent > base_indent and items:
                child, i = parse_list(lines, i, linker)
                items[-1][1] += child
                continue
            items.append([m.group(3).strip(), ""])
            i += 1
            continue
        if line.startswith(" " * max(base_indent, 1)) and items:
            items[-1][0] += " " + line.strip()
            i += 1
            continue
        break
    tag = "ol" if ordered else "ul"
    body = "".join(f"<li>{linker.inline(t)}{c}</li>" for t, c in items)
    return f"<{tag}>{body}</{tag}>", i


def parse_table(rows: list[str], linker: Linker) -> str:
    def cells(r):
        r = r.strip().strip("|")
        return [c.strip() for c in r.split("|")]

    head = cells(rows[0])
    out = ["<div class=\"tablewrap\"><table><thead><tr>"]
    out += [f"<th>{linker.inline(c)}</th>" for c in head]
    out.append("</tr></thead><tbody>")
    for r in rows[2:]:
        out.append("<tr>" + "".join(f"<td>{linker.inline(c)}</td>" for c in cells(r)) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


FAQ_HEAD = re.compile(r"^(faqs?|frequently asked questions|common questions|quick answers)\s*:?$", re.I)
SOURCES_HEAD = re.compile(r"^(sources|references|citations|sources and further reading|sources & further reading|further reading)\s*:?$", re.I)


def render_markdown(text: str, linker: Linker, *, number_h2: bool = True,
                    first_intro: bool = True, split_sources: bool = False, strip_faq: bool = False):
    """Return (body_html, markers_found, sources_html)."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    sources_out: list[str] = []
    target = out
    markers: list[str] = []
    n = 0
    i = 0
    intro_done = not first_intro
    para: list[str] = []

    def flush_para():
        nonlocal intro_done
        if para:
            txt = " ".join(p.strip() for p in para)
            cls = ""
            if not intro_done and target is out:
                cls = ' class="intro"'
                intro_done = True
            target.append(f"<p{cls}>{linker.inline(txt)}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            flush_para()
            i += 1
            continue
        mk = re.fullmatch(r"\[\[\s*([a-z_-]+)\s*\]\]", stripped)
        if mk:
            flush_para()
            markers.append(mk.group(1))
            target.append(f"<!--BLOCK:{mk.group(1)}-->")
            i += 1
            continue
        if stripped.startswith("```"):
            flush_para()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            target.append(f"<pre><code>{esc(chr(10).join(code))}</code></pre>")
            continue
        mh = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", stripped)
        if mh:
            flush_para()
            level = len(mh.group(1))
            title = mh.group(2)
            if level == 1 and not out and not sources_out:
                i += 1  # a leading "# Title" repeats the page title; drop it
                continue
            if level <= 2:
                if split_sources and SOURCES_HEAD.match(title.strip("* ")):
                    target = sources_out
                    i += 1
                    continue
                if strip_faq and FAQ_HEAD.match(title.strip("* ")):
                    out.append("<!--BLOCK:faq-->")
                    target = []  # the front-matter faq replaces this hand-written copy
                    i += 1
                    continue
                target = out
                hid = slugify(title)
                if number_h2:
                    n += 1
                    target.append(f'<h2 id="{hid}"><span class="n">{n}</span> {linker.inline(title)}</h2>')
                else:
                    target.append(f'<h2 id="{hid}">{linker.inline(title)}</h2>')
            else:
                lv = min(level, 4)
                target.append(f"<h{lv}>{linker.inline(title)}</h{lv}>")
            i += 1
            continue
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            flush_para()
            target.append("<hr>")
            i += 1
            continue
        if stripped.startswith(">"):
            flush_para()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            paras = [p for p in "\n".join(quote).split("\n\n") if p.strip()]
            inner = "".join(f"<p>{linker.inline(' '.join(p.split()))}</p>" for p in paras)
            target.append(f"<blockquote>{inner}</blockquote>")
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            flush_para()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            target.append(parse_table(rows, linker))
            continue
        if LIST_RE.match(line) and not para:
            flush_para()
            html_list, i = parse_list(lines, i, linker)
            target.append(html_list)
            continue
        if HTML_BLOCK.match(line) and not para:
            flush_para()
            block = []
            while i < len(lines) and lines[i].strip():
                block.append(lines[i])
                i += 1
            target.append("\n".join(block))
            continue
        para.append(line)
        i += 1
    flush_para()
    return "\n".join(out), markers, "\n".join(sources_out)


def read_front_matter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    if path.suffix in (".yaml", ".yml"):
        data = yaml.safe_load(text) or {}
        if not isinstance(data, dict):
            raise ValueError("YAML file is not a mapping")
        body = data.pop("body", None) or data.pop("content", None) or data.pop("answer", None) or ""
        return data, str(body)
    if text.startswith("---"):
        parts = re.split(r"^---\s*$", text, maxsplit=2, flags=re.M)
        if len(parts) >= 3:
            data = yaml.safe_load(parts[1]) or {}
            return data, parts[2].lstrip("\n")
    return {}, text


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text or ""))

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_icon(name: str) -> str:
    path = ASSETS / "svg" / f"{name}.svg"
    text = path.read_text(encoding="utf-8")
    if name == "machine" and "class=" not in text:
        text = text.replace("<svg", '<svg class="mach"', 1)
    if name == "yt-play" and "aria-hidden" not in text:
        text = text.replace("<svg", '<svg aria-hidden="true"', 1)
    return text


WRITTEN: list[str] = []


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if path.suffix == ".html":
        WRITTEN.append(path.relative_to(PUBLIC).as_posix())


def copy_assets() -> None:
    dest = PUBLIC / "assets"
    shutil.copytree(ASSETS, dest)
    shutil.copy(ASSETS / "icons" / "favicon.ico", PUBLIC / "favicon.ico")
    shutil.copy(ASSETS / "icons" / "apple-touch-icon-180.png", PUBLIC / "apple-touch-icon.png")


MANIFEST = """{
  "name": "The Vending Business",
  "short_name": "Vending Business",
  "icons": [
    {"src": "/assets/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
    {"src": "/assets/icons/icon-512.png", "sizes": "512x512", "type": "image/png"}
  ],
  "theme_color": "#2A1A63",
  "background_color": "#FFF6EA",
  "display": "browser",
  "start_url": "/"
}
"""


def funding_navigator_html(rel: str) -> str:
    """Static, crawlable HTML for the funding programs navigator (filtering is progressive
    enhancement in assets/js/funding-navigator.js). Data: content/data/funding-programs.yaml."""
    data = load_yaml(CONTENT / "data" / "funding-programs.yaml")
    tags = data["tags"]
    label = {t["key"]: t["label"] for t in tags}
    checked = esc(str(data.get("checked") or ""))
    boxes = "".join(
        f'<label class="fn-check"><input type="checkbox" name="fn-tag" value="{esc(t["key"])}"> <span>{esc(t["label"])}</span></label>'
        for t in tags if t["key"] != "everyone"
    )
    cards = []
    for p in data["programs"]:
        chips = "".join(f'<span class="fn-chip">{esc(label[k])}</span>' for k in p["tags"])
        links = f'<a class="btn sm" href="{esc(p["url"])}" rel="noopener">{esc(p.get("url_label") or "Official page")} (official site)</a>'
        if p.get("extra_url"):
            links += f' <a class="fn-more" href="{esc(p["extra_url"])}" rel="noopener">{esc(p.get("extra_label") or "More")}</a>'
        cards.append(
            f'<li class="fn-card" data-tags="{esc(" ".join(p["tags"]))}" id="{esc(p["id"])}">'
            f'<h3>{esc(p["name"])}</h3>'
            f'<p class="fn-kind">{esc(p["kind"])}</p>'
            f'<p><strong>What it is:</strong> {esc(p["what"])}</p>'
            f'<p><strong>Who it is for:</strong> {esc(p["who"])}</p>'
            f'<p class="fn-chips" aria-label="Tags">{chips}</p>'
            f'<p class="fn-links">{links}</p>'
            f'<p class="fn-checked">Last checked: {checked}</p>'
            f"</li>"
        )
    opts = "".join(f'<option value="{i}">{esc(s["state"])}</option>' for i, s in enumerate(data["states"]))
    rows = []
    for i, s in enumerate(data["states"]):
        items = []
        for c in s["centers"]:
            note = ""
            if c.get("check") == "blocked":
                note = " <span class=\"fn-flag\">(the site blocked our automatic check; the link is the address America's SBDC lists)</span>"
            elif c.get("check") == "unverified":
                note = " <span class=\"fn-flag\">(did not respond when we checked; if it fails, use the America's SBDC locator)</span>"
            items.append(f'<li><a href="{esc(c["url"])}" rel="noopener">{esc(c["name"])}</a>{note}</li>')
        rows.append(f'<div class="fn-state" data-i="{i}"><h4>{esc(s["state"])}</h4><ul>{"".join(items)}</ul></div>')
    return (
        '<div class="fn-grantbox" role="note">'
        "<h2>Read this first: there is basically no free government grant money for starting a vending business</h2>"
        "<ul>"
        "<li>Government grants for starting a business like vending basically do not exist. The federal programs that help people start businesses are loans, loan guarantees, free advising and training.</li>"
        "<li>Websites, ads, calls and messages that offer &ldquo;free government grant money&rdquo; for a business are very likely scams.</li>"
        "<li>Never pay a fee to get a &ldquo;grant.&rdquo; A real government agency does not charge a processing fee for a grant you were awarded, and it does not contact you out of the blue to offer one.</li>"
        "</ul>"
        '<p>The FTC says the same: <a href="https://www.govinfo.gov/content/pkg/GOVPUB-FT-PURL-LPS86514/pdf/GOVPUB-FT-PURL-LPS86514.pdf" rel="noopener">&ldquo;Free Government Grants&rdquo;: Don&rsquo;t Take Them for Grant-ed (FTC consumer alert)</a>. '
        'SBA states it &ldquo;does not provide grants for starting and expanding a business&rdquo; (<a href="https://www.sba.gov/loans/additional-funding-opportunities/grants/" rel="noopener">SBA grants page</a>). '
        'Report scams at <a href="https://reportfraud.ftc.gov/" rel="noopener">ReportFraud.ftc.gov</a>. Grants are not listed anywhere on this page on purpose.</p>'
        "</div>"
        '<div class="fn" id="fn-app">'
        "<h2>Federal options, filtered for you</h2>"
        '<p>We do not sell loans or financial products, and we do not take applications. This list only points to official sources. You apply yourself, directly with the program or lender. Nothing you tick here is stored or sent anywhere.</p>'
        '<fieldset class="fn-filters"><legend>Check any that describe you or where you live. Options open to everyone always show.</legend>'
        f'<div class="fn-checks">{boxes}</div>'
        '<button type="button" class="btn sm fn-reset" id="fn-reset" hidden>Clear checks</button></fieldset>'
        '<p class="fn-status" id="fn-status" aria-live="polite"></p>'
        '<div class="fn-legal" id="fn-legal" hidden><strong>A note on minority-owned business programs.</strong> '
        "Court rulings since 2023 and federal policy changes in 2025 have changed or ended some federal programs that were built around race or ethnicity, including parts of the SBA 8(a) program and the Minority Business Development Agency (MBDA). "
        "For that reason we list only programs that are open to everyone or that focus on place and need, and we do not list MBDA business centers. "
        "Rules differ by program and keep changing, so ask each program what it requires today. This is general information, not legal advice.</div>"
        f'<ul class="fn-list" id="fn-list">{"".join(cards)}</ul>'
        '<h2 id="state-sbdc">Your state&rsquo;s free business advisers (SBDC)</h2>'
        "<p>Every state, the District of Columbia and the U.S. territories have a Small Business Development Center network. SBDC advisers give free one-on-one advice and can help you prepare to apply for a loan. They do not lend money. Pick your state, or scroll the full list.</p>"
        '<p><label for="fn-state-pick"><strong>Choose your state or territory</strong></label><br>'
        f'<select id="fn-state-pick"><option value="">Show all</option>{opts}</select></p>'
        f'<div class="fn-states" id="fn-states">{"".join(rows)}</div>'
        f'<p class="fn-checked">Links taken from America&rsquo;s SBDC state directory (<a href="https://americassbdc.org/about-us/state-directors/" rel="noopener">americassbdc.org</a>) and checked {checked}. '
        'If a link has moved, use the <a href="https://americassbdc.org/find-your-sbdc/" rel="noopener">America&rsquo;s SBDC locator</a>. California and Texas have more than one regional network.</p>'
        "</div>"
    )



def error_lookup_view(tool: dict) -> dict:
    """Inline JSON plus a static, crawlable table for tools that carry a lookup dataset
    (the tool file sets data_file: <name>.json, stored under assets/data/)."""
    path = ASSETS / "data" / tool["data_file"]
    data = json.loads(path.read_text(encoding="utf-8"))
    compact = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    src = data["sources"]
    by_family: dict = {}
    for c in data["codes"]:
        by_family.setdefault(c["family"], []).append(c)
    parts = []
    for b in data["brands"]:
        n = sum(len(by_family.get(f["id"], [])) for f in b["families"])
        parts.append(f'<details class="ec-brand"><summary>{esc(b["name"])} <span class="ec-n">({n} entries)</span></summary>')
        for f in b["families"]:
            rows = by_family.get(f["id"], [])
            s0 = src[f["source"]]
            parts.append(f'<h4>{esc(f["name"])}</h4><p class="ec-src">Source: <a href="{esc(s0["url"])}" rel="noopener">{esc(s0["title"])}</a>, {esc(s0["publisher"])}.</p>')
            parts.append('<div class="ec-tablewrap"><table class="ec-table"><thead><tr><th>Code</th><th>What it means</th><th>What to do</th></tr></thead><tbody>')
            for c in rows:
                fix = c.get("fix") or []
                todo = " ".join(esc(x) for x in fix) if fix else "See the source manual."
                parts.append(f'<tr><th scope="row">{esc(c["code"])}</th><td>{esc(c["meaning"])}</td><td>{todo}</td></tr>')
            parts.append("</tbody></table></div>")
        parts.append("</details>")
    return {"has_error_lookup": True, "lookup_json": compact, "lookup_static": "".join(parts),
            "lookup_count": len(data["codes"]), "lookup_brand_count": len(data["brands"]),
            "lookup_reviewed": data["meta"]["last_reviewed"]}


def as_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


CATEGORY_SECTIONS: dict = {}  # filled from site.yaml guide_category_sections

FAQ_CATEGORIES = {"operatorquestions", "operatorquestion", "commonquestions", "faq", "questions"}


def faq_pairs(item: dict) -> list:
    pairs = []
    for f in as_list(item.get("faq")):
        if isinstance(f, dict):
            q = f.get("q") or f.get("question")
            a = f.get("a") or f.get("answer")
            if q and a:
                pairs.append((" ".join(str(q).split()), " ".join(str(a).split())))
    return pairs


def plain(md: str) -> str:
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    return re.sub(r"[*`]", "", t)


def faq_jsonld(item: dict) -> str:
    pairs = faq_pairs(item)
    if not pairs:
        return ""
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}}
        for q, a in pairs]}
    js = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{js}\n</script>'


# ---------------------------------------------------------------------------
# Content loading
# ---------------------------------------------------------------------------

def load_route_articles(section_slugs: set) -> list[dict]:
    items = []
    for path in sorted((CONTENT / "articles").glob("*.md")):
        meta, body = read_front_matter(path)
        if not meta.get("slug") or not meta.get("title"):
            raise SystemExit(f"{path.name}: needs at least a title and a slug in the front matter")
        if meta.get("section") not in section_slugs:
            raise SystemExit(f"{path.name}: unknown section '{meta.get('section')}'")
        meta["kind"] = "route"
        meta["body_md"] = body
        meta["source_file"] = f"content/articles/{path.name}"
        meta["draft"] = bool(meta.get("draft"))
        meta.setdefault("order", 999)
        items.append(meta)
    slugs = [a["slug"] for a in items]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise SystemExit(f"Duplicate article slugs: {', '.join(sorted(dupes))}")
    return sorted(items, key=lambda a: (a.get("order", 999), a["slug"]))


def index_entries(data) -> tuple[list, dict]:
    """Accept the shapes an index file is likely to use. Returns (entries, defaults)."""
    defaults: dict = {}
    if data is None:
        return [], defaults
    if isinstance(data, list):
        return data, defaults
    if isinstance(data, dict):
        for k in ("category", "section", "kind", "type"):
            if k in data and not isinstance(data[k], (list, dict)):
                defaults[k] = data[k]
        for k in ("guides", "items", "entries", "pages", "questions", "articles"):
            if isinstance(data.get(k), list):
                return data[k], defaults
        # mapping of slug -> entry
        entries = []
        for k, v in data.items():
            if isinstance(v, dict):
                row = dict(v)
                row.setdefault("slug", k)
                entries.append(row)
        return entries, defaults
    return [], defaults


def load_guides(section_lookup) -> list[dict]:
    gdir = CONTENT / "guides"
    if not gdir.exists():
        return []
    # 1. every guide file on disk (skip _files and _/. folders)
    files: dict[str, Path] = {}
    for path in sorted(gdir.rglob("*")):
        if not path.is_file() or path.suffix not in (".md", ".yaml", ".yml", ".markdown"):
            continue
        rel_parts = path.relative_to(gdir).parts
        if any(p.startswith(("_", ".")) for p in rel_parts):
            continue
        files[path.relative_to(gdir).as_posix()] = path

    # 2. every _index*.yaml, merged
    index_by_slug: dict[str, dict] = {}
    index_by_file: dict[str, dict] = {}
    for ipath in sorted(gdir.glob("_index*.y*ml")):
        try:
            data = load_yaml(ipath)
        except Exception as exc:  # noqa: BLE001
            warn(f"guides/{ipath.name}: could not read ({exc}); skipped")
            continue
        entries, defaults = index_entries(data)
        for e in entries:
            if isinstance(e, str):
                e = {"file": e} if "." in e or "/" in e else {"slug": e}
            if not isinstance(e, dict):
                continue
            row = {**defaults, **e, "_index": ipath.name}
            f = row.get("file") or row.get("path") or row.get("source")
            if f:
                f = str(f)
                for prefix in ("content/guides/", "guides/", "./"):
                    if f.startswith(prefix):
                        f = f[len(prefix):]
                index_by_file[f] = row
            if row.get("slug"):
                index_by_slug[str(row["slug"])] = row

    guides: dict[str, dict] = {}

    def add(meta: dict, body: str, origin: str):
        title = meta.get("title") or meta.get("question")
        if not title:
            warn(f"guides/{origin}: no title; skipped")
            return
        slug = str(meta.get("slug") or "")
        if not slug:
            stem = Path(origin).stem
            slug = re.sub(r"^\d+[-_]", "", stem)
        slug = slugify(slug)
        if slug in guides:
            warn(f"guides/{origin}: duplicate slug '{slug}' (also {guides[slug]['source_file']}); skipped")
            return
        g = dict(meta)
        g["title"] = str(title)
        g["slug"] = slug
        g["kind"] = "guide"
        g["body_md"] = body or ""
        g["source_file"] = f"content/guides/{origin}"
        g["draft"] = bool(g.get("draft"))
        cat = str(g.get("category") or g.get("type") or "").strip()
        g["category"] = cat or "Researched guide"
        g["is_faq"] = norm_key(cat) in FAQ_CATEGORIES or norm_key(g.get("kind_hint", "")) == "faq"
        sec = section_lookup(g.get("section")) or section_lookup(CATEGORY_SECTIONS.get(g["category"])) \
            or section_lookup(g["category"])
        if g.get("section") and not sec:
            warn(f"guides/{origin}: unknown section '{g.get('section')}'; listed in the library only")
        g["section"] = sec
        guides[slug] = g

    for relname, path in files.items():
        try:
            meta, body = read_front_matter(path)
        except Exception as exc:  # noqa: BLE001
            warn(f"guides/{relname}: could not parse ({exc}); skipped")
            continue
        idx = index_by_file.get(relname) or index_by_slug.get(str(meta.get("slug") or "")) \
            or index_by_slug.get(re.sub(r"^\d+[-_]", "", path.stem))
        merged = {**(idx or {}), **meta}
        if idx and not meta.get("category") and idx.get("category"):
            merged["category"] = idx["category"]
        if idx:
            idx["_used"] = True
        add(merged, body, relname)

    # index entries that carry their own body (no separate file)
    for row in list(index_by_slug.values()) + list(index_by_file.values()):
        if row.get("_used"):
            continue
        row["_used"] = True
        body = row.get("body") or row.get("answer") or row.get("content")
        if body:
            add({k: v for k, v in row.items() if k not in ("body", "answer", "content")}, str(body),
                f"{row['_index']}#{row.get('slug') or row.get('title')}")
        else:
            f = row.get("file") or row.get("path") or row.get("slug")
            warn(f"guides/{row['_index']}: lists '{f}' but no matching file was found; skipped")

    return sorted(guides.values(), key=lambda g: (g.get("order", 999), g["title"].lower()))


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def main() -> None:
    site = load_yaml(CONTENT / "site.yaml")
    base_url = str(site.get("base_url", "https://thevendingbusiness.com")).rstrip("/")
    prelaunch = bool(site.get("prelaunch", True))
    icons = {k: load_icon(v) for k, v in {
        "seed": "seed", "wrench": "wrench", "calc": "calc", "script": "script", "log": "log",
        "book": "book", "machine": "machine", "play": "yt-play",
    }.items()}

    sections_meta = list(site["sections"])
    section_by_slug = {s["slug"]: s for s in sections_meta}
    tools_meta = list(site["tools"])
    tool_by_slug = {t["slug"]: t for t in tools_meta}
    modules = site.get("modules") or {}

    aliases = {}
    for s in sections_meta:
        for name in [s["slug"], s["title"], s.get("nav_title", ""), s.get("crumb", "")] + as_list(s.get("aliases")):
            if name:
                aliases[norm_key(name)] = s["slug"]

    def section_lookup(value):
        if not value:
            return None
        return aliases.get(norm_key(value))

    CATEGORY_SECTIONS.update(site.get("guide_category_sections") or {})
    route_all = load_route_articles(set(section_by_slug))
    guides_all = load_guides(section_lookup)

    route = [a for a in route_all if DRAFTS or not a["draft"]]
    guides = [g for g in guides_all if DRAFTS or not g["draft"]]
    route_by_slug = {a["slug"]: a for a in route_all}
    guide_by_slug = {g["slug"]: g for g in guides_all}

    pages_known = {"start-here": "start-here/", "about": "about/", "affiliate-disclosure": "affiliate-disclosure/",
                   "tools": "tools/", "videos": "videos/", "guides": "guides/", "common-questions": "common-questions/",
                   "home": ""}

    def visible(item) -> bool:
        return DRAFTS or not item.get("draft")

    def path_of(item: dict) -> str:
        if item["kind"] == "route":
            return f"{item['section']}/{item['slug']}/"
        return f"guides/{item['slug']}/"

    def resolve(kind: str, slug: str):
        if kind == "article":
            a = route_by_slug.get(slug)
            if not a:
                return None, "missing"
            return (path_of(a), "ok") if visible(a) else (None, "draft")
        if kind == "guide":
            g = guide_by_slug.get(slug)
            if not g:
                return None, "draft"  # guide library is still being written; render as text
            return (path_of(g), "ok") if visible(g) else (None, "draft")
        if kind == "tool":
            return (f"tools/{slug}/", "ok") if slug in tool_by_slug else (None, "missing")
        if kind == "section":
            return (f"{slug}/", "ok") if slug in section_by_slug else (None, "missing")
        if kind == "page":
            return (pages_known[slug], "ok") if slug in pages_known else (None, "missing")
        return None, "missing"

    registry = {"resolve": resolve}

    if PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    PUBLIC.mkdir()
    copy_assets()
    (PUBLIC / "site.webmanifest").write_text(MANIFEST, encoding="utf-8")

    banner = site.get("prelaunch_banner") if prelaunch else ""
    if DRAFTS:
        banner = "DRAFT PREVIEW: includes unpublished drafts. Never upload this folder."

    def base_ctx(rel: str, title: str, description: str, nav_key: str, has_workbook: bool, path: str) -> dict:
        nav = [dict(item, current=item["key"] == nav_key) for item in site["nav"]]
        return {
            "site": site, "rel": rel, "title": title, "description": description, "nav": nav,
            "icons": icons, "form_id": "workbook-email", "banner": banner,
            "workbook_href": "#workbook" if has_workbook else f"{rel}index.html#workbook",
            "canonical": f"{base_url}/{path}", "noindex": prelaunch or DRAFTS,
            "has_faq": any(g["is_faq"] for g in guides),
        }

    def thumb_view(a: dict) -> dict:
        lines = [str(x) for x in as_list(a.get("thumb_text"))][:2]
        return {
            "has_img": bool(a.get("thumb")),
            "img": a.get("thumb") or "",
            "line1": lines[0] if lines else a.get("tag", ""),
            "line2": lines[1] if len(lines) > 1 else "",
            "variant": f"v{(int(a.get('order', 0)) % 4) + 1}",
        }

    def card(rel: str, a: dict) -> dict:
        c = dict(a)
        c["href"] = rel + path_of(a)
        c["thumbv"] = thumb_view(a)
        c["badge"] = a.get("duration") if a.get("youtube_id") else "Video soon"
        c["card_note"] = "Video + written guide" if a.get("youtube_id") else "Written guide · video coming soon"
        if a.get("draft"):
            c["card_note"] = "DRAFT · not published"
        return c

    def guide_row(rel: str, g: dict) -> dict:
        r = dict(g)
        r["href"] = rel + path_of(g)
        r["summary"] = str(g.get("summary") or g.get("description") or "")
        return r

    def tool_view(rel: str, tool: dict) -> dict:
        t = dict(tool)
        t["href"] = f"{rel}tools/{tool['slug']}/"
        t["icon_svg"] = icons.get(tool.get("icon") or "", "")
        extra = CONTENT / "tools" / f"{tool['slug']}.yaml"
        if extra.exists():
            t.update({k: v for k, v in (load_yaml(extra) or {}).items() if v is not None})
        t.pop("site_yaml_entry", None)
        t.pop("proposed_site_yaml_change", None)
        # coming_soon comes from the tool file, not from ready. ready stays false
        # until Ryan approves; the local build still renders the real content.
        t["coming_soon"] = bool(t.get("coming_soon"))
        t["has_calculator"] = bool(t.get("has_calculator"))
        t["how"] = t.get("how") or []
        t["who"] = (t.get("who") or "").strip()
        t["body"] = (t.get("body") or "").strip()
        t["source_file"] = f"content/tools/{tool['slug']}.yaml"
        if t.get("data_file"):
            t.update(error_lookup_view(t))
        frag = CONTENT / "tools" / f"{tool['slug']}.fragment.html"
        extra = frag.read_text(encoding="utf-8").replace("{REL}", rel) if frag.exists() else ""
        if t.get("has_navigator"):
            extra = funding_navigator_html(rel) + extra
        t["extra_html"] = extra
        t["extra_script"] = str(t.get("extra_script") or "")
        return t

    def section_view(rel: str, slug: str) -> dict:
        s = dict(section_by_slug[slug])
        s["href"] = f"{rel}{slug}/"
        return s

    # ---- render article-like pages (route articles, guides, Start Here) ----

    def render_boxes(item: dict, linker: Linker) -> dict:
        boxes = {}
        if item.get("takeaway"):
            boxes["takeaway"] = (
                f'<div class="take">{icons["machine"]}<div><b>Key takeaway</b>'
                f'<p>{linker.inline(str(item["takeaway"]).strip())}</p></div></div>'
            )
        diffs = [str(d).strip() for d in as_list(item.get("different")) if str(d).strip()]
        if diffs:
            lis = "".join(f"<li>{linker.inline(d)}</li>" for d in diffs)
            boxes["different"] = (
                '<div class="diff"><h3><span class="diff-ic" aria-hidden="true">↻</span> What\'s different today</h3>'
                '<p class="diff-lede">Where my experience depended on when or where I started, and may not repeat for you.</p>'
                f"<ul>{lis}</ul></div>"
            )
        checks = [str(c).strip() for c in as_list(item.get("checklist")) if str(c).strip()]
        if checks:
            lis = "".join(
                f'<li><span class="box" aria-hidden="true"></span><span>{linker.inline(c)}</span></li>' for c in checks
            )
            boxes["checklist"] = (
                f'<div class="check"><h3>{icons["script"]} What you can do right now</h3><ul>{lis}</ul></div>'
            )
        pairs = faq_pairs(item)
        if pairs:
            qa = "".join(f'<div class="qa"><h3>{linker.inline(q)}</h3><p>{linker.inline(a)}</p></div>' for q, a in pairs)
            boxes["faq"] = f'<section class="faq" id="faq"><h2>Frequently asked questions</h2>{qa}</section>'
        return boxes

    def sources_html(item: dict, linker: Linker, from_body: str) -> str:
        rows = []
        for idx, s in enumerate(as_list(item.get("sources")), 1):
            if isinstance(s, dict):
                num = s.get("n") or idx
                title = str(s.get("title") or s.get("name") or s.get("url") or "Source")
                url = s.get("url") or s.get("link") or s.get("href")
                bits = [linker.link(esc(title), str(url)) if url else esc(title)]
                for k in ("publisher", "author", "type_label", "date", "accessed", "note"):
                    if s.get(k):
                        label = "accessed " if k == "accessed" else ""
                        bits.append(esc(label + str(s[k])))
                rows.append(f'<li id="src-{esc(str(num))}" value="{esc(str(num))}">' + " · ".join(bits) + "</li>")
            elif s:
                rows.append(f'<li id="src-{idx}">{linker.inline(str(s))}</li>')
        parts = []
        if rows:
            parts.append(f"<ol>{''.join(rows)}</ol>")
        if from_body.strip():
            parts.append(from_body)
        if not parts:
            return ""
        return '<section class="sources" id="sources"><h2>Sources</h2>' + "".join(parts) + "</section>"

    def build_body(item: dict, linker: Linker, split_sources: bool):
        body, markers, src_from_body = render_markdown(item["body_md"], linker, split_sources=split_sources,
                                                       strip_faq=bool(faq_pairs(item)))
        boxes = render_boxes(item, linker)
        for name, html in boxes.items():
            token = f"<!--BLOCK:{name}-->"
            if token in body:
                body = body.replace(token, html, 1)
            else:
                body += "\n" + html
        body = re.sub(r"<!--BLOCK:[a-z_-]+-->", "", body)
        return body, src_from_body

    def downloads_view(rel: str, item: dict) -> list:
        out = []
        for d in as_list(item.get("downloads")):
            if isinstance(d, str):
                d = {"file": d}
            if not isinstance(d, dict):
                continue
            f = str(d.get("file") or d.get("path") or d.get("href") or "")
            if not f:
                continue
            label = str(d.get("label") or d.get("title") or Path(f).name)
            if f.startswith(("http://", "https://")):
                out.append({"href": f, "label": label, "note": d.get("note") or d.get("size") or ""})
                continue
            for prefix in ("/", "assets/downloads/", "site/assets/downloads/", "downloads/"):
                if f.startswith(prefix):
                    f = f[len(prefix):]
            if not (ASSETS / "downloads" / f).exists():
                warn(f"{item['source_file']}: download not found: assets/downloads/{f}")
                continue
            out.append({"href": f"{rel}assets/downloads/{f}", "label": label,
                        "note": d.get("note") or d.get("size") or Path(f).suffix.lstrip(".").upper(),
                        "filename": Path(f).name})
        return out

    def attach_downloads(rel: str, t: dict) -> dict:
        t["downloads"] = downloads_view(rel, t)
        t["has_downloads"] = bool(t["downloads"])
        return t

    def blocks_html(item: dict, linker: Linker) -> str:
        """Structured YAML guides: intro + blocks (section, table, takeaway, checklist, list, callout)."""
        out = []
        if item.get("intro"):
            out.append(f'<p class="intro">{linker.inline(" ".join(str(item["intro"]).split()))}</p>')
        n = 0
        for b in as_list(item.get("blocks")):
            if not isinstance(b, dict):
                continue
            t = b.get("type", "section")
            head = b.get("heading")
            if t == "section":
                if head:
                    n += 1
                    out.append(f'<h2 id="{slugify(str(head))}"><span class="n">{n}</span> {linker.inline(str(head))}</h2>')
                for para in as_list(b.get("paragraphs")) + as_list(b.get("text")):
                    sub, _, _ = render_markdown(str(para), linker, number_h2=False, first_intro=False)
                    out.append(sub)
                if b.get("items"):
                    out.append("<ul>" + "".join(f"<li>{linker.inline(str(x))}</li>" for x in as_list(b["items"])) + "</ul>")
            elif t == "takeaway":
                out.append(f'<div class="take">{icons["machine"]}<div><b>{esc(str(b.get("label") or "Key takeaway"))}</b>'
                           f'<p>{linker.inline(" ".join(str(b.get("text", "")).split()))}</p></div></div>')
            elif t == "checklist":
                lis = "".join(f'<li><span class="box" aria-hidden="true"></span><span>{linker.inline(str(x))}</span></li>'
                              for x in as_list(b.get("items")))
                title = esc(str(head or "What you can do right now"))
                out.append(f'<div class="check"><h3>{icons["script"]} {title}</h3><ul>{lis}</ul></div>')
            elif t == "table":
                if head:
                    out.append(f"<h3>{linker.inline(str(head))}</h3>")
                cols = as_list(b.get("columns"))
                rows = as_list(b.get("rows"))
                th = "".join(f"<th>{linker.inline(str(c))}</th>" for c in cols)
                trs = "".join("<tr>" + "".join(f"<td>{linker.inline(str(c))}</td>" for c in as_list(r)) + "</tr>" for r in rows)
                out.append(f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>')
                if b.get("note"):
                    out.append(f'<p class="tnote">{linker.inline(str(b["note"]))}</p>')
            elif t in ("list", "bullets"):
                if head:
                    out.append(f"<h3>{linker.inline(str(head))}</h3>")
                out.append("<ul>" + "".join(f"<li>{linker.inline(str(x))}</li>" for x in as_list(b.get("items"))) + "</ul>")
            elif t in ("callout", "note", "warning"):
                out.append(f'<div class="callout">{linker.inline(str(b.get("text", "")))}</div>')
            else:
                warn(f"{item['source_file']}: unknown block type '{t}' (rendered as text)")
                txt = b.get("text") or " ".join(map(str, as_list(b.get("paragraphs"))))
                if txt:
                    out.append(f"<p>{linker.inline(str(txt))}</p>")
        return "\n".join(out)

    CITE = re.compile(r"(?<![\w\]])\[(\d{1,3})\](?![(\[])")

    def link_citations(html: str) -> str:
        parts = re.split(r"(<[^>]+>)", html)
        return "".join(p if p.startswith("<") else CITE.sub(r'<sup class="cite"><a href="#src-\1">[\1]</a></sup>', p) for p in parts)

    def render_item(item: dict):
        rel = "../../"
        path = path_of(item)
        linker = Linker(rel, registry, item["source_file"])
        is_route = item["kind"] == "route"
        if not is_route and item.get("blocks") and not item["body_md"].strip():
            body, src_from_body = blocks_html(item, linker), ""
            if faq_pairs(item):
                body += "\n" + render_boxes(item, linker)["faq"]
            words = int(item.get("word_count") or word_count(re.sub(r"<[^>]+>", " ", body)))
        else:
            body, src_from_body = build_body(item, linker, split_sources=not is_route)
            words = word_count(item["body_md"])
        sources = "" if is_route else sources_html(item, linker, src_from_body)
        notes = []
        for key, label in (("safety_note", "Safety first"), ("disclaimer", "Not legal or tax advice")):
            if item.get(key):
                notes.append(f'<div class="callout"><b>{label}.</b> {linker.inline(" ".join(str(item[key]).split()))}</div>')
        if notes:
            body = "\n".join(notes) + "\n" + body
        if not is_route:
            body = link_citations(body)
        aff_rows = []
        for af in as_list(item.get("affiliate_links")):
            if isinstance(af, dict) and af.get("name"):
                url = af.get("official_url") or ""
                key = str(af.get("affiliate_url") or "").split(":")[-1] or slugify(af["name"])
                name = esc(str(af["name"]))
                link = (f'<a href="{esc(url)}" rel="nofollow noopener" data-affiliate="TODO" data-affiliate-key="{esc(key)}">{name}</a>'
                        if url else f'<span class="aff" data-affiliate="TODO" data-affiliate-key="{esc(key)}">{name}</span>')
                aff_rows.append(f"<li>{link}</li>")
        if aff_rows:
            linker.used_affiliate = True
            body += ('\n<div class="mentioned"><h3>Companies mentioned</h3><p>Official sites, for reference. '
                     'Not endorsements.</p><ul>' + "".join(aff_rows) + "</ul></div>")
        read_min = max(1, round(words / 230))
        a = card(rel, item) if is_route else guide_row(rel, item)
        a["tag"] = item.get("tag") or ("" if is_route else item.get("category", ""))
        a["byline"] = " ".join(str(item.get("byline_note") or "").split())
        a["body_html"] = body
        a["sources_html"] = sources
        a["is_route"] = is_route
        a["is_guide"] = not is_route
        a["is_draft"] = bool(item.get("draft"))
        a["draft_reason"] = item.get("draft_reason") or "Marked draft in the front matter."
        a["thumbv"] = thumb_view(item)
        if is_route:
            a["kind_label"] = f"From the route · {item.get('episode', '')}".rstrip(" ·")
            a["kind_class"] = "kind-route"
            if item.get("youtube_id"):
                a["meta_line"] = f"{item.get('duration', '')} video · {read_min} min read".lstrip(" ·")
            else:
                a["meta_line"] = f"Video coming soon · {read_min} min read · Written from the episode script"
            a["has_affiliates"] = linker.used_affiliate
        else:
            a["kind_label"] = "Operator question" if item["is_faq"] else "Researched guide"
            a["kind_class"] = "kind-faq" if item["is_faq"] else "kind-guide"
            upd = item.get("updated") or item.get("last_reviewed") or item.get("date")
            bits = [str(item.get("read_time") or f"{read_min} min read") + ("" if "read" in str(item.get("read_time") or "read") else " read")]
            if upd:
                bits.append(f"Updated {upd}")
            if sources:
                bits.append("Sources at the end")
            a["meta_line"] = " · ".join(bits)
            a["has_affiliates"] = linker.used_affiliate
        a["downloads"] = downloads_view(rel, item)
        a["has_downloads"] = bool(a["downloads"])

        sec_slug = item.get("section")
        section = section_view(rel, sec_slug) if sec_slug else None
        if item["kind"] == "guide" and item["is_faq"]:
            crumbs = [{"href": f"{rel}common-questions/", "label": "Common questions"}]
        elif section:
            crumbs = [{"href": f"{rel}guides/", "label": "Guides"}, {"href": section["href"], "label": section["crumb"]}]
        else:
            crumbs = [{"href": f"{rel}guides/", "label": "Guides"}]

        related_tools = [tool_view(rel, tool_by_slug[s]) for s in as_list(item.get("related_tools")) if s in tool_by_slug]
        # related guides: explicit, else same section, non-FAQ first
        rg = [guide_by_slug[s] for s in as_list(item.get("related_guides")) if s in guide_by_slug and visible(guide_by_slug[s])]
        if not rg and sec_slug:
            rg = [g for g in guides if g.get("section") == sec_slug and g["slug"] != item["slug"]]
            rg.sort(key=lambda g: g["is_faq"])
        related_guides = [guide_row(rel, g) for g in rg[:4]]

        # route articles to show alongside: explicit related_articles, else same section
        if is_route:
            idx = route.index(item) if item in route else 0
            nxt = [route[(idx + k) % len(route)] for k in range(1, len(route))]
            same = [r for r in nxt if r["section"] == item["section"]]
            other = [r for r in nxt if r not in same]
            watch = (same + other)[:3]
            watch_heading = "Watch next"
        else:
            ra = [route_by_slug[s] for s in as_list(item.get("related_articles")) if s in route_by_slug and visible(route_by_slug[s])]
            if not ra:
                ra = [r for r in route if sec_slug and r["section"] == sec_slug]
            if not ra:
                ra = route[:3]
            watch = ra[:3]
            watch_heading = "From the route"
        ctx = base_ctx(rel, f"{item['title']} · The Vending Business",
                       str(item.get("summary") or item.get("description") or "")[:200], "guides", True, path)
        ctx.update({
            "article": a, "section": section, "crumbs": crumbs,
            "related_tools": related_tools, "has_related_tools": bool(related_tools),
            "related_guides": related_guides, "has_related_guides": bool(related_guides),
            "watch_next": [card(rel, w) for w in watch], "watch_heading": watch_heading,
            "jsonld": faq_jsonld(item),
        })
        write(PUBLIC / path / "index.html", render_template("article.html", ctx))

    for item in route + guides:
        render_item(item)

    # ---- Start Here: written cornerstone (content/pages/start-here.md) ----
    rel = "../"
    meta, body = read_front_matter(CONTENT / "pages" / "start-here.md")
    linker = Linker(rel, registry, "content/pages/start-here.md")
    sh = dict(meta, body_md=body, kind="page", source_file="content/pages/start-here.md")
    sh_body, _ = build_body(sh, linker, split_sources=False)
    start_list = [card(rel, route_by_slug[s]) for s in as_list(meta.get("read_in_order"))
                  if s in route_by_slug and visible(route_by_slug[s])]
    start_tools = [tool_view(rel, tool_by_slug[s]) for s in as_list(meta.get("related_tools")) if s in tool_by_slug]
    ctx = base_ctx(rel, f"{meta.get('title', 'Start Here')} · The Vending Business",
                   str(meta.get("summary", "")), "start-here", True, "start-here/")
    ctx.update({"page": dict(meta, body_html=sh_body), "starter_articles": start_list,
                "related_tools": start_tools, "topics": [section_view(rel, s["slug"]) for s in sections_meta]})
    write(PUBLIC / "start-here" / "index.html", render_template("start-here.html", ctx))

    # ---- Home ----
    rel = ""
    home_slugs = as_list(site.get("home_latest"))
    latest_src = [route_by_slug[s] for s in home_slugs if s in route_by_slug and visible(route_by_slug[s])] or route
    latest = [card(rel, a) for a in latest_src[:6]]
    with_video = [a for a in route if a.get("youtube_id")]
    latest_href = rel + path_of(with_video[-1]) if with_video else f"{rel}videos/"
    featured_all = [attach_downloads(rel, tool_view(rel, t)) for t in tools_meta]
    featured_tools = [t for t in featured_all if not t.get("coming_soon")][:3] or featured_all[:3]
    topics = [section_view(rel, s["slug"]) for s in sections_meta]
    desc_default = site.get("description", "")
    ctx = base_ctx(rel, "The Vending Business", desc_default, "home", True, "")
    ctx.update({"latest": latest, "featured_tools": featured_tools, "latest_href": latest_href, "topics": topics})
    write(PUBLIC / "index.html", render_template("home.html", ctx))

    # ---- Guides hub ----
    rel = "../"
    library = [g for g in guides if not g["is_faq"]]
    cats: dict[str, list] = {}
    for g in library:
        cats.setdefault(str(g.get("category") or "Researched guide"), []).append(guide_row(rel, g))
    faq_count = sum(1 for g in guides if g["is_faq"])
    ctx = base_ctx(rel, "Guides · The Vending Business",
                   "Every guide on the site, grouped by stage, plus the researched guide library.", "guides", True, "guides/")
    ctx.update({
        "sections": [dict(section_view(rel, s["slug"]),
                          count=sum(1 for a in route if a["section"] == s["slug"]) +
                          sum(1 for g in guides if g.get("section") == s["slug"]))
                     for s in sections_meta],
        "library_groups": [{"title": k, "guides": v} for k, v in cats.items()],
        "has_library": bool(library), "faq_count": faq_count, "has_faq_items": faq_count > 0,
    })
    write(PUBLIC / "guides" / "index.html", render_template("guides.html", ctx))

    # ---- Common questions (Operator questions) ----
    faqs = [g for g in guides if g["is_faq"]]
    groups: dict[str, list] = {}
    for g in faqs:
        key = section_by_slug[g["section"]]["title"] if g.get("section") else str(g.get("topic") or "General")
        groups.setdefault(key, []).append(guide_row(rel, g))
    order = [s["title"] for s in sections_meta]
    faq_groups = sorted(groups.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99)
    ctx = base_ctx(rel, "Common questions · The Vending Business",
                   "Answers to questions vending operators ask most, with sources.", "guides", True, "common-questions/")
    ctx.update({"faq_groups": [{"title": k, "items": v} for k, v in faq_groups], "has_faqs": bool(faqs)})
    write(PUBLIC / "common-questions" / "index.html", render_template("common-questions.html", ctx))

    # ---- Section indexes ----
    for s in sections_meta:
        rel = "../"
        arts = [card(rel, a) for a in route if a["section"] == s["slug"]]
        sec_guides = [guide_row(rel, g) for g in guides if g.get("section") == s["slug"] and not g["is_faq"]]
        sec_faqs = [guide_row(rel, g) for g in guides if g.get("section") == s["slug"] and g["is_faq"]]
        sec_tools = [attach_downloads(rel, tool_view(rel, t)) for t in tools_meta if t["slug"] in as_list(s.get("tools"))]
        sec_tools.sort(key=lambda t: as_list(s.get("tools")).index(t["slug"]))
        ctx = base_ctx(rel, f"{s.get('page_title') or s['title']} · The Vending Business", s.get("meta_description") or s["summary"], s.get("nav_key", "guides"), True, f"{s['slug']}/")
        ctx.update({
            "sec_tools": sec_tools, "has_sec_tools": bool(sec_tools),
            "section": section_view(rel, s["slug"]), "articles": arts, "has_articles": bool(arts),
            "sec_guides": sec_guides, "has_sec_guides": bool(sec_guides),
            "sec_faqs": sec_faqs, "has_sec_faqs": bool(sec_faqs),
            "topics": [dict(section_view(rel, t["slug"]), current=t["slug"] == s["slug"]) for t in sections_meta],
        })
        write(PUBLIC / s["slug"] / "index.html", render_template("section.html", ctx))

    # ---- Tools ----
    rel = "../"
    ctx = base_ctx(rel, "Tools · The Vending Business", "Free calculators, scripts and checklists.", "tools", True, "tools/")
    all_tools = [attach_downloads(rel, tool_view(rel, t)) for t in tools_meta]
    ctx.update({
        "ready_tools": [t for t in all_tools if not t.get("coming_soon")],
        "soon_tools": [t for t in all_tools if t.get("coming_soon")],
        "has_soon_tools": any(t.get("coming_soon") for t in all_tools),
    })
    write(PUBLIC / "tools" / "index.html", render_template("tools.html", ctx))
    for t in tools_meta:
        rel = "../../"
        tool = attach_downloads(rel, tool_view(rel, t))
        related_articles = [card(rel, a) for a in route if t["slug"] in as_list(a.get("related_tools"))][:4]
        related_guides = [
            guide_row(rel, guide_by_slug[s])
            for s in as_list(tool.get("related_guides"))
            if s in guide_by_slug and visible(guide_by_slug[s])
        ]
        ctx = base_ctx(rel, f"{t['title'].rstrip('*')} · The Vending Business", t["summary"], "tools", True, f"tools/{t['slug']}/")
        ctx.update({
            "tool": tool,
            "related_articles": related_articles,
            "has_related_articles": bool(related_articles),
            "related_guides": related_guides,
            "has_related_guides": bool(related_guides),
        })
        write(PUBLIC / "tools" / t["slug"] / "index.html", render_template("tool.html", ctx))

    # ---- Videos ----
    rel = "../"
    vgroups = []
    for key, title in modules.items():
        arts = [card(rel, a) for a in route if str(a.get("module")) == str(key)]
        if arts:
            vgroups.append({"title": title, "articles": arts})
    leftover = [card(rel, a) for a in route if str(a.get("module")) not in {str(k) for k in modules}]
    if leftover:
        vgroups.append({"title": "More", "articles": leftover})
    ctx = base_ctx(rel, "Videos · The Vending Business", "Every video, each with a written article.", "videos", True, "videos/")
    ctx["groups"] = vgroups
    write(PUBLIC / "videos" / "index.html", render_template("videos.html", ctx))

    # ---- About + disclosure ----
    rel = "../"
    about = load_yaml(CONTENT / "pages" / "about.yaml")
    about["paragraphs"] = [str(p).strip() for p in about.get("paragraphs") or []]
    about["contact"] = str(about.get("contact") or "").strip()
    ctx = base_ctx(rel, "About · The Vending Business", "About the 17-year operator behind The Vending Business.", "about", True, "about/")
    ctx["page"] = about
    write(PUBLIC / "about" / "index.html", render_template("about.html", ctx))

    disc = load_yaml(CONTENT / "pages" / "affiliate-disclosure.yaml")
    disc["paragraphs"] = [str(p).strip() for p in disc.get("paragraphs") or []]
    disc["lede"] = str(disc.get("lede") or "").strip()
    ctx = base_ctx(rel, "Affiliate disclosure · The Vending Business", "How affiliate links may be used on this site.",
                   "about", True, "affiliate-disclosure/")
    ctx["page"] = disc
    write(PUBLIC / "affiliate-disclosure" / "index.html", render_template("disclosure.html", ctx))

    # ---- 404 (absolute asset paths: Netlify serves it from any URL) ----
    ctx = base_ctx("/", "Page not found · The Vending Business", desc_default, "", False, "404.html")
    ctx["noindex"] = True
    write(PUBLIC / "404.html", render_template("404.html", ctx))

    # ---- sitemap + robots ----
    today = _dt.date.today().isoformat()
    urls = []
    for p in sorted(WRITTEN):
        if p == "404.html":
            continue
        loc = p[: -len("index.html")] if p.endswith("index.html") else p
        urls.append(f"  <url><loc>{base_url}/{loc}</loc><lastmod>{today}</lastmod></url>")
    (PUBLIC / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n",
        encoding="utf-8",
    )
    if prelaunch or DRAFTS:
        robots = ("# Pre-launch: keep search engines out until launch.\n"
                  "# At launch set prelaunch: false in content/site.yaml and rebuild.\n"
                  "User-agent: *\nDisallow: /\n")
    else:
        robots = f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n"
    (PUBLIC / "robots.txt").write_text(robots, encoding="utf-8")

    # ---- summary ----
    pub = [a for a in route_all if not a["draft"]]
    drafts = [a for a in route_all if a["draft"]]
    print(f"Built {len(WRITTEN)} HTML pages into {PUBLIC.relative_to(ROOT)}/")
    print(f"  From the route: {len(pub)} published, {len(drafts)} draft"
          f"{' (included, marked DRAFT)' if DRAFTS else ' (left out)'}")
    gp = [g for g in guides_all if not g["draft"]]
    print(f"  Guides: {sum(1 for g in gp if not g['is_faq'])} researched, "
          f"{sum(1 for g in gp if g['is_faq'])} operator questions, "
          f"{sum(1 for g in guides_all if g['draft'])} draft")
    print(f"  prelaunch: {prelaunch} (robots.txt {'blocks' if prelaunch or DRAFTS else 'allows'} crawlers)")
    if WARNINGS:
        print(f"\n{len(WARNINGS)} warning(s):")
        for w in WARNINGS:
            print(f"  - {w}")


if __name__ == "__main__":
    main()
