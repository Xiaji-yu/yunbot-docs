# YunBot 文档站 UI 与排版重构实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用 YunBot 的工程图纸设计规范重构文档站 UI 和排版，让首页、侧栏、文章页、移动端和暗色模式都成为统一的「墨绿纸色」工程手册。

**Architecture:** 内容仍由 `scripts/sync_docs.py` 从 YunBot 同步；同步时给文档写入 front matter 元数据，并把首页 README 摘录重排为 Hero、能力卡、文档托盘和 README CTA。主题层通过少量 Material partial 覆盖（logo、source、nav-item、content）和 `tokens.css` + `custom.css` 完成布局与视觉，不引入新依赖、不改服务器和部署链路。

**Tech Stack:** MkDocs Material 9.8.3、Python 3.14、原生 CSS（含 `@font-face`）、原生 JavaScript、Material 内置图标与 `pymdownx.emoji`、自托管 JetBrains Mono woff2。

**Spec:** `docs/superpowers/specs/2026-12-31-yunbot-docs-ui-design.md`

## Global Constraints

- 不修改 `Xiaji-yu/YunBot` 上游 `docs/` 正文、标题或锚点；内容源不变。
- 不引入新 Python/Node 依赖，不新增外部字体、脚本、样式、图片或请求；字体只自托管，图标全部内联 SVG。
- 不修改 `server/index.cjs`、`ecosystem.config.cjs`、`nginx/`、`scripts/deploy.sh`、`.github/workflows/ci.yml`。
- 保留现有 URL 结构、子路径 `/yunbot/docs/`、链接改写、原始 README 行号报错、中文锚点、中文搜索、离线 Mermaid、`mkdocs build --strict`。
- 颜色、间距、字体、圆角、动效必须来自设计文档第 4 节 token；`style` 不写外链，CSS `url()` 只能是相对路径。
- 设计遵循四条规则：统一间距刻度；正文无衬线、数字/代码等宽；灰阶为主、单一墨绿强调；图标成列、文字共用左边线。
- 中文回答与中文文案；每次 commit 只包含该任务文件。

## Review Focus

1. **生成 HTML 包装吞掉 Markdown 链接**：`md_in_html` 包裹的 Hero 按钮、能力卡和文档卡片若缺少空行/`markdown="1"`，链接不会渲染成 `<a>` 或被链接改写遗漏；构建测试断言 Hero 两个按钮与 16 张卡片的真实 `href` 均为站内相对链接。
2. **Front matter 破坏 YAML 或锚点**：中文、冒号、引号写入 front matter 时若未正确加引号，构建失败或页面正文偏移；测试断言每篇文档 front matter 字段完整、编号 01–16 连续且构建通过、中文锚点仍存在。
3. **Material 搜索触发无法键盘打开或脚本报错**：`custom.js` 在 DOM 就绪前运行或重复绑定会导致搜索打不开/重复切换；测试断言脚本含 DOM 就绪包裹、`role=button`、`tabindex=0`、`aria-label=搜索`、Enter/Space 处理且无 Mermaid 字样；浏览器验收手动检查。
4. **CSS 资源逃出子路径或外部化**：`@font-face` 或装饰图引用根绝对路径/外链会让 `/yunbot/docs/` 下 404 或外泄请求；测试扫描 `tokens.css`、`custom.css` 的所有 `url(...)` 只允许相对路径，并断言字体文件已复制到站点。
5. **暗色/窄屏不可用或横向溢出**：只写亮色或只写桌面断点会导致暗色文字看不清、手机页面横向滚动；测试断言 `tokens.css` 含完整亮/暗 token，`custom.css` 含 `1099px`/`767px` 断点、`prefers-reduced-motion` 和横向滚动容器规则。

---

### Task 1: 同步生成文档元数据与新首页结构

**Files:**
- Modify: `scripts/sync_docs.py`
- Test: `tests/test_sync_docs.py`

**Interfaces:**
- Consumes: 现有 `NAV_GROUPS`、`DOC_META`、`rewrite_markdown`、`build_homepage`、`sync`。
- Produces:
  - `GROUP_ICONS: dict[str, str]`：5 个分组名到 Material 图标名，顺序与 `NAV_GROUPS` 一致：部署与配置 `material/server`、功能手册 `material/book-open-variant`、记忆与人格 `material/memory`、运维与排障 `material/lifebuoy`、开发参考 `material/code-braces`。
  - `DOC_ICONS: dict[str, str]`：16 篇文档各自的 Material 图标名（全部使用已确认存在的图标）：`deploy-nas` `material/server-network`、`configuration` `material/tune-variant`、`feishu` `material/send`、`features-messaging` `material/message-text`、`features-memory-and-kb` `material/memory`、`features-community` `material/account-group`、`features-skills` `material/tools`、`features-mcp` `material/puzzle`、`features-interaction` `material/robot-happy`、`memory-and-persona` `material/account-heart`、`memory-architecture-table` `material/table-large`、`operations` `material/lifebuoy`、`restore-drill` `material/backup-restore`、`PITFALLS` `material/shield-key`、`web-api-contract` `material/api`、`GENERAL-GUIDELINES` `material/book-open-variant`。
  - 文档 front matter 字段：`title`、`description`、`icon`、`doc_group`、`doc_index`（`01`–`16` 按 `NAV_GROUPS` 顺序连续）、`doc_total`（`16`），所有字符串值用 YAML 双引号安全转义；首页 front matter `hide: [toc]`。
  - 首页标记：`yd-hero`、`yd-eyebrow`、`yd-button`/`yd-button--primary`、`yd-cap-grid`/`yd-cap-card`/`yd-cap-index`、`yd-doc-group`/`yd-group-index`、`yd-card-index`、`yd-readme-cta`，保留 `.doc-cards`、`.doc-card` 与 `**[标题](docs/x.md)` 卡片链接。
  - `build_homepage(readme_text, repo_root)` 返回不含 front matter 的正文；`sync(yunbot_dir, out_dir, assets_dir)` 负责在写文件时包 front matter。

- [ ] **Step 1: 更新并新增同步测试**

在 `tests/test_sync_docs.py` 新增/调整以下测试（保留现有代码块保护、原始行号、必需小节缺失、断链报错测试）：
- `test_sync_writes_doc_front_matter_and_homepage_toc_meta`：对真实 `tests` 使用的小型 README 夹具跑 `sync(...)`；断言 `index.md` 以 `---\nhide: [toc]\n---\n\n` 开头；每篇白名单文档以 `---\n` 开头，包含 `title`、`description`、`icon`、`doc_group`、`doc_index`、`doc_total: "16"`；`doc_index` 按 `NAV_GROUPS` 顺序恰为 `"01"`…`"16"`，`icon` 等于 `DOC_ICONS[name]`，`doc_group` 与分组一致；`build_homepage` 返回值本身不含 `hide:`。
- `test_homepage_has_hero_capabilities_trays_and_buttons`：用真实 `../yunbot/README.md` 或完整夹具调用 `build_homepage`；断言包含 `<div class="yd-hero" markdown="1">`、`<p class="yd-eyebrow">` 文本 `YUNBOT / 工程手册 · DOCS`、`[部署指南](deploy-nas/)`、`[快速开始](#快速开始)`；包含 `## 核心能力`，`class="yd-cap-card"` 出现 6 次，编号 `01`…`06` 各一次，6 个能力名称都在；包含 5 个 `class="yd-doc-group"`、5 个 `class="yd-group-index"`（`01`…`05`）和 5 个 `:material-...:` 分组图标；16 个 `class="doc-card"`、16 个 `yd-card-index`（`01`…`16`）、16 个站内卡片链接；包含 `yd-readme-cta` 与 GitHub README 外链；不包含 `**核心能力**`。
- `test_homepage_requires_capability_list`：删除 README 的 `**核心能力**` 或其列表项后 `build_homepage` 抛 `SyncError`；能力项后缺失说明也抛 `SyncError`。
- `test_homepage_readme_link_errors_keep_original_lineno`：在 README 的简介、某个必需章节、某个能力说明里分别放一个不存在的 `docs/missing.md` 链接，断言 `SyncError` 报的是 README 原始行号，而不是拼接后首页行号。

- [ ] **Step 2: 运行测试确认失败**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest tests.test_sync_docs -v`
Expected: 新增测试因缺少 front matter/新标记而 FAIL，旧测试仍通过。

- [ ] **Step 3: 实现同步脚本改动**

在 `scripts/sync_docs.py`：
- 增加 `GROUP_ICONS`、`DOC_ICONS`；由 `NAV_GROUPS` 计算全局索引与分组索引。
- 新增 `_front_matter(fields: dict[str, str]) -> str`（用 `json.dumps(value, ensure_ascii=False)` 生成双引号 YAML 标量；首页用固定 `hide: [toc]`）。在 `sync()` 中给每篇文档正文前写 front matter，给 `index.md` 前写首页 front matter。
- 重写 `build_homepage()` 的组装：`_split_readme_sections` 已返回 `(lineno, line)`；从 preamble 剥离 shields 行后解析 H1、H1 与 `**核心能力**` 之间的简介段落、`**核心能力**` 后的 `- **名称**：说明` 列表（支持中英文冒号；跳过空行；缺少标题或列表/说明时抛 `SyncError("README.md: 缺少必需内容 **核心能力**")`）。生成顺序：`<div class="yd-hero" markdown="1">`（eyebrow、H1、简介、两个按钮）→ `## 核心能力` + `yd-cap-grid`（6 张 `yd-cap-card`，每张含 `yd-cap-index`、`**名称**`、说明）→ `## 文档导航` + 5 个 `yd-doc-group`（每组 `### :material-xxx: 分组名 <span class="yd-group-index">NN</span>` 与 `.doc-cards`，卡片含 `<span class="yd-card-index">NN</span>`、`**[标题](docs/x.md)**`、描述）→ 原三个必需章节（保留行号映射）→ `yd-readme-cta` 包住 `[在 GitHub 查看完整 README](...)`。所有引用 README 原文的行仍带着原始行号进入 `rewrite_markdown(..., line_numbers=...)`；新生成的包裹行行号为 `None`。能力说明与简介中的坏链必须通过其原始行号报错。
- 保持 `rewrite_markdown` 及现有代码块保护逻辑不改；卡片链接仍走 `docs/<name>` 相对链接改写，确保最终为站内 `name/`。

- [ ] **Step 4: 运行测试并验证真实同步**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest tests.test_sync_docs -v`
Expected: PASS。
Run: `YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py`
Expected: 成功写入 `src/`；`head -20 src/index.md` 显示 `hide: [toc]` 与 `yd-hero`；`head -12 src/operations.md` 显示 front matter；`src/` 中 16 篇文档存在。

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_docs.py tests/test_sync_docs.py
git commit -m "feat: 同步生成文档元数据与新首页结构"
```

---

### Task 2: 主题配置、模板与静态资源骨架

**Files:**
- Modify: `mkdocs.yml`, `theme/assets/custom.js`, `theme/overrides/partials/actions.html`
- Create: `theme/assets/tokens.css`, `theme/assets/fonts/jetbrains-mono-latin-400-normal.woff2`, `theme/assets/fonts/jetbrains-mono-latin-700-normal.woff2`, `theme/assets/fonts/OFL-JetBrainsMono.txt`, `theme/overrides/partials/logo.html`, `theme/overrides/partials/source.html`, `theme/overrides/partials/nav-item.html`, `theme/overrides/partials/content.html`
- Test: `tests/test_site_build.py`

**Interfaces:**
- Consumes Task 1 的 front matter 字段 `title`/`description`/`icon`/`doc_group`/`doc_index`/`doc_total`、首页类名与图标短代码，以及 `GROUP_ICONS` 对应的分组顺序/图标/编号。
- Produces:
  - `mkdocs.yml`：移除 `navigation.tabs`；`extra_css` 为 `assets/tokens.css`、`assets/custom.css`（按此顺序）；`markdown_extensions` 增加 `pymdownx.emoji`（`emoji_index: !!python/name:material.extensions.emoji.twemoji`，`emoji_generator: !!python/name:material.extensions.emoji.to_svg`）；`extra.nav_groups` 列表依次为 `{title: 部署与配置, icon: material/server, index: "01"}`、`{title: 功能手册, icon: material/book-open-variant, index: "02"}`、`{title: 记忆与人格, icon: material/memory, index: "03"}`、`{title: 运维与排障, icon: material/lifebuoy, index: "04"}`、`{title: 开发参考, icon: material/code-braces, index: "05"}`。
  - 模板类名：`.yd-brand-mark`、`.yd-repo-link`、`.yd-nav__group`、`.yd-nav__group-title`、`.yd-nav__icon`、`.yd-nav__index`、`.yd-nav__item`、`.yd-home`、`.yd-doc-header`、`.yd-doc-header__eyebrow`。
  - 资源：`tokens.css` 含 `@font-face`（JetBrains Mono 400/700，`font-display: swap`，`url("fonts/jetbrains-mono-latin-400-normal.woff2")` 等相对路径）与设计文档 4.1/4.3 的全部亮/暗 `--yd-*` token；`custom.js` 仅做搜索触发键盘增强。
  - 模板渲染结构：顶栏 logo 内联 SVG；`source.html` 静态链接无 `data-md-component="source"`；`nav-item.html` 输出首页 + 5 分组 + 16 文档并保留 `.md-nav`/`.md-nav__list`/`.md-nav__item`/`.md-nav__link` 和 active/`aria-current="page"`；`content.html` 首页包 `.yd-home`，文档页在 `page.content` 前输出 `.yd-doc-header`（`DOC NN / 16` + 分组名），并保留 tags/actions/source-file/feedback/comments。

- [ ] **Step 1: 写模板/资源结构测试**

在 `tests/test_site_build.py` 新增（继续复用现有构建夹具和 `YUNBOT_DIR`）：
- `test_theme_config_tokens_and_local_fonts`：构建首页 HTML 的 `<link>` 顺序包含 `assets/tokens.css` 在 `assets/custom.css` 前；不存在 `md-tabs`；`site/assets/fonts/jetbrains-mono-latin-400-normal.woff2`、`...-700-normal.woff2`、`OFL-JetBrainsMono.txt` 存在且 woff2 文件非空；`site/assets/tokens.css` 含 `@font-face`、`font-display: swap`、`--yd-paper`、`--yd-accent`、`[data-md-color-scheme="slate"]`、`--yd-space-1`…`--yd-space-8`；`custom.js` 不含 `.mermaid`、`mermaid.run`、`mermaid`，含 `aria-label`、`role`、`tabindex`、`keydown`、`Enter`，并包裹在 DOM 就绪逻辑内。
- `test_sidebar_groups_icons_and_active_state`：`index.html` 有 5 个 `yd-nav__group`、组编号 `01`…`05`、5 个组图标 `<svg`，16 个 `yd-nav__index` 覆盖 `01`…`16`；`deploy-nas/index.html` 的侧栏存在 `md-nav__link--active` 且包含 `aria-current="page"`，激活链接文本为 `NAS 部署指南`；首页链接也处于 active；`nav` 中保留 `md-nav`、`md-nav__list`、`md-nav__item`、`md-nav__link`。
- `test_static_repo_link_and_no_github_api_component`：任意页面 HTML 不含 `data-md-component="source"` 与 `api.github.com`；存在 `class="md-source` 且 `href="https://github.com/Xiaji-yu/YunBot"` 的静态链接，链接文本含 `GitHub`；`md-source__repository` 不再依赖 Material source JS。
- `test_home_wrapper_doc_header_and_toc_meta`：`index.html` 恰好一个 `class="yd-home"`，不含 `yd-doc-header`，右侧目录容器不可见（`hidden` 属性或不存在）；`deploy-nas/index.html` 含 `yd-doc-header` 与 `DOC 01 / 16`、`部署与配置`；`feishu/index.html` 含 `DOC 03 / 16`；16 篇文档页的 `yd-doc-header` 编号与 `DOC_ICONS` 对应的 01–16 一致；首页仍有 `yd-hero` 渲染出的真实 `<a href="deploy-nas/">` 与 `href="#快速开始"`，16 张 `.doc-card` 的真实 `href` 仍为站内目录 URL（非 `http`/`/` 开头）。
- 保留并检查现有搜索索引、Mermaid、编辑链接、strict 坏链测试仍通过。

- [ ] **Step 2: 运行测试确认失败**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest tests.test_site_build -v`
Expected: 新增测试因缺少模板/资源/新标记而 FAIL。

- [ ] **Step 3: 实现主题配置、模板与资源**

- 复制字体三件套：`cp /home/xiaji/code/yunbot/web/src/assets/fonts/{jetbrains-mono-latin-400-normal.woff2,jetbrains-mono-latin-700-normal.woff2,OFL-JetBrainsMono.txt} theme/assets/fonts/`。
- 新建 `theme/assets/tokens.css`：写两个 `@font-face`（`font-weight: 400` / `700`，`font-display: swap`，相对 `fonts/...`）和亮/暗 `--yd-*` 颜色、间距、圆角、动效变量（按设计文档 4.1/4.3 精确值；亮色 `:root`，暗色 `[data-md-color-scheme="slate"]`）。
- 修改 `mkdocs.yml`：按 Interfaces 更新 features、extra_css、emoji 扩展、`extra.nav_groups`；保留 `theme.font: false`、现有 nav、搜索、Mermaid 配置。
- 新建 `theme/overrides/partials/logo.html`：内联 SVG 墨色方块 + 右下角强调色小方块（约 24×24，加 `aria-hidden="true"`）；不写图片文件。
- 新建 `source.html`：静态外链 `https://github.com/Xiaji-yu/YunBot`，图标用 `.icons/fontawesome/brands/github.svg`（先确认存在；不存在则用 `material/source-branch` 等内置图标），文本 `GitHub`，`target="_blank" rel="noopener"`，无 `data-md-component`。
- 新建 `nav-item.html`：按本站两层结构实现 macro `render(nav_item, path, level)`；首页项用 `nav_item.is_homepage` 加 home 图标并输出 `md-nav__item--active`/`md-nav__link--active`/`aria-current="page"`；分组从 `config.extra.nav_groups` 按标题匹配图标/编号（Jinja `namespace` 查找），输出分组头与嵌套 `<nav class="md-nav" data-md-level="2">` + `<ul class="md-nav__list">`；文档项读取 `nav_item.meta.icon`/`doc_index`，输出 20px 图标列、标题、右侧编号，当前页带 active 和 `aria-current="page"`；所有图标 `aria-hidden="true"`，装饰性 span 不抢文本。
- 新建 `content.html`：`{% if page.is_homepage %}<div class="yd-home">{{ page.content }}</div>{% else %}` 文档页输出 `.yd-doc-header`（当 `page.meta.doc_index` 存在时，含 `DOC {{ ... }} / {{ page.meta.doc_total }}` 与 `page.meta.doc_group`）再 `{{ page.content }}`；保留 tags、actions、h1 兜底、source-file、feedback、comments。
- 更新 `actions.html`：保持首页不显示编辑链接；给编辑按钮加 `aria-label="编辑此页"` 或保留 title，类名不变。
- 重写 `theme/assets/custom.js`：`DOMContentLoaded`（或 readyState 判断）内找到 `label.md-header__button[for="__search"]`，设置 `role="button"`、`tabindex="0"`、`aria-label="搜索"`，在 `keydown` 的 Enter/空格时 `preventDefault()` 并 `.click()`；文件中不要出现 `mermaid` 任何字样。

- [ ] **Step 4: 运行测试并做第一次严格构建**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest tests.test_site_build -v`
Expected: PASS。
Run: `YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py && .venv/bin/mkdocs build --strict`
Expected: 构建成功，无断链/未识别链接/断锚警告；检查 `site/assets/fonts/` 存在字体文件；`site/index.html` 有内联 SVG 图标与真实站内链接。

- [ ] **Step 5: Commit**

```bash
git add mkdocs.yml theme/assets/tokens.css theme/assets/fonts theme/assets/custom.js theme/overrides/partials tests/test_site_build.py
git commit -m "feat: 搭建工程图纸主题模板与本地字体"
```

---

### Task 3: 视觉样式、响应式排版与文档更新

**Files:**
- Modify: `theme/assets/custom.css`, `README.md`
- Test: `tests/test_site_build.py`

**Interfaces:**
- Consumes Task 2 的 `tokens.css` 变量、模板类名和 Material DOM 结构。
- Produces: 完整 `custom.css`，覆盖设计文档第 4/5 节的 Material 变量映射、顶栏、搜索、侧栏、首页组件、文档排版、代码/表格/提示块、目录、页脚、暗色、移动端、焦点与 reduced-motion。

- [ ] **Step 1: 写样式契约与子路径扫描测试**

在 `tests/test_site_build.py` 新增/扩展：
- `test_design_tokens_complete`：读取 `theme/assets/tokens.css`，逐项断言亮色/暗色关键值：`--yd-paper`（`#f4f2eb` / `#0b1f1a`）、`--yd-paper-raised`（`#fbfaf5` / `#122d26`）、`--yd-ink`（`#18201d` / `#e9e5d8`）、`--yd-accent`（`#275d4d` / `#8cc7b5`）、`--yd-line-soft`（`#d1d3ca` / `#1e3a32`）、spacing 1–8（4/8/12/16/24/32/48/64px）、圆角与 `--yd-motion-fast: 160ms`/`--yd-motion-normal: 240ms`。
- `test_custom_css_layout_and_components_contract`：读取 `theme/assets/custom.css`，断言包含并映射：`[data-md-color-scheme="default"]`/`slate` 下 Material 变量、`.md-header`、`.md-search__form`、`.md-sidebar--primary`、`.yd-nav__group`、`.yd-nav__link`/`.md-nav__link`（或实际选择器）、`.md-typeset`、`.yd-hero`、`.yd-cap-grid`、`.yd-cap-card`、`.yd-doc-group`、`.doc-cards`、`.doc-card`、`.yd-readme-cta`、`.yd-doc-header`、`.md-typeset table`、`.md-typeset pre`、`.md-typeset blockquote`、`.admonition`、`.md-nav--secondary`、`.md-footer`；含 `@media (max-width: 1099px)`（或等价断点语法）和 `@media (max-width: 767px)`、`prefers-reduced-motion: reduce`、`:focus-visible`、`overflow-x: auto`；含 `radial-gradient`/`linear-gradient` 的 Hero 网格背景；无 `http://`/`https://`/`url(/` 外链或根路径。
- `test_stylesheet_urls_and_search_index_stay_under_subpath`：扫描生成站点 `assets/tokens.css`、`assets/custom.css` 中所有 `url(...)`（排除 `data:`）：每个值不得以 `/`、`//` 或 `http(s):` 开头，不得包含 `..`；断言引用的本地字体路径在 `site/assets/` 实际存在。读取 `site/search/search_index.json`：每个 `docs[].location` 不得以 `/` 开头、不得是 `http(s)`/`//`、不得含 `..`；文档 location 覆盖 16 个目录 URL；首页 location 为空字符串或站内相对路径（不以 `/` 开头）。
- 保留 `test_generated_pages_stay_under_subpath` 的 HTML 检查，并补扫 `srcset` 属性（存在时不得以 `/` 或 `http` 开头、不得以 `/` 开头的站外路径）。
- 更新现有首页/主题断言（如有）以适配新结构，不删除任何原有行为断言。

- [ ] **Step 2: 运行测试确认失败**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest tests.test_site_build -v`
Expected: 新增样式测试因旧 `custom.css` 缺失新组件/断点而 FAIL。

- [ ] **Step 3: 重写 `custom.css` 并更新 README**

按设计文档第 4/5 节重写 `theme/assets/custom.css`（只消费 `--yd-*`，不新增外部资源）：
- 变量映射：亮/暗下把 Material `--md-default-bg-color` 等映射到语义 token；`--md-text-font`/`--md-code-font` 用设计字体栈；覆盖 Material 默认主色/强调色/页脚色/表格色/代码色。
- 布局：`--md-container`/`.md-grid` 最大宽度 1480px；`.md-header` 56px 纸色 raised + 1px line 底边，`.md-header__button`/`.md-source`/搜索表单 40px；`.md-sidebar--primary` 264px 纸色，`.md-sidebar--secondary` 220px；`.md-content` 内容可读宽 820px，首页 `.md-content:has(.yd-home)` 放宽 1120px；桌面列间距 32px；≥1100 三栏、≤1099 隐藏右侧目录、<768 抽屉单列。
- 组件：按设计 5.1–5.5 实现顶栏/搜索（含 `.md-search__form` 40px、搜索弹层纸面）、侧栏分组/条目/激活态/焦点环、Hero 蓝图网格与按钮、能力卡、文档托盘与卡片、文档页眉标、正文/标题/链接/行内代码/代码块/复制按钮/Mermaid、表格/引用/Admonition/details/图片/任务列表/tabbed、右侧目录（用伪元素或样式呈现等宽「本页目录」）、页脚上下页卡片与版权行、移动端抽屉/触摸目标/无页面级横向滚动。断点与尺寸严格按设计文档 4.4/5.5。
- 动效只用设计 4.3 变量，`@media (prefers-reduced-motion: reduce)` 关闭过渡/变换；`@font-face` 使用相对 `fonts/...`。
- 更新 `README.md`：更新目录结构里的 `theme/` 说明（包含 `tokens.css`、字体、覆盖 partial），增加「视觉与排版」小节，说明主题文件（`tokens.css`、`custom.css`、覆盖 partial、`custom.js`、本地字体及 OFL 许可来源）、亮/暗与 1440/900/390 本地检查方法、无外部请求与 source 组件移除；不改部署章节。

- [ ] **Step 4: 运行测试、严格构建并做浏览器检查**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest discover tests -v`
Expected: 全部 Python 测试 PASS。
Run: `node --test server/test/index.test.cjs`
Expected: 全部 Node 测试 PASS。
Run: `YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py && .venv/bin/mkdocs build --strict`
Expected: 构建成功。
Run 本地预览：`YUNBOT_DIR=../yunbot .venv/bin/mkdocs serve -a 127.0.0.1:8000`（后台）并用 Chromium 检查：1440/900/390 宽，亮色/暗色，首页、`deploy-nas/`、`configuration/`、`operations/`、`memory-and-persona/`；无页面横向滚动，侧栏编号/图标对齐，搜索可键盘打开，Mermaid 3 图渲染且无 pageerror，网络无 `api.github.com`/外部字体/脚本请求。

- [ ] **Step 5: Commit**

```bash
git add theme/assets/custom.css README.md tests/test_site_build.py
git commit -m "feat: 重写工程图纸风格样式与响应式排版"
```

---

## 收尾验收与上线

所有任务完成后：
- [ ] 跑全量回归：`YUNBOT_DIR=../yunbot .venv/bin/python -m unittest discover tests -v`、`node --test server/test/index.test.cjs`、`YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py`、`.venv/bin/mkdocs build --strict`、`bash -n scripts/deploy.sh`。
- [ ] 用本地静态服务器检查子路径兼容（`DOC_ROOT=$PWD/site PORT=4181 node server/index.cjs`，访问 `/healthz` 与页面；确认无 404 资源）。
- [ ] 独立审查整条分支；Critical/Important 修复后重新跑全量测试。
- [ ] 提交并推送 `main`；服务器执行 `ssh xiaji.xin 'cd /var/www/yunbot-docs && CHECK_PUBLIC=1 bash scripts/deploy.sh'`（仅内容/主题变化无需 `RESTART_SERVER`）。
- [ ] 公网验证 `https://xiaji.xin/yunbot/docs/` 200、`/yunbot/docs` 301、`/yunbot/docs/healthz` 为 `yunbot-docs ok`、16 篇深链 200、未知路径 404、首页/文章为新主题、字体与 CSS 本地 200、无外部脚本/字体/`api.github.com` 请求、Mermaid 离线渲染，`https://xiaji.xin/` 与 xiaji-home 正常。
