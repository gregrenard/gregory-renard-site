# Instructions for coding agents

This repository is the **deployed output** of gregory-renard.com, not where its content is written.

- Page content lives in a design tool and is pulled into this repository by the scripts in `.claude/skills/sync-site/`. A page file edited here is overwritten by the next sync. Change **deploy behaviour** in those scripts, and change **content** in the design source.
- Every transform is a script run by `deploy.sh`; generated files (Markdown twins, lower-case aliases, section and French `llms.txt`, the schema feed, `ask-prompts.js`, the Agent Skills index) are rebuilt on each run. Do not hand-edit them.
- Permanent files that no sync touches: `404.html`, `CNAME`, `robots.txt`, `llms.txt`, `webmcp.js`, `pricing.md`, `ask-gregory.md`, `.nojekyll`, and everything under `.well-known/` except the generated `index.json`.
- Before committing, run `bash .claude/skills/sync-site/verify.sh`. It must end with "all checks passed".

## Facts

- Never invent a fact, a client, a price or a date. The facts file `ask-gregory.md`, `llms.txt`, `pricing.md` and the Privacy page must say the same thing as the site, and the Privacy page must match what the code actually does (no analytics or cookies; two local-storage keys; Google Fonts; contact messages posted to a Google Apps Script).
- The site has no API, no sign-in and no checkout. Do not publish metadata for things it does not have.
- Prices are not published; do not add any.

## Conventions

- Everything written in the repository (commit messages, comments, docs) is in English. Commit messages explain what was wrong, why this fix, the numbers, and what was checked.
- The contact form posts to a Google Apps Script; the Ask your AI buttons send nothing to this site. Keep both true.
- In-page tools for browser agents are registered by `webmcp.js`. They may only do what a visitor can do by hand, and the contact tool must only fill the form, never send it.
