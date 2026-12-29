"""Lega index.html alla versione esatta di app.js e style.css, cosi' il browser non mescola file vecchi e nuovi."""
import hashlib, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))


def stamped(html):
    def tag(m):
        with open(os.path.join(ROOT, m.group(1)), "rb") as f:
            return f'{m.group(1)}?v={hashlib.sha256(f.read()).hexdigest()[:10]}"'
    return re.sub(r'(app\.js|style\.css)(?:\?v=\w+)?"', tag, html)


if __name__ == "__main__":
    path = os.path.join(ROOT, "index.html")
    html = open(path, encoding="utf8").read()
    open(path, "w", encoding="utf8").write(stamped(html))
