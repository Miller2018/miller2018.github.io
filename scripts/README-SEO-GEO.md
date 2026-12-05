# 新增文章时如何自动满足 SEO/GEO 要求

发布流程已把优化内建到 CI，你**只需写文章，不需要手动检查**。

## 你要做的（唯一手动步骤）

1. 在 `content/posts/` 新建文章，front matter 必须包含 6 个必填字段：

   ```yaml
   ---
   title: "OS系列（七）：标题"
   date: 2026-12-05T10:00:00+08:00
   description: "一段 30 字以上的摘要，说明这篇报告写了什么、给谁看。"
   tags: ["操作系统", "AI"]
   categories: ["行业思考"]
   reportUrl: "/reports/xxx.html"
   reportLabel: "OS系列（七）"
   ---
   ```

2. 在 `static/reports/` 放入对应的完整报告 HTML（正文包在 `<main>` 里）。

3. `git push`。CI 会自动完成其余全部工作。

**为什么只需这些**：`title` 决定标题与结构化数据，`description` 是搜索摘要与 AI 引用源，`reportUrl` 建立文章页到全文页的关联，`tags/categories` 进 sitemap 与分类页。这些是只有你能提供的内容，无法自动生成。

## CI 自动做的事（你不用管）

按顺序执行，任一步失败则**发布中止**：

1. `seo_geo_apply.py` — 幂等地给每个报告页注入：
   - meta description / author / canonical / og 标签 / twitter card
   - Article JSON-LD（含 author、publisher、时间、URL）
   - 底部「系列阅读」内链（按标题前缀自动分组，OS 系列与信创系列）
   - 若报告页已有人工撰写的 description，自动保留并同步到 JSON-LD
   - 重建 `static/llms-full.txt`（8+ 篇全文，按日期排序）
2. `seo_geo_check.py` — 门禁检查：必填字段齐全、reportUrl 指向文件存在、canonical 正确、JSON-LD 合法、正文长度合理。缺项直接让构建失败。
3. Hugo 构建部署。

## 本地可选验证

推送前想先自查：

```bash
python scripts/seo_geo_apply.py    # 自动补齐（可反复运行）
python scripts/seo_geo_check.py    # 门禁检查
```

## 重要约定

- **不要从首页删除 Google/Bing 验证标签**（`extend_head.html` 与 `hugo.toml` 中的 meta），删了 GSC/Bing 会失去验证状态。
- **不要手动编辑报告页中 `<!-- data-seo-meta: p0 -->` 和 `<!-- data-series-nav -->` 标注的块**——下次 push 会被自动覆盖。要改描述请改文章 front matter 或报告页自带的 description。
- 系列归属由标题前缀自动判断：`OS系列` / `信创系列`。新增其他系列时，在 `seo_geo_apply.py` 的 `series_of()` 加一行即可。
- 脚本依赖 `beautifulsoup4`（CI 自动安装；本地用 `pip install beautifulsoup4`）。
