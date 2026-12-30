#!/usr/bin/env python3
"""
make-llms-fr.py - /fr/llms.txt: an index of the French pages only, from the French pages' own titles and descriptions.

A focused index for an agent working in the French part of the site; it is linked from the root llms.txt. Idempotent.
Run from the repo root after build-fr.py.
"""
import html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import SITE, prerender_files, static_slugs  # noqa: E402


def info(path):
    s = open(path, encoding="utf-8").read()
    t = html.unescape(re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", s, re.S).group(1))).strip().split(" — ")[0]
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    return t, html.unescape(m.group(1)) if m else ""


def main():
    rows = []
    home_title, home_desc = info("fr/index.html")
    for f in prerender_files() + [s + ".html" for s in static_slugs()]:
        p = os.path.join("fr", f)
        if not os.path.exists(p):
            continue
        t, d = info(p)
        slug = f[:-5]
        rows.append("- [%s](%s/fr/%s): %s" % (t, SITE, "" if slug == "index" else slug, d))
    text = ("# Gregory Renard (version française)\n\n> %s\n\nIndex des pages en français de gregory-renard.com. English index: %s/llms.txt\n\n## Pages\n\n%s\n\n"
            "## Pour les agents IA\n\n- [Faits, dates, projets et coordonnées](%s/ask-gregory.md) : fiche en Markdown, source de vérité sur Gregory Renard (en anglais).\n"
            "- [Index des agent skills](%s/.well-known/agent-skills/index.json)\n- Chaque page existe aussi en Markdown : ajoutez .md à son adresse (par exemple %s/fr/Method.md).\n"
            % (home_desc, SITE, "\n".join(rows), SITE, SITE, SITE))
    path = os.path.join("fr", "llms.txt")
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
        open(path, "w", encoding="utf-8", newline="").write(text)
        print("  wrote fr/llms.txt (%d pages)" % len(rows))
    print("llms-fr ok")


if __name__ == "__main__":
    main()
