#!/usr/bin/env python3
"""
make-lowercase-aliases.py - /method answers, not just /Method.

The site's page URLs carry capitals (/Method, /Keynote-Speaker) and GitHub Pages is case-sensitive, so an address typed or normalised to
lower case (agents often do) is a 404. For each page whose slug has a capital this writes a small alias page at the lower-case address, as a
FOLDER (method/index.html, fr/method/index.html), never as method.html: a macOS checkout is case-insensitive and method.html would collide
with Method.html. The alias answers 200 with a link and the description (agents that do not follow redirects still get it), a canonical to
the real page, a Markdown alternate, noindex, and a redirect for browsers. Idempotent. Run from the repo root, after the pages exist.
"""
import html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import SITE, content_slugs, static_slugs  # noqa: E402


def stub(prefix, slug, lang):
    real = "/" + prefix + slug
    s = open(prefix + slug + ".html", encoding="utf-8").read()
    title = html.unescape(re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", s, re.S).group(1))).strip()
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    desc = html.unescape(m.group(1)) if m else ""
    said = "This page is at" if lang == "en" else "Cette page se trouve à"
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<title>%(t)s</title>
<meta name="robots" content="noindex,follow">
<link rel="canonical" href="%(site)s%(real)s">
<link rel="alternate" type="text/markdown" href="%(real)s.md">
<meta http-equiv="refresh" content="0; url=%(real)s">
<script>location.replace('%(real)s');</script>
</head>
<body>
<p>%(said)s <a href="%(real)s">%(site)s%(real)s</a>.</p>
<p>%(d)s</p>
</body>
</html>
""" % {"lang": lang, "t": html.escape(title), "site": SITE, "real": real, "said": said, "d": html.escape(desc)}


def main():
    n = 0
    for slug in content_slugs() + static_slugs():
        if slug == slug.lower():
            continue
        for prefix, lang in (("", "en"), ("fr/", "fr")):
            if not os.path.exists(prefix + slug + ".html"):
                continue
            d = prefix + slug.lower()
            path = os.path.join(d, "index.html")
            new = stub(prefix, slug, lang)
            if not os.path.exists(path) or open(path, encoding="utf-8").read() != new:
                os.makedirs(d, exist_ok=True)
                open(path, "w", encoding="utf-8", newline="").write(new)
                n += 1
    print("lowercase aliases: %d written or updated" % n)


if __name__ == "__main__":
    main()
