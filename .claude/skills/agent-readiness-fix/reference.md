# Recipes and formats (checked against primary sources on 2026-12-29)

Every item here was verified when written. Specs move: re-read the source before relying on a detail.

## Static files (class: static)

- **robots.txt**: allow `User-agent: *`; list the sitemap. AI crawlers need no special treatment beyond not being disallowed.
- **llms.txt**: `# Title`, a `> summary` line, a `## Pages` list with one line per page, and a **"When to use this site"** section (best-fit jobs, what not to use the site for, how an agent should call it). Every link must resolve.
- **Markdown fact sheet** at a stable URL, linked from llms.txt. It is the source of truth agents quote.
- **Markdown twins**: `/index.md` (required for any credit), `.md` beside each page for full credit, and `<link rel="alternate" type="text/markdown" href="...">` in the head. A static `/llms.md` or `/agents.md` also counts for the negotiation check.
- **JSON-LD**: one `@graph`, no duplicate blocks. Organization needs contact details and a PostalAddress for full credit: that is owner data.
- **Document structure**: one `<h1>`, a `<main>` landmark, alt text, labelled controls, at least 500 characters of text in the raw HTML on every page and about 5% text-to-markup ratio on the home page (assistant prompts or large inline data in attributes spoil this).
- **Agent Skills index** at `/.well-known/agent-skills/index.json`, format v0.2.0 (github.com/cloudflare/agent-skills-discovery-rfc): `{"$schema": "https://schemas.agentskills.io/discovery/0.2.0/schema.json", "skills": [{"name", "type": "skill-md", "description", "url", "digest": "sha256:<hex of the raw SKILL.md bytes>"}]}`. `name` lowercase letters, digits and single hyphens, equal to the folder. Each `SKILL.md` starts with YAML frontmatter `name` and `description`. Generate the index and its digests from the files so they cannot go stale.
- **ARD catalog** at `/.well-known/ard.json` (agenticresourcediscovery.org, v1.0): `{"specVersion": "1.0", "host": {"displayName"}, "entries": [...]}`. Entry: `identifier` (lowercase `urn:air:<host>:<name>[:<kind>]`), `type` (a media type such as `text/markdown`, `application/agent-skills+json`, `application/agent-skills+md`), exactly one of `url` or `data`, and `displayName`, `description`, `tags`, 2 to 5 `representativeQueries`. No entry for things the site does not have.
- **GitHub Pages**: the default Jekyll build skips dot-folders, so `/.well-known` returns 404 unless the repo has an empty `.nojekyll`. Verify on the live host after publishing.
- **Capitalised page URLs** (`/Method`) 404 when an agent lowercases them (`/method`) on a case-sensitive host. Add lowercase aliases as folders (`method/index.html`), not as files: macOS file systems are case-insensitive and `method.html` would collide with `Method.html`.

## WebMCP (class: static, the largest single gain)

The API names differ between sources: the scanner looks for `document.modelContext.registerTool()` with `navigator.modelContext` as a fallback; the current W3C draft exposes `window.toolManager.registerTool()` with `naturalLanguageProperties`, `outputSchema` and `annotations.effectHint`. Feature-detect all three, adapt the argument and return shapes to each, do nothing when none exists, and never let the API break the page. Tool names `[A-Za-z0-9_.-]`, 1 to 128 chars. Mark read-only tools honestly (`readOnlyHint` / `effectHint: "none"`). Test with stand-ins for each API in a real browser; a current Chrome may expose none of them.

## Needs the owner (class: owner)

Pricing (a real price and currency in a page, `pricing.md` or `Offer` markup), Organization contact and address, a privacy page (the scanner wants `/about`, `/contact`, `/privacy` of 500+ characters each). Draft them from facts the owner already published and mark what is missing; do not guess.

## Out of reach on a static content site (do not fake)

OAuth and protected-resource metadata, auth.md, agent-auth endpoints, MCP server cards and tool checks, OpenAPI and API catalogs, payments protocols, content negotiation (`Accept: text/markdown`), HTTP `Link` headers, a Markdown 404 body, NLWeb `/ask`. They need a server, an API or a product.

## Found while using it

- An agent journey (a real agent given a task on the live site) is the best test of content quality. It showed a 404 on a lowercased address, headline figures without context, and assistant prompts in link attributes read as injected instructions.
- Registry and directory listings (ChatGPT apps, skills.sh, MCP registries) are submissions on someone else's service: owner's go only.
- The scanner's own CLI (`npx ax audit <url> --min-score 70`) gives the same data and can gate CI; it is a third-party package, so tell the owner before running it.
- **The cached score endpoint (`GET /api/score/<domain>`) can serve a scan several runs old** (it kept returning the first scan of the day after three newer ones). `POST /api/scan` returns the latest scan with the full result; use it, and compare scores by `scannedAt`, not by the order of calls. A POST right after a publish may return the previous scan for a few minutes: retry until `scannedAt` changes.
- Ranking fields shown on the scanner's page (grade, rank among all scanned sites) are not in the API result; the layer weights on the page also differ from the API's `layers[].maxScore`.
