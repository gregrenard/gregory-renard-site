---
name: sync-site
description: Sync the gregory-renard.com site from Claude Design to GitHub so the live site updates, re-applying deploy-only fixes (clean root URL) that Claude Design can't do. Use when the user has edited pages in claude.ai/design and wants the changes published — triggers like "sync the site", "j'ai modifié dans Claude Design", "publie / mets à jour le site", "push my edits", "déploie le site".
---

# Sync site — Claude Design → GitHub (with deploy-only fixes)

Pull the latest **text** content from the user's Claude Design project, **re-apply the deploy-only transforms** Claude Design can't do (clean root URL), verify all internal links, then push to GitHub. GitHub Pages redeploys the live site automatically (~1 min).

## Automated flow (do this — 4 scripts + the DesignSync pulls)
Once the user confirms editing is **finished**:
1. **Detect structure changes:** `DesignSync list_files` → confirm the page filenames match `pages.json` (`python3 .claude/skills/sync-site/manifest.py design`). A renamed/added/removed page changes a URL (SEO + redirect impact) — update `pages.json` first, then `sitemap.xml` + `llms.txt`; verify's gate (i) fails until all three agree.
2. **Pull pages:** `DesignSync get_file` for each of the 15 root pages (full resync) or just the edited ones. Pull first so results flush to the transcript.
3. **Write them byte-exact:** `python3 .claude/skills/sync-site/extract-pulled.py`  (reads the transcript: inline + persisted .txt, freshest wins).
4. **Transform + verify in one shot:** `bash .claude/skills/sync-site/deploy.sh`  (full pipeline → then `verify.sh`).
   - If verify flags a **MISSING asset** (image changed/added in Design, ≤256 KiB): `DesignSync get_file assets/<file>` → `python3 .claude/skills/sync-site/pull-asset.py assets/<file>` → re-run `bash .claude/skills/sync-site/verify.sh`. (>256 KiB → ask the user to send the file.)
4b. **Refresh the proof-reading copies:** `python3 .claude/skills/sync-site/extract-contents.py` → rewrites `.works/contents/{en,fr}/<slug>.txt` (one text file per URL, EN + FR, for Gregory's reviewer). Must run AFTER `deploy.sh`. `.works/` is gitignored, so it never enters the commit.
5. **Review + ship:** `git diff -U0 -- '*.html'` to eyeball the real content delta, then `git add -A && git commit` (English message, no Claude attribution), then **`git push origin main` — do NOT stop to ask.** Gregory stated on 2026-09-01 that "mets à jour le site" covers the push: this is his own site, he is the sole author, and a static Pages deploy is trivially revertable. The authorization removes the question, not the verification — still gate the push on `verify.sh` 9/9 and a reviewed diff. (Scoped to THIS repo; Slack/mail/Jira and shared repos stay draft-first.) After pushing, remind the user to open `/` in a browser to confirm the dc-runtime renders.
   - ⚠️ **Push auth:** this repo MUST be pushed with the **`gregrenard`** gh account (the `gh` CLI also has `gregoryrenard-ai`, which gets a 403). If push is denied: `gh auth switch --user gregrenard` then `git -c credential.helper= -c credential.helper='!gh auth git-credential' push origin main`. See memory `github-account-for-push`.

Everything below is the reference for what those scripts do.

## Project facts
- **Source of truth:** Claude Design project **"gregory-renard.com"**, projectId `25751aee-ab2f-4af9-a3b3-66cf466244c4`. The user edits the **root-level** components there.
- **Repo / remote:** `origin/main` → `github.com/gregrenard/gregory-renard-site` (this working directory).
- **Live site:** https://gregory-renard.com (custom domain, HTTPS; also reachable at https://gregrenard.github.io/gregory-renard-site).
- **DesignSync is READ-ONLY for this project** (type `PROJECT_TYPE_PROJECT`). NEVER call `write_files`/`finalize_plan`/`delete_files` against it — only `list_files` and `get_file`.

## Syncable files (TEXT only)
Root-level files that map 1:1 to the repo root and pull via DesignSync `get_file`:

- **The pages — listed in `pages.json`, the single source of truth.** Query it rather than re-typing a list: `manifest.py design` (Design filenames to pull), `home-design`, `subpages`, `content`, `stubs`, `prerender`, `sitemap-urls`. 15 pages today: the home (`Gregory Renard - Home v2.dc.html`), 11 content pages, and 3 redirect stubs (`AI-Lab`, `AI-Transformation`, `Advisory-Execution`).
- `support.js`, `sitemap.xml`, `robots.txt`, `llms.txt`
- NOTE: do NOT pull Design's `index.html` (it's a redirect stub). In the repo, `index.html` is a **generated deploy artifact** — see "Deploy-only transforms" below.

⚠️ **Binaries cannot be synced.** `get_file` is capped at 256 KiB, so `assets/*.png|jpg|pdf|mp4` (images, keynote PDF, video) will NOT come through. They are already in the repo. If the user says they changed an image or the video in Design, tell them it must be transferred **manually** (have them send/point you to the new file) — DesignSync can't pull it.

## Steps
1. **Confirm editing is finished.** DesignSync reads the live project — if the user is still editing, content changes between reads (verified: a page's nav order / hero sizing shifted between two pulls). Ask them to confirm "done" before a full pull, or you'll capture a half-edited snapshot.
2. **Scope:** if the user named specific page(s), pull only those. If they say "everything"/"tout" or don't specify, pull all the text files above.
3. **Pull (byte-exact, no retyping):** `DesignSync get_file` each in-scope file.
   - Large results (≈>50 KB, e.g. Home) auto-persist to a `tool-results/<toolu_…>.txt` file — the result gives the path. `python3 -c "import json;print(json.load(open(P))['content'],end='')"` → write to disk.
   - Smaller pages come back **inline**. DO NOT hand-retype them (corruption risk on a live site). Instead extract them byte-exact from the session transcript JSONL at `~/.claude/projects/<proj>/<session-id>.jsonl`: parse each line, walk for string values starting with `{"method":"get_file"`, json-parse, keep the **last** occurrence per path (= freshest). Write each `content` to disk. (Pull first, extract in a later step so the results are flushed to the JSONL.) Verify freshness with a known marker from the new edit before trusting it.
4. **Reconcile:** overwrite the local pages with the pulled versions, then **re-apply the deploy-only transforms** (clean root + home-link → `./`) — see next section. `git diff` is then the source of truth for what really changed.
5. **Binary assets** (images/video changed in Design): try `get_file` — if it returns `isBase64:true` and `truncated:false`, base64-decode and write to `assets/`. If `truncated` (file >256 KiB), it CANNOT be pulled — keep the previous working ref for that spot (don't commit a broken ref) and ask the user to upload the file manually.
6. **Verify** internal links AND asset existence — see "Verify".
7. **Refresh the proof-reading copies:** `python3 .claude/skills/sync-site/extract-contents.py`
   rewrites `.works/contents/{en,fr}/<slug>.txt` — one plain-text file per URL, EN + FR, for
   Gregory's reviewer. Run it AFTER `deploy.sh` (EN is read from the pre-render mirror each
   page carries; FR is re-rendered from a throwaway `lang:'fr'` sibling). `.works/` is
   gitignored, so this never enters a commit — but skipping it leaves the reviewer's copies
   describing the previous version of the site.
8. If nothing changed at all, stop and tell the user "no changes to push".
9. Otherwise `git add -A`, commit (message in English, listing what changed — NO Claude
   attribution trailer, per the user's global rule), then `git push origin main`. No approval
   step: see the automated flow, item 5.
10. Report files updated + confirm push. Remind the user GitHub Pages redeploys in ~1 min, and to **open `/` in a browser to confirm rendering** (curl proves bytes served, not that the dc-runtime rendered — check console for `[dc-runtime] … failed`). Restate any asset still needing manual upload.

## The page manifest (`pages.json`)

`extract-pulled.py`, `deploy.sh`, `verify.sh` and `prerender.py` all read their page
lists from **`pages.json`** through `manifest.py`. Before this existed, the same list was
hardcoded in four scripts plus `sitemap.xml` and `llms.txt` — six places that had to agree
and none that checked the others. That is exactly how the v3 drift survived five weeks:
`llms.txt` still advertised three retired stubs and omitted `/Method`.

Each entry has a `design` filename, a deployed `slug`, and a `role`:

| role | deployed as | static SEO head | pre-render | sitemap + llms.txt |
|---|---|---|---|---|
| `home` | `index.html` (generated) | yes | yes | yes (as `/`) |
| `content` | `<slug>.html` | yes | yes | yes |
| `stub` | `<slug>.html` | title + refresh only | no | **no** |

**Adding a page in Claude Design → one entry in `pages.json`**, then its URL in
`sitemap.xml` and a line in `llms.txt`. Gate (i) fails until the three agree. `llms.txt`
prose stays hand-written — a generator would produce weaker copy than the editorial text.

⚠️ **Never re-hardcode a page list in a script.** Bash callers must read `manifest.py`
output line-by-line (`| tr '\n' ' '` for slug lists, plain `$(...)` for `home-design`) —
the home's Design filename contains spaces and word-splitting would break it.

## Deploy-only transforms (what Claude Design can't do)
Claude Design's `index.html` is a redirect and its pages link to the home as `Gregory%20Renard%20-%20Home%20v2.dc.html` (a redirect + an ugly `%20` URL). For a clean root URL, a working contact form and static SEO, we maintain the deploy-only edits below **in the repo**; they must be re-applied every time pages are pulled, because a fresh pull reverts them. `deploy.sh` is the executable reference — if this list and `deploy.sh` ever disagree, `deploy.sh` wins:

1. **Clean root:** make `index.html` a direct copy of the home page (no redirect):
   ```bash
   cp "Gregory Renard - Home v2.dc.html" index.html
   ```
   (Verified safe: `support.js`'s `boot()` adopts the inline `<x-dc>` block, and the pages have no sibling-component references — only `<a href>` links — so rendering doesn't depend on the filename.)
2. **Rewrite the home link to `./`** across every page (both the `href="…"` form and the `url: '…'` form inside the `<script data-dc-script>` JS arrays). Quote-anchored so it can't produce `.//`:
   ```bash
   sed -i '' 's|"Gregory%20Renard%20-%20Home%20v2\.dc\.html"|"./"|g' *.dc.html index.html
   sed -i '' "s|'Gregory%20Renard%20-%20Home%20v2\.dc\.html'|'./'|g" *.dc.html index.html
   ```
3. **Wire the Contact form to the Google Sheet endpoint.** Claude Design's "Let's Build" form does nothing on submit (just shows "Message received") — re-apply the idempotent patch that POSTs it to the Apps Script Web App:
   ```bash
   python3 .claude/skills/sync-site/patch-contact-form.py
   ```
   (Posts firstName/lastName/email/message via `fetch(..., {mode:'no-cors'})` to a Google Apps Script `/exec` that appends a row to the contacts sheet. Endpoint lives in that script; update it there if the deployment changes.)

4. **Clean URLs + static SEO** — run on every `*.dc.html` + `index.html`, AFTER the home-link rewrite and the contact-form patch, BEFORE renaming:
   ```bash
   python3 .claude/skills/sync-site/seo-clean-urls.py
   ```
   Strips the `.dc.html` extension from all links/canonical/og:url, copies each page's `<helmet>` into the real `<head>` (so non-JS crawlers + social/AI scrapers get title/description/canonical/og/twitter/JSON-LD), and adds `lang="en"`. Idempotent.
5. **Rename to extensionless `.html`** + drop the redundant home source:
   ```bash
   for f in AI-Lab AI-Transformation Advisory-Execution Contact Ethics Keynote-Speaker Method Press Publications Why AI-for-Good-2026 WEF-Digital-Safety-2026 AI-for-Humanity-2018; do mv "$f.dc.html" "$f.html"; done
   rm -f "Gregory Renard - Home v2.dc.html"   # index.html is the deployed home
   ```
   GitHub Pages serves `X.html` at `/X` (verified live — `/AI-Transformation` → 200). `index.html` stays the root. Bump `sitemap.xml`'s `<lastmod>` to today (it already lists the extensionless URLs).

**Pipeline order (critical):** cp Home→index → home-link `./` → `patch-contact-form.py` → `enrich-seo.py` → `seo-clean-urls.py` → `hero-wrap-fix.py` → gallery `.png`→`.jpg` → rename `*.dc.html`→`*.html` (+ rm Home) → `add-ask-widget.py` (corner widget and "Let's talk" popup on every deployed content page, with the AI links and the contact form; both point at the permanent file `ask-gregory.md`, and `patch-contact-form.py` also prefills the form from the URL fragment) → bump sitemap → `prerender.py`. The contact-form patch must run while the file is still `Contact.dc.html`; `enrich-seo.py` must run BEFORE `seo-clean-urls.py` so the enriched tags land in the static `<head>`; the SEO/clean-URL transform must run before the rename; `prerender.py` runs LAST, on the final `*.html` set.

## Verify ("tout nickel")
After the transforms, confirm no broken internal links AND no missing assets:
Run AFTER the rename, on the final `*.html` set:
```bash
# (a) extension fully gone, no accidental .//
grep -rl "\.dc\.html" *.html && echo "BAD: .dc.html remains" || echo "ok: extensionless"
grep -rn '\.//' *.html || echo "ok: no .//"
# (b) index.html is the homepage (not a redirect) and renders
grep -c 'http-equiv="refresh"' index.html   # expect 0
grep -c '<x-dc>' index.html                 # expect 1
# (c) static SEO present: each page has <title> + og:title inside <head>
for f in *.html; do h=$(awk 'BEGIN{p=1}/<body/{p=0}{if(p)print}' "$f"); echo "$h" | grep -q "<title>" && echo "$h" | grep -q "og:title" && echo "OK seo-head $f" || echo "MISS seo-head $f"; done
# (d) every internal page link (extensionless) resolves to a .html file
for n in AI-Lab AI-Transformation Advisory-Execution Contact Ethics Keynote-Speaker Method Press Publications Why AI-for-Good-2026 WEF-Digital-Safety-2026 AI-for-Humanity-2018; do
  grep -qhoE "href=\"$n\"|url: '$n'" *.html && { [ -f "$n.html" ] && echo "OK link $n" || echo "MISS $n.html"; }
done
# (e) every local asset reference resolves
for t in $(grep -rhoE "assets/[A-Za-z0-9%@_.-]+\.(png|jpg|jpeg|webp|gif|svg|mp4|pdf)" *.html | sort -u); do
  [ -f "$t" ] && echo "OK $t" || echo "MISS $t"
done
```
Gate **(i)** additionally diffs `pages.json` against `sitemap.xml` and `llms.txt` in both directions, so a page added or retired in Design cannot ship half-wired.

A MISS in (e) = an asset the user added in Design; fetch the binary (step 5) or flag it. Template `{{ … }}` placeholders are NOT broken links (bound at runtime from the JS arrays).

## Assets (all resolved — keep present in `assets/`)
- **`assets/greg-home-orange.png`** (Why portrait, 870 KiB) — user-provided manually; >256 KiB so un-fetchable via DesignSync. The fresh Design `Why` already references `assets/greg-home-orange.png`, so just keep the file in `assets/` (don't let it get deleted). No revert needed anymore.
- **`assets/favicon.png` (256) + `assets/favicon-64.png` (64)** — generated GR logo (blue gradient + white "GR", via Pillow). Keep them; referenced site-wide.
- Every `assets/*` reference in the pages must resolve to a file — the Verify step (d) catches anything new the user adds in Design.

## Pending Claude Design fixes (temporary transforms — verify each future sync)
Convention: when the user will fix something in Claude Design *later*, add an idempotent
deploy step that keeps the live site correct meanwhile, list it here with a removal
condition, then delete both once a sync's `git diff` shows the step is a no-op.

- **Photo-gallery `.png` → `.jpg` (added 2026-07-23, `deploy.sh` step 4c):** the Design
  recap pages reference some gallery photos as `.png` (`assets/wef_digital_safety_sf/*`,
  `assets/ai4humanity_elysee/panel_feifei_li_cani`), but the repo stores ALL gallery photos
  as optimized JPEGs (PNG originals were 1.5–5.5 MB each — pulled from the user's
  project-export zip, resized to 2400 px max, JPEG q82). deploy.sh rewrites the refs for
  both dirs on every sync. Removal condition: the assets are re-uploaded as `.jpg` in
  Claude Design and the pages reference them directly.
- (Resolved 2026-06-14: the footer "Navigate" label was fixed in Claude
  Design — `deploy.sh` step 2b removed; `verify.sh` check **(g)** kept as a permanent
  consistency guard that warns if the footer label ever drifts from the top nav again.)

## Permanent repo files (NOT from Design — never delete/clobber on sync)
These live only in the repo (Claude Design doesn't know about them). A sync pulls/overwrites only the Design-sourced files above, so these survive — just don't `rm` them or let a transform touch them:
- `CNAME` (custom domain), `404.html` (migration catch-all + branded 404), `services.html` + `keynotes-speaker.html` (200 redirect stubs: old Wix slugs → `/Advisory-Execution` and `/Keynote-Speaker`).
- ⚠️ **macOS case-insensitivity trap:** never create a flat redirect stub whose name collides case-insensitively with a real page (e.g. `why.html` would overwrite `Why.html` on APFS). Only slugs with NO capitalized twin are safe as flat files (`services`, `keynotes-speaker`); all case-only old slugs (`/why`, `/contact`, …) are handled by `404.html`'s JS redirect instead.

## Notes
- Filenames with spaces (`Gregory Renard - Home v2.dc.html`) are fine for git, sed globs, and DesignSync — pass them verbatim.
- Don't re-fetch files outside the user's scope; it wastes time and context.

## French twins (`/fr/`) — since v3.7

The French version is no longer a JavaScript toggle on the same URL: every page has a real French twin under `/fr/` (`/fr/`, `/fr/Method`, ...), English URLs unchanged. `build-fr.py` (run by `deploy.sh` before `prerender.py`) generates `fr/*.html` from the final English pages, turns the FR/EN button into a real link, adds `hreflang` (en, fr, x-default), pins `localStorage grx_lang` to the URL's language, and rewrites `sitemap.xml` with both languages. The French `<title>` and description of each page are in the `FR` dict at the top of `build-fr.py`: add an entry there when adding a page. `verify.sh` gate (j) checks the twins, `prerender.py` renders both languages. Claude Design is no longer the source: edit the English pages here, then run `build-fr.py` and `prerender.py`.
