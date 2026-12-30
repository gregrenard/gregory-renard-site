#!/usr/bin/env python3
"""
make-schema-feed.py - a schema.org feed of the site and the robots.txt `schemamap:` line that points to it (NLWeb "Schema Feeds").

Writes /schema-feed.jsonl (one schema.org object per line: the Person from the home page's JSON-LD, one WebPage per page and language, taken
from each page's own title, description and address), /schemamap.xml (a sitemap-format list whose entry gives the feed's address and
<sf:contentType>structuredData/schema.org</sf:contentType>) and adds `schemamap: <url>` to robots.txt. The format follows the scanner's recommendation
text for this check; the Schema Feeds specification itself was not read, so treat it as best effort. Idempotent. Run from the repo root.
"""
import html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import SITE, prerender_files, static_slugs  # noqa: E402


def head(s, tag):
    m = re.search(tag, s)
    return html.unescape(m.group(1)).strip() if m else ""


def main():
    home = open("index.html", encoding="utf-8").read()
    person = None
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', home, re.S):
        try:
            d = json.loads(b)
        except ValueError:
            continue
        nodes = d.get("@graph", [d]) if isinstance(d, dict) else d
        person = next((x for x in nodes if isinstance(x, dict) and x.get("@type") == "Person"), None)
        if person:
            break
    lines = []
    if person:
        person = dict(person); person.setdefault("@context", "https://schema.org"); lines.append(person)
    for f in prerender_files() + [s + ".html" for s in static_slugs()]:
        for prefix, lang in (("", "en"), ("fr/", "fr")):
            p = prefix + f
            if not os.path.exists(p):
                continue
            s = open(p, encoding="utf-8").read()
            slug = f[:-5]
            lines.append({"@context": "https://schema.org", "@type": "WebPage", "name": re.sub(r"\s+", " ", head(s, r"<title>(.*?)</title>")), "url": SITE + "/" + prefix + ("" if slug == "index" else slug),
                          "description": head(s, r'<meta name="description" content="([^"]*)"'), "inLanguage": lang, "isPartOf": {"@type": "WebSite", "name": "Gregory Renard", "url": SITE + "/"}})
    feed = "\n".join(json.dumps(x, ensure_ascii=False, sort_keys=True) for x in lines) + "\n"
    smap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:sf="http://schema.org/schemas/schemafeed/0.1">\n'
            '  <url>\n    <loc>%s/schema-feed.jsonl</loc>\n    <sf:contentType>structuredData/schema.org</sf:contentType>\n  </url>\n</urlset>\n' % SITE)
    for path, text in (("schema-feed.jsonl", feed), ("schemamap.xml", smap)):
        if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
            open(path, "w", encoding="utf-8", newline="").write(text)
            print("  wrote", path)
    robots = open("robots.txt", encoding="utf-8").read()
    if "schemamap:" not in robots.lower():
        open("robots.txt", "w", encoding="utf-8", newline="").write(robots.rstrip("\n") + "\n\nschemamap: %s/schemamap.xml\n" % SITE)
        print("  robots.txt: schemamap line added")
    print("schema feed: %d objects" % len(lines))


if __name__ == "__main__":
    main()
