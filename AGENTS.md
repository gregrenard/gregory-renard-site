# Instructions for coding agents

This repository is the **deployed output** of a website, not where its content is written.

- Page content lives in a design tool and is pulled into this repository by the scripts in `.claude/skills/sync-site/`. A page file edited here is overwritten by the next sync. Change **deploy behaviour** in those scripts, and **content** in the design source.
- Every transform is a script run by `deploy.sh`. Generated files (Markdown twins of the pages, lower-case address aliases, section and language `llms.txt`, the schema feed, the assistant-prompt script, the Agent Skills index) are rebuilt on each run: do not hand-edit them.
- Permanent files that no sync touches: the 404 page, the custom-domain file, `robots.txt`, `llms.txt`, the in-page tools script, `pricing.md`, the facts file, `.nojekyll`, the hand-made redirect stubs, and everything under `.well-known/` except the generated index.
- Before committing, run `bash .claude/skills/sync-site/verify.sh`. It must end with "all checks passed". Chain publishing after it with `&&`.

## Facts

- Never invent a fact, a client, a price or a date. The facts file, `llms.txt`, `pricing.md` and the privacy notice must say the same thing as the site, and the privacy notice must match what the code actually does (trackers, cookies, storage keys, third-party hosts, where forms post).
- The site has no API, no sign-in and no checkout. Do not publish metadata for things it does not have.
- Prices are not published; do not add any.

## Conventions

- Everything written in the repository (commit messages, comments, docs) is in English. Commit messages explain what was wrong, why this fix, the numbers, and what was checked.
- Forms post to a third-party endpoint; assistant buttons send nothing to this site. Keep both true.
- In-page tools for browser agents may only do what a visitor can do by hand, and the contact tool must only fill the form, never send it.
- Hosting publishes every folder of this repository, hidden ones included: do not put tooling or notes that must stay private in it.

## Making a site easier for agents

The principles behind the generated files (readable without scripts, a plain-text twin of every page, one index and one facts file that agree, discovery files only for what exists, honest in-page tools, trust pages written from what the code does, tolerant addresses, a measured loop that stops after three flat attempts) are written up in general terms in the README section "Agent-readiness layer". The measured loop that applies them is the skill in `.claude/skills/agent-readiness-fix/`: read its README and `PRINCIPLES.md` before changing any generated file.
