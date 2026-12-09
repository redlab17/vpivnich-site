#!/usr/bin/env python3
"""Download remote font files referenced in site/assets/fonts.css and rewrite URLs."""

from __future__ import annotations

import hashlib
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS_CSS = ROOT / "site" / "assets" / "fonts.css"
FONT_DIR = ROOT / "site" / "assets" / "fonts" / "files"

URL_RE = re.compile(r'url\("?(https?://[^")\s]+)"?\)')


def local_name(url: str) -> str:
    path = url.split("?")[0].rstrip("/")
    base = path.rsplit("/", 1)[-1]
    if base and len(base) < 200 and "/" not in base:
        return base
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    ext = Path(path).suffix or ".bin"
    return f"{digest}{ext}"


def main() -> None:
    css = FONTS_CSS.read_text()
    urls = sorted(set(URL_RE.findall(css)))
    FONT_DIR.mkdir(parents=True, exist_ok=True)

    mapping: dict[str, str] = {}
    for url in urls:
        dest = FONT_DIR / local_name(url)
        if not dest.exists() or dest.stat().st_size == 0:
            print(f"fetch {dest.name}")
            urllib.request.urlretrieve(url, dest)
        rel = f"./fonts/files/{dest.name}"
        mapping[url] = rel

    def repl(match: re.Match[str]) -> str:
        url = match.group(1)
        if url not in mapping:
            return match.group(0)
        return f'url("{mapping[url]}")'

    new_css = URL_RE.sub(repl, css)
    FONTS_CSS.write_text(new_css)
    print(f"Localized {len(mapping)} font files into {FONT_DIR.relative_to(ROOT)}")
    framer_left = new_css.count("framerusercontent")
    gstatic_left = new_css.count("fonts.gstatic")
    if framer_left or gstatic_left:
        raise SystemExit(f"Remain remote refs: framer={framer_left} gstatic={gstatic_left}")


if __name__ == "__main__":
    main()