"""Pre-publish gate: fail (non-zero exit) if any article misses SEO/GEO hard requirements.

Run automatically in CI before Hugo build, and locally before pushing:
    python scripts/seo_geo_check.py

Checks only things that must be HUMAN-PROVIDED. Anything auto-generatable is
handled by seo_geo_apply.py.
"""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "content" / "posts"
REPORTS = ROOT / "static" / "reports"
SITE = "https://miller2018.github.io"

REQUIRED = ["title", "date", "description", "tags", "categories", "reportUrl"]
MIN_DESC = 30

errors, warns = [], []


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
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


def check_post(path):
    meta = front_matter(path)
    name = path.name
    if meta is None:
        errors.append(f"{name}: front matter 缺失或格式错误")
        return
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        errors.append(f"{name}: 缺少必填字段 {missing}")
    desc = str(meta.get("description", ""))
    if desc and len(desc) < MIN_DESC:
        warns.append(f"{name}: description 仅 {len(desc)} 字，建议 ≥{MIN_DESC}")
    url = meta.get("reportUrl", "")
    if url:
        if not url.startswith("/reports/"):
            errors.append(f"{name}: reportUrl 必须以 /reports/ 开头: {url}")
        rpath = REPORTS / Path(url).name
        if not rpath.exists():
            errors.append(f"{name}: reportUrl 对应文件不存在: {rpath.name}")
            return
        check_report(name, rpath, url, meta)


def check_report(post_name, path, url, meta):
    t = path.read_text(encoding="utf-8")
    s = BeautifulSoup(t, "html.parser")

    main = s.find("main")
    if not main:
        errors.append(f"{path.name}: 缺少 <main> 语义容器")
    else:
        text_len = len(main.get_text(strip=True))
        if text_len < 2000:
            warns.append(f"{path.name}: 正文仅 {text_len} 字符，内容偏薄")

    canonical = s.find("link", rel="canonical")
    expect = SITE + url
    if not canonical:
        errors.append(f"{path.name}: 缺少 canonical")
    elif canonical.get("href") != expect:
        errors.append(f"{path.name}: canonical 不符，应为 {expect}，实际 {canonical.get('href')}")

    desc = s.find("meta", attrs={"name": "description"})
    if not desc or not desc.get("content"):
        errors.append(f"{path.name}: 缺少 meta description")

    ld = s.find_all("script", type="application/ld+json")
    found = False
    for b in ld:
        try:
            d = json.loads(b.string or b.get_text())
            if d.get("@type") == "Article" and d.get("url") == expect:
                found = True
        except Exception as e:
            errors.append(f"{path.name}: JSON-LD 解析失败: {e}")
    if not found:
        errors.append(f"{path.name}: 缺少匹配的 Article JSON-LD (url={expect})")

    title_match = meta.get("title", "") in t
    if not title_match:
        warns.append(f"{path.name}: 报告页 title 与文章 front matter 不一致")


def main():
    posts = sorted(POSTS.glob("*.md"))
    print(f"Checking {len(posts)} articles...")
    for path in posts:
        check_post(path)

    if warns:
        print(f"\n[WARN] {len(warns)}:")
        for w in warns:
            print("  -", w)
    if errors:
        print(f"\n[FAIL] {len(errors)}:")
        for e in errors:
            print("  -", e)
        print("\n发布被拦截。请修复上述问题后重试。")
        sys.exit(1)

    print(f"\n[PASS] 全部 {len(posts)} 篇文章满足 SEO/GEO 硬性要求。")


if __name__ == "__main__":
    main()
