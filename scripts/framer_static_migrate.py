#!/usr/bin/env python3
"""Migrate Framer SSR HTML exports into faithful standalone static pages."""

from __future__ import annotations

import argparse
import re
import urllib.request
from pathlib import Path
from urllib.parse import quote

SITE_ROOT = Path(__file__).resolve().parents[1] / "site"
ASSETS_DIR = SITE_ROOT / "assets"
FRAMER_ORIGIN = "https://contextual-center-566396.framer.app"

PROJECT_ANSWERS: dict[str, str] = {
    "Мобільний командний пункт": (
        "Безпосереднє управління підрозділами під час ведення бойових дій, "
        "розміщення групи спеціалістів які здійснюють управління та коригування "
        "діями військових підрозділів та частин під час ведення бойових дій в "
        "місцях найбільйошії військової активності е однією з переваг української армії."
    ),
    "Прально-банний комплекс": (
        "Унаслідок постійних ракетно-артилерійських обстрілів від російських окупантів, "
        "багато регіонів нашої країни постраждали від відсутності електроенергії, газу "
        "та водопостачання. Це призвело до складних гігієнічних умов у численних районах "
        "і містах, де військовим доводиться важко задовольняти навіть базові гігієнічні "
        "потреби. Як результат, у цих районах виникла серйозна епідеміологічна криза. "
        'Комплекс "Мобільна лазня" призначений для використання військовими та сприятиме '
        "задоволенню їхніх основних гігієнічних потреб"
    ),
    "Полювання на шахедів": (
        "Розробка та виготовлення легкого маневреного транспорту для зміцнення бойового "
        "потенціалу Збройних сил України. Отримання тактичної та стратегічної переваги "
        "над ворогом на полі бою."
    ),
    "Нестримні тачки": (
        "Ми здійснюємо закупівлі автомобілів, привозимо їх на передову та проводимо "
        "необхідні ремонтні роботи для наших військових. Ця ініціатива дозволяє нам "
        "забезпечити наше військо надійними транспортними засобами, що допомагають їм "
        "виконувати свої завдання в умовах війни та забезпечити їх мобільність і безпеку."
    ),
    "Дрони-камікадзе": (
        "Створення нового високоточного та ефективного маневреного озброєння призначеного "
        "для високоточного ураження з повітря стаціонарних та пересувних об'єктів противника, "
        "легко та середньо броньованої техніки, матеріальних, радіолокаційних, транспортних "
        "засобів та максимального ураження живої сили як в будівлях, так і на відкритому "
        "просторі.\nСупутнім призначенням є повітряна розвідка та здійснення повітряних "
        "перевезень (ліки,іжа тощо ..)"
    ),
}

INSTAGRAM_SVG = (
    '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">'
    '<path d="M7.5 10C7.5 8.619 8.619 7.5 10 7.5C11.381 7.5 12.5 8.619 12.5 10'
    'C12.5 11.381 11.381 12.5 10 12.5C8.619 12.5 7.5 11.381 7.5 10Z" fill="#fff"/>'
    '<path d="M13.438 2.188H6.563C4.146 2.188 2.188 4.146 2.188 6.563V13.438'
    'C2.188 15.854 4.146 17.813 6.563 17.813H13.438C15.854 17.813 17.813 15.854 '
    '17.813 13.438V6.563C17.813 4.146 15.854 2.188 13.438 2.188ZM10 13.75'
    'C7.929 13.75 6.25 12.071 6.25 10C6.25 7.929 7.929 6.25 10 6.25C12.071 6.25 '
    '13.75 7.929 13.75 10C13.75 12.071 12.071 13.75 10 13.75ZM14.063 6.875'
    'C13.545 6.875 13.125 6.455 13.125 5.938C13.125 5.42 13.545 5 14.063 5'
    'C14.58 5 15 5.42 15 5.938C15 6.455 14.58 6.875 14.063 6.875Z" fill="#fff"/>'
    "</svg>"
)


def extract_page_css(html: str) -> str:
    blocks = re.findall(r"<style[^>]*>([\s\S]*?)</style>", html)
    for block in blocks:
        if len(block) > 40000 and ".framer-" in block:
            return block
    raise ValueError("Page CSS block not found")


def extract_breakpoint_css(html: str) -> str:
    match = re.search(
        r"<style data-framer-breakpoint-css>([\s\S]*?)</style>", html
    )
    return match.group(1) if match else ""


def extract_body_class(html: str) -> str:
    match = re.search(r'<body[^>]*class="([^"]*)"', html)
    return match.group(1) if match else ""


def extract_svg_templates(html: str) -> str:
    match = re.search(r'<div id="svg-templates"[\s\S]*?</div>', html)
    return match.group(0) if match else ""


def extract_title(html: str, fallback: str) -> str:
    match = re.search(r"<title>([^<]+)</title>", html)
    return match.group(1).strip() if match else fallback


def extract_main_inner(html: str) -> str:
    start = html.find("data-framer-generated-page")
    if start < 0:
        raise ValueError("Framer generated page marker not found")
    start = html.find(">", start) + 1
    end = html.find('<div id="overlay"></div></div>', start)
    if end >= 0:
        end += len('<div id="overlay"></div>')
    else:
        end = html.find('<link rel="modulepreload"', start)
        if end < 0:
            end = html.find("<script", start)
    if end < 0:
        raise ValueError("End of Framer page content not found")
    inner = html[start:end]
    inner = re.sub(r"<script[\s\S]*?</script>", "", inner)
    inner = re.sub(r"<!--[\s\S]*?-->", "", inner)
    return inner


def framer_url_to_filename(url: str) -> str | None:
    clean = url.split("?")[0]
    if "/images/" in clean or "/assets/" in clean:
        name = clean.rsplit("/", 1)[-1]
        if "." in name and len(name) < 120:
            return name
    return None


def localize_assets(html: str, asset_prefix: str) -> str:
    def repl(match: re.Match[str]) -> str:
        url = match.group(0)
        filename = framer_url_to_filename(url)
        if not filename:
            return url
        dest = ASSETS_DIR / filename
        if not dest.exists():
            try:
                urllib.request.urlretrieve(url.split("?")[0], dest)
            except Exception as err:
                print(f"Warn: failed to fetch {url}: {err}")
                return url
        return f"{asset_prefix}{filename}"

    html = re.sub(r"https://framerusercontent\.com/[^\"'\s)>,]+", repl, html)
    # Remove redundant srcset when all entries point to the same local file
    html = re.sub(
        r'\ssrcset="[^"]*assets/[^"]*"(?=\s+src="[^"]*assets/)', "", html
    )
    return html


def fix_internal_links(html: str, depth: int) -> str:
    root = "./" if depth == 0 else "../" * depth

    def rewrite_href(match: re.Match[str]) -> str:
        href = match.group(1)
        if href.startswith(("http://", "https://", "mailto:", "tel:", "#")):
            return f'href="{href}"'

        if depth == 2:
            # Framer article lives at /blog/<slug>, so ../ is site root and ./<other> is /blog/<other>
            if href in ("../", "./"):
                return f'href="{root}"'
            if href in ("../about-us", "../about-us/"):
                return f'href="{root}about-us/"'
            if href in ("../blog", "../blog/"):
                return f'href="{root}blog/"'
            if href in ("../donate", "../donate/"):
                return f'href="{root}donate/"'
            if href.startswith("./"):
                slug = href[2:].strip("/")
                if slug:
                    return f'href="../{slug}/"'
            if href.startswith("../blog/"):
                slug = href[len("../blog/") :].strip("/")
                return f'href="../{slug}/"' if slug else f'href="{root}blog/"'
            return f'href="{href}"'

        # depth 0 (home) or depth 1 (/about-us/, /blog/, /donate/)
        # In Framer all these live at root level without trailing slash, so ./ is site root
        if href == "./":
            return f'href="{root}"'
        if href in ("./about-us", "./about-us/"):
            return f'href="{root}about-us/"'
        if href in ("./blog", "./blog/"):
            return f'href="{root}blog/"'
        if href in ("./donate", "./donate/"):
            return f'href="{root}donate/"'
        if href.startswith("./blog/"):
            slug = href[len("./blog/") :].strip("/")
            return f'href="{root}blog/{slug}/"' if slug else f'href="{root}blog/"'
        return f'href="{href}"'

    return re.sub(r'href="([^"]+)"', rewrite_href, html)


def activate_marquee(html: str) -> str:
    def repl(match: re.Match[str]) -> str:
        section_open = match.group(1)
        ul_open = match.group(2)
        ul_body = match.group(3)

        section_open = section_open.replace("opacity:0", "opacity:1")
        if "data-marquee" not in ul_open:
            ul_open = ul_open.replace("<ul ", '<ul data-marquee="" ', 1)
        # Repeat items 4x for seamless infinite CSS marquee (matches Framer Ticker)
        repeated = ul_body * 4
        return f"{section_open}{ul_open}{repeated}</ul></section>"

    return re.sub(
        r"(<section[^>]*list-style-type:none[^>]*>)(<ul[^>]*>)([\s\S]*?)</ul></section>",
        repl,
        html,
    )


def activate_animations(html: str) -> str:
    # Make split-text appear headlines visible and eligible for smooth reveal
    html = re.sub(
        r'(<div style="[^"]*padding:0);opacity:0(")',
        r'\1;opacity:1\2 data-reveal=""',
        html,
    )
    # Make scroll-reveal containers (e.g. Blog grid, marquee wrapper) visible with data-reveal
    html = re.sub(
        r'(style="[^"]*)will-change:transform;opacity:0(?:;transform:[^";]+)?([^"]*")',
        r'\1opacity:1\2 data-reveal=""',
        html,
    )
    # Tag achievement counters (100, 10, 8, 7) for count-up animation
    html = re.sub(
        r'(<p class="framer-text"[^>]*--framer-font-size:48px[^>]*>)(100|10|8|7)(</p>)',
        r'\1<span data-counter="\2">\2</span>\3',
        html,
    )
    return html


def activate_accordion(html: str) -> str:
    def repl(match: re.Match[str]) -> str:
        question_div = match.group(1)
        title = match.group(2).strip()
        closing = match.group(3)

        if "data-project-toggle" not in question_div:
            question_div = question_div.replace(
                'data-framer-name="Question"',
                'data-framer-name="Question" data-project-toggle="" role="button" aria-expanded="false"',
                1,
            )
        answer_text = PROJECT_ANSWERS.get(title, "")
        if not answer_text:
            return match.group(0)
        paragraphs = "".join(
            f'<p class="framer-text project-answer-p">{line}</p>'
            for line in answer_text.split("\n")
        )
        answer_block = f'<div class="project-answer" hidden>{paragraphs}</div>'
        return f"{question_div}{title}{closing}{answer_block}"

    return re.sub(
        r'(<div class="framer-1r9tztk" data-framer-name="Question"[\s\S]*?<p class="framer-text"[^>]*>)([^<]+)(</p></div></div>)',
        repl,
        html,
    )


def activate_mobile_menu_trigger(html: str) -> str:
    return re.sub(
        r'<div class="framer-ccnkkk" data-framer-name="Icon"([^>]*)>',
        (
            '<div class="framer-ccnkkk" data-framer-name="Icon" '
            'data-menu-toggle="" role="button" aria-expanded="false" '
            'aria-controls="mobile-menu" aria-label="Меню"\1>'
        ),
        html,
    )


def activate_youtube_facades(html: str) -> str:
    def repl(match: re.Match[str]) -> str:
        full = match.group(0)
        yt_id = match.group(1)
        if "data-youtube-id" in full:
            return full
        return full.replace("<article ", f'<article data-youtube-id="{yt_id}" ', 1)

    return re.sub(
        r"<article [^>]*>[\s\S]*?i\.ytimg\.com/vi(?:_webp)?/([A-Za-z0-9_-]{11})/[\s\S]*?</article>",
        repl,
        html,
    )


def build_mobile_menu(prefix: str) -> str:
    return (
        f'<nav id="mobile-menu" class="mobile-menu" aria-label="Меню" hidden>'
        f'<a href="{prefix}about-us/">Про нас</a>'
        f'<a href="{prefix}blog/">Новини</a>'
        f'<a class="mobile-menu-cta" href="{prefix}donate/">Підтримати</a>'
        f'<a class="mobile-menu-social" href="https://www.instagram.com/vpivnich/" '
        f'target="_blank" rel="noopener noreferrer" aria-label="Instagram">{INSTAGRAM_SVG}</a>'
        f"</nav>"
    )


def build_page(
    *,
    framer_html: str,
    layout_css_name: str,
    asset_depth: int,
    title: str,
    description: str,
    output: Path,
    enable_accordion: bool = False,
) -> None:
    prefix = "./" if asset_depth == 0 else "../" * asset_depth
    assets_link = "./assets" if asset_depth == 0 else f'{"../" * asset_depth}assets'
    asset_prefix = f"{assets_link}/"

    page_css = extract_page_css(framer_html)
    (ASSETS_DIR / layout_css_name).write_text(page_css)

    breakpoint_css = extract_breakpoint_css(framer_html)
    body_class = extract_body_class(framer_html)
    svg_templates = extract_svg_templates(framer_html)
    resolved_title = extract_title(framer_html, title)

    inner = extract_main_inner(framer_html)
    inner = localize_assets(inner, asset_prefix)
    inner = fix_internal_links(inner, asset_depth)
    inner = activate_marquee(inner)
    inner = activate_animations(inner)
    if enable_accordion:
        inner = activate_accordion(inner)
    inner = activate_mobile_menu_trigger(inner)
    inner = activate_youtube_facades(inner)

    body_tag = f'<body class="{body_class}">' if body_class else "<body>"
    bp_tag = (
        f"<style data-framer-breakpoint-css>{breakpoint_css}</style>\n"
        if breakpoint_css
        else ""
    )
    menu = build_mobile_menu(prefix)

    doc = f"""<!doctype html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{description}">
<meta name="theme-color" content="#071210">
<title>{resolved_title}</title>
<link rel="icon" href="{assets_link}/OHqDA6cbLZ7MQCKANBD6WQYk5qA.svg" type="image/svg+xml">
<link rel="stylesheet" href="{assets_link}/fonts.css">
{bp_tag}<link rel="stylesheet" href="{assets_link}/{layout_css_name}">
<link rel="stylesheet" href="{assets_link}/migration.css">
<script src="{assets_link}/site-interactions.js" defer></script>
</head>
{body_tag}
<div id="main">{inner}</div>
{menu}
{svg_templates}
</body>
</html>
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(doc)
    print(f"Wrote {output.relative_to(SITE_ROOT)} ({len(doc)} bytes)")


def fetch_cached(url_path: str, cache_name: str, refresh: bool = False) -> str:
    dest = Path("/tmp") / cache_name
    if refresh or not dest.exists():
        urllib.request.urlretrieve(f"{FRAMER_ORIGIN}{url_path}", dest)
    return dest.read_text()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=["home", "donate", "about", "blog", "all"],
    )
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()

    def run_home() -> None:
        html = fetch_cached("/", "framer-home.html", args.refresh)
        build_page(
            framer_html=html,
            layout_css_name="home-layout.css",
            asset_depth=0,
            title="Волонтери Північ",
            description="Допомога ОК Північ",
            output=SITE_ROOT / "index.html",
            enable_accordion=True,
        )

    def run_donate() -> None:
        html = fetch_cached("/donate", "framer-donate.html", args.refresh)
        build_page(
            framer_html=html,
            layout_css_name="donate-layout.css",
            asset_depth=1,
            title="Підтримати — Волонтери Північ",
            description="Реквізити благодійного фонду «Волонтери Північ»",
            output=SITE_ROOT / "donate" / "index.html",
        )

    def run_about() -> None:
        html = fetch_cached("/about-us", "framer-about.html", args.refresh)
        build_page(
            framer_html=html,
            layout_css_name="about-layout.css",
            asset_depth=1,
            title="Про нас — Волонтери Північ",
            description="Допомога ОК Північ",
            output=SITE_ROOT / "about-us" / "index.html",
        )

    def run_blog() -> None:
        html = fetch_cached("/blog", "framer-blog.html", args.refresh)
        build_page(
            framer_html=html,
            layout_css_name="news-layout.css",
            asset_depth=1,
            title="Новини — Волонтери Північ",
            description="Новини та звіти фонду «Волонтери Північ»",
            output=SITE_ROOT / "blog" / "index.html",
        )

    def run_articles() -> None:
        for path in sorted((SITE_ROOT / "blog").iterdir()):
            if not path.is_dir():
                continue
            slug = path.name
            html = fetch_cached(
                f"/blog/{quote(slug)}", f"framer-blog-{slug}.html", args.refresh
            )
            build_page(
                framer_html=html,
                layout_css_name="article-layout.css",
                asset_depth=2,
                title="Новина — Волонтери Північ",
                description="Допомога ОК Північ",
                output=path / "index.html",
            )

    if args.command == "home":
        run_home()
    elif args.command == "donate":
        run_donate()
    elif args.command == "about":
        run_about()
    elif args.command == "blog":
        run_blog()
        run_articles()
    elif args.command == "all":
        run_home()
        run_donate()
        run_about()
        run_blog()
        run_articles()


if __name__ == "__main__":
    main()
