---
title: "用 Hugo 和 GitHub Pages 搭建个人博客"
date: 2026-11-28T15:00:00+08:00
draft: false
description: "一次静态博客的搭建记录：Hugo + PaperMod + GitHub Actions。"
tags: ["Hugo", "GitHub"]
categories: ["工作分享"]
---

## 为什么折腾这一套

静态博客的好处是省心：没有数据库，不依赖运行时，内容就是 Markdown 文件，托管在 GitHub Pages 上几乎零成本。

## 基本组合

- **Hugo**：生成静态页面，速度快
- **PaperMod**：简洁的博客主题
- **GitHub Actions**：推送后自动构建并部署

## 关键步骤

1. 用 `hugo new site` 初始化站点
2. 把主题作为 git submodule 引入
3. 在 `hugo.toml` 里配置站点信息和菜单
4. 写一个部署工作流，让 GitHub Actions 负责构建
5. 在仓库 Settings → Pages 里把 Source 设为 GitHub Actions

## 日常写作

写完 Markdown 后执行：

```bash
git add .
git commit -m "新增文章"
git push
```

剩下的交给 GitHub Actions，等一两分钟刷新网站就能看到新内容。
