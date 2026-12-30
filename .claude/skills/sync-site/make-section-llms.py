#!/usr/bin/env python3
"""
make-section-llms.py - a focused llms.txt per main section (/method/llms.txt, /why/llms.txt, ...), linked from the root llms.txt.

An agent working on one subject can fetch a small index (the page, its Markdown twin, its French twin, the facts file) instead of the whole
site. They live in the lower-case alias folders written by make-lowercase-aliases.py (run that first). Idempotent. Run from the repo root.
"""
import html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import SITE, content_slugs  # noqa: E402


def info(path):
    s = open(path, encoding="utf-8").read()
    t = html.unescape(re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", s, re.S).group(1))).strip().split(" — ")[0]
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    return t, html.unescape(m.group(1)) if m else ""


def main():
    n, sections = 0, []
    for slug in content_slugs():
        d = slug.lower()
        if not os.path.isdir(d) or not os.path.exists(slug + ".html"):
            continue
        title, desc = info(slug + ".html")
        ftitle, fdesc = info("fr/%s.html" % slug) if os.path.exists("fr/%s.html" % slug) else (title, desc)
        text = ("# %s - Gregory Renard\n\n> %s\n\nA focused index for this section. Index of the whole site: %s/llms.txt\n\n## This section\n\n"
                "- [%s](%s/%s): %s\n- [%s as Markdown](%s/%s.md): the same page as plain text.\n- [%s, in French](%s/fr/%s): %s\n\n"
                "## Facts about Gregory Renard\n\n- [Facts, dates, projects and contact routes](%s/ask-gregory.md)\n- [Contact](%s/Contact)\n"
                % (title, desc, SITE, title, SITE, slug, desc, title, SITE, slug, ftitle, SITE, slug, fdesc, SITE, SITE))
        path = os.path.join(d, "llms.txt")
        if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
            open(path, "w", encoding="utf-8", newline="").write(text)
            n += 1
        sections.append((title, d))
    print("section llms.txt: %d written or updated (%d sections)" % (n, len(sections)))
    # root llms.txt: link every section index, once
    root = open("llms.txt", encoding="utf-8").read()
    block = "## Section indexes\n\n" + "\n".join("- [%s](%s/%s/llms.txt)" % (t, SITE, d) for t, d in sections) + "\n"
    if "## Section indexes" in root:
        root2 = re.sub(r"## Section indexes\n\n(?:- .*\n)+", block, root, count=1)
    else:
        root2 = root.replace("## For AI agents", block + "\n## For AI agents", 1)
    if root2 != root:
        open("llms.txt", "w", encoding="utf-8", newline="").write(root2)
        print("  root llms.txt: section indexes linked")


if __name__ == "__main__":
    main()
