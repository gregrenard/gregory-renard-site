#!/usr/bin/env python3
"""Deploy-only transform: real French URLs (/fr/...) next to the English ones.

Until this existed the French version was a JavaScript toggle on the same URL
(localStorage "grx_lang"), so search engines could only ever index English. Now:

  English  /            /Method          /Keynote-Speaker ...   (unchanged URLs)
  French   /fr/         /fr/Method       /fr/Keynote-Speaker ...

What it does, idempotently, on the final English pages (run it AFTER the English
pages are final and BEFORE prerender.py, which renders both languages):

English pages (edited in place)
  * the FR/EN <button> becomes a real <a href> to the counterpart URL (crawlers
    follow it; a JS-only toggle is invisible to them);
  * a tiny <head> script pins localStorage grx_lang to the page's own language, so
    the runtime (which still reads that key on mount) renders the language of the URL,
    never a stale choice from a previous visit;
  * <link rel="alternate" hreflang="en|fr|x-default"> and og:locale:alternate.

French pages (fr/*.html, generated from the English files)
  * <html lang="fr">, runtime initial language fr, French <title>, description, og:*,
    twitter:*, canonical, og:url, og:locale;
  * root-relative asset / script / home links (the page now lives one level down);
    page links such as href="Method" stay relative and resolve to /fr/Method;
  * the same hreflang trio, self-referencing.

Also rewrites sitemap.xml with both languages (xhtml:link alternates).

Usage:  python3 .claude/skills/sync-site/build-fr.py      (from the repo root)
"""
import os, time, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import prerender_files, static_slugs  # noqa: E402

SITE = "https://gregory-renard.com"
REPO = os.getcwd()

# slug -> (title, description) in French. Written by hand: these are what Google shows.
FR = {
    "index": ("Gregory Renard — Pionnier de l'IA & architecte IA appliquée",
              "Gregory Renard — pionnier de l'IA appliquée, de l'IA conversationnelle et du NLP depuis plus de 30 ans. Créateur de Cognitive Orchestration™, lauréat du NASA FDL Applied AI Award of Merit."),
    "Method": ("Méthode de transformation IA — Gregory Renard",
               "De l'ambition IA à la réalité opérationnelle — une méthode éprouvée en trois phases qui mène les entreprises de l'idée à la production, à grande échelle."),
    "Essays": ("Essais — Le travail à l'ère de l'IA · Gregory Renard",
               "Deux essais sur le travail à l'ère de l'IA — Le capital technologique. 30 ans d'IA appliquée distillés : expériences, leçons apprises et vision de l'avenir de l'IA et du travail. Disponibles en anglais et en français."),
    "Why": ("Qui est Gregory Renard ? — Pionnier de l'IA & architecte IA appliquée",
            "L'histoire de Gregory Renard — pionnier de l'IA appliquée, de l'IA conversationnelle et du NLP depuis plus de 30 ans, de xBrain et Angie au NASA FDL et à Cognitive Orchestration™."),
    "Keynote-Speaker": ("Conférencier IA (keynotes) — Gregory Renard",
                        "Keynotes sur l'IA pour dirigeants et décideurs. Pas de hype, pas de théorie pour la théorie — des signaux clairs et l'expérience du terrain pour des décisions critiques."),
    "AI-for-Good-2026": ("AI for Good 2026 — Vers une IA bénéfique pour les enfants · Gregory Renard",
                         "Retour sur l'intervention de Gregory Renard sur la Solution Stage, avec la Dre Mathilde Cerioli, au sommet AI for Good de l'ONU / UIT à Genève — un label de sécurité pour les outils d'IA utilisés par les enfants."),
    "WEF-Digital-Safety-2026": ("WEF Global Coalition for Digital Safety 2026 — Protéger les enfants à l'ère de l'intelligence · Gregory Renard",
                                "Retour sur la participation de Gregory Renard, expert invité, au workshop de la Global Coalition for Digital Safety du World Economic Forum à San Francisco — pour façonner les bonnes pratiques d'une IA sûre pour les enfants."),
    "AI-for-Humanity-2018": ("AI for Humanity 2018 — Dîner à l'Élysée & stratégie IA de la France · Gregory Renard",
                             "Retour sur la soirée de Gregory Renard à l'Élysée avec le président Emmanuel Macron pour le sommet AI for Humanity — l'un des trois co-initiateurs d'AI4Humanity, la stratégie nationale d'IA de la France."),
    "Ethics": ("Éthique & responsabilité de l'IA — Gregory Renard",
               "L'IA doit rester centrée sur l'humain. Depuis 2016, Gregory Renard défend publiquement une approche éthique et responsable de l'intelligence artificielle."),
    "Publications": ("Publications, brevets & recherche — Gregory Renard",
                     "Trois décennies à la frontière de l'IA appliquée — sciences spatiales, automatisation d'entreprise et IA responsable, avec plus de 15 brevets et des travaux évalués par les pairs."),
    "Press": ("Presse & distinctions — Gregory Renard",
              "Reconnu pour son rôle dans l'IA appliquée — du prix d'excellence IA appliquée de la NASA aux distinctions nationales et aux plus grandes scènes du monde."),
    "Contact": ("Contact — Gregory Renard",
                "Construisons. De la stratégie à la production — si votre organisation est prête à passer de l'expérimentation à de vrais résultats, contactons-nous."),
}


def esc(t):
    return t.replace("&", "&amp;").replace('"', "&quot;")


def slug_of(fname):
    return "index" if fname == "index.html" else fname[:-5]


def url(lang, slug):
    if lang == "en":
        return SITE + ("/" if slug == "index" else "/" + slug)
    return SITE + ("/fr/" if slug == "index" else "/fr/" + slug)


def path(lang, slug):
    return url(lang, slug)[len(SITE):]


def strip_alternates(s):
    s = re.sub(r'\n?<link rel="alternate" hreflang="[^"]*" href="[^"]*">', "", s)
    s = re.sub(r'\n?<meta property="og:locale:alternate" content="[^"]*">', "", s)
    s = re.sub(r'\n?<script data-grx-lang>.*?</script>', "", s, flags=re.S)
    return s


def add_alternates(s, slug, lang):
    en, fr = url("en", slug), url("fr", slug)
    block = ('\n<link rel="alternate" hreflang="en" href="%s">'
             '\n<link rel="alternate" hreflang="fr" href="%s">'
             '\n<link rel="alternate" hreflang="x-default" href="%s">'
             '\n<meta property="og:locale:alternate" content="%s">') % (
                 en, fr, en, "fr_FR" if lang == "en" else "en_US")
    return re.sub(r'(<link rel="canonical" href="[^"]*">)', lambda m: m.group(1) + block, s)


def pin_language(s, lang, support):
    """One tiny script before support.js: the runtime reads grx_lang on mount, so pin it
    to the language of this URL (never a stale choice from an earlier visit)."""
    tag = "<script data-grx-lang>try{localStorage.setItem('grx_lang','%s')}catch(e){}</script>\n" % lang
    return s.replace('<script src="%s"></script>' % support, tag + '<script src="%s"></script>' % support, 1)


TOGGLE_BTN = re.compile(
    r'<button onClick="\{\{ toggleLang \}\}" style="([^"]*)">\{\{ langLabel \}\}</button>')
TOGGLE_JS = re.compile(r"toggleLang: \(\) => this\.setLang\(lang === 'en' \? 'fr' : 'en'\)")


def prepare_en(s, slug):
    s = strip_alternates(s)
    s = TOGGLE_BTN.sub(
        lambda m: '<a class="grx-lang" href="{{ langHref }}" hreflang="{{ otherLang }}" style="%s;text-decoration:none;display:inline-block">{{ langLabel }}</a>' % m.group(1), s)
    s = TOGGLE_JS.sub("langHref: '%s', otherLang: 'fr'" % path("fr", slug), s)
    s = add_alternates(s, slug, "en")
    s = pin_language(s, "en", "./support.js")
    return s


def head_fr(s, slug):
    title, desc = FR[slug]
    t, d = esc(title), esc(desc)
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % t, s, flags=re.S)
    s = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + d + m.group(2), s)
    for prop, val in (("og:title", t), ("og:description", d)):
        s = re.sub(r'(<meta property="%s" content=")[^"]*(")' % prop, lambda m: m.group(1) + val + m.group(2), s)
    for name, val in (("twitter:title", t), ("twitter:description", d)):
        s = re.sub(r'(<meta name="%s" content=")[^"]*(")' % name, lambda m: m.group(1) + val + m.group(2), s)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(">)', lambda m: m.group(1) + url("fr", slug) + m.group(2), s)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(">)', lambda m: m.group(1) + url("fr", slug) + m.group(2), s)
    s = re.sub(r'(<meta property="og:locale" content=")[^"]*(">)', lambda m: m.group(1) + "fr_FR" + m.group(2), s)
    return s


def build_fr_page(en_html, slug):
    s = strip_alternates(en_html)
    s = re.sub(r"\n?<style id=\"dc-prerender-css\">.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<!--dc-prerender-start-->.*?<!--dc-prerender-end-->\n?", "", s, flags=re.S)
    s = s.replace('<html lang="en">', '<html lang="fr">', 1)
    # runtime: initial language fr (the head script also pins localStorage)
    s = re.sub(r"(state = \{[^}]*?lang: )'en'", r"\1'fr'", s)
    # the toggle now points to the English counterpart
    s = s.replace("langHref: '%s', otherLang: 'fr'" % path("fr", slug),
                  "langHref: '%s', otherLang: 'en'" % path("en", slug))
    s = head_fr(s, slug)
    s = add_alternates(re.sub(r'\n?<link rel="alternate" hreflang="[^"]*" href="[^"]*">', "", s), slug, "fr")
    # page now lives under /fr/: root-relative assets, runtime and home
    s = re.sub(r"(?<![\w/.:%-])assets/", "/assets/", s)
    s = s.replace('src="./support.js"', 'src="/support.js"').replace("'./support.js'", "'/support.js'")
    s = s.replace('href="./"', 'href="/fr/"').replace("'./'", "'/fr/'").replace('"./"', '"/fr/"')
    return pin_language(s, "fr", "/support.js")


def sitemap(slugs):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    old = open("sitemap.xml", encoding="utf-8").read()
    meta = {}
    for blk in re.findall(r"<url>(.*?)</url>", old, re.S):
        loc = re.search(r"<loc>([^<]+)</loc>", blk).group(1)
        meta[loc] = (re.search(r"<lastmod>([^<]*)</lastmod>", blk).group(1),
                     re.search(r"<changefreq>([^<]*)</changefreq>", blk).group(1),
                     re.search(r"<priority>([^<]*)</priority>", blk).group(1))
    for slug in slugs:
        lm, cf, pr = meta.get(url("en", slug), meta.get(url("en", slug).rstrip("/"), (time.strftime("%Y-%m-%d"), "monthly", "0.5")))
        for lang in ("en", "fr"):
            out.append("  <url>")
            out.append("    <loc>%s</loc>" % url(lang, slug))
            out.append('    <xhtml:link rel="alternate" hreflang="en" href="%s"/>' % url("en", slug))
            out.append('    <xhtml:link rel="alternate" hreflang="fr" href="%s"/>' % url("fr", slug))
            out.append('    <xhtml:link rel="alternate" hreflang="x-default" href="%s"/>' % url("en", slug))
            out.append("    <lastmod>%s</lastmod>\n    <changefreq>%s</changefreq>\n    <priority>%s</priority>" % (lm, cf, pr))
            out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def main():
    files = [f for f in prerender_files() if os.path.exists(f)]
    os.makedirs("fr", exist_ok=True)
    slugs = []
    for f in files:
        slug = slug_of(f)
        if slug not in FR:
            print("SKIP (no French meta):", f); continue
        slugs.append(slug)
        s = open(f, encoding="utf-8").read()
        s2 = prepare_en(s, slug)
        if s2 != s:
            open(f, "w", encoding="utf-8").write(s2)
        fr = build_fr_page(s2, slug)
        open(os.path.join("fr", f), "w", encoding="utf-8").write(fr)
        print("built fr/%s" % f)
    allslugs = slugs + [s for s in static_slugs() if os.path.exists(os.path.join("fr", s + ".html"))]
    open("sitemap.xml", "w", encoding="utf-8").write(sitemap(allslugs))
    print("sitemap.xml: %d URLs" % (2 * len(allslugs)))


if __name__ == "__main__":
    main()
