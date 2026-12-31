# yunbot-docs 独立文档站实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `https://xiaji.xin/yunbot/docs/` 上线一个由 MkDocs Material 构建、内容从 `yunbot/docs/` 同步、独立 PM2 进程托管的文档站。

**Architecture:** `scripts/sync_docs.py` 把 `yunbot` 的 16 篇白名单文档与 2 个示例复制到 `src/`，改写跨仓库链接并从 README 生成首页；MkDocs build 输出到带时间戳的 `releases/`，由 `current` 符号链接原子指向；零依赖 Node 服务每请求跟随 `current`，PM2 + Nginx 子路由对外提供服务；`scripts/deploy.sh` 负责拉取、构建、切换和健康检查。

**Tech Stack:** Python 3.11+（服务器 3.14）、MkDocs Material 9.8.3、pymdown-extensions、jieba、Node 22+（零依赖内置模块）、PM2、Nginx、GitHub Actions。

**Spec:** `docs/superpowers/specs/2026-12-31-yunbot-docs-site-design.md`

## Global Constraints

- 站点 URL 固定 `https://xiaji.xin/yunbot/docs/`，`use_directory_urls: true`。
- 内容唯一来源是 `Xiaji-yu/YunBot` 的 `docs/` 与 `README.md`；不在本仓库提交 Markdown 副本，`src/` 整个 gitignore。
- 白名单 16 篇：`deploy-nas.md`、`configuration.md`、`feishu.md`、`features-messaging.md`、`features-memory-and-kb.md`、`features-community.md`、`features-skills.md`、`features-mcp.md`、`features-interaction.md`、`memory-and-persona.md`、`memory-architecture-table.md`、`operations.md`、`restore-drill.md`、`PITFALLS.md`、`web-api-contract.md`、`GENERAL-GUIDELINES.md`；示例 `examples/mcp-servers.json`、`examples/cron-jobs.example.json`；过程文档 `plan-tts.md`、`plan-web-refactor.md`、`superpowers/**` 不上站点。
- 运行时零外网 CDN/字体：不引外部字体、脚本、图片；Mermaid 自托管 `theme/assets/mermaid.min.js`（Mermaid 11.x，与 Material 内置加载逻辑兼容）。
- 配色：墨绿 `#103e36`、纸色底 `#fbfaf5`、次级纸面 `#f4f2eb`、绿强调 `#2f6a45`、浅绿边 `#a5cdc2`；亮色为主，暗色跟随系统并可手动切换。
- 服务器：零依赖 Node 22+，只监听 `127.0.0.1:4180`；`/healthz` 返回 200 固定正文 `yunbot-docs ok`；无 SPA 回退；`server/index.cjs`、`ecosystem.config.cjs` 变化才需要 PM2 reload。
- 发布目录 `/var/www/yunbot-docs`，属主 `xiaji`；PM2 应用名 `yunbot-docs`；Nginx 片段贴入 `xiaji.xin` 443 server 块且位于 `location /` 之前。
- 文档站不得改动 `yunbot` 主仓库，也不得影响 `xiaji-home`。
- `mkdocs build --strict` 必须对断链、断锚点失败；所有命令在仓库根目录执行（除特别注明）。

## Review Focus

1. **子路径逃逸**：生成页面里的站内链接、资源、搜索索引必须落在 `/yunbot/docs/` 下，不能出现 `/assets/...` 这类被 `xiaji-home` 接走的根绝对路径。→ Task 2 `test_assets_and_urls_stay_under_subpath`。
2. **路径穿越与 NUL/编码绕过**：`/%2e%2e/`、`%00`、仓库外符号链接不能让静态服务器读到发布目录外文件。→ Task 3 `test_rejects_traversal_nul_and_outside_symlink`。
3. **改写误伤**：代码块、行内代码里的 `[x](../README.md)` 或 `docs/x.md` 不能被改写。→ Task 1 `test_leaves_code_blocks_and_inline_code_untouched`。
4. **上游漂移**：README 缺少必需小节、链接无法解析、文档链接到不存在的仓库文件时，同步必须失败并报文件和行号，不得静默产出坏站。→ Task 1 `test_missing_section_and_unresolved_link_fail_loudly`。
5. **压缩与条件请求边界**：`br` / `gzip` / `gzip;q=0` / `identity`、HEAD 无正文、ETag/304、哈希资源长缓存与 HTML 不缓存要同时正确，避免 CDN/浏览器缓存错版本。→ Task 3 `test_compression_negotiation_and_vary`、`test_cache_headers_etag_and_304`。

---

### Task 1: 内容同步与链接改写

**Files:**
- Create: `scripts/sync_docs.py`
- Create: `tests/test_sync_docs.py`
- Create: `.gitignore`

**Interfaces:**
- Consumes: 无（直接用标准库 + `git` 命令）。
- Produces:
  - 常量：`REPO_URL = "https://github.com/Xiaji-yu/YunBot"`、`WHITELIST_DOCS: tuple[str, ...]`、`EXAMPLE_FILES = ("examples/mcp-servers.json", "examples/cron-jobs.example.json")`、`NAV_GROUPS: tuple[tuple[str, tuple[str, ...]], ...]`、`DOC_META: dict[str, tuple[str, str]]`（文件名 → (卡片标题, 一句话说明)，16 项）。
  - `class SyncError(Exception)`。
  - `github_slug(heading: str) -> str`：GitHub 风格标题锚点，小写、去标点、空格转 `-`，中文字符保留。
  - `rewrite_markdown(text: str, *, source: str, kind: str, included_anchors: frozenset[str] = frozenset(), repo_root: Path | None = None) -> str`：`kind` 为 `"doc"` 或 `"readme"`；失败抛 `SyncError`，消息含 `source:行号` 和原始链接。
  - `build_homepage(readme_text: str, repo_root: Path) -> str`：返回已改写的首页 Markdown；缺必需小节抛 `SyncError`。
  - `ensure_cached_yunbot(cache_dir: Path, repo_url: str = REPO_URL) -> Path`：`git clone --depth 1 --filter=blob:none --sparse` + `git sparse-checkout set --no-cone '/docs/' '/README.md'`；已有缓存则 `git fetch --depth 1 origin main` + `git reset --hard FETCH_HEAD`，并确认稀疏检出仍包含 `docs/` 与 `README.md`。
  - `resolve_yunbot_dir(cli_value: str | None, repo_root: Path | None = None) -> Path`：优先级 `--yunbot-dir` → 环境变量 `YUNBOT_DIR` → `../yunbot` → `~/.cache/yunbot-docs/yunbot`（走 `ensure_cached_yunbot`）。
  - `sync(yunbot_dir: Path, out_dir: Path, assets_dir: Path) -> None`：清空重建 `out_dir`；复制 `assets_dir` 到 `out_dir/assets/`；写 16 篇（`doc` 模式改写）与 `examples/`；写 `index.md`。
  - CLI：`python scripts/sync_docs.py [--yunbot-dir DIR] [--out-dir DIR] [--assets-dir DIR]`，默认 `out_dir=<repo>/src`、`assets_dir=<repo>/theme/assets`。

- [ ] **Step 1: 写失败测试** `tests/test_sync_docs.py`（用 `tempfile.TemporaryDirectory` 造迷你仓库，不依赖真实 yunbot；`REPO_ROOT` 由 `Path(__file__).resolve().parents[1]` 得到）

至少包含以下测试（名字固定，断言写死）：

```python
# 测试内的最小仓库夹具：README.md + 全部 16 篇白名单文档（测试里循环生成占位正文，
# 其中 docs/configuration.md 与 docs/features-interaction.md 用特定内容）
# + docs/plan-tts.md + docs/examples/mcp-servers.json + review/REVIEW-WORKFLOW.md
# + README 必需小节（架构总览/快速开始/一键部署）与 **核心能力** 列表。
```

- `test_rewrites_doc_links`: doc 中 `[x](operations.md#运行)` 保持；`[x](../README.md)` → `https://github.com/Xiaji-yu/YunBot/blob/main/README.md`；`[x](../review/REVIEW-WORKFLOW.md#a)` → `.../blob/main/review/REVIEW-WORKFLOW.md#a`（`../` 仓库路径不要求本地存在，因为部署缓存只稀疏检出 `docs/` 与 `README.md`）；`[x](plan-tts.md)` → `.../blob/main/docs/plan-tts.md`；`[x](examples/mcp-servers.json)` 保持；`https://...`、`mailto:` 不变。
- `test_unresolved_relative_doc_link_fails_with_line`: 第 7 行放 `[x](missing.md)`（docs 内不存在的相对链接），`assertRaisesRegex(SyncError, r"example\.md:7")`。
- `test_leaves_code_blocks_and_inline_code_untouched`: 围栏代码块里 `[x](../README.md)`、行内 `` `[x](../README.md)` `` 原样保留。
- `test_homepage_extracts_sections_cards_and_rewrites`: README 含 shields.io 徽章、`## 文档` 表格、`## 架构总览`、`## 快速开始`、`## 一键部署`、`[平台支持与移植边界](#平台支持与移植边界)`、`[docs/operations.md](docs/operations.md)`；断言首页无 `img.shields.io`、无 `## 文档` 表格、含 16 个 `doc-card` 组（或按 NAV_GROUPS 分组的卡片）、卡片链接为站内 `operations.md`、未收录锚点变为 `https://github.com/Xiaji-yu/YunBot/blob/main/README.md#平台支持与移植边界`、含 `https://github.com/Xiaji-yu/YunBot/blob/main/README.md` 的「完整 README」链接；`DOC_META` 与 `NAV_GROUPS` 恰好覆盖 16 篇无重复。
- `test_missing_section_and_unresolved_link_fail_loudly`: 删除 `## 一键部署` 抛 `SyncError`；README 链接 `docs/nope.md` 抛 `SyncError` 且含 `README.md` 与行号。
- `test_github_slug`: `"运行期切换模型（多 provider）"` → `"运行期切换模型多-provider"`（按 GitHub 规则去全角括号、空格转 `-`）。
- `test_sync_rebuilds_out_dir`: 预置脏文件到 `out_dir`，`sync()` 后消失；存在 16 篇 + `examples/` 两文件 + `assets/` 文件 + `index.md`；排除文档不存在；链接已改写。
- `test_resolve_yunbot_dir_priority`: `--yunbot-dir`/环境变量优先；传入不存在的目录抛 `SyncError`。

- [ ] **Step 2: 跑测试确认失败**

Run: `python3 -m unittest tests.test_sync_docs -v`
Expected: ERROR `ModuleNotFoundError: No module named 'scripts'` / `ImportError`（脚本尚未实现）。

- [ ] **Step 3: 实现 `scripts/sync_docs.py`**

实现要点（必须遵守）：
- 逐行扫描 Markdown，维护围栏状态（`^ {0,3}(```|~~~)` 开闭）；用占位符保护行内反引号代码段；用 `(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)` 匹配普通链接，跳过图片。
- `kind="doc"`：相对路径以文档所在 `docs/` 为基准 `posixpath.normpath`；命中 `WHITELIST_DOCS` 或 `EXAMPLE_FILES` 保留；否则若以 `../` 开头取去掉 `../` 的仓库路径（不要求本地存在，直接映射 GitHub，若剩余路径再含 `..` 或为空则报错）；否则加 `docs/` 前缀，若归一化路径在 `docs/` 内且含 `..` 则报错，若该 `repo_root/docs/<path>` 不存在则报错，存在但不在白名单/示例（即过程文档）映射到 GitHub。目录（原路径以 `/` 结尾）用 `tree`，其余 `blob`，拼 `https://github.com/Xiaji-yu/YunBot/{blob|tree}/main/<path>` 并保留 `#anchor`；失败抛 `SyncError(f"{source}:{lineno}: 无法解析链接 {target}")`。
- `kind="readme"`：以仓库根为基准；`docs/<name>` 命中白名单改写为站内 `<name>`；`docs/` 下不存在的路径报错；其他仓库内相对路径（如 `AGENTS.md`、`tests/conftest.py`）映射 GitHub 链接（不要求本地存在），逃出仓库根（`..`）报错；纯 `#anchor` 若不在 `included_anchors` 中改 `https://github.com/Xiaji-yu/YunBot/blob/main/README.md#anchor`。
- `build_homepage`：按 `^## (.+)$` 切分（代码围栏内的 `#` 行不算标题）；前置简介（含 `**核心能力**` 列表）去掉 shields.io 整行徽章；用按 `NAV_GROUPS` 分组、`DOC_META` 标题/说明的卡片区替换 `## 文档`（**卡片必须使用 Markdown 链接并包裹在 `<div class="doc-cards" markdown="1">` / `<div class="doc-card" markdown="1">` 中（启用 `md_in_html`），以便 MkDocs 把 `operations.md` 转成目录 URL 并做链接校验**）；再接 `## 架构总览`、`## 快速开始`、`## 一键部署` 三节；末尾加 `[在 GitHub 查看完整 README](https://github.com/Xiaji-yu/YunBot/blob/main/README.md)`。缺任一必需 `## ` 小节或缺少 `**核心能力**` → `SyncError`。
- 从拼接后的首页中提取所有 `##`/`###` 标题（跳过代码围栏），用 `github_slug` 得 `included_anchors`，再对整篇首页跑 `rewrite_markdown(kind="readme")`。
- `DOC_META` 的 16 条标题/说明从 yunbot README 文档表与各文档 H1 提炼，中文一句话；与 `NAV_GROUPS` 的 16 篇必须完全一致（模块加载或测试断言）。
- `sync()` 先 `shutil.rmtree(out_dir, ignore_errors=True)`；`shutil.copytree(assets_dir, out_dir/"assets")`（`assets_dir` 不存在时报错）；README 缺失报错。
- 子进程 git 操作用参数列表、`check=True`，失败把 stderr 摘要包进 `SyncError`。
- CLI `main()` 捕获 `SyncError` 打印到 stderr 并 `sys.exit(1)`，成功打印同步篇数。

`.gitignore` 内容至少：`src/`、`site/`、`.venv/`、`__pycache__/`、`*.pyc`、`current`、`releases/`、`logs/*`、`!logs/.gitkeep`、`*.tmp*`、`.pytest_cache/`。

- [ ] **Step 4: 跑测试与真实仓库冒烟**

Run: `python3 -m unittest tests.test_sync_docs -v`
Expected: 全部 PASS。
Run: `mkdir -p /tmp/opencode/yunbot-docs-assets && touch /tmp/opencode/yunbot-docs-assets/custom.css && python3 scripts/sync_docs.py --yunbot-dir ../yunbot --out-dir /tmp/opencode/yunbot-docs-src --assets-dir /tmp/opencode/yunbot-docs-assets`
Expected: 退出码 0；`/tmp/opencode/yunbot-docs-src` 有 `index.md`、16 篇、`examples/`、`assets/custom.css`；抽查 `index.md` 无 `img.shields.io`、无 `plan-tts` 站内链接，`features-interaction.md` 中计划文档链接指向 GitHub blob。

- [ ] **Step 5: commit**

```bash
git add .gitignore scripts/sync_docs.py tests/test_sync_docs.py
git commit -m "feat: 添加文档同步与链接改写脚本"
```

---

### Task 2: MkDocs 站点、墨绿纸色主题与构建验证

**Files:**
- Create: `requirements.txt`
- Create: `mkdocs.yml`
- Create: `theme/assets/custom.css`
- Create: `theme/assets/custom.js`
- Create: `theme/assets/mermaid.min.js`（从 npm `mermaid@11` 提取并提交，版本记录在 `README.md` 或文件头注释）
- Create: `theme/overrides/partials/actions.html`
- Create: `tests/test_site_build.py`

**Interfaces:**
- Consumes: Task 1 的 `scripts/sync_docs.py` CLI 与 `src/`、`theme/assets/` 目录约定；`mkdocs` 与 `mkdocs-material`。
- Produces: `mkdocs.yml`（`site_dir: site`、`docs_dir: src`、`site_url: https://xiaji.xin/yunbot/docs/`）；可执行 `mkdocs build --strict` 的完整站点；`theme/assets/mermaid.min.js` 本地副本。

- [ ] **Step 1: 锁定依赖并准备 Mermaid**

写 `requirements.txt`（已在本地 Python 3.14 探测可用）：
```
mkdocs-material==9.8.3
mkdocs==1.6.1
pymdown-extensions==14.1
jieba==0.42.1
Markdown==3.11.5
mkdocs-material-extensions==1.3.1
```
创建 `.venv` 并安装：`python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt`。
获取 Mermaid 11.x 自托管文件：在 `/tmp/opencode` 用 `npm pack mermaid@11`（记录解析到的具体版本，如 11.12.0）并解包，把 `package/dist/mermaid.min.js` 复制到 `theme/assets/mermaid.min.js`（文件头加一行注释写明版本与来源）。不要使用 Mermaid 13。

- [ ] **Step 2: 写 `tests/test_site_build.py` 失败测试**

`tests/test_site_build.py` 使用 `unittest`：`setUpClass` 中所有子进程都用 `cwd=REPO_ROOT`；定位 yunbot 目录（环境变量 `YUNBOT_DIR`，否则 `REPO_ROOT.parent/"yunbot"`，不存在则 `raise unittest.SkipTest`）；运行 `[sys.executable, "scripts/sync_docs.py", "--yunbot-dir", str(yunbot_dir)]` 生成真实工作区 `src/`，再运行 `[sys.executable, "-m", "mkdocs", "build", "--strict", "-d", str(tmp_site)]`。测试内容：

- `test_home_cards_and_theme_assets`: `<tmp>/site/index.html` 含 `class="doc-cards"`、文档卡片链接指向 `operations/`、`feishu/` 等目录 URL（不是 `operations.md`）；含自定义 CSS/JS 引用；无 `img.shields.io`；含 GitHub 完整 README 链接；包含 `data-md-color-scheme` 的亮/暗 palette 配置（页面 body 有 `data-md-color-scheme="default"`）。
- `test_assets_and_urls_stay_under_subpath`: 首页 canonical 为 `https://xiaji.xin/yunbot/docs/`；`sitemap.xml` 中 `operations/` 的 `<loc>` 以 `https://xiaji.xin/yunbot/docs/` 开头；扫描所有生成 HTML，不存在 `href="/` 或 `src="/` 的站内根绝对路径（排除 `//` 外链与 `mailto:`），不存在 `https://unpkg.com`/`https://cdn.jsdelivr.net` 的 script/link 标签。
- `test_docs_nav_and_exclusions`: 16 篇都生成 `<doc>/index.html`；`plan-tts`、`plan-web-refactor`、`superpowers` 不出现在输出；导航文本含 `部署与配置`、`功能手册`、`记忆与人格`、`运维与排障`、`开发参考`；某文档页含上一页/下一页导航。
- `test_mermaid_local_and_markup`: `memory-and-persona/index.html` 至少含 3 处 `class="mermaid"`；页面 HTML 不含 `unpkg.com` 的 script 标签；`site/assets/mermaid.min.js` 存在且 > 500KB；`site/assets/custom.js` 存在。
- `test_edit_link_only_on_docs`: `operations/index.html` 含 `https://github.com/Xiaji-yu/YunBot/edit/main/docs/operations.md`；`index.html` 不含 `edit/main/docs/index.md`。
- `test_zh_search_index`: `site/search/search_index.json` 可解析，config.lang 含 `zh`，docs 列表含 `features-memory-and-kb/` 且正文含「长期记忆」；至少一篇文本含 `\u200b`（jieba 分词标记）。
- `test_strict_build_fails_on_broken_link_and_anchor`: 复制 `src/`、`theme/`、`mkdocs.yml` 到临时目录（`mkdocs.yml` 中 `docs_dir: src`、`theme.custom_dir: theme/overrides` 原样即可，`cwd=tmp`），向临时 `src/operations.md` 追加 `\n[x](configuration.md#不存在的锚点)\n`，运行 `[sys.executable, "-m", "mkdocs", "build", "--strict"]`，断言返回码非 0 且输出包含该锚点；恢复后换成 `[x](missing.md)` 再构建，断言也失败（同一测试两个断言）。

- [ ] **Step 3: 跑测试确认失败**

Run: `.venv/bin/python -m unittest tests.test_site_build -v`
Expected: FAIL，`mkdocs.yml` 不存在或构建失败。

- [ ] **Step 4: 实现 `mkdocs.yml` 与主题**

`mkdocs.yml` 要点（值照抄）：
```yaml
site_name: YunBot 文档
site_url: https://xiaji.xin/yunbot/docs/
site_description: YunBot 部署、功能、运维与开发参考文档
repo_url: https://github.com/Xiaji-yu/YunBot
repo_name: Xiaji-yu/YunBot
edit_uri: edit/main/docs/
docs_dir: src
site_dir: site
use_directory_urls: true
theme:
  name: material
  language: zh
  custom_dir: theme/overrides
  features:
    - navigation.tabs
    - navigation.sections
    - navigation.top
    - navigation.tracking
    - search.suggest
    - search.highlight
    - content.code.copy
    - content.action.edit
    - toc.follow
  palette:
    - media: "(prefers-color-scheme: light)"
      scheme: default
      primary: custom
      accent: custom
      toggle: { icon: material/brightness-7, name: 切换到暗色模式 }
    - media: "(prefers-color-scheme: dark)"
      scheme: slate
      primary: custom
      accent: custom
      toggle: { icon: material/brightness-4, name: 切换到亮色模式 }
plugins:
  - search:
      lang: zh
validation:
  nav:
    omitted_files: warn
  links:
    not_found: warn
    absolute_links: warn
    unrecognized_links: warn
    anchors: warn
markdown_extensions:
  - admonition
  - attr_list
  - md_in_html
  - tables
  - toc:
      permalink: true
  - pymdownx.details
  - pymdownx.highlight:
      anchor_linenums: true
  - pymdownx.inlinehilite
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
  - pymdownx.tabbed:
      alternate_style: true
  - pymdownx.tasklist:
      custom_checkbox: true
extra_css:
  - assets/custom.css
extra_javascript:
  - assets/mermaid.min.js
  - assets/custom.js
nav:
  - 首页: index.md
  - 部署与配置:
      - deploy-nas.md
      - configuration.md
      - feishu.md
  - 功能手册:
      - features-messaging.md
      - features-memory-and-kb.md
      - features-community.md
      - features-skills.md
      - features-mcp.md
      - features-interaction.md
  - 记忆与人格:
      - memory-and-persona.md
      - memory-architecture-table.md
  - 运维与排障:
      - operations.md
      - restore-drill.md
      - PITFALLS.md
  - 开发参考:
      - web-api-contract.md
      - GENERAL-GUIDELINES.md
```
（nav 标题可继续用文档 H1，但分组标题必须与上面中文一致；`edit_uri` 不要带前导 `/`，Material 会拼成 `https://github.com/Xiaji-yu/YunBot/edit/main/docs/<page>`。）

`theme/overrides/partials/actions.html`：复制 Material 9.8.3 的 `partials/actions.html`，在 `{% if page.edit_url %}` 后加条件 `and page.file.src_uri != "index.md"`（或等价的 `{% if page.file.src_uri != "index.md" %}` 包裹），确保首页不显示编辑/查看源码按钮，文档页仍显示。

`theme/assets/custom.css`：
- 定义亮色 `[data-md-color-scheme="default"]`：`--md-default-bg-color: #fbfaf5`、`--md-default-fg-color: #1d2b26`、`--md-primary-fg-color: #103e36`、`--md-primary-bg-color: #fbfaf5`、`--md-accent-fg-color: #2f6a45`、`--md-typeset-a-color: #2f6a45`、纸面/边框变量为 `#f4f2eb` / `#a5cdc2`；暗色 `[data-md-color-scheme="slate"]` 用深墨底（如 `#0b1f1a`）、浅纸字（如 `#e9e5d8`）、墨绿浅强调，保证对比度。
- 墨绿顶栏与链接、纸色代码块背景（`--md-code-bg-color: #f4f2eb` 亮色）、系统中文无衬线字体栈（不 @import 外部字体）。
- `.doc-cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(240px,1fr)); gap:.8rem; }`、`.doc-card` 纸面卡片、hover 边框 `#a5cdc2`、`strong` 标题与描述排版；移动端单列。
- `@media (max-width: 600px)` 或全局让 `.md-typeset__table { display:block; max-width:100%; overflow-x:auto; }`、`.md-typeset pre { overflow-x:auto; }`、`.md-typeset code { word-break: normal; }`，宽表格/代码块不撑破布局。
- 首页 hero/header 微调颜色，不隐藏 Material 的搜索、TOC、回到顶部组件。

`theme/assets/custom.js`：Material 若未渲染仍留在 DOM 中的 `.mermaid` 节点，做兜底：
```js
// 延迟检查未被 Material 渲染的 Mermaid 节点，按需初始化本地 mermaid。
window.addEventListener("load", () => {
  setTimeout(() => {
    const nodes = document.querySelectorAll(".md-content .mermaid");
    if (!nodes.length || typeof mermaid === "undefined") return;
    mermaid.run({ nodes });
  }, 1500);
});
```
（若最终验证发现 Material 内置逻辑已可靠渲染（包括 instant navigation），保持该兜底无副作用即可；不要替换 Material 的组件。）

- [ ] **Step 5: 跑测试与构建验证**

Run: `YUNBOT_DIR=../yunbot .venv/bin/python -m unittest tests.test_site_build -v`
Expected: 全部 PASS，无 strict 警告。若 `--strict` 暴露 yunbot 既有文档的断链/断锚：先确认是 `sync_docs.py` 改写问题并修脚本加测试；若确属 yunbot 文档内容缺陷，**不要改动 yunbot 仓库**，暂停并向用户报告具体文件与锚点，不得擅自放宽校验规则。
Run: `YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py && .venv/bin/mkdocs build --strict`
Expected: 退出码 0，`site/index.html`、`site/404.html` 生成。

- [ ] **Step 6: commit**

```bash
git add requirements.txt mkdocs.yml theme tests/test_site_build.py
git commit -m "feat: 配置 MkDocs Material 墨绿纸色文档站"
```

---

### Task 3: 零依赖静态服务器

**Files:**
- Create: `server/index.cjs`
- Create: `server/test/index.test.cjs`

**Interfaces:**
- Consumes: 发布目录中 `index.html`、`404.html`、带内容哈希的静态资源（Material 产物）；`current` 符号链接（默认 `<repo>/current`）。
- Produces: `module.exports = { createStaticServer }`；`createStaticServer(options?: { docRoot?: string, logger?: { error: (...args: any[]) => void } }) -> http.Server`（`docRoot` 默认 `process.env.DOC_ROOT || path.join(__dirname, "..", "current")`）。CLI 入口：`node server/index.cjs`，读 `HOST`（默认 `127.0.0.1`）、`PORT`（默认 `4180`）、`DOC_ROOT`；启动后打印 `yunbot-docs listening on http://HOST:PORT`；收到 `SIGTERM` 后 `server.close()` 并退出 0。

- [ ] **Step 1: 写失败测试** `server/test/index.test.cjs`（`node:test` + `node:assert/strict`，不引任何 npm 包；`createStaticServer` 绑定 `127.0.0.1:0` 后用 `http.request` 发请求，辅助函数返回 `{status, headers, body:Buffer}`）

测试清单：
- `test_healthz_exact_body_and_head`: `/healthz` GET 200、`content-type` 含 `text/plain`、body 精确等于 `yunbot-docs ok`；HEAD 同状态且 body 空；带 `Accept-Encoding: br` 时正文仍精确可读。
- `test_methods_only_get_head`: POST/PUT/DELETE 返回 405 且 `allow: GET, HEAD`。
- `test_serves_index_and_redirects_directory`: `/` 返回 `index.html`；`/doc/` 返回 `doc/index.html`；`/doc` 返回 301，`location` 为相对 `doc/`（不含 `http://`、不带前导 `/`、不含 `/yunbot/docs`）。
- `test_404_no_spa_fallback`: 未知路径 404，正文为 `404.html` 且不含首页标识；根目录无 `404.html` 时返回纯文本 `Not Found` 404。
- `test_rejects_traversal_nul_and_outside_symlink`: 根目录外放 `secret.txt`；`/%2e%2e/secret.txt`、`/%2e%2e%2fsecret.txt`、`/..%2fsecret.txt`、`/a%00b`、根内指向根外文件的符号链接，全部返回 404（不得返回 secret 内容或 200）。
- `test_compression_negotiation_and_vary`: 对 text/html 或 css 发 `Accept-Encoding: br` → `content-encoding: br`、`vary: Accept-Encoding`、`zlib.brotliDecompressSync(body)` 等于原文；`gzip` → `gzip` 且 `gunzipSync` 等于原文；`gzip;q=0` 与 `identity` 不压缩；压缩结果第二次请求命中缓存（可断言响应头一致且 ETag 稳定）；HEAD + `br` 无正文但有 `content-encoding`。
- `test_cache_headers_etag_and_304`: HTML `cache-control: no-cache`；`assets/app.3f2a1b2c.min.js` 为 `public, max-age=31536000, immutable`；`assets/plain.css` 为 `public, max-age=3600`；响应带 `etag`；用该 ETag 发 `If-None-Match` → 304 空正文；修改文件内容后 ETag 变化、旧 ETag 不再 304。
- `test_follows_current_symlink_swap_without_restart`: `docRoot=<tmp>/current` → `releases/a`（含首页标识 A）；请求看到 A；用临时链接 + `fs.renameSync` 把 `current` 指到 `releases/b`（标识 B）；同一 server 下一次请求看到 B。
- `test_cli_sigterm_graceful`: 子进程 `node server/index.cjs`，随机空闲端口，轮询 `/healthz` 成功后发 `SIGTERM`，3 秒内退出码 0。

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test server/test/`
Expected: FAIL（`server/index.cjs` 不存在）。

- [ ] **Step 3: 实现 `server/index.cjs`**

实现要点：
- 只用 `http`、`fs`/`fs.promises`、`path`、`url`、`zlib`、`crypto`。
- 每请求：解析 `new URL(req.url, "http://localhost")`；`decodeURIComponent` 失败 → 400；路径含 NUL、反斜杠或不安全段（解码后逐段包含 `..`）→ 404；按 `root` 实时 `fs.realpath`（解析 `current` 符号链接，根不存在返回 404/503 取 404 即可）；`path.resolve(realRoot, "." + pathname)` 后对候选路径 `realpath`，断言 `real === realRoot || real.startsWith(realRoot + path.sep)`，否则 404（防内部符号链接逃逸）；只接受 GET/HEAD。
- 路由：`/healthz` 先行处理（GET/HEAD，200 `text/plain; charset=utf-8`，`Cache-Control: no-store`，正文固定 `yunbot-docs ok`，不压缩、无 ETag 也可）；目录：路径无尾斜杠时 301 相对 `Location: <最后一段>/`（保留 query，若路径为 `/` 不跳转），有尾斜杠取 `index.html`；找不到时若根有 `404.html` 返回其内容（状态 404，HTML `no-cache`），否则纯文本 404；无 SPA 回退。
- MIME 表覆盖 html、css、js/mjs、json、map、svg、png、jpg/jpeg、gif、webp、ico、txt、md、xml、woff、woff2、ttf；`X-Content-Type-Options: nosniff`。
- 压缩：仅对可压缩文本类型和 > 1024 字节文件；解析 `Accept-Encoding` 含 `br`/`gzip` 且 `q` 不为 0（`q=0` 视为拒绝），br 优先；用 `zlib.brotliCompressSync`/`gzipSync`；缓存 `Map` 键 `realPath + mtimeMs + size + encoding`；有编码时 `Vary: Accept-Encoding`（无编码也发送 `Vary: Accept-Encoding` 便于缓存正确）；HEAD 与 GET 同头无正文。
- 缓存/ETag：用原始文件内容 SHA-256 生成强 ETag（含编码后缀，如 `"<hash>-br"` / `"<hash>"`；同编码下 If-None-Match 任一匹配或 `*` → 304，无正文，保留 ETag/Cache-Control/Vary）；HTML `Cache-Control: no-cache`；哈希资源正则 `/\.[0-9a-f]{8,}\.(?:min\.)?[a-z0-9]+$/i`（覆盖 Material 的 `main.57a0d79d.min.css`、`bundle.a5f9d56c.min.js`）→ `public, max-age=31536000, immutable`；其他 `public, max-age=3600`；404 页面 `no-cache`。
- SIGTERM/SIGINT 优雅关闭；`server.on('clientError', ...)` 只记日志；异常捕获后 500，不崩溃。
- 导出 `{ createStaticServer }`；`if (require.main === module) start()` 启动 CLI。注意 `createStaticServer` 接受 `{ docRoot, logger }`，每请求重新解析 `docRoot`（测试符号链接切换用 `docRoot`）。

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test server/test/`
Expected: 全部 PASS（零 npm 依赖）。

- [ ] **Step 5: 手工验证 CLI 健康检查与关闭**

Run: `DOC_ROOT=/tmp/opencode/yunbot-docs-site PORT=4181 node server/index.cjs &` 后 `curl -s http://127.0.0.1:4181/healthz`；Expected: 输出 `yunbot-docs ok`；`kill -TERM %1` 后正常退出（若 `/tmp/opencode/yunbot-docs-site` 尚未构建，可先跳过此手工步，用测试里的 CLI 用例已覆盖）。

- [ ] **Step 6: commit**

```bash
git add server/index.cjs server/test/index.test.cjs
git commit -m "feat: 添加零依赖文档静态服务器"
```

---

### Task 4: 部署脚本、PM2、Nginx 片段与运维 README

**Files:**
- Create: `ecosystem.config.cjs`
- Create: `nginx/yunbot-docs.conf`
- Create: `scripts/deploy.sh`（可执行）
- Create: `README.md`
- Create: `logs/.gitkeep`

**Interfaces:**
- Consumes: Task 1 `scripts/sync_docs.py`（含缓存更新）、Task 2 `mkdocs build --strict`、Task 3 `server/index.cjs`；环境变量 `RESTART_SERVER=1`、`CHECK_PUBLIC=1`、`PORT`（默认 4180）。
- Produces: 在服务器 `/var/www/yunbot-docs` 执行的幂等发布入口 `bash scripts/deploy.sh`；PM2 应用 `yunbot-docs`；Nginx 子路由片段。

- [ ] **Step 1: 写配置文件**

`ecosystem.config.cjs`：
```js
module.exports = {
  apps: [{
    name: "yunbot-docs",
    script: "server/index.cjs",
    cwd: __dirname,
    exec_mode: "fork",
    instances: 1,
    autorestart: true,
    watch: false,
    max_memory_restart: "200M",
    max_restarts: 10,
    min_uptime: "20s",
    kill_timeout: 8000,
    env: {
      NODE_ENV: "production",
      HOST: "127.0.0.1",
      PORT: "4180",
      DOC_ROOT: __dirname + "/current"
    },
    out_file: __dirname + "/logs/out.log",
    error_file: __dirname + "/logs/error.log",
    merge_logs: true,
    time: true
  }]
};
```

`nginx/yunbot-docs.conf`：照抄设计文档 5.6 节片段（`location = /yunbot/docs` 301，`location ^~ /yunbot/docs/` 反代 `http://127.0.0.1:4180/`，包含 `proxy_set_header Accept-Encoding $http_accept_encoding;` 与超时 60s）。

- [ ] **Step 2: 写 `scripts/deploy.sh`**

用 `#!/usr/bin/env bash` + `set -euo pipefail`，`chmod +x`。逻辑顺序严格按设计 5.7 节：
1. `APP_DIR` 默认脚本所在目录的父目录；`cd "$APP_DIR"`；若 `id -u` 为 0 报错退出并提示用 `xiaji` 用户运行；`[[ -d .git ]]` 检查；`git status --porcelain` 非空报错退出（不自动 stash/reset）。`git fetch origin main` + 记录 `OLD_COMMIT=$(git rev-parse HEAD)`、`git pull --ff-only origin main`、`NEW_COMMIT=$(git rev-parse HEAD)`；用 `git diff --name-only "$OLD_COMMIT" "$NEW_COMMIT" -- server/index.cjs ecosystem.config.cjs` 判断 `SERVER_CHANGED`，对 `requirements.txt` 判断 `REQS_CHANGED`。
2. 首次或 `REQS_CHANGED`：缺 `.venv/bin/python` 时 `python3 -m venv .venv`；然后 `.venv/bin/pip install -q -r requirements.txt`（无论是否 changed 保证 .venv 就绪，requirements 未变且 venv 有 python 时跳过安装节省时间）。
3. 更新与同步：若环境没设 `YUNBOT_DIR` 且无 `../yunbot`，调用 `sync_docs.py` 会自动更新 `~/.cache/yunbot-docs/yunbot`；为了部署脚本行为明确，先执行 `rm -rf "$APP_DIR/src"` 由 sync 重建，然后 `.venv/bin/python scripts/sync_docs.py`；若失败立即退出，旧 `current` 不动。
4. 生成 `REL_NAME="$(date -u +%Y%m%dT%H%M%SZ)-$$"`、`REL_DIR="$APP_DIR/releases/$REL_NAME"`，`mkdir -p releases`；`mkdocs build --strict --site-dir "$REL_DIR"`；构建失败时 `rm -rf "$REL_DIR"` 并退出，旧版本不动。记 `OLD_TARGET="$(readlink current || true)"`（首次为空）。
5. 原子切换：`TMP_LINK="$APP_DIR/.current.tmp.$$"`；`ln -sfn "releases/$REL_NAME" "$TMP_LINK"`；`mv -Tf "$TMP_LINK" "$APP_DIR/current"`；清理旧 release：按目录名排序保留最新 5 个（保留刚发布的，删除其余 `releases/*`）。
6. 服务端变化：查找 pm2（`command -v pm2` 或 `$HOME/.npm-global/bin/pm2`，加入 PATH）。`pm2 describe yunbot-docs >/dev/null 2>&1` 判断是否已存在：
   - 不存在：`pm2 start ecosystem.config.cjs && pm2 save`（首次无论 `RESTART_SERVER` 都启动；算已重启，继续健康检查）。
   - 存在且 `SERVER_CHANGED` 且 `RESTART_SERVER != 1`：打印「服务端代码有变化，内容已发布；请手动执行 `pm2 reload yunbot-docs`（或带 `RESTART_SERVER=1` 重跑）」并 exit 2（按设计在发布内容后提示，不假装代码已生效）。
   - 存在且 `SERVER_CHANGED` 且 `RESTART_SERVER=1`：`pm2 reload ecosystem.config.cjs --update-env` 并 `pm2 save`（重新读取 ecosystem 文件，覆盖 `ecosystem.config.cjs` 变化；若只是 `server/index.cjs` 变化该命令同样有效）。
   - 其他情况无需动作。
7. 回滚辅助函数 `restore_current`：若 `OLD_TARGET` 非空，`ln -sfn "$OLD_TARGET" "$APP_DIR/.current.tmp.$$" && mv -Tf ... current`；否则 `rm -f current`（首次失败不留坏版本）。
8. 本地健康检查（必过）：`LOCAL_PORT="${PORT:-4180}"`；`curl -fsS --max-time 10 "http://127.0.0.1:$LOCAL_PORT/healthz"` 必须精确等于 `yunbot-docs ok`，且 `curl -fsS --max-time 10 "http://127.0.0.1:$LOCAL_PORT/"` 必须包含 `doc-cards`；任一失败 → `restore_current`、打印失败原因（如有 pm2 日志提示）并 exit 1。
9. 公网检查：`CHECK_PUBLIC=1` 时 `curl -fsS --max-time 10 "https://xiaji.xin/yunbot/docs/healthz"` 必须精确等于 `yunbot-docs ok`，失败 → `restore_current` 并 exit 1。
10. 成功打印 release 路径、commit 范围、是否 reload、提示可 `CHECK_PUBLIC=1`。

脚本中 curl/git/pm2 全部用数组或明确参数，避免 `eval`；不自动 `git reset`；不写 `src` 以外内容（除 venv/releases/current/logs）。

- [ ] **Step 3: 静态检查**

Run: `bash -n scripts/deploy.sh && node -e "const c=require('./ecosystem.config.cjs'); if(c.apps[0].name!=='yunbot-docs'||c.apps[0].env.PORT!=='4180') throw new Error('bad config'); console.log('ok')"`
Expected: 无误，`ok`。

- [ ] **Step 4: 写 `README.md`**

中文运维手册，至少包含：
- 项目说明：Markdown 唯一来源 `Xiaji-yu/YunBot` 的 `docs/`，本仓库只放构建/服务/部署；目录结构。
- 本地开发：`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`；`YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py`；`.venv/bin/mkdocs serve`；测试命令（unittest + `node --test server/test/` + `mkdocs build --strict`）。
- 首次上线（可复制命令）：
  1. 服务器一次性：`sudo mkdir -p /var/www/yunbot-docs && sudo chown xiaji:xiaji /var/www/yunbot-docs`。
  2. 以 `xiaji`：`git clone https://github.com/Xiaji-yu/yunbot-docs.git /var/www/yunbot-docs && cd /var/www/yunbot-docs && bash scripts/deploy.sh`（脚本会建 venv、拉 yunbot、构建、`pm2 start ecosystem.config.cjs && pm2 save`、健康检查）。
  3. 把 `nginx/yunbot-docs.conf` 内容贴到 `/etc/nginx/sites-available/main.conf` 的 `location / {` 之前（需 `sudo` 编辑），执行 `sudo nginx -t && sudo systemctl reload nginx`。
  4. `cd /var/www/yunbot-docs && CHECK_PUBLIC=1 bash scripts/deploy.sh` 验证 `https://xiaji.xin/yunbot/docs/healthz` 正文为 `yunbot-docs ok`。
- 日常更新：改 yunbot 文档并 push main 后，服务器 `cd /var/www/yunbot-docs && bash scripts/deploy.sh`；涉及 `server/index.cjs`/`ecosystem.config.cjs` 时用 `RESTART_SERVER=1 bash scripts/deploy.sh`，或按提示手动 `pm2 reload yunbot-docs`。
- 回滚：内容 `ln -sfn releases/<旧目录名> .current.tmp && mv -Tf .current.tmp current`；代码 `git revert <commit> && pm2 reload yunbot-docs`。
- 排查：`pm2 status yunbot-docs`、`pm2 logs yunbot-docs --lines 100`、`curl -s http://127.0.0.1:4180/healthz`、Nginx 配置位置；说明 `deploy.sh` 失败时不切换 `current`，以及首次失败会移除 `current`。
- 记录 Mermaid 版本与来源。

- [ ] **Step 5: commit**

```bash
git add ecosystem.config.cjs nginx/yunbot-docs.conf scripts/deploy.sh README.md logs/.gitkeep
git commit -m "feat: 添加部署脚本、PM2 与 Nginx 配置及运维说明"
```

---

### Task 5: CI、GitHub 仓库与首次上线

**Files:**
- Create: `.github/workflows/ci.yml`

**Interfaces:**
- Consumes: Task 1–4 的所有脚本与配置；GitHub 账号 `Xiaji-yu` 的 `gh` 登录；SSH 别名 `xiaji.xin`；用户执行的一次性 `sudo`（建目录、贴 Nginx）。
- Produces: 公开仓库 `Xiaji-yu/yunbot-docs`（默认分支 `main`）；线上 PM2 `yunbot-docs` 与 `https://xiaji.xin/yunbot/docs/`。

- [ ] **Step 1: 写 CI 工作流**

`.github/workflows/ci.yml`：
```yaml
name: ci
on:
  push:
  pull_request:
jobs:
  build:
    runs-on: ubuntu-latest
    env:
      YUNBOT_DIR: ${{ github.workspace }}/yunbot
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
      - run: pip install -r requirements.txt
      - uses: actions/checkout@v4
        with:
          repository: Xiaji-yu/YunBot
          path: yunbot
          sparse-checkout: |
            docs
            README.md
      - run: python scripts/sync_docs.py --yunbot-dir yunbot
      - run: python -m unittest discover tests -v
      - run: node --test server/test/
      - run: mkdocs build --strict
```
（`tests/test_site_build.py` 会再用临时目录构建一次；`YUNBOT_DIR` 已指向 CI 克隆的 `yunbot`。若 CI 中 `tests/test_site_build.py` 因路径配置找不到则调整测试读取 `YUNBOT_DIR`。）

- [ ] **Step 2: 本地全量验证**

Run：`YUNBOT_DIR=../yunbot .venv/bin/python -m unittest discover tests -v && node --test server/test/ && YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py && .venv/bin/mkdocs build --strict`
Expected: 全部通过。

- [ ] **Step 3: 重命名分支并推送 GitHub**

```bash
git branch -m main
git add .github/workflows/ci.yml
git commit -m "ci: 添加同步、测试与严格构建工作流"
gh repo create Xiaji-yu/yunbot-docs --public --source=. --remote=origin --push
gh repo edit Xiaji-yu/yunbot-docs --default-branch main
```
（若仓库已存在则 `git remote add origin git@github.com:Xiaji-yu/yunbot-docs.git && git push -u origin main`；以实际 owned 账号 `Xiaji-yu` 为准。完成后查看 Actions 运行结果应全绿。）

- [ ] **Step 4: 用户一次性 sudo 与首次服务器部署（需要用户配合）**

向用户给出并等待其执行：
```bash
ssh xiaji.xin 'sudo mkdir -p /var/www/yunbot-docs && sudo chown xiaji:xiaji /var/www/yunbot-docs'
```
然后（无需 sudo，账号 xiaji）：
```bash
ssh xiaji.xin 'git clone https://github.com/Xiaji-yu/yunbot-docs.git /var/www/yunbot-docs && cd /var/www/yunbot-docs && bash scripts/deploy.sh'
```
预期：脚本创建 `.venv`、拉取 yunbot 缓存、生成 `releases/<ts>-*`、`current` 指向最新、`pm2 start ecosystem.config.cjs`、`pm2 save`、`curl 127.0.0.1:4180/healthz` 返回 `yunbot-docs ok`、首页含 `doc-cards`。验证 `ssh xiaji.xin 'curl -s http://127.0.0.1:4180/healthz; pm2 ls; ss -ltnp | grep 4180'`：只监听 `127.0.0.1:4180`，`yunbot-docs` online。

- [ ] **Step 5: 用户贴 Nginx 并公开验证（需要用户配合）**

给用户可直接照做的说明：把仓库里 `nginx/yunbot-docs.conf` 内容加到服务器 `/etc/nginx/sites-available/main.conf` 的 `location / {` 之前（在 xiaji.xin 的 443 server 块内），然后：
```bash
ssh xiaji.xin 'sudo nginx -t && sudo systemctl reload nginx'
```
之后：
```bash
ssh xiaji.xin 'cd /var/www/yunbot-docs && CHECK_PUBLIC=1 bash scripts/deploy.sh'
```
并在本地验证：
- `curl -s https://xiaji.xin/yunbot/docs/healthz` → `yunbot-docs ok`
- `curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' https://xiaji.xin/yunbot/docs` → `301 .../yunbot/docs/`
- `curl -s -o /dev/null -w '%{http_code}\n' https://xiaji.xin/yunbot/docs/` → `200`
- `curl -s -o /dev/null -w '%{http_code}\n' https://xiaji.xin/yunbot/docs/features-messaging/` → `200`
- `curl -s -o /dev/null -w '%{http_code}\n' https://xiaji.xin/yunbot/docs/not-found-xyz` → `404`
- 浏览器验收：墨绿纸色主题、暗色切换、16 篇导航、中文搜索「长期记忆 / 反向 WS / NAS 部署」、`memory-and-persona` 三张 Mermaid 在断网（DevTools Offline）下渲染、外链跳转 GitHub 正确、无外网 CDN 请求。
- 回归：`curl -s -o /dev/null -w '%{http_code}\n' https://xiaji.xin/` 为 200，`xiaji-home` 正常；服务器 `pm2 ls` 中 `xiaji-home` 仍 online。

- [ ] **Step 6: 最终检查与收尾**

- 检查 git 状态干净，worker 不含 `src/`、`site/`、`.venv/`、`releases/`、`logs/` 内容。
- `git log --oneline` 含 5 个任务提交；远端 main 已同步。
- 记录部署中遇到的偏差（若有）到 README 排查节。

---

## Self-Review 检查记录

- **Spec coverage:** 第 5.1 仓库结构 → Task 1–4 文件表；5.2 同步/白名单/链接改写/首页 → Task 1；5.3 导航与页面能力 → Task 2；5.4 视觉 → Task 2；5.5 服务器 → Task 3；5.6 PM2/Nginx → Task 4；5.7 部署回滚 → Task 4 + Task 5；5.8 CI → Task 5；第 6 节验收 → Task 5 Step 5（公网与浏览器验收）+ 各任务单测。
- **Step scan:** 每个测试步给出固定测试名与断言；实现步给出签名、关键常量与不可自行决定的规则；部署步给出具体环境变量、目录、命令；没有「适当处理」类空步。
- **Type consistency:** `rewrite_markdown` 的 `kind` 值、`sync()` 的 `assets_dir` 参数、`sync_docs.py` CLI 参数与 Task 2/4 调用一致；`createStaticServer` 选项在 Task 3 测试与实现中一致；`ecosystem.config.cjs` 的 `DOC_ROOT` 与服务器 `current` 路径一致。
- **Review Focus:** 5 条均已在对应任务中指定测试（Task 1 的代码块保护与上游漂移，Task 2 的子路径，Task 3 的穿越与压缩缓存）。
- **Proportion:** 计划以测试名、接口签名、配置值和命令为主，未粘贴完整实现代码。
