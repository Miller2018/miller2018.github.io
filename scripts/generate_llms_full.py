"""Generate static/llms-full.txt from the 8 standalone HTML reports.

Reads article metadata from content/posts/*.md (front matter) and full text from
static/reports/*.html (<main> only). Output is a single plain-text file that gives
AI engines the complete readable body in one fetch.

Re-run this script whenever a report is added or updated:
    python scripts/generate_llms_full.py
"""
import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "content" / "posts"
REPORTS = ROOT / "static" / "reports"
OUT = ROOT / "static" / "llms-full.txt"

SITE = "https://miller2018.github.io"


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 4)
    block = text[4:end]
    data = {}
    for line in block.splitlines():
        m = re.match(r'^([A-Za-z]+):\s*(.*)$', line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val.startswith('"') and val.endswith('"'):
            val = val[1:-1]
        elif val.startswith("[") and val.endswith("]"):
            val = [v.strip().strip('"') for v in val[1:-1].split(",") if v.strip()]
        data[key] = val
    return data


def clean_text(node):
    for tag in node.find_all(["script", "style", "svg", "nav"]):
        tag.decompose()
    text = node.get_text(separator="\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def render_report(meta):
    report_url = meta["reportUrl"]
    fname = Path(report_url).name
    html_path = REPORTS / fname
    if not html_path.exists():
        print(f"WARN missing report: {html_path}")
        return ""
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "html.parser")
    main = soup.find("main") or soup.find("body") or soup
    body = clean_text(main)

    parts = [
        f"## {meta['title']}",
        "",
        f"- 发布时间: {meta.get('date', '')[:10]}",
        f"- 入口页: {SITE}{meta.get('permalink', '')}",
        f"- 全文: {SITE}{report_url}",
        f"- 分类: {', '.join(meta.get('categories', [])) if isinstance(meta.get('categories'), list) else meta.get('categories', '')}",
        "",
        f"摘要: {meta.get('description', '')}",
        "",
        "--- 正文 ---",
        "",
        body,
        "",
    ]
    return "\n".join(parts)


def main():
    posts = []
    for path in sorted(POSTS.glob("*.md")):
        meta = front_matter(path)
        if not meta.get("reportUrl"):
            continue
        stem = path.stem
        meta["permalink"] = f"/posts/{stem}/"
        posts.append(meta)
    posts.sort(key=lambda m: m.get("date", ""))

    header = [
        f"# {SITE} full content",
        "",
        "> Complete readable text of all in-depth reports. ",
        "> Organized by publish date. Each section gives canonical URLs and the full body.",
        "",
        f"Author: Miller | GitHub: https://github.com/Miller2018",
        "",
        "---",
        "",
    ]
    sections = [render_report(m) for m in posts]
    OUT.write_text("\n".join(header) + "\n\n".join(sections), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} | reports: {len(posts)} | bytes: {OUT.stat().st_size}")


if __name__ == "__main__":
    main()
