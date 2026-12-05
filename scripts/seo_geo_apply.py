"""Idempotently apply SEO/GEO metadata to reports and regenerate llms-full.txt.

Run after adding/updating any article or report:
    python scripts/seo_geo_apply.py

Idempotency: removes the two managed regions by their exact textual markers,
then re-inserts one fresh copy. Everything else in each report is byte-for-byte
untouched (no BeautifulSoup re-serialization of the whole document).

Managed regions:
  - head:  <!-- data-seo-meta: p0 --> ... </script>
  - body:  <!-- data-series-nav --> ... </nav>   (or legacy bare <nav class="series-nav">)
"""
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "content" / "posts"
REPORTS = ROOT / "static" / "reports"
SITE = "https://miller2018.github.io"
AUTHOR = "Miller"
AUTHOR_URL = "https://github.com/Miller2018"

META_MARK = "<!-- data-seo-meta: p0 -->"
NAV_MARK = "<!-- data-series-nav -->"
NAV_END = "<!-- /data-series-nav -->"

CSS = """
nav.series-nav{margin:56px 0 8px;border:1px solid var(--line);border-radius:12px;background:var(--card);padding:22px 24px}
nav.series-nav .sn-title{font-size:12px;letter-spacing:2px;color:var(--muted);margin:0 0 14px;font-weight:600}
nav.series-nav .sn-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
nav.series-nav a{display:block;padding:11px 13px;border:1px solid var(--line);border-radius:8px;text-decoration:none;color:var(--ink2);font-size:13px;line-height:1.5;transition:background .15s,border-color .15s}
nav.series-nav a:hover{background:#faf6ee;border-color:var(--accent)}
nav.series-nav a.sn-current{background:#faf6ee;border-color:var(--accent);color:var(--accent);font-weight:600;cursor:default}
nav.series-nav .sn-note{font-size:11.5px;color:var(--muted);margin:12px 0 0}
@media(max-width:640px){nav.series-nav .sn-list{grid-template-columns:1fr}}
"""


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 4)
    data = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z]+):\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val.startswith('"') and val.endswith('"'):
            val = val[1:-1]
        elif val.startswith("[") and val.endswith("]"):
            val = [v.strip().strip('"') for v in val[1:-1].split(",") if v.strip()]
        data[key] = val
    return data


def load_posts():
    posts = []
    for path in sorted(POSTS.glob("*.md")):
        meta = front_matter(path)
        if not meta.get("reportUrl"):
            continue
        meta["permalink"] = f"/posts/{path.stem}/"
        posts.append(meta)
    posts.sort(key=lambda m: m.get("date", ""))
    return posts


def series_of(title):
    if title.startswith("OS系列"):
        return "OS 系列"
    if title.startswith("信创系列"):
        return "信创系列"
    return None


def build_meta_block(meta, url, desc=None):
    # Prefer an existing human-written <meta name="description"> in the report's
    # own head (several OS reports have a richer one than the article summary).
    desc = desc or meta.get("description", "")
    title = meta.get("title", "")
    date = str(meta.get("date", ""))[:10]
    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title, "description": desc,
        "datePublished": date, "dateModified": date, "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {"@type": "Person", "name": AUTHOR, "url": AUTHOR_URL},
        "publisher": {"@type": "Person", "name": AUTHOR},
        "inLanguage": "zh-CN",
    }
    return "\n".join([
        META_MARK,
        f'<meta name="description" content="{desc}">',
        f'<meta name="author" content="{AUTHOR}">',
        f'<link rel="canonical" href="{url}">',
        '<meta property="og:type" content="article">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        f'<meta property="og:url" content="{url}">',
        '<meta name="twitter:card" content="summary">',
        '<script type="application/ld+json">',
        json.dumps(ld, ensure_ascii=False, indent=2),
        '</script>',
    ])


def build_nav_block(posts, current):
    cur_series = series_of(current.get("title", ""))
    peers = [p for p in posts if series_of(p.get("title", "")) == cur_series] if cur_series else posts
    if len(peers) < 2:
        peers = posts
    label = cur_series or "延伸阅读"
    lines = [
        NAV_MARK,
        f'<nav class="series-nav" aria-label="{label}系列阅读">',
        f'  <div class="sn-title">{label} · 系列阅读</div>',
        '  <div class="sn-list">',
    ]
    for p in peers:
        fname = Path(p["reportUrl"]).name
        is_cur = fname == Path(current["reportUrl"]).name
        attrs = ' class="sn-current" aria-current="page"' if is_cur else ""
        href = fname if is_cur else f"/reports/{fname}"
        lines.append(f'    <a href="{href}"{attrs}>{p.get("title", "")}</a>')
    lines += [
        '  </div>',
        '  <div class="sn-note">本系列按发布顺序编排；点击标题跳转到对应全文报告。</div>',
        '</nav>',
        NAV_END,
    ]
    return "\n".join(lines)


def strip_managed(t):
    # meta region: from marker through the closing </script> immediately after it
    pat_meta = re.compile(re.escape(META_MARK) + r".*?</script>\s*", re.S)
    t, n_meta = pat_meta.subn("", t, count=1)
    # current-format nav region
    pat_nav = re.compile(re.escape(NAV_MARK) + r".*?" + re.escape(NAV_END) + r"\s*", re.S)
    t, n_nav = pat_nav.subn("", t, count=1)
    # legacy bare nav (from the first series-nav <nav> to its </nav>)
    if n_nav == 0:
        pat_legacy = re.compile(r'<nav class="series-nav"[^>]*>.*?</nav>\s*', re.S)
        t, n_nav = pat_legacy.subn("", t, count=1)
    return t, n_meta, n_nav


def apply_report(meta, posts):
    url = SITE + meta["reportUrl"]
    path = REPORTS / Path(meta["reportUrl"]).name
    if not path.exists():
        print(f"  WARN missing report: {path.name}")
        return False
    raw = path.read_text(encoding="utf-8")

    # Capture a human-written description that lives OUTSIDE the managed block.
    # Reports that ship with their own <meta name="description"> in head should
    # keep it; we reuse its value instead of duplicating the tag.
    existing_desc = None
    head_region = raw[:raw.find("</head>")] if "</head>" in raw else raw
    managed_start = head_region.find(META_MARK)
    if managed_start >= 0:
        head_region = head_region[:managed_start]
    m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', head_region)
    if m:
        existing_desc = m.group(1)

    t, _, _ = strip_managed(raw)

    # CSS: append once if absent
    if "nav.series-nav{" not in t:
        i = t.find("</style>")
        if i > 0:
            t = t[:i] + CSS + "\n" + t[i:]

    # meta before </head>
    if "</head>" not in t:
        print(f"  WARN no </head>: {path.name}")
        return False
    block = build_meta_block(meta, url, desc=existing_desc)
    if existing_desc:
        # Page already has its own <meta name="description">; drop ours from the
        # block so there is exactly one, but keep the value for JSON-LD/og.
        block = block.replace(f'<meta name="description" content="{existing_desc}">\n', '', 1)
    t = t.replace("</head>", block + "\n</head>", 1)

    # nav before </main>
    m = t.rfind("</main>")
    if m > 0:
        t = t[:m] + build_nav_block(posts, meta) + "\n" + t[m:]

    if t != raw:
        path.write_text(t, encoding="utf-8")
        print(f"  updated: {path.name}")
    else:
        print(f"  unchanged: {path.name}")
    return True


def clean_text(node):
    for tag in node.find_all(["script", "style", "svg", "nav"]):
        tag.decompose()
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in node.get_text(separator="\n").splitlines()]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def regen_llms_full(posts):
    header = [
        f"# {SITE} full content", "",
        "> Complete readable text of all in-depth reports.",
        "> Organized by publish date. Each section gives canonical URLs and the full body.", "",
        f"Author: {AUTHOR} | GitHub: {AUTHOR_URL}", "", "---", "",
    ]
    sections = []
    for meta in posts:
        path = REPORTS / Path(meta["reportUrl"]).name
        if not path.exists():
            continue
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        main = soup.find("main") or soup.find("body") or soup
        cats = meta.get("categories", [])
        cats = ", ".join(cats) if isinstance(cats, list) else str(cats)
        sections.append("\n".join([
            f"## {meta.get('title','')}", "",
            f"- 发布时间: {str(meta.get('date',''))[:10]}",
            f"- 入口页: {SITE}{meta['permalink']}",
            f"- 全文: {SITE}{meta['reportUrl']}",
            f"- 分类: {cats}", "",
            f"摘要: {meta.get('description','')}", "",
            "--- 正文 ---", "", clean_text(main), "",
        ]))
    out = ROOT / "static" / "llms-full.txt"
    out.write_text("\n".join(header) + "\n\n".join(sections), encoding="utf-8")
    print(f"  regenerated llms-full.txt: {len(posts)} reports, {out.stat().st_size} bytes")


def main():
    posts = load_posts()
    print(f"Found {len(posts)} articles with reportUrl")
    ok = True
    for meta in posts:
        ok = apply_report(meta, posts) and ok
    regen_llms_full(posts)
    print("DONE" if ok else "DONE WITH WARNINGS")


if __name__ == "__main__":
    main()
