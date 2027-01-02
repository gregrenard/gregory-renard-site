#!/usr/bin/env bash
# deploy.sh — re-apply ALL deploy-only transforms after pulling the *.dc.html pages
# from Claude Design (via extract-pulled.py), then verify. Idempotent.
#
# Pipeline order is critical (see SKILL.md):
#   cp Home->index -> home-link ./ -> patch-contact-form -> seo-clean-urls
#   -> rename *.dc.html->*.html (+ rm Home) -> bump sitemap -> verify
#
# Does NOT touch the permanent repo files (404.html, services.html,
# keynotes-speaker.html, CNAME, robots.txt, llms.txt, support.js, webmcp.js, .nojekyll,
# .well-known/agent-skills/*/SKILL.md) — those are not
# from Design and must survive every sync.
#
# Usage:  bash .claude/skills/sync-site/deploy.sh      (run from anywhere)
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SKILL_DIR/../../.." && pwd)"
cd "$REPO"

# Page lists come from pages.json via manifest.py — never re-hardcode them here.
# HOME_SRC is read as a whole line: the Design home filename contains spaces.
HOME_SRC="$(python3 "$SKILL_DIR/manifest.py" home-design)"
SUBPAGES="$(python3 "$SKILL_DIR/manifest.py" subpages | tr '\n' ' ')"

[ -f "$HOME_SRC" ] || { echo "ERROR: '$HOME_SRC' not found — run extract-pulled.py first."; exit 1; }

echo "==> 1/6  clean root: index.html = home page"
cp "$HOME_SRC" index.html

echo "==> 2/6  rewrite home link -> ./  (href + JS url forms, quote-anchored)"
# v3 home file is "… - Home v2.dc.html"; also keep the legacy "- Home" form (no-op if absent)
sed -i '' 's|"Gregory%20Renard%20-%20Home%20v2\.dc\.html"|"./"|g' *.dc.html index.html
sed -i '' "s|'Gregory%20Renard%20-%20Home%20v2\.dc\.html'|'./'|g" *.dc.html index.html
sed -i '' 's|"Gregory%20Renard%20-%20Home\.dc\.html"|"./"|g' *.dc.html index.html
sed -i '' "s|'Gregory%20Renard%20-%20Home\.dc\.html'|'./'|g" *.dc.html index.html

echo "==> 3/6  wire contact form -> Google Sheet (+ honeypot)"
python3 "$SKILL_DIR/patch-contact-form.py"

echo "==> 3b/6 enrich SEO: 'AI pioneer' title/description + rich Person JSON-LD (home + Why)"
python3 "$SKILL_DIR/enrich-seo.py"

echo "==> 4/6  clean URLs + static SEO head"
python3 "$SKILL_DIR/seo-clean-urls.py"

echo "==> 4b/6 mobile hero-wrap fix (let hero titles wrap < 900px instead of shrinking)"
python3 "$SKILL_DIR/hero-wrap-fix.py"

echo "==> 4b'/6 mobile book banner (cover left, text right < 900px, instead of a centred cover over left-aligned text)"
python3 "$SKILL_DIR/book-banner-mobile.py"

echo "==> 4b''/6 book banner: Kindle link = the short /dp/ address the book site uses (opens the Amazon app cleanly on a phone)"
sed -i '' 's|amazon\.com/Working-with-Another-Intelligence/dp/B0HYQ99XL6|amazon.com/dp/B0HYQ99XL6|g' *.dc.html index.html 2>/dev/null || true

echo "==> 4c/6 photo galleries: .png refs -> .jpg (repo stores optimized JPEGs; Design references .png)"
sed -i '' 's|\(assets/wef_digital_safety_sf/[A-Za-z0-9_-]*\)\.png|\1.jpg|g' *.dc.html index.html
sed -i '' 's|\(assets/ai4humanity_elysee/[A-Za-z0-9_-]*\)\.png|\1.jpg|g' *.dc.html index.html

echo "==> 5/6  rename *.dc.html -> *.html (+ drop redundant home source)"
for f in $SUBPAGES; do [ -f "$f.dc.html" ] && mv "$f.dc.html" "$f.html"; done
rm -f "$HOME_SRC"

echo "==> 5b/6 'Ask your AI' widget + \"Let's talk\" modal on every deployed content page (-> ask-gregory.md + contact form)"
ASK_PAGES="$(python3 "$SKILL_DIR/manifest.py" prerender | tr '\n' ' ')"
python3 "$SKILL_DIR/add-ask-widget.py" $ASK_PAGES

echo "==> 5c/7 WebMCP tools (webmcp.js) on every content page + agent-skills index (digests from the SKILL.md files)"
python3 "$SKILL_DIR/add-webmcp.py" $ASK_PAGES
python3 "$SKILL_DIR/make-agent-skills-index.py"
python3 "$SKILL_DIR/enrich-org-schema.py" index.html Why.html

echo "==> 5d/7 hand-managed Privacy page (EN + FR), before the French twins and the sitemap are built"
python3 "$SKILL_DIR/make-privacy-page.py"

echo "==> 6/6  bump sitemap <lastmod> to today"
TODAY="$(date +%F)"
sed -i '' "s|<lastmod>[^<]*</lastmod>|<lastmod>$TODAY</lastmod>|g" sitemap.xml

echo "==> 6b/7 French twins: fr/<page>.html + hreflang + bilingual sitemap (build-fr.py)"
python3 "$SKILL_DIR/build-fr.py"

echo "==> 7/7  static pre-render (headless, EN + FR): real content for no-JS / non-JS crawlers"
python3 "$SKILL_DIR/prerender.py"

echo "==> 8/8  Markdown twins + <link rel=alternate>, lower-case aliases (/method), French and section llms.txt, schema feed  (after the pre-render)"
python3 "$SKILL_DIR/make-markdown-twins.py"
python3 "$SKILL_DIR/make-lowercase-aliases.py"
python3 "$SKILL_DIR/make-llms-fr.py"
python3 "$SKILL_DIR/make-section-llms.py"
python3 "$SKILL_DIR/make-schema-feed.py"

echo
bash "$SKILL_DIR/verify.sh"
