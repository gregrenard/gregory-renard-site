# gregory-renard.com

Personal site of Gregory Renard — AI architect. Static site served by GitHub Pages at
**https://gregory-renard.com**.

## Skills in this repository (for a coding agent that just cloned or pulled it)

This repository ships its own working method as skills in `.claude/skills/`. A coding agent loads them from there automatically; read the one that matches the task before changing anything.

| Task | Skill | What it does |
|---|---|---|
| Publish a page change from the design source | `.claude/skills/sync-site/` | Pulls the pages, applies the deploy transforms (clean URLs, pre-render, language build, Markdown twins, discovery files), runs `verify.sh`, and publishes only if every gate passes. |
| Make the site easy for AI agents, and keep it so | `.claude/skills/agent-readiness-fix/` | A measured loop: scan, sort each failing check by what it takes, fix, verify offline, publish, rescan, record, stop after three flat attempts. Its README is written for an agent; `PRINCIPLES.md` holds the general rules. |

Work end to end in this order: change the content in the design source, run the sync skill, then run the readiness loop on the result. Other concerns of a good site (desktop and mobile rendering, search visibility, speed) are gates in `verify.sh`; add a check there when you find a new failure class instead of fixing it once by hand.

> ### Reading this repo to reproduce the setup elsewhere?
>
> **Start with [`ADAPT-THIS-SETUP.md`](ADAPT-THIS-SETUP.md), not with the code.** It is
> written for an AI agent whose human pointed it at this repository and asked for the same
> Claude Design → GitHub Pages sync on their own site. It covers what transfers unchanged,
> what is this site's content in code and must be rewritten, the ordering constraints that
> hold the pipeline together, and the mistakes worth not repeating.
>
> Read it end to end before copying any file. About half of what is in
> `.claude/skills/sync-site/` is generic machinery and half is specific to this site —
> `patch-contact-form.py` in particular carries a live form endpoint, so copying it
> unchanged sends someone else's contact submissions to this site's spreadsheet.
>
> If you are here to work on *this* site instead, skip that file and read
> [`.claude/skills/sync-site/SKILL.md`](.claude/skills/sync-site/SKILL.md).

## How this repo relates to Claude Design

**Claude Design is the source of truth**, not this repo. The pages are authored visually in
the Claude Design project *gregory-renard.com*; this repo holds the **deployed output** —
the Design pages plus a set of deploy-only transforms Claude Design cannot express
(clean root URL, extensionless URLs, static SEO head, wired contact form, static
pre-render).

Consequence: **never edit a page here by hand** expecting it to last. The next sync pulls
from Design and overwrites it. Content changes go in Claude Design; deploy behaviour goes
in the sync scripts.

## Updating the site

Run the `/sync-site` skill (`.claude/skills/sync-site/`). The page list lives in one place —
`.claude/skills/sync-site/pages.json`. The skill pulls the pages from Claude
Design, re-applies every deploy transform, verifies the result, and pushes. See
`.claude/skills/sync-site/SKILL.md` for the full pipeline and its ordering constraints.

## Structure

`index.html` is a **generated artifact** — a direct copy of the Design home page, so `/`
serves the homepage with no redirect. GitHub Pages serves `X.html` at `/X`, so every page
is reachable extensionless.

Content pages:

| URL | Page |
|---|---|
| `/` | Home / Vision |
| `/Method` | The three-phase Applied AI method |
| `/Why` | Career timeline, vision and values |
| `/Keynote-Speaker` | Keynotes, topics and references |
| `/Ethics` | Human-centered, responsible AI |
| `/Publications` | Patents and peer-reviewed research |
| `/Press` | Awards, distinctions and media coverage |
| `/Contact` | Contact form (wired to a Google Sheet) |
| `/AI-for-Good-2026` | UN/ITU AI for Good Global Summit recap |
| `/WEF-Digital-Safety-2026` | WEF Digital Safety workshop recap |
| `/AI-for-Humanity-2018` | Élysée Palace AI dinner recap |

Redirect stubs (kept so old URLs and backlinks resolve):

| URL | Redirects to | Indexed |
|---|---|---|
| `/AI-Transformation` | `/Method` | yes (canonical → `/Method`) |
| `/AI-Lab` | `freedom.ai` | no |
| `/Advisory-Execution` | `freedom.ai` | no |
| `/services` | `/Advisory-Execution` | — |
| `/keynotes-speaker` | `/Keynote-Speaker` | — |

## Agent-readiness layer

A set of generated and permanent files makes the site easy for AI agents to read and use. They follow general principles, not anything specific to this site, so the approach transfers; what has to be rewritten for another site is the *content* (facts, identifiers, contact details), never the structure.

| Principle | What implements it here | Produced by | When you adapt it |
|---|---|---|---|
| Readable without scripts: real text in the first HTML, no instruction-like text in attributes | pre-rendered pages; assistant prompts kept in an external script and added to a link when it is used | `prerender.py`, `add-ask-widget.py` | keep the pre-render, point the script at your own facts file |
| A plain-text twin of every page | a Markdown twin per page and language, with front matter, advertised by `<link rel="alternate" type="text/markdown">` | `make-markdown-twins.py` | none: it reads your own pages |
| One agent index, with when to use and when not to | `llms.txt`, a language index, a small index per section | hand-written root file, `make-llms-fr.py`, `make-section-llms.py` | rewrite the root file's prose |
| One sourced facts file; everything else agrees with it | the facts file, `pricing.md`, structured data, the catalog | hand-written | rewrite the facts; keep the consistency checks |
| Discovery files only for what exists | an Agent Skills index (digests generated from the skill files) and a resource catalog | `make-agent-skills-index.py`, `.well-known/ard.json` | rewrite the entries; do not add auth, API or tool-server metadata you do not have |
| Honest in-page tools | a script that registers a few read-and-navigate tools and a form-filling tool that never sends | `webmcp.js`, `add-webmcp.py` | change the tools to what your visitors can do by hand |
| Trust pages that match what the code does | a privacy notice written from the code's real data flows, an about address, a contact page | `make-privacy-page.py` | rewrite from your own data flows, and have the owner confirm the commitments |
| Addresses agents try | lower-case aliases that carry the page text, as folders (not files, because of case-insensitive file systems) | `make-lowercase-aliases.py` | none |
| Contact and structured data from published facts only | contact point and locations on the organisation | `enrich-org-schema.py` | use only what you publish |
| Say plainly what is not published | a pricing file that states that prices are not published and how work is scoped | hand-written | state your own reality; never a made-up number |
| A measured loop | scan, fix, verify offline, publish, rescan, record, stop after three attempts that change nothing | the generic skill in `.claude/skills/agent-readiness-fix/` (loaded after a `git pull`) | read its README first, it is written for an agent; it names no scanner, set `READINESS_API` |

Gotchas that cost time and are worth knowing before you start: this host publishes every folder of the repository, hidden ones included, so private tooling and notes must live elsewhere; a default build skips dot-folders unless a marker file is present (the discovery files live in one); capitalised addresses are 404 when an agent lower-cases them; a scanner's cached score can be several scans old; and verification must pass before anything is published.

## Repo-only files (not from Claude Design — a sync must never clobber them)

`CNAME` (custom domain) · `404.html` (branded 404 + JS redirect for old Wix slugs) ·
`services.html`, `keynotes-speaker.html` (redirect stubs) · `robots.txt` · `sitemap.xml` ·
`llms.txt` (site summary for AI crawlers) · `support.js` (the dc-runtime) · `webmcp.js`, `pricing.md`, `AGENTS.md`, `.nojekyll`, `.well-known/` (agent-readiness layer, see above) · the hand-made redirect stubs for working together.

⚠️ **macOS case-insensitivity trap:** never add a flat redirect stub whose name collides
case-insensitively with a real page — `why.html` would overwrite `Why.html` on APFS. Only
slugs with no capitalized twin are safe as flat files; the rest are handled by `404.html`.
