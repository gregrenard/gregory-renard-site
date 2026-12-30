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


EXTRA = {"about": "Why"}   # conventional addresses for a page that has another name here


def md_to_html(md):
    """The Markdown twin as plain HTML (headings, lists, paragraphs, links, bold): enough for a crawler that does not follow the redirect."""
    body = re.sub(r"^---\n.*?\n---\n", "", md, flags=re.S)
    out, items = [], []
    inline = lambda t: re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', html.escape(t, quote=False)))
    def close():
        if items:
            out.append("<ul>" + "".join("<li>%s</li>" % inline(i) for i in items) + "</ul>"); items.clear()
    for block in re.split(r"\n\s*\n", body):
        for line in block.split("\n"):
            m = re.match(r"(#{1,6}) (.+)", line)
            if m:
                close(); out.append("<h%d>%s</h%d>" % (len(m.group(1)), inline(m.group(2)), len(m.group(1))))
            elif re.match(r"\s*(- |\d+\. )", line):
                items.append(re.sub(r"^\s*(- |\d+\. )", "", line))
            elif line.strip():
                close(); out.append("<p>%s</p>" % inline(line.strip()))
        close()
    return "\n".join(out)


def stub(prefix, slug, lang, alias=None):
    real = "/" + prefix + slug
    s = open(prefix + slug + ".html", encoding="utf-8").read()
    title = html.unescape(re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", s, re.S).group(1))).strip()
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    desc = html.unescape(m.group(1)) if m else ""
    said = "This page is at" if lang == "en" else "Cette page se trouve à"
    twin = prefix + slug + ".md"
    text = md_to_html(open(twin, encoding="utf-8").read()) if os.path.exists(twin) else "<p>%s</p>" % html.escape(desc)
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
<main>
%(text)s
</main>
</body>
</html>
""" % {"lang": lang, "t": html.escape(title), "site": SITE, "real": real, "said": said, "text": text}


def main():
    n = 0
    pairs = [(slug, slug.lower()) for slug in content_slugs() + static_slugs() if slug != slug.lower()] + sorted((t, a) for a, t in EXTRA.items())
    for slug, alias in pairs:
        for prefix, lang in (("", "en"), ("fr/", "fr")):
            if not os.path.exists(prefix + slug + ".html"):
                continue
            d = prefix + alias
            path = os.path.join(d, "index.html")
            new = stub(prefix, slug, lang)
            if not os.path.exists(path) or open(path, encoding="utf-8").read() != new:
                os.makedirs(d, exist_ok=True)
                open(path, "w", encoding="utf-8", newline="").write(new)
                n += 1
    print("lowercase aliases: %d written or updated" % n)


if __name__ == "__main__":
    main()
