# YunBot 文档文章页照搬博客版式 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把文档站文章页改成博客（blog.xiaji.xin）文章页的版式：居中大标题 + 通栏细线 + 规格行 + 左侧编号目录 + 900px 正文 + 文末上下篇卡片 + 居中 mono 页脚，保留左侧文档导航与顶栏。

**Architecture:** 新增 `theme/overrides/main.html` 只覆盖 `base.html` 的 `site_nav` 与 `container` 两个块：主导航侧栏留在原位，TOC 侧栏（`.md-sidebar--secondary`）移入 `.md-content`，与 `article.md-content__inner` 组成 `.yd-doc-body` 两列网格；标题区 `.yd-doc-head` 位于网格之上、横跨正文区。目录编号与滑动指示条由 `theme/assets/custom.js` 在浏览器端生成，样式全部追加在 `theme/assets/custom.css` 第 12 章并以 `.yd-doc` 作用域限定，首页不受影响。

**Tech Stack:** MkDocs Material（Jinja2 3.1.6 模板覆盖）、Python 3（`scripts/sync_docs.py`）、原生 CSS（自定义属性 `--yd-*`）、原生 ES5 风格 JS（无依赖）、unittest。

**Spec:** `docs/superpowers/specs/2027-01-01-yunbot-docs-blog-article-layout-design.md`

## Global Constraints

- 字号换算：文档站 `html{font-size:125%}`（1rem = 20px），博客 1rem = 16px。博客数值乘 0.8 后写入 CSS：标题 2.4rem → `1.92rem`、正文 .95rem → `0.78rem`（现状已等价，**不得**放大到 0.95rem）、h2 1.5rem → `1.2rem`、h3 1.2rem → `0.98rem`、规格行 .85rem → `0.68rem`、目录标题 .75rem → `0.6rem`、目录链接 .8rem → `0.64rem`、h3 目录链接 .73rem → `0.58rem`、页脚 .8rem → `0.64rem`、目录编号 .62rem → `0.5rem`、指示条高 1.1rem → `0.88rem`。
- 正文排版：行高 `2`、字距 `0.04em`、最大宽度 `45rem`（900px）；正文颜色 `var(--yd-ink-soft)`。
- CSS 中禁止出现 `http://`、`https://`、`url(/`、`url('/`、`url("/`；禁止出现 `@media (min-width: 1100px)`。
- `custom.js` 中禁止出现 `mermaid` 字样（测试断言）；不得引入外部依赖。
- 保留 `theme/assets/custom.css` 第 9、10、11 章的既有声明（测试用正则断言），新样式只追加第 12 章并覆盖。
- 保留抽屉内移动端目录 `.yd-mobile-toc` 与文案「本页目录」；侧栏目录文案改为「目录」（CSS `::after` 补「· CONTENTS」）。
- `mkdocs.yml` features 移除 `navigation.footer`（上下篇改到正文末尾）；其余 features 不动。
- 规格行只含「图号 DOC NN / 16 · 分类 分组 · EN」与「更新 YYYY-MM-DD · 阅读时间 N min」；不做「比例 1:1」「浏览」。
- 分组英文短名只在 `scripts/sync_docs.py` 的 `_DOC_GROUP_EN` 维护，不写进 `mkdocs.yml`。
- 每个任务结束必须 `git add <精确路径> && git commit`。

## Review Focus

- 页面没有 h2/h3（短文档）：目录栏仍占位并显示「暂无章节 · NO SECTIONS」，指示条不出现 → Task 2 / Task 4 测试。
- 404 页（`page` 为 Undefined）：必须走非文章页分支，`mkdocs build --strict` 不报错 → Task 2 测试（构建已覆盖）+ 模板守卫。
- 代码块里出现 `<h1` 字面量：标题提取只取首个 `<h1`…`</h1>`，且不得删掉正文其它内容 → Task 2 模板守卫（`find` + 切片）。
- 窄屏：≤1099px 隐藏左目录、正文单列居中；≤767px 上下篇卡片纵向堆叠、标题缩小 → Task 3 CSS 断言 + Task 5 截图。
- 长标题 / 长目录项：标题 `overflow-wrap: anywhere`，目录项两行截断，sticky 目录自身 `overflow-y: auto` → Task 3 CSS 断言。

---

### Task 1: 同步脚本补充规格行元数据

**Files:**
- Modify: `scripts/sync_docs.py`
- Test: `tests/test_sync_docs.py`

**Interfaces:**
- Consumes: 现有 `WHITELIST_DOCS`、`NAV_GROUPS`、`DOC_META`、`DOC_ICONS`、`_DOC_GROUP`、`_DOC_INDEX`、`_front_matter(fields: dict[str, str]) -> str`、`sync(yunbot_dir: Path, out_dir: Path, assets_dir: Path) -> None`。
- Produces:
  - `_DOC_GROUP_EN: dict[str, str]`（`部署与配置→DEPLOY`、`功能手册→FEATURES`、`记忆与人格→MEMORY`、`运维与排障→OPS`、`开发参考→DEV`）
  - `_doc_updated(yunbot_dir: Path, name: str) -> str`（`git log -1 --format=%cd --date=short -- docs/{name}`，失败或非 git 仓库时回退 `datetime.date.today().isoformat()`）
  - `_read_minutes(text: str) -> int`（`max(1, ceil(去空白字符数 / 200))`）
  - `_doc_front_matter(name: str, updated: str, read_minutes: int) -> str`（在原有 6 个字段后追加 `doc_group_en`、`doc_updated`、`read_minutes`，值均为 JSON 字符串）
  - front matter 新键：`doc_group_en`、`doc_updated`（`YYYY-MM-DD`）、`read_minutes`（数字字符串，≥1）

- [x] **Step 1: 写失败测试**

在 `tests/test_sync_docs.py` 的 `test_sync_writes_doc_front_matter_and_homepage_toc_meta` 中追加：

```python
            self.assertEqual(meta["doc_group_en"], GROUP_EN[group])
            self.assertRegex(meta["doc_updated"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertGreaterEqual(int(meta["read_minutes"]), 1)
```

并在文件顶部 import 列表加入 `GROUP_EN`（`from scripts.sync_docs import GROUP_EN`）。新增测试：

```python
    def test_read_minutes_counts_non_whitespace_chars(self):
        from scripts.sync_docs import _read_minutes

        self.assertEqual(_read_minutes("字" * 200), 1)
        self.assertEqual(_read_minutes("字" * 201), 2)
        self.assertEqual(_read_minutes("   \n\t"), 1)

    def test_doc_updated_falls_back_to_today_without_git(self):
        from scripts.sync_docs import _doc_updated

        value = _doc_updated(self.repo, "operations.md")  # 假仓库不是 git 仓库
        self.assertRegex(value, r"^\d{4}-\d{2}-\d{2}$")
```

- [x] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_sync_docs.py -q`
Expected: FAIL（`ImportError: cannot import name 'GROUP_EN'` 或 `AttributeError`）

- [x] **Step 3: 实现**

在 `scripts/sync_docs.py` 中：`import datetime`、`import math`；新增模块级 `GROUP_EN = _DOC_GROUP_EN`（`_DOC_GROUP_EN` 为 `dict[str, str]`，键与 `NAV_GROUPS` 的组名一致，`GROUP_EN` 是它的公开别名）；实现 `_doc_updated` 与 `_read_minutes`；`_doc_front_matter` 增加 `updated` / `read_minutes` 两个参数并写入三个新字段；`sync()` 里对每篇文档用 `rewritten` 文本调用 `_read_minutes`、用 `yunbot_dir` 调用 `_doc_updated` 后再写 front matter。`_doc_updated` 用 `subprocess.run(["git", "log", "-1", "--format=%cd", "--date=short", "--", f"docs/{name}"], cwd=yunbot_dir, text=True, capture_output=True)`，仅在 `returncode == 0` 且输出为 10 字符日期时采用，否则回退今天。

- [x] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_sync_docs.py -q`
Expected: PASS

- [x] **Step 5: 提交**

```bash
git add scripts/sync_docs.py tests/test_sync_docs.py
git commit -m "feat(sync): 注入规格行元数据 doc_group_en/doc_updated/read_minutes"
```

---

### Task 2: 文章页结构层（模板）

**Files:**
- Create: `theme/overrides/main.html`
- Create: `theme/overrides/partials/yd-doc-head.html`
- Create: `theme/overrides/partials/footer.html`
- Modify: `theme/overrides/partials/content.html`
- Modify: `theme/overrides/partials/toc.html`
- Modify: `mkdocs.yml`
- Test: `tests/test_site_build.py`

**Interfaces:**
- Consumes: Task 1 的 `page.meta.doc_group_en` / `doc_updated` / `read_minutes`；`base.html` 的 `site_nav` / `container` / `content` 块；`page.is_homepage`、`page.toc`、`page.previous_page.url` / `.title`、`page.next_page.url` / `.title`、`nav.homepage.url`。
- Produces（DOM 契约，后续任务依赖）：
  - `main.html` 在 `container` 块内定义 `yd_h1` / `yd_body`（`page.content` 去掉首个 `<h1>…</h1>` 后的正文与被提取的 h1 HTML），文章页分支输出 `<div class="md-content yd-doc" data-md-component="content">` → `<header class="yd-doc-head">`（含 `.yd-title-block`、`<hr class="yd-divider">`、两个 `<p class="yd-spec-block">`、编辑按钮）→ `<div class="yd-doc-body">`（`.md-sidebar.md-sidebar--secondary` 在前、`article.md-content__inner.md-typeset` 在后）；非文章页分支输出原样 `.md-content > article.md-content__inner.md-typeset`。`content` 块只定义一次，另一处用 `{{ self.content() }}`。
  - `yd-doc-head.html` 读取 `yd_h1`；`content.html` 文档分支输出 `{{ yd_body | default(page.content) | safe }}` 与 `<nav class="yd-post-nav">`（`.yd-post-nav__card--prev` / `--next`，内含 `.yd-post-nav__dir` 与 `.yd-post-nav__title`，带 `rel="prev"` / `rel="next"`）。
  - `toc.html` 标题文案「目录」；无章节时输出 `<p class="yd-toc-empty">暂无章节 · NO SECTIONS</p>`。
  - `footer.html` 输出 `<footer class="md-footer"><div class="yd-footer-block">`，含首页链接（`nav.homepage.url | url`）、仓库链接（`config.repo_url`）、`<span class="yd-field">内容源</span> Xiaji-yu/YunBot`、`<span class="yd-field">构建</span> MkDocs Material`。

- [x] **Step 1: 写失败测试**

改写 `tests/test_site_build.py`：

```python
    def test_doc_head_spec_and_left_toc_layout(self):
        from scripts.sync_docs import DOC_META

        home = self.read_html("index.html")
        self.assertEqual(home.count('class="yd-home"'), 1)
        self.assertNotIn("yd-doc-head", home)
        self.assertNotIn("md-sidebar--secondary", home)

        deploy = self.read_html("deploy-nas/index.html")
        self.assertIn('class="md-content yd-doc"', deploy)
        self.assertLess(deploy.index("yd-doc-head"), deploy.index("yd-doc-body"))
        self.assertLess(
            deploy.index("md-sidebar--secondary"), deploy.index("md-content__inner")
        )
        self.assertEqual(deploy.count("<h1"), 1)
        title = re.search(r'<div class="yd-title-block">(.*?)</div>', deploy, re.DOTALL)
        self.assertIsNotNone(title)
        self.assertIn(DOC_META["deploy-nas.md"][0], title.group(1))
        spec = "\n".join(re.findall(r'<p class="yd-spec-block">(.*?)</p>', deploy, re.DOTALL))
        self.assertIn("DOC 01 / 16", spec)
        self.assertIn("部署与配置", spec)
        self.assertIn("DEPLOY", spec)
        self.assertIn("阅读时间", spec)
        self.assertIn("更新", spec)
        self.assertRegex(spec, r"\d{4}-\d{2}-\d{2}")

        for index, name in enumerate(DOC_ICONS, 1):
            slug = name.removesuffix(".md")
            page = self.read_html(f"{slug}/index.html")
            self.assertIn(f"DOC {index:02d} / 16", page, f"{slug} 规格行编号")
            self.assertEqual(page.count("<h1"), 1, f"{slug} 只能有一个 h1")
            self.assertIn("yd-toc-empty" if "md-nav__link" not in page.split("yd-doc-body")[1] else "md-nav__link", page)

    def test_footer_block_and_post_nav(self):
        operations = self.read_html("operations/index.html")
        self.assertIn("yd-footer-block", operations)
        self.assertIn("内容源", operations)
        self.assertIn("yd-post-nav__card--prev", operations)
        self.assertIn("yd-post-nav__card--next", operations)
        self.assertNotIn("md-footer__inner", operations)
        self.assertNotIn("md-footer__link", operations)
        self.assertNotIn("Made with", operations)
        self.assertIn("目录", operations)
```

同时把 `test_custom_css_layout_and_components_contract` 选择器列表里的 `.yd-doc-header` 替换为 `.yd-doc-head`、`.yd-doc-body`、`.yd-spec-block`、`.yd-post-nav`、`.yd-footer-block`（Task 3 会补 `.yd-toc-number` / `.yd-toc-progress`）。

- [x] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_site_build.py -q`
Expected: FAIL（`yd-doc-head` / `yd-footer-block` 等不存在）

- [x] **Step 3: 实现模板**

1. `theme/overrides/main.html`：`{% extends "base.html" %}`；`site_nav` 块只输出 `.md-sidebar--primary`（结构与 `base.html` 一致，含 `.md-sidebar__scrollwrap > .md-sidebar__inner` 与 `partials/nav.html`）；`container` 块按 Interfaces 描述输出两个分支，`content` 块只定义一次、另一处用 `{{ self.content() }}`；文章页守卫 `{% set is_doc = page and page.content is defined and not page.is_homepage %}`；标题提取用 `page.content.find('<h1')` / `find('</h1>', start)` 切片。
2. `theme/overrides/partials/yd-doc-head.html`：`{% if yd_h1 %}{{ yd_h1 | safe }}{% else %}<h1>{{ page.title | d(config.site_name, true) }}</h1>{% endif %}` 包在 `.yd-title-block`；其后 `<hr class="yd-divider">`、两个 `.yd-spec-block`（规格行文案见 Global Constraints）、`{% include "partials/actions.html" %}`。
3. `theme/overrides/partials/content.html`：保留 `tags` include 与首页 `.yd-home` 分支；文档分支改为 `yd_body` + `.yd-post-nav`；末尾保留 `source-file` / `feedback` / `comments` include；移除旧 `.yd-doc-header` 与补 h1 逻辑。
4. `theme/overrides/partials/toc.html`：标题改为 `<div class="md-nav__title">目录</div>`；`{% if toc %}` 的 `{% else %}` 分支输出 `.yd-toc-empty`。
5. `theme/overrides/partials/footer.html`：按 Interfaces 输出 `.yd-footer-block`。
6. `mkdocs.yml`：features 删除 `- navigation.footer`。

- [x] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_site_build.py -q`
Expected: PASS（若 `test_footer_navigation_and_toc_title` 旧断言仍在，先按 Step 1 一并改写）

- [x] **Step 5: 提交**

```bash
git add theme/overrides mkdocs.yml tests/test_site_build.py
git commit -m "feat(theme): 文章页改为标题区 + 左目录 + 文末上下篇 + 博客页脚"
```

---

### Task 3: 样式层（custom.css 第 12 章）

**Files:**
- Modify: `theme/assets/custom.css`
- Test: `tests/test_site_build.py`

**Interfaces:**
- Consumes: Task 2 的 DOM 类名（`.yd-doc`、`.yd-doc-head`、`.yd-title-block`、`.yd-divider`、`.yd-spec-block`、`.yd-spec-label`、`.yd-doc-body`、`.yd-post-nav*`、`.yd-footer-block`、`.yd-field`、`.yd-toc-empty`）。
- Produces: 第 12 章「文章页照搬博客版式（方案 B）」，全部选择器以 `.yd-doc` 作用域限定（页脚除外），以及 Task 4 依赖的类：`.yd-toc-number`、`.yd-toc-label`、`.yd-toc-progress`（`.is-visible`）、`.yd-toc-active`、`.yd-toc-flash`。

- [x] **Step 1: 写失败测试**

在 `tests/test_site_build.py` 的 `test_custom_css_layout_and_components_contract` 选择器列表追加 `.yd-toc-number`、`.yd-toc-progress`、`.yd-toc-label`、`.yd-toc-flash`、`.yd-toc-active`、`.yd-toc-empty`；新增：

```python
    def test_article_layout_css_matches_blog_metrics(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(encoding="utf-8")
        self.assertIn("12. 文章页照搬博客版式", css)
        self.assertRegex(
            css,
            r"\.yd-doc \.yd-doc-body\s*\{[^}]*grid-template-columns:\s*10rem minmax\(0,\s*45rem\);",
        )
        self.assertRegex(css, r"\.yd-doc \.md-sidebar--secondary\s*\{[^}]*position:\s*sticky;")
        self.assertRegex(css, r"\.yd-doc \.md-sidebar--secondary\s*\{[^}]*align-self:\s*start;")
        self.assertRegex(css, r"\.yd-doc \.md-typeset\s*\{[^}]*line-height:\s*2;")
        self.assertRegex(css, r"\.yd-doc \.md-typeset\s*\{[^}]*letter-spacing:\s*0\.04em;")
        self.assertRegex(css, r"\.yd-doc \.yd-doc-head h1\s*\{[^}]*font-size:\s*1\.92rem;")
        self.assertRegex(css, r"\.yd-doc \.yd-doc-head h1\s*\{[^}]*overflow-wrap:\s*anywhere;")
        self.assertRegex(css, r"\.yd-toc-label\s*\{[^}]*-webkit-line-clamp:\s*2;")
        self.assertIn("@media (max-width: 1099px)", css)
        self.assertNotIn("@media (min-width: 1100px)", css)
```

- [x] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_site_build.py -q`
Expected: FAIL（第 12 章不存在）

- [x] **Step 3: 实现 CSS**

1. 删除旧眉标死规则：`theme/assets/custom.css` 中 `.yd-doc-header` / `.yd-doc-header__eyebrow` / `.yd-doc-header__index` / `.yd-doc-header__group` 的四处规则（约第 122、1014–1045、1792–1799、2958–2975 行），保留同组其它选择器。
2. 文件末尾追加第 12 章，数值按 Global Constraints 换算：
   - `.md-content.yd-doc { display: block; padding: 0 0 0 var(--yd-space-5); }`
   - `.yd-doc .yd-doc-head { position: relative; padding: var(--yd-space-8) 0 var(--yd-space-6); text-align: center; }`、`h1` 1.92rem/700/1.3/-0.01em/`overflow-wrap: anywhere`、`.headerlink { display: none }`、`.md-content__button { top: var(--yd-space-6); right: 0 }`
   - `.yd-divider { margin: var(--yd-space-5) 0; border: 0; border-top: 1px solid var(--yd-line); }`
   - `.yd-spec-block`（mono、0.68rem、letter-spacing 0.1em、line-height 1.9、`var(--yd-muted)`）、`.yd-spec-label`（`var(--yd-ink)`、700）、`strong`（`var(--yd-ink)`、600）
   - `.yd-doc .yd-doc-body { display: grid; grid-template-columns: 10rem minmax(0, 45rem); gap: var(--yd-space-7); align-items: start; }`、`> .md-content__inner { padding: 0; margin: 0; max-width: none; width: auto; }`
   - `.yd-doc .md-sidebar--secondary { position: sticky; top: calc(var(--yd-header-height) + var(--yd-space-5)); align-self: start; width: auto; padding: 0; border: 0; background: transparent; }`（**不要**设置 `display`，保留 `hidden` 与既有 ≤1099px 隐藏规则）
   - `.yd-doc .md-nav--secondary { position: relative; padding-left: var(--yd-space-5); border-left: 1px solid var(--yd-line-soft); }`、链接 `display: flex; align-items: baseline; gap: 0.4rem; margin-left: -0.5rem; padding: 0.3rem 0.5rem; font-size: 0.64rem;`、嵌套链接 `padding-left: 1.25rem; font-size: 0.58rem;`、`.yd-toc-active`（`color: var(--yd-ink); font-weight: 600; background: rgba(17, 17, 17, 0.06);`）
   - `.yd-toc-number { min-width: 1.4em; text-align: right; opacity: 0.7; font-size: 0.5rem; }`、`.yd-toc-label { flex: 1; min-width: 0; white-space: normal; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }`
   - `.yd-toc-progress { position: absolute; left: -1px; top: 0; width: 2px; height: 0.88rem; background: var(--yd-ink); opacity: 0; transition: transform 0.3s, opacity 0.3s; }` + `.yd-toc-progress.is-visible { opacity: 1 }`
   - `.yd-toc-flash { background: rgba(17, 17, 17, 0.12) !important; }`、`.yd-toc-empty { margin: 0; color: var(--yd-muted); font-size: 0.58rem; }`
   - `.yd-doc .md-typeset { font-size: 0.78rem; line-height: 2; letter-spacing: 0.04em; }` + `p { letter-spacing: 0.04em }`
   - `.yd-doc .yd-post-nav`（flex、gap space-5、`margin: var(--yd-space-6) 0 0`）、`__card`（`flex: 1 1 0; display: block; padding: 0.6rem 1rem; border: 1px solid var(--yd-line-soft); background: var(--yd-paper-raised); font-family: var(--yd-font-mono); font-size: 0.68rem; letter-spacing: 0.06em;`、`:hover { border-color: var(--yd-ink); box-shadow: 4px 4px 0 var(--yd-ink); }`）、`--next { text-align: right }`、`__dir { display: block; color: var(--yd-muted); font-size: 0.56rem; }`
   - `.md-footer { background: transparent; border-top: 0; }`、`.yd-footer-block`（`max-width: var(--yd-container); margin: 0 auto; padding: var(--yd-space-6); border-top: 1px solid var(--yd-line); text-align: center; font-family: var(--yd-font-mono); font-size: 0.64rem; letter-spacing: 0.08em; line-height: 1.9; color: var(--yd-muted);`）、`.yd-footer-block a { color: var(--yd-muted); text-decoration: none; }`、`.yd-field { color: var(--yd-ink); font-weight: 600; }`
   - `@media (max-width: 1099px) { .yd-doc .yd-doc-body { grid-template-columns: minmax(0, 45rem); justify-content: center; } .yd-doc .md-sidebar--secondary { display: none; } }`
   - `@media (max-width: 767px) { .yd-doc .yd-doc-head { padding: var(--yd-space-6) 0 var(--yd-space-5); } .yd-doc .yd-doc-head h1 { font-size: 1.5rem; } .yd-doc .yd-post-nav { flex-direction: column; } .yd-doc .yd-post-nav__card--next { text-align: left; } }`

- [x] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_site_build.py -q`
Expected: PASS

- [x] **Step 5: 提交**

```bash
git add theme/assets/custom.css tests/test_site_build.py
git commit -m "style: 追加第 12 章文章页博客版式并移除旧眉标样式"
```

---

### Task 4: 交互层（目录编号与滑动指示条）

**Files:**
- Modify: `theme/assets/custom.js`
- Test: `tests/test_site_build.py`

**Interfaces:**
- Consumes: Task 2 的 `nav.md-nav--secondary` 与 `ul.md-nav__list[data-md-component="toc"]`、`article.md-content__inner` 内的 `h2` / `h3`（带 `id`）；Task 3 的类名。
- Produces: `enhanceDocToc()`（在 `DOMContentLoaded` 与已加载时调用）：为每个目录链接插入 `<span class="yd-toc-number">NN</span>`（h2/h3 扁平连续编号，从 `01` 起）并给原有文本节点包一层 `<span class="yd-toc-label">`；追加 `<div class="yd-toc-progress">`；滚动时用 `requestAnimationFrame` 找到最后一个 `getBoundingClientRect().top <= headerHeight + 24` 的标题，给对应链接加 `.yd-toc-active` 并把指示条 `transform: translateY(<link.offsetTop>px)` + `.is-visible`；点击目录链接给链接加 `.yd-toc-flash` 并在 1200ms 后移除；无标题或无目录时不创建指示条。不得出现 `mermaid` 字样。

- [x] **Step 1: 写失败测试**

在 `tests/test_site_build.py` 的 `test_theme_config_tokens_and_local_fonts` 中，把 JS 断言扩展为：

```python
        for token in (
            "aria-label",
            "role",
            "tabindex",
            "keydown",
            "Enter",
            "DOMContentLoaded",
            "yd-toc-number",
            "yd-toc-label",
            "yd-toc-progress",
            "yd-toc-active",
            "yd-toc-flash",
            "requestAnimationFrame",
        ):
            self.assertIn(token, js)
        for forbidden in ("mermaid", "http://", "https://"):
            self.assertNotIn(forbidden, js)
```

- [x] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_site_build.py::SiteBuildTest::test_theme_config_tokens_and_local_fonts -q`
Expected: FAIL（`yd-toc-number` 等不存在）

- [x] **Step 3: 实现 JS**

在 `theme/assets/custom.js` 的 IIFE 内新增 `enhanceDocToc` 函数并在 `DOMContentLoaded` / 已加载分支与 `enhanceSearchTriggers` 一起调用；`headerHeight` 取 `document.querySelector(".md-header")` 的 `getBoundingClientRect().height`（缺失时用 56）；滚动监听用 `{ passive: true }`；对 `h2`/`h3` 的 `id` 与目录链接 `href="#id"` 建立映射（`decodeURIComponent` 后比较）。

- [x] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_site_build.py -q`
Expected: PASS

- [x] **Step 5: 提交**

```bash
git add theme/assets/custom.js tests/test_site_build.py
git commit -m "feat(theme): 目录扁平编号与滑动指示条"
```

---

### Task 5: 全量验证与三档截图

**Files:**
- Modify: 无（仅验证；如发现样式问题回到 Task 3 修）

**Interfaces:**
- Consumes: Task 1–4 的全部产物。
- Produces: 验证结论与截图（`~/yd-shots/yd-doc-1440.png`、`yd-doc-1280.png`、`yd-doc-390.png`）。

- [x] **Step 1: 严格构建 + 全量测试**

Run: `.venv/bin/python -m mkdocs build --strict && .venv/bin/python -m pytest -q`
Expected: 构建无 warning 退出 0；测试全绿（`test_deploy_script.py` 不受本次改动影响）。

- [x] **Step 2: 三档截图**

Run（本地静态服务已在 `site/` 上跑 4198；若未启动先 `cd site && python3 -m http.server 4198 --bind 127.0.0.1 &`）：

```bash
node ~/yd-shots/shot.mjs http://127.0.0.1:4198/operations/ ~/yd-shots/yd-doc-1440.png 1440 1200
node ~/yd-shots/shot.mjs http://127.0.0.1:4198/operations/ ~/yd-shots/yd-doc-1280.png 1280 1200
node ~/yd-shots/shot.mjs http://127.0.0.1:4198/operations/ ~/yd-shots/yd-doc-390.png 390 900
```

Expected: 1440 档 = 左导航 + 左目录（编号、细线轨道）+ 居中标题 + 规格行 + 正文；1280 档同上且正文不溢出；390 档单列、无左目录、上下篇纵向堆叠。截图必须写到 `~/yd-shots/`（写 `/tmp/opencode` 会 Permission denied）。

- [x] **Step 3: 滚动验证目录高亮**

用截图脚本的 `waitExpr` 滚动到正文中部后截图，确认当前章节链接带 `.yd-toc-active` 且指示条位于该链接左侧；若 Material `toc.follow` 与自建高亮冲突（两者同时加粗），以自建 `.yd-toc-active` 为准并确认无样式抖动。

- [x] **Step 4: 汇报**

向用户汇报：改动清单、测试结果、三档截图路径，以及 Global Constraints 中的偏差（正文保持 0.78rem、规格行不含比例与浏览、上下篇移到文末、页脚只留信息块、英文分组名只在同步脚本维护）。

---

## 实现记录（2027-01-01）

提交顺序：`e754e93`（同步脚本）→ `e393f12`（结构）→ `769424b`（样式）→ `fe80f06`（目录交互）→ `1e7a6e1`（吸顶与高亮修复）→ `01d56ce`（勾选）。

验证：`.venv/bin/python -m unittest tests.test_site_build tests.test_sync_docs tests.test_deploy_script` → 48 tests OK；`mkdocs build --strict` 通过；1440 / 1280 / 390 三档与首页截图核对，均无横向溢出，目录与左侧导航吸顶生效。

踩坑与结论（后续改主题时先看这里）：

1. **改了 `theme/assets/*` 必须先同步再构建。** `extra_css` 解析到 `src/assets/`，而 `src/` 由 `scripts/sync_docs.py` 从 `theme/assets/` 复制且被 gitignore。顺序：`.venv/bin/python scripts/sync_docs.py --yunbot-dir /home/xiaji/code/yunbot` → `.venv/bin/python -m mkdocs build --strict`；用 `md5sum src/assets/custom.css theme/assets/custom.css site/assets/custom.css` 确认三者一致。
2. **`body { overflow-x: hidden }` 会让全站 `position: sticky` 失效。** 它把 body 变成滚动容器（computed `overflow: hidden auto`），sticky 元素相对不滚动的 body 定位，于是目录和左侧导航都跟着页面滚走。已改为 `overflow-x: clip`（第 11 章 body 规则）。
3. **Material 脚本会往 `.md-sidebar` 写内联 `top: 56px`**，压过样式表规则。目录吸顶位置用 `top: calc(var(--yd-header-height) + var(--yd-space-5)) !important` 固定为 80px。
4. **目录高亮只留自建的一处。** Material `toc.follow` 的 `--active` 与自建 `.yd-toc-active` 判定阈值不同，会同时点亮两项；第 12 章把 `--active` / `--passed` 的字色、边框、背景、字重全部还原。
5. **Material 的 `.md-nav--secondary .md-nav__title` 自带 sticky + 背景 + box-shadow**（目录标题灰底的来源），第 12 章在 `.yd-doc` 作用域内中和。
6. **文章页 article 内的 `partials/content.html` 必须直接 include**，不能包 `{% block content %}`——Jinja 嵌套 block 看不到外层 block 里 `{% set %}` 的 `yd_h1` / `yd_body`，会导致正文重复 h1。404 页仍走非 doc 分支的 `{% block content %}`。
7. **正文 0.78rem 与博客 .95rem 像素等价**（文档站 `html{font-size:125%}` → 1rem = 20px；博客 1rem = 16px），不要照抄博客的 rem 数值。
