from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from markdown_it import MarkdownIt

parser = MarkdownIt("commonmark").enable("table")
for f in Path(".").rglob("*.md"):
    if set(f.parts) & {".git", "node_modules", ".venv", ".terraform"}:
        continue
    data = f.read_text(encoding="utf8")
    assert data.strip(), f
    for tok in parser.parse(data):
        if tok.type == "fence":
            assert data.splitlines()[tok.map[1] - 1].strip().startswith(tok.markup), f
        for a in tok.children or []:
            link = a.attrGet("href") or a.attrGet("src")
            if not link:
                continue
            u = urlsplit(link)
            if u.scheme:
                assert u.scheme in ("http", "https", "mailto"), f
            elif u.path:
                target = (f.parent / unquote(u.path)).resolve()
                assert target.is_relative_to(Path.cwd()) and target.is_file(), (f, link)
for f in Path(".").rglob("*.svg"):
    if not set(f.parts) & {".git", "node_modules", ".venv"}:
        ElementTree.parse(f)
