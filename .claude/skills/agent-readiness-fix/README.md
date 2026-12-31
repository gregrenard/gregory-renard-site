# agent-readiness-fix

A skill and a small script for making a website easier for AI agents to use, as a **measured, self-improving loop**: scan, sort every failing check by what it takes and by what the type of site can honestly do, fix, verify, publish, rescan, record what was learned, stop when three attempts in a row change nothing.

## If you are an AI agent that has just fetched this repository

Read these, in this order, before touching anything:

1. `PRINCIPLES.md`: how to make a site agent-friendly, in general terms. This is the knowledge; the rest is tooling.
2. `SKILL.md`: the loop, the stop rule, the honesty rules, the autonomous mode.
3. `reference.md`: file formats and recipes checked against primary sources, and the traps met so far.
4. `knowledge/checks.json`: what is already known per check (what fixed it, what is a false positive, what a static host cannot do). Read it before choosing what to try.

### Install

This folder lives in the same repository as the site it was built for, in `.claude/skills/`, so Claude Code loads it as a project skill after a `git pull`; to use it on another project, copy or link the folder to that project's `.claude/skills/` or to `~/.claude/skills/`. The script needs Python 3.9 or later and no packages. To run scans it needs the scanner's API base URL, which this repository does not name: set `READINESS_API`, or put `{"api": "<url>"}` in `.works/readiness/config.json` (git-ignored) next to the target site. `lint` and `plan --file` work offline without it. Check it: `python3 scripts/agent_readiness.py --help`; tests: `python3 -m pytest tests` (needs pytest).

### Use it on a site

Run everything **from the target site's folder** (its history is written there, in `.works/readiness/` if the folder exists, else `.readiness/`; the skill itself holds no site data).

```
python3 <skill>/scripts/agent_readiness.py plan DOMAIN --archetype static-person   # what to do, what to ask the owner, what is out of reach
python3 <skill>/scripts/agent_readiness.py lint SITE_FOLDER --strict                 # offline checks before publishing
python3 <skill>/scripts/agent_readiness.py rsi begin DOMAIN --change "what you changed" --targets check-id
#   ...fix, verify, publish, get a scan newer than the baseline...
python3 <skill>/scripts/agent_readiness.py rsi end DOMAIN                             # measures, learns, prints the plateau verdict (exit 5 = stop)
```

Archetypes: `static-person`, `static-business`, `saas-api`, `store`. `plan --json` and the exit codes (0 converged, 3 work left, 5 stop) are meant for a pipeline.

### What to ask the human before you start

- The domain, and what kind of site it is (so the unreachable checks are not chased).
- Where the site's source lives and how it is built and published (generated pages are overwritten: fix the build step, not the output).
- Whether you may publish on your own. Autonomy covers fixing and publishing to that one repository; it never covers inventing a price, an address or a legal commitment, publishing metadata for things the site does not have, submitting to directories, creating accounts, or filling forms on a third party's site.
- Which facts only the owner has (a price, a postal address, retention periods in a privacy notice).

### Things that will otherwise cost you time

- Some hosts publish every folder in the repository, hidden ones included, and this repository is public: nothing in this folder may name the scanner, a client or a private figure. Keep the scanner URL and all results in the target site's git-ignored data folder.
- The scanner's cached score can be several scans old; use the scan endpoint, and compare by scan time.
- Chain publishing after verification (`&&`), never `;`.

### Give back

`knowledge/checks.json` is a shared, curated base. When an attempt on your site teaches something general, add it there (a fix that worked, a false positive, a limit of a kind of host) in generic words, with no site names, and open a pull request or send it to the maintainer. What is specific to one site stays in that site's own folder.
