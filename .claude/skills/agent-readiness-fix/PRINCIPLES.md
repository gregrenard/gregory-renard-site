# Principles: making a website easy for AI agents to use

These hold for any site. They are what the tools in this repository measure and what the fixes apply. Nothing here depends on a particular site, host or scanner.

## 1. Be readable without running anything

- The answer must be in the initial HTML: real text, one clear heading, headings in order. Page weight that is not content (scripts, inline data, long attributes) lowers the share of text and hides it.
- Keep text that reads like an instruction to an AI out of the HTML (long prompts inside links or attributes look like injected instructions to an agent that reads the page). Put it in a script that builds the link when it is used.
- Give every page a plain Markdown twin (add `.md` to the address), advertise it with `<link rel="alternate" type="text/markdown">`, and give the home page one too.

## 2. Tell agents where things are, once

- One index file for agents (`llms.txt`): a one-line summary, one line per page, **when to use the site and when not to**, and where the sourced facts live. Add small indexes for sections or languages when the site is large or multilingual.
- One sourced facts file in plain Markdown. Everything else (index, structured data, catalogs, tools) must agree with it; when a fact changes, change it in one place.
- Structured data (JSON-LD) once per entity, no duplicate blocks, with contact details and locations only where they are published.

## 3. Publish discovery files only for what you have

- A skills index (a list of the instruction files agents can load, each with a name, a description and a content digest) and a resource catalog (a list of resources with identifiers, media types and example queries) are honest on any site that has facts and guidance to offer.
- Never publish metadata for something that does not exist: an authorisation server, a tool server or an agent card for a site with no API, no sign-in and no agent is false, and agents will act on it.
- Generate every index from the files it describes, digests included, so it cannot go stale.

## 4. Tools inside the page (browser agent APIs)

- Offer only what a visitor can already do by hand: read, list, navigate, fill a form. Never send, buy, post or delete for the visitor; a contact tool fills the form and the person sends it.
- The API names are still moving: detect every entry point in use, adapt the argument and return shapes, do nothing when none exists, and never let an error from the API break the page.
- Declare honest hints (read-only or not, whether the output can contain other people's text) in each tool's own definition; name tools with a verb.

## 5. Trust pages that tell the truth

- A real about page, a real contact page and a real privacy notice, each with enough text to be read.
- The privacy notice is written from what the code does (trackers, cookies, storage keys, third-party hosts, where forms post) and checked against it. It must neither omit a data flow that exists nor deny one that does. Commitments that only the owner can make (retention, deletion on request) are the owner's to confirm.

## 6. Addresses agents will try

- Agents normalise addresses (lower case, trailing slash, `/about`, `/privacy`, `/pricing`). Answer the likely probes with real content, not a bare redirect and never a 404. On a case-insensitive file system, create the lower-case variants as folders, not as files.
- Keep real 404 status codes for things that do not exist.

## 7. Say plainly what you do not publish

- If there is no price, say so in a plain file, and say how the work is structured and how to ask. Never invent a figure to satisfy a checker; a number only counts if it is real.
- Do not claim capabilities, clients or results that the facts file does not state.

## 8. Know the ceiling of your hosting and your site type

- A static host cannot vary a response by request header, set arbitrary response headers or serve a different error body to agents. Checks that need that are out of reach; record them as limits instead of faking them.
- Hosting quirks cost points silently: dot-folders skipped by a default build, case-sensitive paths, caching of scans. Probe the live files after every publish.
- A content site has no checkout, API or sign-in; a product site does. The achievable ceiling depends on the type of site, so measure against that ceiling, not against 100.

## 9. Work as a measured loop

- Change one thing, publish, measure with a scan newer than the change, record the result, and learn from it. The headline score is a rounded integer: a gain inside a layer is still progress.
- Stop after three consecutive attempts that change nothing. Keep what each attempt taught, including the failures and the false positives, and do not retry a limit without a new idea.
- Never push past a failing verification. Chain publish after check.
