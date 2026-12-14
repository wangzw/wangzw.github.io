"""Tests for check_sitemap.py. Run: python3 -m unittest discover -s scripts -v"""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import check_sitemap

EN = "https://example.org/en/"
ZH = "https://example.org/zh/"
ALTERNATES = (("en-US", EN), ("zh-CN", ZH))
EN_PAGES = {EN: ("2026-01-02T00:00:00+08:00", ALTERNATES), EN + "about/": ("2026-01-01T00:00:00+08:00", ())}
ZH_PAGES = {ZH: ("2026-01-02T00:00:00+08:00", ALTERNATES)}
INDEX = (
    '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    f"<sitemap><loc>{EN}sitemap.xml</loc></sitemap></sitemapindex>"
)


def urlset(pages):
    """pages maps a URL to its lastmod and its (hreflang, href) alternates."""
    urls = []
    for loc, (lastmod, alternates) in pages.items():
        links = "".join(f'<xhtml:link rel="alternate" hreflang="{lang}" href="{href}"/>' for lang, href in alternates)
        urls.append(f"<url><loc>{loc}</loc><lastmod>{lastmod}</lastmod>{links}</url>")
    return (
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
        + "".join(urls)
        + "</urlset>"
    )


def run(files):
    """Write `files` (path under the output directory -> text), run the script; return (exit code, stdout)."""
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as root:
        for name, text in files.items():
            path = Path(root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        with contextlib.redirect_stdout(out):
            code = check_sitemap.main([root])
    return code, out.getvalue()


def site(root_pages):
    """The files of a two-language build whose root sitemap lists `root_pages`."""
    return {"sitemap.xml": urlset(root_pages), "en/sitemap.xml": urlset(EN_PAGES), "zh/sitemap.xml": urlset(ZH_PAGES)}


class CheckSitemapTest(unittest.TestCase):
    def test_root_listing_every_language_passes(self):
        """A root sitemap with the entries of both language sitemaps passes."""
        code, out = run(site({**EN_PAGES, **ZH_PAGES}))
        self.assertEqual(code, 0)
        self.assertIn("all 3 pages", out)

    def test_sitemap_index_at_the_root_fails(self):
        """A root sitemap that only points to the language sitemaps fails."""
        code, out = run({**site({}), "sitemap.xml": INDEX})
        self.assertEqual(code, 1)
        self.assertIn("::error title=Sitemap::could not read the sitemaps: expected a <urlset>, found <sitemapindex>", out)

    def test_page_missing_from_the_root_fails(self):
        """A page of a language sitemap that the root sitemap lacks fails the check and is named."""
        code, out = run(site(EN_PAGES))
        self.assertEqual(code, 1)
        self.assertIn(f"::error title=Sitemap::{ZH} is in /zh/sitemap.xml and missing from /sitemap.xml", out)
        self.assertNotIn(EN + "about/", out)

    def test_different_lastmod_fails(self):
        """An entry whose lastmod differs from the language sitemap's fails."""
        code, out = run(site({**EN_PAGES, ZH: ("2026-02-02T00:00:00+08:00", ALTERNATES)}))
        self.assertEqual(code, 1)
        self.assertIn(f"{ZH} has another lastmod or other alternates in /sitemap.xml than in /zh/sitemap.xml", out)

    def test_different_alternates_fail(self):
        """An entry without the hreflang alternates of the language sitemap fails."""
        code, out = run(site({**EN_PAGES, ZH: (ZH_PAGES[ZH][0], ())}))
        self.assertEqual(code, 1)
        self.assertIn(f"{ZH} has another lastmod or other alternates", out)

    def test_page_only_in_the_root_fails(self):
        """A page the root sitemap lists and no language sitemap does fails."""
        code, out = run(site({**EN_PAGES, **ZH_PAGES, ZH + "old/": ("2026-01-01T00:00:00+08:00", ())}))
        self.assertEqual(code, 1)
        self.assertIn(f"{ZH}old/ is in /sitemap.xml and in no language sitemap", out)

    def test_directory_without_language_sitemaps_fails(self):
        """A directory with no language sitemap fails: a wrong path must not pass."""
        code, out = run({"sitemap.xml": urlset(EN_PAGES)})
        self.assertEqual(code, 1)
        self.assertIn("no language sitemap found", out)


if __name__ == "__main__":
    unittest.main()
