#!/usr/bin/env python3
"""
enrich-org-schema.py - contact details and locations on the Organization in the home and Why pages' JSON-LD.

The Person's worksFor Organization (Freedom.AI) carried a name and a url only. This adds what Freedom.AI itself publishes on www.freedom.ai:
a contact email (contact@freedom.ai) and the cities where it is present (San Francisco, Paris, Brussels), as locality-only PostalAddress entries.
No street, postal code or telephone is added because none is published. Idempotent. Usage: enrich-org-schema.py page.html [page.html ...]
"""
import json, re, sys

CONTACT = {"@type": "ContactPoint", "contactType": "general inquiries", "email": "contact@freedom.ai", "availableLanguage": ["English", "French"]}
ADDRESS = [{"@type": "PostalAddress", "addressLocality": "San Francisco", "addressCountry": "US"},
           {"@type": "PostalAddress", "addressLocality": "Paris", "addressCountry": "FR"},
           {"@type": "PostalAddress", "addressLocality": "Brussels", "addressCountry": "BE"}]
BLOCK = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


def patch(node):
    changed = False
    if isinstance(node, dict):
        if node.get("@type") == "Organization" and node.get("name") == "Freedom.AI":
            for k, v in (("email", "contact@freedom.ai"), ("contactPoint", CONTACT), ("address", ADDRESS)):
                if node.get(k) != v:
                    node[k] = v; changed = True
        for v in node.values():
            changed = patch(v) or changed
    elif isinstance(node, list):
        for v in node:
            changed = patch(v) or changed
    return changed


def main():
    for f in sys.argv[1:]:
        s = open(f, encoding="utf-8").read()
        def one(m):
            try:
                data = json.loads(m.group(2))
            except ValueError:
                return m.group(0)
            return m.group(1) + (json.dumps(data, ensure_ascii=False) if patch(data) else m.group(2)) + m.group(3)
        new = BLOCK.sub(one, s)
        if new != s:
            open(f, "w", encoding="utf-8", newline="").write(new)
            print("  org schema enriched:", f)


if __name__ == "__main__":
    main()
