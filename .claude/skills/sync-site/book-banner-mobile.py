#!/usr/bin/env python3
"""
book-banner-mobile.py — deploy-only CSS override for the book announcement bar.

The bar above the hero is a centred, wrapping flex row (cover thumbnail + one long
sentence) with inline styles from the design tool. On a phone the sentence is wider
than the row, so the cover drops onto a line of its own, centred, and the text sits
left-aligned below it: five lines, wasted space, and the cover detached from its
text. Below 900px (the site's own mobile breakpoint, where the burger menu appears) this keeps the row unwrapped: cover on the left, text on the right.
Desktop keeps the one-line look. The selector finds the bar by its cover image, so
it survives a restyle in the design tool. Idempotent.

Usage:
  python3 book-banner-mobile.py                 # deploy context: *.dc.html + index.html
  python3 book-banner-mobile.py index.html fr/index.html
"""
import glob, sys, os

BAR = 'div:has(>a>img[src*="book-thumb"])'
CSS = ('<style id="grx-book-banner-mobile">'
       '@media (max-width:900px){'
       + BAR + '{flex-wrap:nowrap!important;justify-content:flex-start!important;'
       'align-items:center!important;gap:12px!important;padding:10px 16px!important;'
       'font-size:11.5px!important;letter-spacing:0!important}'
       + BAR + '>a{flex:0 0 auto}'
       + BAR + ' img{width:36px!important;height:54px!important}'
       '}</style>')


def main():
    files = sys.argv[1:] if len(sys.argv) > 1 else (glob.glob("*.dc.html") + ["index.html"])
    seen, n = set(), 0
    for f in files:
        if f in seen or not os.path.exists(f):
            continue
        seen.add(f)
        s = open(f, encoding="utf-8").read()
        if "grx-book-banner-mobile" in s or "book-thumb" not in s:
            continue
        if "</head>" in s:
            s = s.replace("</head>", CSS + "\n</head>", 1)
            open(f, "w", encoding="utf-8", newline="").write(s)
            n += 1
            print("  book-banner mobile fix:", f)
    print("book-banner: %d file(s) patched" % n)


if __name__ == "__main__":
    main()
