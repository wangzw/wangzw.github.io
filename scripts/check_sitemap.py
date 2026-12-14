#!/usr/bin/env python3
"""Check that the root sitemap of a build lists the pages of every language sitemap.

Exits 1 when /sitemap.xml is not a <urlset>, when the directory holds no language
sitemap, or when an entry (URL, lastmod, hreflang alternates) is in one and not in
the other. Standard library only, Python 3.8 or later.
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
XHTML_NS = "{http://www.w3.org/1999/xhtml}"
NAME = "sitemap.xml"


def parse(path: Path) -> dict[str, tuple]:
    """Return {loc: (lastmod, sorted (hreflang, href) pairs)} for the <urlset> sitemap at `path`.

    Raises ValueError when the file is another kind of sitemap, OSError or
    ET.ParseError when it cannot be read.
    """
    root = ET.parse(path).getroot()
    if root.tag != f"{SITEMAP_NS}urlset":
        raise ValueError(f"expected a <urlset>, found <{root.tag.rpartition('}')[2]}>")
    entries = {}
    for url in root.findall(f"{SITEMAP_NS}url"):
        loc = (url.findtext(f"{SITEMAP_NS}loc") or "").strip()
        lastmod = (url.findtext(f"{SITEMAP_NS}lastmod") or "").strip()
        alternates = sorted((link.get("hreflang", ""), link.get("href", "")) for link in url.findall(f"{XHTML_NS}link"))
        entries[loc] = (lastmod, tuple(alternates))
    return entries


def check(public: Path) -> tuple[int, list[str]]:
    """Return the number of pages in the language sitemaps under `public` and the problems of the root sitemap."""
    languages = sorted(public.glob(f"*/{NAME}"))
    if not languages:
        return 0, [f"no language sitemap found in {public}; is it the Hugo output directory?"]
    try:
        root = parse(public / NAME)
        expected: dict[str, tuple] = {}
        source: dict[str, str] = {}
        for path in languages:
            name = f"/{path.parent.name}/{NAME}"
            for loc, entry in parse(path).items():
                expected[loc] = entry
                source[loc] = name
    except (OSError, ValueError, ET.ParseError) as error:
        return 0, [f"could not read the sitemaps: {error}"]
    problems = []
    for loc, entry in expected.items():
        if loc not in root:
            problems.append(f"{loc} is in {source[loc]} and missing from /{NAME}")
        elif root[loc] != entry:
            problems.append(f"{loc} has another lastmod or other alternates in /{NAME} than in {source[loc]}")
    problems.extend(f"{loc} is in /{NAME} and in no language sitemap" for loc in root if loc not in expected)
    return len(expected), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument("public", nargs="?", default="public", help="the Hugo output directory (default: public)")
    args = parser.parse_args(argv)

    pages, problems = check(Path(args.public))
    for problem in problems:
        print(f"::error title=Sitemap::{problem}")
    if problems:
        return 1
    print(f"Sitemap: /{NAME} lists all {pages} pages of the language sitemaps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
