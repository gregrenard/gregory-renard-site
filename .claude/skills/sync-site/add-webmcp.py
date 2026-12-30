#!/usr/bin/env python3
"""
add-webmcp.py - deploy-only transform: load /webmcp.js on every content page.

webmcp.js (a permanent file at the repo root) registers four in-page tools for browser agents (WebMCP):
get_about_gregory_renard, list_pages, open_page, open_contact_form. This script only adds the one <script> tag before
</body>, on every file passed in (deploy.sh passes every content page, before build-fr.py so the French twins inherit it).
Idempotent (guarded by the "/webmcp.js" reference).

Usage: add-webmcp.py page.html [page.html ...]
"""
import sys

TAG = '<script src="/webmcp.js" defer></script>'


def main():
    for f in sys.argv[1:]:
        s = open(f, encoding="utf-8").read()
        if "/webmcp.js" in s:
            continue
        if "</body>" not in s:
            print("  skip (no </body>): %s" % f); continue
        open(f, "w", encoding="utf-8", newline="").write(s.replace("</body>", TAG + "\n</body>", 1))
        print("  webmcp tag added: %s" % f)


if __name__ == "__main__":
    main()
