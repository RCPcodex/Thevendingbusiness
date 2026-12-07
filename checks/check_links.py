#!/usr/bin/env python3
"""Check every internal link, image, script and stylesheet in a built site.

    python3 checks/check_links.py            # checks public/
    python3 checks/check_links.py preview-drafts
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "public")


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for k in ("href", "src"):
            if a.get(k) is not None and not (tag == "link" and a.get("rel") in ("canonical",)) and not (tag == "meta"):
                self.refs.append((tag, a[k]))


def target_file(page: Path, ref: str):
    parts = urlsplit(ref)
    path = unquote(parts.path)
    if path.startswith("/"):
        f = OUT / path.lstrip("/")
    elif path == "":
        f = page
    else:
        f = (page.parent / path)
    if path.endswith("/") or (f.exists() and f.is_dir()):
        f = f / "index.html"
    return f.resolve(), parts.fragment


def main():
    pages = sorted(OUT.rglob("*.html"))
    ids = {}
    refs = {}
    for p in pages:
        c = Collector()
        c.feed(p.read_text(encoding="utf-8"))
        ids[p.resolve()] = c.ids
        refs[p] = c.refs
    bad = []
    checked = 0
    for p, rs in refs.items():
        for tag, ref in rs:
            if re.match(r"^(https?:|mailto:|tel:|data:|javascript:)", ref) or ref in ("#", ""):
                continue
            checked += 1
            f, frag = target_file(p, ref)
            if p.name == "404.html" and ref.startswith("/"):
                pass
            if not f.exists():
                bad.append(f"{p.relative_to(OUT)}: {ref} -> missing {f}")
            elif frag and f.suffix == ".html" and frag not in ids.get(f, set()):
                bad.append(f"{p.relative_to(OUT)}: {ref} -> no id '#{frag}'")
    # manifest icons
    man = OUT / "site.webmanifest"
    for src in re.findall(r'"src":\s*"([^"]+)"', man.read_text()):
        if not (OUT / src.lstrip("/")).exists():
            bad.append(f"site.webmanifest: {src} missing")
    # sitemap urls map to files
    sm = (OUT / "sitemap.xml").read_text()
    for loc in re.findall(r"<loc>https?://[^/]+/(.*?)</loc>", sm):
        f = OUT / loc
        if loc.endswith("/") or loc == "":
            f = f / "index.html"
        if not f.exists():
            bad.append(f"sitemap.xml: {loc} has no page")
    # Every file in assets/downloads/ should be referenced at least once, and every
    # built download link should already have been checked above as an href.
    dl_dir = OUT / "assets" / "downloads"
    if dl_dir.exists():
        linked = set()
        for pth, rs in refs.items():
            for tag, ref in rs:
                if "/assets/downloads/" in ref or ref.startswith("assets/downloads/"):
                    linked.add(Path(unquote(urlsplit(ref).path)).name)
        for f in sorted(dl_dir.iterdir()):
            if f.is_file() and f.name not in linked:
                # unused is a warning, not a broken link
                print(f"Note: {f.relative_to(OUT)} is not linked from any page")
        print(f"Checked {checked} internal references across {len(pages)} pages in {OUT.name}/")
    if bad:
        print(f"{len(bad)} broken:")
        for b in bad:
            print("  " + b)
        sys.exit(1)
    print("No broken internal links.")


if __name__ == "__main__":
    main()
