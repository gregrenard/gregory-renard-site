#!/usr/bin/env python3
"""
make-markdown-twins.py - a Markdown twin of every page, and the <link rel="alternate" type="text/markdown"> that advertises it.

For each page (EN and FR content pages, plus the static Privacy page): /Method -> /Method.md, / -> /index.md, /fr/Method -> /fr/Method.md.
The text comes from the page's own static pre-render mirror (or its <main> for hand-made pages), converted to plain Markdown with a small
HTML parser: headings, paragraphs, lists, links (made absolute), bold and italics; header, navigation, footer, forms and scripts are left out.
Each twin starts with YAML front matter (title, description, url, language). Run AFTER prerender.py. Idempotent. Run from the repo root.

    python3 make-markdown-twins.py            writes the twins and the <link> tags
    python3 make-markdown-twins.py --selftest checks the converter on a small snippet
"""
import html, json, os, re, sys, urllib.parse
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import SITE, prerender_files, static_slugs  # noqa: E402

SKIP = {"script", "style", "svg", "noscript", "button", "form", "select", "textarea", "header", "nav", "footer", "iframe", "template", "head", "title"}
BLOCKS = {"p", "div", "section", "article", "main", "figure", "figcaption", "table", "tr", "details", "summary", "dl", "dt", "dd", "aside", "address"}
HEADS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}


class MD(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.blocks, self.cur, self.skip = base, [], [], 0
        self.prefix, self.kind, self.lists, self.quote, self.marks = "", "other", [], 0, []

    def flush(self):
        text = re.sub(r"\s+", " ", "".join(self.cur)).strip()
        self.cur = []
        if text and text not in ("**", "*"):
            self.blocks.append((self.kind, ("> " if self.quote else "") + self.prefix + text))
        self.prefix, self.kind = "", "other"

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        a = dict(attrs)
        if tag in HEADS:
            self.flush(); self.prefix = "#" * HEADS[tag] + " "
        elif tag in BLOCKS:
            self.flush()
        elif tag in ("ul", "ol"):
            self.flush(); self.lists.append([tag, 0])
        elif tag == "li":
            self.flush()
            if self.lists:
                self.lists[-1][1] += 1
                marker = "- " if self.lists[-1][0] == "ul" else "%d. " % self.lists[-1][1]
            else:
                marker = "- "
            self.prefix, self.kind = "  " * max(len(self.lists) - 1, 0) + marker, "li"
        elif tag == "blockquote":
            self.flush(); self.quote += 1
        elif tag == "br":
            self.cur.append(" ")
        elif tag == "a":
            href = a.get("href", "")
            ok = href and not href.startswith(("#", "javascript:", "mailto:", "tel:"))
            self.marks.append(("a", len(self.cur), urllib.parse.urljoin(self.base, href) if ok else None))
        elif tag in ("strong", "b", "em", "i"):
            self.marks.append((tag, len(self.cur), None))
            self.cur.append("**" if tag in ("strong", "b") else "*")

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(self.skip - 1, 0)
            return
        if self.skip:
            return
        if tag in HEADS or tag in BLOCKS or tag == "li":
            self.flush()
        elif tag in ("ul", "ol"):
            self.flush()
            if self.lists:
                self.lists.pop()
        elif tag == "blockquote":
            self.flush(); self.quote = max(self.quote - 1, 0)
        elif tag in ("a", "strong", "b", "em", "i") and self.marks:
            for i in range(len(self.marks) - 1, -1, -1):
                if self.marks[i][0] == tag:
                    _, start, href = self.marks.pop(i)
                    inner = "".join(self.cur[start:]).strip("* ")
                    if tag == "a":
                        self.cur[start:] = ["[%s](%s)" % (inner.strip(), href)] if (inner.strip() and href) else [inner]
                    elif not inner.strip():
                        self.cur[start:] = []
                    else:
                        self.cur.append("**" if tag in ("strong", "b") else "*")
                    break

    def handle_data(self, data):
        if not self.skip:
            self.cur.append(data)

    def markdown(self):
        self.flush()
        out, prev = [], None
        for kind, text in self.blocks:
            if text == prev:
                continue
            if out:
                out.append("\n" if (kind == "li" and prev_kind == "li") else "\n\n")
            out.append(text)
            prev, prev_kind = text, kind
        return "".join(out).strip() + "\n"


def convert(fragment, base):
    p = MD(base)
    p.feed(fragment)
    p.close()
    return p.markdown()


def meta(s, name):
    m = re.search(r'<meta name="%s" content="([^"]*)"' % name, s)
    return html.unescape(m.group(1)) if m else ""


def pages():
    files = list(prerender_files()) + [s + ".html" for s in static_slugs()]
    for f in files:
        for prefix in ("", "fr/"):
            if os.path.exists(prefix + f):
                yield prefix, f


def page_url(prefix, f):
    slug = f[:-5]
    return SITE + "/" + prefix + ("" if slug == "index" else slug)


def main():
    n = 0
    for prefix, f in pages():
        path = prefix + f
        s = open(path, encoding="utf-8").read()
        url = page_url(prefix, f)
        m = re.search(r"<!--dc-prerender-start-->(.*?)<!--dc-prerender-end-->", s, re.S) or re.search(r"<main[^>]*>(.*?)</main>", s, re.S)
        if not m:
            print("  SKIP (no content region):", path); continue
        title = html.unescape(re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", s, re.S).group(1))).strip()
        body = convert(m.group(1), url)
        if not re.match(r"#\s", body):
            body = "# %s\n\n%s" % (title.split(" — ")[0], body)
        lang = "fr" if prefix else "en"
        text = "---\ntitle: %s\ndescription: %s\nurl: %s\nlanguage: %s\n---\n\n%s" % (json.dumps(title, ensure_ascii=False), json.dumps(meta(s, "description"), ensure_ascii=False), url, lang, body)
        md_path = path[:-5] + ".md"
        if not os.path.exists(md_path) or open(md_path, encoding="utf-8").read() != text:
            open(md_path, "w", encoding="utf-8", newline="").write(text)
            n += 1
        link = '<link rel="alternate" type="text/markdown" href="/%s">' % md_path
        head_end = s.index("</head>")
        if 'type="text/markdown"' not in s[:head_end]:
            open(path, "w", encoding="utf-8", newline="").write(s[:head_end] + link + "\n" + s[head_end:])
    print("markdown twins: %d written or updated" % n)


def selftest():
    md = convert('<header><a href="/">nav</a></header><h2>Title</h2><p>One <strong>bold</strong> and <a href="Method">a link</a>.</p><ul><li>a</li><li>b <em>x</em></li></ul><script>x()</script><footer>no</footer>', SITE + "/Press")
    want = "## Title\n\nOne **bold** and [a link](https://gregory-renard.com/Method).\n\n- a\n- b *x*\n"
    assert md == want, repr(md)
    print("selftest ok")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main()
