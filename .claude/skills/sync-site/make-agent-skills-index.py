#!/usr/bin/env python3
"""
make-agent-skills-index.py - writes /.well-known/agent-skills/index.json from the SKILL.md files beside it.

Format: Agent Skills Discovery index v0.2.0 (https://github.com/cloudflare/agent-skills-discovery-rfc):
{"$schema": ..., "skills": [{"name", "type": "skill-md", "description", "url", "digest": "sha256:<hex of the raw SKILL.md bytes>"}]}

The SKILL.md files are permanent repo files (a sync never touches them); this script only derives the index and its
digests from them, so an edited skill can never leave a stale digest. Idempotent. Run by deploy.sh; with --check it
writes nothing and exits 1 when index.json is out of date or a skill breaks a rule (used by verify.sh).
"""
import hashlib, json, os, re, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
ROOT = os.path.join(REPO, ".well-known", "agent-skills")
SCHEMA = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def frontmatter(raw):
    m = re.match(r"---\n(.*?)\n---\n", raw, re.S)
    if not m:
        raise ValueError("no YAML frontmatter")
    out = {}
    for line in m.group(1).split("\n"):
        k, _, v = line.partition(":")
        out[k.strip()] = v.strip()
    return out


def build():
    skills = []
    for d in sorted(os.listdir(ROOT)):
        p = os.path.join(ROOT, d, "SKILL.md")
        if not os.path.isfile(p):
            continue
        data = open(p, "rb").read()
        fm = frontmatter(data.decode("utf-8"))
        name, desc = fm.get("name", ""), fm.get("description", "")
        if name != d or not NAME.match(name) or len(name) > 64:
            raise ValueError("%s: name must equal the folder and be lowercase letters, digits and single hyphens (max 64)" % d)
        if not desc or len(desc) > 1024:
            raise ValueError("%s: description is required and at most 1024 characters" % d)
        skills.append({"name": name, "type": "skill-md", "description": desc, "url": "/.well-known/agent-skills/%s/SKILL.md" % name,
                       "digest": "sha256:" + hashlib.sha256(data).hexdigest()})
    if not skills:
        raise ValueError("no skill found")
    return json.dumps({"$schema": SCHEMA, "skills": skills}, indent=2, ensure_ascii=False) + "\n"


def check_ard():
    """ard.json (Agentic Resource Discovery catalog): valid shape, urn:air identifiers, every local url resolves to a file."""
    path = os.path.join(REPO, ".well-known", "ard.json")
    try:
        d = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("  BAD: .well-known/ard.json unreadable: %s" % e); return 1
    bad = []
    seen = set()
    for i, e in enumerate(d.get("entries", [])):
        tag = "entry %d" % i
        ident = e.get("identifier", "")
        if not re.match(r"^urn:air:[a-z0-9.-]+:[^:\s]+(:[^:\s]+)?$", ident) or ident in seen:
            bad.append("%s: identifier must be a unique lowercase urn:air:<host>:<name>[:<kind>]" % tag)
        seen.add(ident)
        if not e.get("type"):
            bad.append("%s: type is required" % tag)
        if ("url" in e) == ("data" in e):
            bad.append("%s: exactly one of url or data" % tag)
        if not 2 <= len(e.get("representativeQueries", [])) <= 5:
            bad.append("%s: 2 to 5 representativeQueries" % tag)
        m = re.match(r"^https://gregory-renard\.com(/[^?#]*)$", e.get("url", ""))
        if "url" in e and m and not os.path.isfile(os.path.join(REPO, m.group(1).lstrip("/"))):
            bad.append("%s: %s does not exist in the repo" % (tag, m.group(1)))
    if not d.get("entries"):
        bad.append("no entries")
    for b in bad:
        print("  BAD: ard.json %s" % b)
    if not bad:
        print("  ok: ard.json valid (%d entries, local urls resolve)" % len(d["entries"]))
    return 1 if bad else 0


def main():
    try:
        want = build()
    except ValueError as e:
        print("  BAD: agent skills: %s" % e); return 1
    path = os.path.join(ROOT, "index.json")
    have = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if "--check" in sys.argv:
        rc = check_ard()
        if have == want:
            print("  ok: agent-skills index.json up to date (%d skills)" % len(json.loads(want)["skills"])); return rc
        print("  BAD: .well-known/agent-skills/index.json is missing or out of date: run make-agent-skills-index.py"); return 1
    if have != want:
        open(path, "w", encoding="utf-8", newline="").write(want)
    print("agent-skills index: %d skills" % len(json.loads(want)["skills"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
