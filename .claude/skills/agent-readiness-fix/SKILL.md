---
name: agent-readiness-fix
description: Raise a website's agent-readiness score as far as its type allows, as a loop (scan, classify, fix, verify, rescan, stop at the ceiling). Use when someone shares an agent-readiness score or a list of failing checks, asks how to make a site easier for AI agents to read and use, or wants to gate publication on it. Sorts every failing check by what it takes (static files, an owner decision, a listing elsewhere, a server, a product), refuses to fake what the site's type cannot have (checkout, OAuth, an MCP server), fixes the rest, and records before and after.
---

# Agent-readiness fix loop

A scan scores how well AI agents can discover, access and use a site. Many failing checks cannot honestly be fixed on a given site: a personal site has no checkout and no API. The job is to reach the **ceiling for that type of site**, not 100.

Script (standard library only, run from the site's repository): `python3 <this skill>/scripts/agent_readiness.py ...`. Results are kept in `./.readiness/` or in the file named by `READINESS_LEDGER`.

## 1. Pick the site type (ask only if it is unclear)

`static-person` (personal or consulting site on a static host), `static-business`, `saas-api` (a product with an API and sign-in), `store`. The type decides which checks are out of reach.

## 2. The loop

1. **Plan.** `agent_readiness.py plan DOMAIN --archetype TYPE` (add `--json` for a machine). It reads the live scan and sorts every failing check:
   - **do now**: static files and markup the site owns.
   - **ask the owner**: a price, an address, legal text, a decision. Never invent any.
   - **needs the owner's go**: a listing or submission on someone else's service.
   - **blocked by type**: needs a server, an API, sign-in or checkout the site does not have. Say so; do not fake it.
   - **hygiene**: good practice the scanner does not score (one `<h1>`, a `<main>` landmark, no duplicate JSON-LD). Shown, never blocks the loop.
   - **unclassified**: a check this script does not know yet. Read its `details` and `recommendation`, classify it, and tell the user.
   It prints the ceiling reachable from "do now" alone and with the owner's answers.
2. **Fix** the "do now" list, biggest estimated gain first. Recipes and exact formats: `reference.md`. If the site is generated (a design tool, a static-site build), put the work in the build or deploy step, not in generated pages that the next sync overwrites.
3. **Check before publishing.** `agent_readiness.py lint SITE_DIR --archetype TYPE --strict` is offline: same check ids, exit 0 when nothing is left to do now, 3 while something is, 1 on a failure. Run the site's own tests too. For any script that talks to a browser API, test in a real browser with stand-ins for the API.
4. **Publish only on the owner's explicit go** (commit locally, show the diff, wait). The scan only sees live sites.
5. **Rescan.** `plan DOMAIN --archetype TYPE --rescan`, then `compare DOMAIN`. If points did not move, read that check's `details` in the saved snapshot before changing anything else.
6. **Stop** when `plan` says `converged: true` (nothing left to do now, nothing unclassified), or after **three consecutive attempts that each changed something real and left the score unchanged** (the owner's rule, 2026-12-30). An attempt that moves the score resets the count. Then ask the owner the "ask the owner" questions.
7. **Show the score at every iteration.** After each pass of steps 2 and 3, run `agent_readiness.py status DOMAIN --site SITE_DIR --archetype TYPE --iteration N` and give the user its line as it is: the **live score** (and the previous one), the **estimate for the unpublished work**, what is still to do now, the ceiling. The live score moves only after publication, so say which of the two numbers is which. Do this at iteration 0 (baseline) too.
8. **Report**: score before and after, what stayed out of reach and why, the questions for the owner.

## 3. The loop that learns (RSI)

The score is the reward. Each pass is an **attempt**: one real change, published, then measured by a *newer* scan. The outcome is written back so the next run (yours or someone else's) starts from what is known.

1. Read `knowledge/checks.json` first: it holds, per check, what fixed it, what is a false positive, what is stuck, what is out of reach for a static site, and general lessons. `plan` already files stuck and false-positive checks under **known limit**: do not retry them without a new idea.
2. `agent_readiness.py rsi begin DOMAIN --change "what you changed" --targets id1,id2` records the baseline score before you publish.
3. Verify, commit, push, wait for the host, then get a scan **newer than the baseline** (the scan endpoint can return the previous scan for a while; the scanner page's Rescan link forces one).
4. `agent_readiness.py rsi end DOMAIN` measures the delta, writes the outcome into the knowledge base (solved, still failing, stuck after two attempts, solved but worth zero points) and prints the plateau count.
5. `rsi status DOMAIN` gives the verdict: **CONTINUE**, or **STOP after three consecutive attempts that left the score unchanged**. An attempt that moves the score resets the count.
6. Between attempts, pick the next experiment from the highest estimated gain that is not a known limit; when nothing has a gain, try the cheapest unexplored check or a different mechanism for a stuck one. Add a general lesson to `_lessons` whenever the scanner surprised you. The knowledge file is part of the skill: share it, and merge other people's.

## 4. Autonomous mode

When the owner has said the loop may run on its own for a given repository (for example: "what you detect, you fix automatically, and you can push to the repo"; record the authorisation and its scope in memory), do not stop to ask between iterations: fix every do-now item, run the site's own checks and `lint --strict`, commit with a full message (what was wrong, why this fix, numbers, what was checked), push to **that repository only**, wait for the host to build, probe the live files, `plan --rescan`, show the scoreboard, and go round again until `converged`, or three consecutive attempts with an unchanged score. Autonomy covers fixing and pushing; it does not lift the rules below. Chain the push after the verification with `&&` so a failing check can never be pushed.

## 5. Rules that keep it honest

- Never invent a price, an address, a client or a capability. A **privacy page** may be written when the owner delegates it, but only from facts read in the site's own code (trackers, cookies, storage keys, third-party hosts, where forms post), with the two commitments that are the owner's (retention, deletion on request) flagged in the report; `lint` checks that the page exists, has 500+ characters, mentions every data flow it detects, and does not deny one that exists (`privacy-claims-match`). A pricing page with no price earns nothing and misleads.
- Tools registered for agents (WebMCP) and skills published for agents must describe things that exist, and must only do what a visitor can already do by hand. Nothing is ever sent, bought or posted on a visitor's behalf: a contact tool fills the form and the person sends it.
- Do not publish metadata for something the site does not have (OAuth endpoints, an MCP server card, an agent card) to gain points.
- Submissions, listings, sign-ups and forms that send an email (including "get the report by email" boxes on scanner sites) need the owner's explicit go. Do not sign in or create accounts on the owner's behalf.
- If the owner wants the scanner's name kept off the public site, keep it out of every public file, comment and commit message.
- Do not run a third-party package from the network (for example a scanner's `npx` CLI) without telling the owner what it is; the API gives the same data.

## 6. API in one paragraph

`GET <api>/score/<domain>` returns the cached scan: `score`, `grade`, `layers[]` each with `checks[]` (`id`, `status` pass|warning|fail|na, `score`, `maxScore`, `details`, `recommendation`, `estScoreGain`, `tier`: required|recommended|emerging). `POST <api>/scan` with `{"url": "<domain>"}` asks for a fresh scan. `estScoreGain` is the scanner's estimate in overall points and is 0 for "emerging" checks, so those cost nothing to skip. Scoring changes over time (`scoringRevision`): compare scores only within the same revision.

The scanner is not named here: set `READINESS_API` to its API base URL (or `{"api": "<url>"}` in `<data folder>/config.json`, kept with the target site and git-ignored). Any scanner that returns the JSON shape above works.
