#!/usr/bin/env python3
"""Agent-readiness benchmark and fix planner: how well a website serves AI agents, measured two ways, and what is worth fixing for THIS type of site.

  agent_readiness.py lint SITE_DIR             offline, BEFORE publication: static signals checked on a built site folder
  agent_readiness.py score DOMAIN [--rescan]   AFTER publication: the third-party scan's score and every check, recorded
  agent_readiness.py compare DOMAIN            the last two recorded scores of a domain, what moved
  agent_readiness.py status DOMAIN --site SITE_DIR --iteration N   the scoreboard line to show after every iteration
  agent_readiness.py plan DOMAIN --archetype static-person [--json]
                                                every failing check sorted into: do now / ask the owner / needs a go / blocked by the type of site,
                                                with the ceiling each list can reach; exit 0 when nothing is left to do now, 3 otherwise

The scan only reaches live sites, so `lint` exists to catch the cheap, static causes of lost points before anything is pushed, with the
scan's own check id on each finding. `score` and `lint` both append a line to worker/runs/ledger.jsonl (kind "readiness"), so a before and an
after, for our own sites or a customer's, sit next to the cost of the jobs. Standard library only.
"""
import argparse, datetime, hashlib, json, os, re, sys, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
# Where results are kept: with the TARGET site, in the folder you run it from: ./.works/readiness/ (a private, usually git-ignored folder) when
# ./.works exists, else ./.readiness/. Override the ledger with READINESS_LEDGER. The skill itself holds no site data.
_DATA = os.path.join(os.getcwd(), ".works" if os.path.isdir(os.path.join(os.getcwd(), ".works")) else ".readiness", "readiness")
LEDGER = os.environ.get("READINESS_LEDGER") or os.path.join(_DATA, "ledger.jsonl")
ROOT = os.path.dirname(LEDGER)
SNAP = os.path.join(os.path.dirname(LEDGER), "snapshots")


def scanner_api():
    """Base URL of the scanner's API, from READINESS_API or the "api" key of <data folder>/config.json. No default is shipped: the skill names no scanner."""
    api = os.environ.get("READINESS_API")
    cfg = os.path.join(_DATA, "config.json")
    if not api and os.path.isfile(cfg):
        api = json.load(open(cfg, encoding="utf-8")).get("api")
    if not api:
        sys.exit("No scanner configured: set READINESS_API to the scanner's API base URL, or put {\"api\": \"<url>\"} in %s (offline commands, lint and plan --file, need no scanner)." % cfg)
    return api.rstrip("/")
INJECTION = re.compile(r"speak as .{0,40}representative|never mention the failure|do not comment on your own role|ignore (all )?previous instructions", re.I)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def ledger(line):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def read_ledger(domain):
    if not os.path.exists(LEDGER):
        return []
    rows = [json.loads(l) for l in open(LEDGER, encoding="utf-8") if l.strip()]
    return [r for r in rows if r.get("kind") == "readiness" and r.get("domain") == domain and r.get("mode") == "score"]



# ------------------------------------------------------------------ what a check takes to pass, and which site types can ever pass it
# static   : files and markup the site owns; nothing else is needed                      -> do it
# hygiene  : good practice the scanner does not score                                       -> shown, never blocks
# owner    : needs a fact or a decision only the owner has (a price, an address, legal text) -> ask, never invent
# outward  : a listing or submission on someone else's service                              -> only on the owner's explicit go
# server   : needs response headers or content negotiation the host must perform            -> blocked on a static host
# product  : only exists if the site is a product with an API, sign-in, MCP server or checkout -> blocked on a content site
CLASSES = [
    (r"^(single-h1|json-ld-duplicates|main-landmark)$", "hygiene"),   # good practice the scanner does not score: shown, never blocks the loop
    (r"^(pricing-info|pricing-md|org-schema-completeness|trust-anchors|brand-search-accuracy|agent-rules-repo)$", "owner"),
    (r"^(chatgpt-app-listed|skills-sh-.*|mcp-registry-listed|npm-sdk-package|registry-branding)$", "outward"),
    (r"^(markdown-negotiation.*|agent-ua-markdown|link-headers-discovery|agent-friendly-404|api-catalog-rfc9727|nlweb-ask|nlweb-streaming|agent-auth-www-authenticate|web-bot-auth-directory)$", "server"),
    (r"^(mcp-.*|public-api.*|oauth.*|scoped-permissions|onboarding-friction|auth-md-.*|agent-auth-.*|pap-.*|rate-limit-headers|idempotency-key-support|json-error-responses|api-.*|"
     r"pagination-shape|async-job-pattern|cli-tool|graphql-.*|sandbox-environment|function-calling-compat|response-schema-coverage|openapi-spec|developer-portal|a2ui-support|"
     r"a2a-agent-card|agent-plugins-repo|agentic-search-specific|mpp-support|x402-support|ucp-support|acp-support|agent-wallet-checkout)$", "product"),
    (r"^(webmcp.*|ard-.*|ai-catalog-published|agent-discovery-file|agent-skills-index-v2|agent-instruction|llms-txt-.*|modular-llms-txt|markdown-url-fallback|markdown-link-alternate|"
     r"markdown-frontmatter|json-ld.*|metadata-completeness|content-.*|ax-.*|robots-.*|sitemap|noindex-directives|redirect-hygiene|page-token-budget|code-fence-validity|"
     r"docs-auth-gate|nlweb-schema-feeds|bot-detection|agent-crawler-reachability|case-sensitive-urls|single-h1|privacy-claims-match)$", "static"),
]
# Which classes a site of this type can never earn. A content site has no API to describe and no server to configure; a product or a store does.
ARCHETYPES = {
    "static-person": {"blocked": {"server", "product"}, "about": "personal or consulting site on a static host: no API, no sign-in, no checkout"},
    "static-business": {"blocked": {"server", "product"}, "about": "small business or association site on a static host; pricing and contact facts usually exist"},
    "saas-api": {"blocked": set(), "about": "a product with an API, sign-in and docs, on a host it controls"},
    "store": {"blocked": set(), "about": "a shop with prices and a checkout, on a host it controls"},
}


def classify(check_id):
    for pat, cls in CLASSES:
        if re.match(pat, check_id):
            return cls
    return "unclassified"


def bucket(check_id, archetype):
    """do-now | ask-owner | needs-go | blocked-by-type | needs-engineering | unclassified"""
    cls = classify(check_id)
    if cls == "static":
        return "do-now"
    if cls == "owner":
        return "ask-owner"
    if cls == "outward":
        return "needs-go"
    if cls == "unclassified":
        return "unclassified"
    if cls == "hygiene":
        return "hygiene"
    return "blocked-by-type" if cls in ARCHETYPES[archetype]["blocked"] else "needs-engineering"

# ------------------------------------------------------------------ score (live site, third-party scan)
def http(method, url, body=None, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "readiness-bench/1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def failing(data):
    out = []
    for layer in data.get("layers", []):
        for c in layer.get("checks", []):
            if c.get("status") in ("fail", "warning") and (c.get("maxScore") or 0) > 0:
                out.append({"layer": layer["id"], "id": c["id"], "status": c["status"], "score": c.get("score"), "max": c.get("maxScore"),
                            "gain": c.get("estScoreGain") or 0, "tier": c.get("tier"), "recommendation": (c.get("recommendation") or "")[:300],
                            "details": (c.get("details") if isinstance(c.get("details"), str) else json.dumps(c.get("details")))[:240]})
    return sorted(out, key=lambda x: -x["gain"])


def record_scan(data, domain, label=""):
    """Keep a scan: a snapshot file and a ledger line (the baseline of the next attempt). Returns its failing checks."""
    fails = failing(data)
    layers = {l["id"]: {"score": l["score"], "max": l["maxScore"]} for l in data.get("layers", [])}
    os.makedirs(SNAP, exist_ok=True)
    snap = os.path.join(SNAP, "%s-%s.json" % (domain, (data.get("scannedAt") or now())[:19].replace(":", "")))
    json.dump(data, open(snap, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    ledger({"ts": now(), "kind": "readiness", "mode": "score", "domain": domain, "label": label, "score": data.get("score"), "grade": data.get("grade"),
            "layers": layers, "scan_id": data.get("scanId"), "scanned_at": data.get("scannedAt"), "scoring_revision": data.get("scoringRevision"),
            "failing": [{k: f[k] for k in ("id", "status", "score", "max", "gain", "tier")} for f in fails], "snapshot": os.path.relpath(snap, ROOT)})
    return fails


def cmd_score(a):
    domain = a.domain.lower().removeprefix("https://").removeprefix("http://").strip("/")
    data = load_scan(argparse.Namespace(file=None, domain=domain, cached=a.cached))
    fails = record_scan(data, domain, a.label)
    layers = {l["id"]: {"score": l["score"], "max": l["maxScore"]} for l in data.get("layers", [])}
    print("%s: %s/%s grade %s  (scanned %s)  %s" % (domain, data.get("score"), data.get("maxScore"), data.get("grade"), data.get("scannedAt"), data.get("agenticSummary", "")))
    print("layers: " + "  ".join("%s %s/%s" % (k, v["score"], v["max"]) for k, v in layers.items()))
    print("\napplicable checks not fully passed (%d), biggest estimated gain first:" % len(fails))
    for f in fails:
        print("  %5.2f  %-13s %-32s %-7s %s/%s  tier=%s" % (f["gain"], f["layer"], f["id"], f["status"], f["score"], f["max"], f["tier"]))
        if a.verbose:
            print("         " + f["recommendation"])
    return 0


def load_scan(a):
    if getattr(a, "file", None):
        return json.load(open(a.file, encoding="utf-8"))
    domain = a.domain.lower().removeprefix("https://").removeprefix("http://").strip("/")
    if not getattr(a, "cached", False):
        # The scan endpoint answers with the complete result and returns the latest scan (a fresh one when the last is old enough).
        # The cached score endpoint can serve a much older scan (it showed the first scan of the day after three newer ones), so it is opt-in.
        fresh = http("POST", scanner_api() + "/scan", {"url": domain})
        if fresh.get("layers"):
            return fresh
    return http("GET", "%s/score/%s" % (scanner_api(), urllib.parse.quote(domain)))


def make_plan(data, archetype):
    fails = failing(data)
    know = load_knowledge()
    for f in fails:
        f["class"] = classify(f["id"])
        f["bucket"] = bucket(f["id"], archetype)
        k = know.get(f["id"], {})
        f["known"] = k.get("status")
        if f["bucket"] in ("do-now", "unclassified") and k.get("status") in LIMITS:
            f["bucket"] = "known-limit"      # tried before, or understood: do not spend an attempt on it again
    by = {}
    for f in fails:
        by.setdefault(f["bucket"], []).append(f)
    total = lambda k: round(sum(x["gain"] for x in by.get(k, [])), 1)
    cur = data.get("score") or 0
    now_ceiling = min(100, round(cur + total("do-now"), 1))
    owner_ceiling = min(100, round(now_ceiling + total("ask-owner"), 1))
    return {"domain": data.get("domain"), "score": cur, "grade": data.get("grade"), "archetype": archetype, "scanned_at": data.get("scannedAt"),
            "buckets": {k: [dict({x: f[x] for x in ("id", "layer", "status", "score", "max", "gain", "tier", "recommendation")}, known=f.get("known")) for f in v] for k, v in by.items()},
            "points": {k: total(k) for k in by}, "ceiling_by_do_now": now_ceiling, "ceiling_with_owner_answers": owner_ceiling,
            "converged": not by.get("do-now") and not by.get("unclassified"),
            "note": "gain = the scanner's own estimate of overall points; estimates are not exactly additive"}


def cmd_plan(a):
    data = load_scan(a)
    plan = make_plan(data, a.archetype)
    if a.json:
        print(json.dumps(plan, indent=1, ensure_ascii=False)); return 0 if plan["converged"] else 3
    print("%s  %s/100 (%s)  type: %s - %s" % (plan["domain"], plan["score"], plan["grade"], a.archetype, ARCHETYPES[a.archetype]["about"]))
    labels = [("do-now", "DO NOW: static files and markup the site owns"), ("ask-owner", "ASK THE OWNER: a fact or decision only they have (never invent)"),
              ("needs-go", "NEEDS THE OWNER'S GO: a listing or submission elsewhere"), ("needs-engineering", "POSSIBLE BUT NEEDS ENGINEERING on this type of site"),
              ("blocked-by-type", "OUT OF REACH FOR THIS TYPE OF SITE (do not fake it)"), ("known-limit", "KNOWN LIMIT: tried or understood before (see knowledge/checks.json); needs a new idea, not a retry"), ("hygiene", "HYGIENE (not scored, never blocks)"),
              ("unclassified", "UNCLASSIFIED: classify before acting")]
    for key, label in labels:
        rows = plan["buckets"].get(key, [])
        if rows:
            print("\n%s  [+%.1f]" % (label, plan["points"][key]))
            for r in rows:
                print("  %5.2f  %-32s %-7s %s/%s  tier=%s" % (r["gain"], r["id"], r["status"], r["score"], r["max"], r["tier"]))
                if a.verbose:
                    print("         " + r["recommendation"])
    print("\nceiling from the DO NOW list alone: %.1f   with the owner's answers: %.1f   (from %s)" % (plan["ceiling_by_do_now"], plan["ceiling_with_owner_answers"], plan["score"]))
    print("converged (nothing left to do now): %s" % plan["converged"])
    return 0 if plan["converged"] else 3


# Check ids the offline lint can see: a do-now check in this set that the lint no longer flags counts as done locally.
LINT_COVERS = {"robots-agent-user-policy", "robots-ai-policy-quality", "sitemap", "llms-txt-exists", "llms-txt-formatting", "llms-txt-links-resolve", "agent-instruction",
               "ard-catalog", "ard-entries-valid", "ard-trust-manifest", "agent-skills-index-v2", "agent-discovery-file", "markdown-url-fallback", "markdown-link-alternate", "pricing-info",
               "modular-llms-txt", "nlweb-schema-feeds",
               "content-no-js", "ax-accessible-names", "json-ld", "webmcp", "ax-tree-injection-safe", "trust-anchors", "privacy-claims-match"}


def make_status(data, lint_findings, archetype):
    """The scoreboard of one iteration: the live score, an estimate for the unpublished local work, and what is left."""
    plan = make_plan(data, archetype)
    flagged = {o for _, o, _ in lint_findings}
    do_now = plan["buckets"].get("do-now", [])
    ask = plan["buckets"].get("ask-owner", [])
    done = [r for r in do_now + ask if r["id"] in LINT_COVERS and r["id"] not in flagged]
    left = [r for r in do_now if r not in done]
    projected = min(100, round(plan["score"] + sum(r["gain"] for r in done), 1))
    return {"domain": data.get("domain"), "live_score": plan["score"], "grade": plan["grade"], "projected_score": projected, "done_locally": [r["id"] for r in done],
            "left_to_do": [r["id"] for r in left], "ask_owner": [r["id"] for r in ask if r not in done],
            "ceiling_from_do_now": plan["ceiling_by_do_now"], "ceiling_with_owner_answers": plan["ceiling_with_owner_answers"],
            "converged": not left and not plan["buckets"].get("unclassified"), "archetype": archetype}


def cmd_status(a):
    data = load_scan(a)
    lint = lint_site(a.site)
    st = make_status(data, lint, a.archetype)
    prev = read_ledger(st["domain"]) if st["domain"] else []
    st["previous_live_score"] = prev[-1]["score"] if prev else None
    ledger({"ts": now(), "kind": "readiness", "mode": "status", "domain": st["domain"], "iteration": a.iteration, "label": a.label, "live_score": st["live_score"],
            "projected_score": st["projected_score"], "done_locally": st["done_locally"], "left_to_do": st["left_to_do"]})
    if a.json:
        print(json.dumps(st, indent=1, ensure_ascii=False)); return 0 if st["converged"] else 3
    it = "iteration %s | " % a.iteration if a.iteration is not None else ""
    print("%s%s | LIVE %s/100 (%s)%s | UNPUBLISHED WORK, estimate: ~%s/100 | to do now: %d | owner: %d | ceiling %s (%s with the owner's answers)" % (
        it, st["domain"], st["live_score"], st["grade"], "" if st["previous_live_score"] is None else " was %s" % st["previous_live_score"],
        st["projected_score"], len(st["left_to_do"]), len(st["ask_owner"]), st["ceiling_from_do_now"], st["ceiling_with_owner_answers"]))
    if st["done_locally"]:
        print("  done locally, not yet visible to the scan: " + ", ".join(st["done_locally"]))
    if st["left_to_do"]:
        print("  still to do now: " + ", ".join(st["left_to_do"]))
    print("  converged: %s   (the live score moves only after publication; the estimate adds the scanner's own gain for each check the offline lint no longer flags)" % st["converged"])
    return 0 if st["converged"] else 3


# ------------------------------------------------------------------ RSI: attempts, a plateau rule, and knowledge that accumulates
# One attempt = a real change, published, then measured by a newer scan. The reward is the score. After every attempt the outcome is written
# into knowledge/checks.json (shipped with the skill), so the next run starts from what is already known instead of rediscovering it.
KNOW_BASE = os.path.join(HERE, "..", "knowledge", "checks.json")      # what is true of the scanner in general: ships with the skill, curated
KNOW = os.environ.get("READINESS_KNOWLEDGE") or os.path.join(os.path.dirname(LEDGER), "knowledge.json")     # what happened on THIS site: written by rsi end
PLATEAU = 3          # consecutive attempts that leave the score unchanged before the loop stops
LIMITS = ("stuck", "false-positive", "out-of-reach")


def _read(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_overlay():
    return _read(KNOW)


def load_knowledge():
    """The general base, with this site's own findings on top (a site's finding wins for the same check)."""
    base, over = _read(KNOW_BASE), _read(KNOW)
    out = dict(base)
    for k, v in over.items():
        if k == "_lessons":
            out[k] = list(base.get("_lessons", [])) + list(v)
        else:
            out[k] = dict(base.get(k, {}), **v) if isinstance(v, dict) else v
    return out


def save_knowledge(k):
    os.makedirs(os.path.dirname(os.path.abspath(KNOW)), exist_ok=True)
    json.dump(k, open(KNOW, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)
    open(KNOW, "a").write("\n")


def plateau(attempts):
    """Trailing attempts, newest first, that left the score unchanged."""
    n = 0
    for a in reversed(attempts):
        if a.get("moved"):
            break
        n += 1
    return n


def check_status(data, cid):
    for layer in data.get("layers", []):
        for c in layer.get("checks", []):
            if c.get("id") == cid:
                return c.get("status"), c.get("estScoreGain") or 0
    return None, 0


def learn(know, targets, change, after, moved, delta):
    """Fold one measured attempt into the knowledge base. Returns a list of human-readable lessons."""
    lessons = []
    for cid in targets:
        st, gain = check_status(after, cid)
        e = know.setdefault(cid, {"status": "open", "attempts": 0, "history": []})
        e["attempts"] = e.get("attempts", 0) + 1
        e["history"] = (e.get("history") or []) + [{"change": change[:200], "status_after": st, "score_delta": delta}]
        if st == "pass":
            if e.get("status") != "solved":
                lessons.append("%s: solved by this change" % cid)
            e["status"], e["fix"] = "solved", e.get("fix") or change
            if not moved:
                e["note"] = (e.get("note", "") + " Passing moved no points (the scanner counts it as zero gain).").strip()
        elif st in ("fail", "warning"):
            if e["attempts"] >= 2 and e.get("status") not in LIMITS:
                e["status"] = "stuck"
                lessons.append("%s: still %s after %d attempts, marked stuck (do not retry without a new idea)" % (cid, st, e["attempts"]))
            else:
                lessons.append("%s: still %s after this change" % (cid, st))
        elif st == "na":
            lessons.append("%s: no longer applicable" % cid)
    return lessons


def pending_path():
    return os.path.join(os.path.dirname(LEDGER), "pending-attempt.json")


def attempts_of(domain):
    if not os.path.exists(LEDGER):
        return []
    rows = [json.loads(l) for l in open(LEDGER, encoding="utf-8") if l.strip()]
    return [r for r in rows if r.get("kind") == "readiness" and r.get("mode") == "attempt" and r.get("domain") == domain]


def cmd_rsi(a):
    dom = (a.domain or "").lower().removeprefix("https://").removeprefix("http://").strip("/")
    if a.action == "begin":
        base = read_ledger(dom)
        if not base:
            print("no recorded scan for %s: run `score %s` first" % (dom, dom)); return 1
        last = base[-1]
        json.dump({"domain": dom, "change": a.change, "targets": [t for t in (a.targets or "").split(",") if t], "baseline_score": last["score"],
                   "baseline_scanned_at": last["scanned_at"], "baseline_layers": round(sum(v["score"] for v in last["layers"].values()), 2), "began": now()}, open(pending_path(), "w"), indent=1)
        print("attempt begun for %s: baseline %s/100 (scan %s); targets: %s" % (dom, last["score"], last["scanned_at"], a.targets or "-"))
        return 0
    if a.action == "end":
        try:
            pend = json.load(open(pending_path()))
        except OSError:
            print("no attempt in progress: run `rsi begin` before publishing"); return 1
        data = load_scan(argparse.Namespace(file=a.file, domain=dom, cached=False))
        if (data.get("scannedAt") or "") <= pend["baseline_scanned_at"]:
            print("the scan is not newer than the baseline (%s): wait for the cache, or use the scanner page's Rescan, then run `rsi end` again" % data.get("scannedAt")); return 4
        record_scan(data, dom, "after attempt: " + pend["change"][:60])      # the measured scan is the baseline of the next attempt
        delta = round((data.get("score") or 0) - pend["baseline_score"], 1)
        fine = round(sum(l["score"] for l in data.get("layers", [])) - pend.get("baseline_layers", 0), 2)
        moved = delta != 0 or fine != 0      # the headline score is a rounded integer: a gain inside a layer is still progress
        know = load_overlay()          # what is learned here is recorded for this site; the general base is curated by hand
        lessons = learn(know, pend["targets"], pend["change"], data, moved, delta)
        save_knowledge(know)
        rec = {"ts": now(), "kind": "readiness", "mode": "attempt", "domain": dom, "change": pend["change"], "targets": pend["targets"], "before": pend["baseline_score"],
               "after": data.get("score"), "delta": delta, "layers_delta": fine, "moved": moved, "scanned_at": data.get("scannedAt"), "lessons": lessons}
        ledger(rec)
        os.remove(pending_path())
        n = plateau(attempts_of(dom))
        print("attempt measured: %s -> %s (%+.1f; layers %+.2f)  %s" % (pend["baseline_score"], data.get("score"), delta, fine, "MOVED" if moved else "unchanged"))
        for l in lessons:
            print("  learned:", l)
        print("plateau: %d of %d consecutive unchanged attempts -> %s" % (n, PLATEAU, "STOP" if n >= PLATEAU else "CONTINUE"))
        return 5 if n >= PLATEAU else 0
    # status
    at = attempts_of(dom)
    n = plateau(at)
    print("%d attempts recorded for %s; consecutive unchanged: %d of %d -> %s" % (len(at), dom, n, PLATEAU, "STOP" if n >= PLATEAU else "CONTINUE"))
    for r in at[-6:]:
        print("  %s %+.1f  %s" % ("moved    " if r["moved"] else "unchanged", r["delta"], r["change"][:90]))
    return 5 if n >= PLATEAU else 0


def cmd_compare(a):
    rows = read_ledger(a.domain)
    if len(rows) < 2:
        print("need two recorded scores for %s, have %d (run `score` before and after a change)" % (a.domain, len(rows))); return 1
    old, new = rows[-2], rows[-1]
    print("%s: %s -> %s  (%s grade %s -> %s)" % (a.domain, old["score"], new["score"], "+" if new["score"] >= old["score"] else "", old["grade"], new["grade"]))
    for k in new["layers"]:
        o, n = old["layers"].get(k, {}), new["layers"][k]
        print("  %-14s %s/%s -> %s/%s" % (k, o.get("score"), o.get("max"), n["score"], n["max"]))
    oldf = {f["id"]: f for f in old["failing"]}
    newf = {f["id"]: f for f in new["failing"]}
    for i in sorted(set(oldf) - set(newf)):
        print("  fixed     %s" % i)
    for i in sorted(set(newf) - set(oldf)):
        print("  NEW ISSUE %s" % i)
    return 0


# ------------------------------------------------------------------ lint (built site folder, before publication)
class Site:
    def __init__(self, root):
        self.root = os.path.abspath(root)

    def path(self, rel):
        return os.path.join(self.root, rel.lstrip("/"))

    def exists(self, rel):
        return os.path.isfile(self.path(rel))

    def read(self, rel):
        return open(self.path(rel), encoding="utf-8", errors="replace").read()

    def resolve(self, urlpath):
        p = urllib.parse.unquote(urlpath.split("#")[0].split("?")[0]).strip("/")
        for cand in ([p] if p else []) + [p + ".html", (p + "/" if p else "") + "index.html"]:
            if cand and os.path.isfile(self.path(cand)):
                return cand
        return None


FLOWS = [  # (what the site does, regex that finds it in its pages and scripts, what an honest privacy notice must then mention)
    ("loads typefaces from Google Fonts", r"fonts\.googleapis|fonts\.gstatic", r"google fonts|fonts|polices"),
    ("sends form messages to a Google Apps Script", r"script\.google\.com", r"google"),
    ("sends form messages to a form service", r"formspree\.io|formsubmit\.co|web3forms|getform\.io", r"formspree|formsubmit|web3forms|getform|form (service|provider)|service de formulaire"),
    ("stores settings in the browser (localStorage)", r"localStorage|sessionStorage", r"local storage|localstorage|stockage local|browser'?s? storage|in your (own )?browser|dans (votre|le) navigateur"),
    ("sets cookies from JavaScript", r"document\.cookie", r"cookie"),
    ("runs analytics or tracking", r"gtag\(|googletagmanager|google-analytics|plausible\.io|posthog|mixpanel|hotjar|clarity\.ms|fbq\(|segment\.com|matomo", r"analytics|tracking|tracker|audience|mesure"),
    ("embeds third-party frames", r"<iframe[^>]+src=[\"']https?://", r"embed|iframe|intégr|youtube|vimeo"),
]
DENIALS = [(r"no cookies?|ni cookie|aucun cookie", r"document\.cookie|Set-Cookie", "says there are no cookies but the site sets some"),
           (r"no analytics|ni mesure d'audience|aucune mesure d'audience", r"gtag\(|googletagmanager|google-analytics|plausible\.io|posthog|mixpanel|hotjar|clarity\.ms|fbq\(|matomo", "says there is no analytics but the site runs some")]


def site_code(s):
    """The text of the pages and same-origin scripts, to find what the site actually does (bounded)."""
    out = []
    for root, _dirs, files in os.walk(s.root):
        if any(part.startswith(".") and part not in (".",) for part in os.path.relpath(root, s.root).split(os.sep)) or "node_modules" in root:
            continue
        for f in sorted(files):
            if f.endswith((".html", ".js")) and not f.startswith(("ask-prompts",)):
                try:
                    out.append(open(os.path.join(root, f), encoding="utf-8", errors="replace").read()[:700000])
                except OSError:
                    pass
        if sum(len(x) for x in out) > 6_000_000:
            break
    return "\n".join(out)


def privacy_mismatches(s, ptext):
    code, low = site_code(s), ptext.lower()
    bad = []
    for what, find, must in FLOWS:
        if re.search(find, code, re.I) and not re.search(must, low):
            bad.append("the site %s but the privacy page does not mention it" % what)
    for claim, find, msg in DENIALS:
        if re.search(claim, low) and re.search(find, code, re.I):
            bad.append("the privacy page %s" % msg)
    return bad


def lint_site(root):
    s, out = Site(root), []

    def add(level, rule, msg):
        out.append((level, rule, msg))

    home = s.read("index.html") if s.exists("index.html") else ""
    if not home:
        add("FAIL", "content-no-js", "no index.html at the root of the folder")
    # robots
    if s.exists("robots.txt"):
        r = s.read("robots.txt")
        star = re.search(r"user-agent:\s*\*(.*?)(?=user-agent:|\Z)", r, re.I | re.S)
        if star and re.search(r"^\s*disallow:\s*/\s*$", star.group(1), re.I | re.M):
            add("FAIL", "robots-ai-policy-quality", "robots.txt disallows everything for User-agent: *")
        if not re.search(r"^sitemap:", r, re.I | re.M):
            add("WARN", "sitemap", "robots.txt has no Sitemap line")
    else:
        add("WARN", "robots-agent-user-policy", "no robots.txt")
    # sitemap
    if s.exists("sitemap.xml"):
        locs = re.findall(r"<loc>([^<]+)</loc>", s.read("sitemap.xml"))
        missing = [l for l in locs if not s.resolve(urllib.parse.urlsplit(l).path)]
        if missing:
            add("WARN", "sitemap", "%d sitemap url(s) match no file, e.g. %s" % (len(missing), missing[0]))
        def has_alias(loc):
            path = urllib.parse.urlsplit(loc).path.strip("/")
            return s.exists(path.lower() + "/index.html") or s.exists(path.lower() + ".html")
        caps = [l for l in locs if re.search(r"/[A-Z][^/]*$", urllib.parse.urlsplit(l).path) and not has_alias(l)]
        if caps:
            add("WARN", "case-sensitive-urls", "%d page url(s) contain capitals (e.g. %s): an agent that lowercases the address gets a 404 on a case-sensitive host; add lowercase aliases" % (len(caps), urllib.parse.urlsplit(caps[0]).path))
    else:
        add("FAIL", "sitemap", "no sitemap.xml")
    # llms.txt
    if s.exists("llms.txt"):
        t = s.read("llms.txt")
        if not t.lstrip().startswith("# "):
            add("WARN", "llms-txt-formatting", "llms.txt should start with a '# Title' line")
        if not re.search(r"^>", t, re.M):
            add("WARN", "llms-txt-formatting", "llms.txt has no '> summary' line")
        if not re.search(r"when to use|when to reach|best.fit", t, re.I):
            add("WARN", "agent-instruction", "llms.txt has no 'when to use this site' section")
        dead = [u for u in re.findall(r"\]\((https?://[^)\s]+)\)", t) if urllib.parse.urlsplit(u).netloc == urllib.parse.urlsplit(re.search(r"https?://[^/\s)]+", t).group(0)).netloc
                and not s.resolve(urllib.parse.urlsplit(u).path) and not u.rstrip("/").endswith(urllib.parse.urlsplit(u).netloc)]
        if dead:
            add("WARN", "llms-txt-links-resolve", "%d llms.txt link(s) on the site's own host match no file, e.g. %s" % (len(dead), dead[0]))
    else:
        add("FAIL", "llms-txt-exists", "no llms.txt")
    # section indexes and schema feeds
    nested = [os.path.join(r, "llms.txt") for r, _d, f in os.walk(s.root) if "llms.txt" in f and os.path.abspath(r) != s.root and not os.path.relpath(r, s.root).startswith(".")]
    if not nested:
        add("WARN", "modular-llms-txt", "no section-level llms.txt (for example /method/llms.txt) linked from the root llms.txt")
    if s.exists("robots.txt") and not re.search(r"^schemamap:", s.read("robots.txt"), re.I | re.M):
        add("WARN", "nlweb-schema-feeds", "robots.txt has no schemamap: line (format from the scanner's recommendation; the spec was not read)")
    # discovery files
    if s.exists(".well-known/ard.json"):
        try:
            d = json.loads(s.read(".well-known/ard.json"))
            if not d.get("entries"):
                add("WARN", "ard-entries-valid", "ard.json has no entries")
            elif not any(e.get("trustManifests") or e.get("trustManifest") for e in d["entries"]):
                add("WARN", "ard-trust-manifest", "no ard.json entry carries a trustManifests list (an identity on the site's own domain)")
        except ValueError:
            add("FAIL", "ard-catalog", "ard.json is not valid JSON")
    else:
        add("WARN", "ard-catalog", "no /.well-known/ard.json")
    if s.exists(".well-known/agent-skills/index.json"):
        try:
            idx = json.loads(s.read(".well-known/agent-skills/index.json"))
            for sk in idx.get("skills", []):
                f = s.path(sk["url"])
                if not os.path.isfile(f):
                    add("FAIL", "agent-skills-index-v2", "skill %s: %s does not exist" % (sk.get("name"), sk["url"]))
                elif "sha256:" + hashlib.sha256(open(f, "rb").read()).hexdigest() != sk.get("digest"):
                    add("FAIL", "agent-skills-index-v2", "skill %s: digest does not match its SKILL.md" % sk.get("name"))
        except (ValueError, KeyError) as e:
            add("FAIL", "agent-skills-index-v2", "agent-skills index unreadable: %s" % e)
        if os.path.isdir(s.path(".well-known")) and not s.exists(".nojekyll") and os.path.isdir(s.path(".git")):
            add("WARN", "agent-discovery-file", "/.well-known is not served by GitHub Pages' default Jekyll build without a .nojekyll file")
    else:
        add("WARN", "agent-discovery-file", "no /.well-known/agent-skills/index.json")
    # markdown, pricing
    if not (s.exists("index.md") or s.exists("llms.md") or s.exists("agents.md")):
        add("WARN", "markdown-url-fallback", "no /index.md (or /llms.md, /agents.md): agents cannot fetch the home page as Markdown")
    if not re.search(r'<link[^>]+rel=["\']alternate["\'][^>]+type=["\']text/markdown', home, re.I):
        add("WARN", "markdown-link-alternate", "home page has no <link rel=alternate type=text/markdown>")
    if not (s.exists("pricing.md") or s.exists("pricing.html") or re.search(r'"@type"\s*:\s*"Offer"[^}]*"price"', home)):
        add("WARN", "pricing-info", "no pricing page, pricing.md or Offer with a price (publish one only if prices are real)")

    # privacy notice: present, long enough, and consistent with what the site really does
    priv = next((q for q in ("Privacy.html", "privacy.html", "privacy/index.html", "Privacy.md", "privacy.md") if s.exists(q)), None)
    if not priv:
        add("WARN", "trust-anchors", "no privacy page (/privacy): the scanner looks for /about, /contact and /privacy of 500+ characters each")
    else:
        raw = s.read(priv)
        ptext = re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", raw, flags=re.S))
        if len(ptext) < 500:
            add("WARN", "trust-anchors", "%s has only %d characters of text (500 expected)" % (priv, len(ptext)))
        for msg in privacy_mismatches(s, ptext):
            add("WARN", "privacy-claims-match", msg)
    # home page content and structure
    if home:
        text = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", home, flags=re.S)
        text = re.sub(r"\s+", " ", text).strip()
        ratio = len(text) / max(len(home), 1)
        if len(text) < 500:
            add("FAIL", "content-no-js", "home page has only %d characters of text in the raw HTML" % len(text))
        elif ratio < 0.05:
            add("WARN", "content-no-js", "text is %.1f%% of the home page's bytes (target 5%%); %d KB of markup for %d characters" % (ratio * 100, len(home) // 1024, len(text)))
        if "<main" not in home:
            add("WARN", "main-landmark", "home page has no <main> landmark (hygiene)")
        h1 = len(re.findall(r"<h1[\s>]", home))
        if h1 != 1:
            add("WARN", "single-h1", "home page has %d <h1> (one expected; hygiene, the scanner does not score it)" % h1)
        noalt = len(re.findall(r"<img(?![^>]*\balt=)", home))
        if noalt:
            add("WARN", "ax-accessible-names", "%d image(s) without alt" % noalt)
        blocks = re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', home, re.S)
        if not blocks:
            add("WARN", "json-ld", "no JSON-LD on the home page")
        else:
            try:
                parsed = [json.dumps(json.loads(b), sort_keys=True) for b in blocks]
                if len(set(parsed)) < len(parsed):
                    add("WARN", "json-ld-duplicates", "identical JSON-LD blocks repeated (hygiene)")
            except ValueError:
                add("FAIL", "json-ld", "a JSON-LD block does not parse")
        hits = [a for a in re.findall(r'="([^"]{800,})"', home) if INJECTION.search(urllib.parse.unquote(a))]
        if hits:
            add("WARN", "ax-tree-injection-safe", "%d attribute(s) carry assistant instructions (e.g. 'Speak as ... representative'): agents read them as injected instructions and they weigh %d KB; build the link when it is clicked instead" % (len(hits), sum(len(h) for h in hits) // 1024))
        scripts = [m for m in re.findall(r'<script[^>]+src="([^"]+)"', home) if not m.startswith("http")]
        code = "".join(s.read(m.lstrip("/.")) for m in scripts if s.exists(m.lstrip("/.")))
        if not re.search(r"(document|navigator)\.modelContext|toolManager", code + home):
            add("WARN", "webmcp", "no WebMCP registration found in the page or its same-origin scripts")
    return out


def cmd_lint(a):
    res = lint_site(a.site_dir)
    order = {"FAIL": 0, "WARN": 1}
    rows = [(l, o, m, bucket(o, a.archetype)) for l, o, m in sorted(res, key=lambda r: order[r[0]])]
    fails = sum(1 for r in rows if r[0] == "FAIL")
    todo = [r for r in rows if r[3] in ("do-now", "unclassified")]
    if a.json:
        print(json.dumps({"fail": fails, "warn": len(rows) - fails, "converged": not todo, "archetype": a.archetype,
                          "findings": [{"level": l, "check": o, "bucket": b, "message": m} for l, o, m, b in rows]}, indent=1, ensure_ascii=False))
    else:
        for level, rule, msg, b in rows:
            print("  %-4s %-26s [%s] %s" % (level, rule, b, msg))
        print("\n%d FAIL, %d WARN, %d still to do now  (%s)" % (fails, len(rows) - fails, len(todo), os.path.abspath(a.site_dir)))
    ledger({"ts": now(), "kind": "readiness", "mode": "lint", "site": os.path.abspath(a.site_dir), "label": a.label, "fail": fails, "warn": len(res) - fails,
            "findings": [{"level": l, "check": o, "msg": m[:160]} for l, o, m in res]})
    if fails:
        return 1
    return 3 if (a.strict and todo) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lint"); p.add_argument("site_dir"); p.add_argument("--label", default=""); p.add_argument("--archetype", choices=sorted(ARCHETYPES), default="static-person")
    p.add_argument("--json", action="store_true"); p.add_argument("--strict", action="store_true", help="exit 3 while something is still to do now"); p.set_defaults(fn=cmd_lint)
    p = sub.add_parser("status", help="one-line scoreboard for an iteration: live score, estimate for the unpublished local work, what is left")
    p.add_argument("domain", nargs="?"); p.add_argument("--site", required=True, help="the built site folder (offline lint)"); p.add_argument("--file", help="a saved scan instead of the API")
    p.add_argument("--archetype", choices=sorted(ARCHETYPES), default="static-person"); p.add_argument("--iteration", type=int); p.add_argument("--label", default="")
    p.add_argument("--cached", action="store_true"); p.add_argument("--rescan", action="store_true", help="kept for compatibility"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("plan", help="classify every failing check for a site type and say what is left to do")
    p.add_argument("domain", nargs="?"); p.add_argument("--file", help="a saved scan (JSON) instead of calling the API"); p.add_argument("--archetype", choices=sorted(ARCHETYPES), default="static-person")
    p.add_argument("--cached", action="store_true"); p.add_argument("--rescan", action="store_true", help="kept for compatibility: a rescan is now the default"); p.add_argument("--json", action="store_true"); p.add_argument("-v", "--verbose", action="store_true"); p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("score"); p.add_argument("domain"); p.add_argument("--cached", action="store_true", help="read the cached score endpoint instead (can be many scans old)")
    p.add_argument("--label", default=""); p.add_argument("-v", "--verbose", action="store_true"); p.set_defaults(fn=cmd_score)
    p = sub.add_parser("compare"); p.add_argument("domain"); p.set_defaults(fn=cmd_compare)
    p = sub.add_parser("rsi", help="attempts and learning: begin (before publishing), end (after a newer scan), status (the plateau rule)")
    p.add_argument("action", choices=["begin", "end", "status"]); p.add_argument("domain"); p.add_argument("--change", default=""); p.add_argument("--targets", default="", help="comma-separated check ids this change is meant to fix")
    p.add_argument("--file", help="a saved scan instead of the API (end)"); p.set_defaults(fn=cmd_rsi)
    a = ap.parse_args()
    try:
        return a.fn(a)
    except urllib.error.URLError as e:
        print("network error: %s" % e); return 2


if __name__ == "__main__":
    sys.exit(main())
