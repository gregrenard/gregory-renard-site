#!/usr/bin/env bash
# verify.sh — post-deploy sanity checks. Exits non-zero if anything is wrong.
# Safe to run standalone:  bash .claude/skills/sync-site/verify.sh
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SKILL_DIR/../../.." && pwd)"
cd "$REPO"

# Page lists come from pages.json via manifest.py — never re-hardcode them here.
# CONTENT = the real pages, which carry the static SEO head. STUBS are intentional
# redirect-only pages (AI-Lab/Advisory-Execution -> freedom.ai, AI-Transformation ->
# /Method) with only <title> + a meta refresh, so they skip the og:title check.
SUBPAGES="$(python3 "$SKILL_DIR/manifest.py" subpages | tr '\n' ' ')"
CONTENT="$(python3 "$SKILL_DIR/manifest.py" content  | tr '\n' ' ')"
STUBS="$(python3   "$SKILL_DIR/manifest.py" stubs    | tr '\n' ' ')"
fail=0

echo "--- (a) extension gone + no accidental .// ---"
if grep -rl "\.dc\.html" *.html >/dev/null 2>&1; then echo "  BAD: .dc.html still present"; fail=1; else echo "  ok: extensionless"; fi
if grep -rn '\.//' *.html >/dev/null 2>&1;        then echo "  BAD: .// found";            fail=1; else echo "  ok: no .//"; fi

echo "--- (b) index.html is the homepage (not a redirect) ---"
[ "$(grep -c 'http-equiv="refresh"' index.html)" = "0" ] && echo "  ok: no refresh redirect" || { echo "  BAD: index has refresh"; fail=1; }
[ "$(grep -c '<x-dc>' index.html)" -ge 1 ]               && echo "  ok: <x-dc> present"      || { echo "  BAD: no <x-dc>"; fail=1; }

echo "--- (c) static SEO present: each content page has <title> + og:title inside <head> ---"
cfail=0
for f in index.html $(for n in $CONTENT; do echo "$n.html"; done); do
  h=$(awk 'BEGIN{p=1}/<body/{p=0}{if(p)print}' "$f")
  if echo "$h" | grep -q "<title>" && echo "$h" | grep -q "og:title"; then :; else echo "  MISS seo-head: $f"; fail=1; cfail=1; fi
done
[ $cfail -eq 0 ] && echo "  ok: all content pages have <title> + og:title in <head>"
echo "--- (c2) redirect stubs carry a refresh + canonical ---"
for n in $STUBS; do
  [ -f "$n.html" ] || continue
  if grep -q 'http-equiv="refresh"' "$n.html" && grep -q 'rel="canonical"' "$n.html"; then echo "  ok: $n redirect stub"; else echo "  WARN: $n missing refresh/canonical"; fi
done

echo "--- (d) every internal page link resolves to a .html file ---"
for n in $SUBPAGES; do
  if grep -qhoE "href=\"$n\"|url: '$n'" *.html 2>/dev/null; then
    [ -f "$n.html" ] && echo "  ok: $n" || { echo "  MISS: $n.html"; fail=1; }
  fi
done

echo "--- (e) every local asset reference resolves ---"
for t in $(grep -rhoE "assets/[A-Za-z0-9%@_./-]+\.(png|jpg|jpeg|webp|gif|svg|mp4|pdf)" *.html fr/*.html 2>/dev/null | sort -u); do
  [ -f "$t" ] && echo "  ok: $t" || { echo "  MISS: $t"; fail=1; }
done

echo "--- (f) permanent redirect / SEO files intact (must NOT be clobbered by a sync) ---"
for pf in 404.html services.html keynotes-speaker.html CNAME robots.txt sitemap.xml llms.txt support.js webmcp.js .nojekyll .well-known/agent-skills/index.json .well-known/ard.json ask-prompts.js AGENTS.md pricing.md Work-with-Gregory.html Travailler-avec-Gregory.html Privacy.html fr/Privacy.html fr/llms.txt schemamap.xml schema-feed.jsonl; do
  [ -f "$pf" ] && echo "  ok: $pf" || { echo "  BAD: $pf MISSING"; fail=1; }
done
# 404.html must still carry its migration redirect logic
grep -q "location.replace" 404.html 2>/dev/null && echo "  ok: 404.html redirect logic present" || { echo "  BAD: 404.html redirect logic gone"; fail=1; }

echo "--- (g) footer label consistent with top nav ---"
if grep -rq "label: 'Work together'\|label: 'Travailler ensemble'" *.html 2>/dev/null; then
  echo "  WARN: footer says 'Work together'/'Travailler ensemble' but the top nav says"
  echo "        'Advisory & Execution' — fix the footer label in Claude Design."
else
  echo "  ok: footer label matches top nav"
fi

echo "--- (h) static pre-render mirror present + resolved (no {{ }} inside it) ---"
for f in index.html $(for n in $CONTENT; do echo "$n.html"; done); do
  python3 - "$f" <<'PY' || fail=1
import sys, re
f = sys.argv[1]; s = open(f, encoding="utf-8").read()
m = re.search(r"<!--dc-prerender-start-->(.*?)<!--dc-prerender-end-->", s, re.S)
if not m:
    print("  MISS pre-render mirror:", f); sys.exit(1)
if 'id="dc-prerender-css"' not in s:
    print("  MISS swap CSS:", f); sys.exit(1)
ph = len(re.findall(r"\{\{[^}]*\}\}", m.group(1)))
if ph:
    print("  BAD: %d unresolved {{ }} inside mirror: %s" % (ph, f)); sys.exit(1)
print("  ok:", f)
PY
done

echo "--- (i) pages.json == sitemap.xml == llms.txt (three-way, both directions) ---"
python3 - "$SKILL_DIR" <<'PY2' || fail=1
import re, sys
sys.path.insert(0, sys.argv[1])
from manifest import sitemap_urls, SITE

def norm(u):
    u = u.split("#")[0].split("?")[0].rstrip("/")
    return u if u else SITE          # home: "" and "/" both normalise to SITE

want = {norm(u) for u in sitemap_urls()}          # pages.json = the reference

sm = {norm(m) for m in re.findall(r"<loc>([^<]+)</loc>",
                                  open("sitemap.xml", encoding="utf-8").read())
      if not re.match(re.escape(SITE) + r"/fr(/|$)", m)}   # French twins: gate (j)

txt = open("llms.txt", encoding="utf-8").read()
# only the "## Pages" section, and only on-site links — the "Elsewhere" and
# "Retired URLs" sections legitimately point elsewhere and must not trigger a diff
m = re.search(r"^## Pages\s*$(.*?)(?=^## |\Z)", txt, re.S | re.M)
if not m:
    print("  BAD: llms.txt has no '## Pages' section"); sys.exit(1)
ll = {norm(u) for u in re.findall(r"\]\((https://gregory-renard\.com[^)]*)\)", m.group(1))}

bad = 0
for label, got in (("sitemap.xml", sm), ("llms.txt", ll)):
    for u in sorted(want - got):
        print("  BAD: in pages.json but missing from %s: %s" % (label, u)); bad = 1
    for u in sorted(got - want):
        print("  BAD: in %s but not a content page in pages.json (retired/stub?): %s" % (label, u)); bad = 1
if bad:
    print("  -> a page was added or retired in Design: update pages.json first, then")
    print("     sitemap.xml and llms.txt (llms.txt prose is editorial — write it by hand)")
    sys.exit(1)
print("  ok: pages.json, sitemap.xml and llms.txt agree on the same %d URLs" % len(want))
PY2

echo "--- (j) French twins: /fr/<page> exist, hreflang is reciprocal, sitemap lists both ---"
python3 - "$SKILL_DIR" <<'PYJ' || fail=1
import os, re, sys
sys.path.insert(0, sys.argv[1])
from manifest import prerender_files, SITE
bad = 0
sm = open("sitemap.xml", encoding="utf-8").read()
def u(lang, slug):
    return SITE + (("/" if slug == "index" else "/" + slug) if lang == "en" else ("/fr/" if slug == "index" else "/fr/" + slug))
for f in prerender_files():
    slug = "index" if f == "index.html" else f[:-5]
    fr = os.path.join("fr", f)
    if not os.path.exists(fr):
        print("  MISS:", fr); bad = 1; continue
    en_s = open(f, encoding="utf-8").read(); fr_s = open(fr, encoding="utf-8").read()
    errs = []
    if '<html lang="fr">' not in fr_s: errs.append('html lang is not fr')
    if '<html lang="en">' not in en_s: errs.append('EN html lang is not en')
    if ('rel="canonical" href="%s"' % u("fr", slug)) not in fr_s: errs.append("FR canonical wrong")
    if ('rel="canonical" href="%s"' % u("en", slug)) not in en_s: errs.append("EN canonical wrong")
    for name, txt in (("EN", en_s), ("FR", fr_s)):
        for hl, target in (("en", u("en", slug)), ("fr", u("fr", slug)), ("x-default", u("en", slug))):
            if ('hreflang="%s" href="%s"' % (hl, target)) not in txt: errs.append("%s missing hreflang %s" % (name, hl))
    if re.search(r'(?:src|href)="assets/', fr_s): errs.append("FR page has a relative assets/ reference")
    if 'src="./support.js"' in fr_s: errs.append("FR page loads ./support.js")
    m = re.search(r"<!--dc-prerender-start-->(.*?)<!--dc-prerender-end-->", fr_s, re.S)
    if not m: errs.append("FR pre-render mirror missing")
    elif re.search(r"\{\{[^}]*\}\}", m.group(1)): errs.append("unresolved {{ }} in FR mirror")
    if ('href="%s" hreflang="fr"' % u("fr", slug)[len(SITE):]) not in en_s: errs.append("EN toggle does not link to the FR page")
    if ('href="%s" hreflang="en"' % u("en", slug)[len(SITE):]) not in fr_s: errs.append("FR toggle does not link to the EN page")
    for lang in ("en", "fr"):
        if ("<loc>%s</loc>" % u(lang, slug)) not in sm: errs.append("sitemap lacks " + u(lang, slug))
    if errs:
        bad = 1
        for e in errs: print("  BAD: %s: %s" % (fr, e))
    else:
        print("  ok:", fr)
sys.exit(bad)
PYJ

echo "--- (k) agent access: webmcp.js on every content page (EN + FR), agent-skills index matches its SKILL.md files ---"
kfail=0
for f in $(python3 "$SKILL_DIR/manifest.py" prerender) $(ls fr/*.html 2>/dev/null); do
  grep -q '/webmcp.js' "$f" || { echo "  MISS webmcp.js tag: $f"; fail=1; kfail=1; }
done
[ $kfail -eq 0 ] && echo "  ok: webmcp.js referenced on every content page"
node --check webmcp.js 2>/dev/null && echo "  ok: webmcp.js parses" || { echo "  BAD: webmcp.js does not parse (or node missing)"; fail=1; }
python3 "$SKILL_DIR/make-agent-skills-index.py" --check || fail=1

echo "--- (l) twins, aliases, privacy page, French llms.txt ---"
python3 - "$SKILL_DIR" <<'PYL' || fail=1
import os, re, sys
sys.path.insert(0, sys.argv[1])
from manifest import prerender_files, content_slugs, static_slugs, SITE
bad = []
pages = [(p, f) for f in prerender_files() + [s + ".html" for s in static_slugs()] for p in ("", "fr/") if os.path.exists(p + f)]
for prefix, f in pages:
    path = prefix + f
    md = path[:-5] + ".md"
    if not os.path.exists(md):
        bad.append("no Markdown twin: " + md); continue
    t = open(md, encoding="utf-8").read()
    if not t.startswith("---\ntitle:") or len(t) < 500:
        bad.append("Markdown twin too short or without front matter: " + md)
    if ('type="text/markdown" href="/%s"' % md) not in open(path, encoding="utf-8").read():
        bad.append("%s lacks its <link rel=alternate type=text/markdown>" % path)
for slug in content_slugs() + static_slugs():
    if slug == slug.lower():
        continue
    for prefix in ("", "fr/"):
        a = os.path.join(prefix + slug.lower(), "index.html")
        if os.path.exists(prefix + slug + ".html") and not (os.path.exists(a) and ('rel="canonical" href="%s/%s%s"' % (SITE, prefix, slug)) in open(a, encoding="utf-8").read()):
            bad.append("lower-case alias missing or wrong: " + a)
for p in ("index.html", "Why.html", "fr/index.html", "fr/Why.html"):
    if '"contactPoint"' not in open(p, encoding="utf-8").read(): bad.append(p + ": the Organization in the JSON-LD has no contactPoint")
for lang, p in (("en", "Privacy.html"), ("fr", "fr/Privacy.html")):
    if not os.path.exists(p):
        bad.append("missing " + p); continue
    s = open(p, encoding="utf-8").read()
    txt = re.sub(r"\s+", " ", re.sub(r"<style.*?</style>|<script.*?</script>|<[^>]+>", " ", s, flags=re.S))
    if len(txt) < 1500: bad.append(p + ": too short for a privacy notice")
    if "<main" not in s or s.count("<h1") != 1: bad.append(p + ": needs one <h1> inside <main>")
    for tgt in ("https://gregory-renard.com/Privacy", "https://gregory-renard.com/fr/Privacy"):
        if tgt not in s: bad.append("%s: link to %s missing (hreflang/canonical)" % (p, tgt))
for slug in content_slugs():
    sec = os.path.join(slug.lower(), "llms.txt")
    if not os.path.exists(sec): bad.append("section index missing: " + sec)
    elif ("/%s/llms.txt" % slug.lower()) not in open("llms.txt", encoding="utf-8").read(): bad.append("root llms.txt does not link " + sec)
if not re.search(r"^schemamap:\s*https://gregory-renard\.com/schemamap\.xml", open("robots.txt", encoding="utf-8").read(), re.M | re.I): bad.append("robots.txt has no schemamap line")
elif not (os.path.exists("schemamap.xml") and os.path.exists("schema-feed.jsonl")): bad.append("schemamap.xml or schema-feed.jsonl missing")
if not os.path.exists("fr/llms.txt"): bad.append("fr/llms.txt missing")
elif "fr/llms.txt" not in open("llms.txt", encoding="utf-8").read(): bad.append("root llms.txt does not link fr/llms.txt")
for b in bad: print("  BAD:", b)
if not bad: print("  ok: %d Markdown twins, lower-case aliases, Privacy EN+FR, fr/llms.txt" % len(pages))
sys.exit(1 if bad else 0)
PYL

echo
[ $fail -eq 0 ] && echo "VERIFY: all checks passed ✅" || echo "VERIFY: FAILURES above ❌"
exit $fail
