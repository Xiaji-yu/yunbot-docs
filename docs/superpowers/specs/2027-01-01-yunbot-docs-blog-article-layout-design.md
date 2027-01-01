# 文档站文章页照搬博客排版（方案 B）设计

- 日期：2027-01-01
- 状态：已确认（用户 2027-01-01 批准，直接实施）
- 范围：16 篇文档文章页的正文区结构与排版、站点页脚、同步脚本新增 front matter 字段、相应测试。首页、顶栏、左侧导航不变。

## 意图与背景

用户要求“把本项目参考我的博客重做排版”。上一版（`706c34d`）只把颜色、字体、字号向博客纸面靠拢，文章页仍是文档站的三栏：左导航 + 820px 正文 + 右侧无编号目录；正文 0.78rem 与博客 .95rem 像素等价（1rem 分别为 20px / 16px），真正落后的是行高（1.8）、字距与正文宽度（820px）。

博客（`blog.xiaji.xin`，paper 主题）的文章页是“图纸式”版式：居中大标题 → 通栏细线 → 居中规格行 → 左目录（扁平编号 + 滑动指示条）+ 900px 正文 → 上一篇/下一篇卡片 → 居中 mono 页脚。

用户已在三档范围中选定 **方案 B：正文区照搬博客文章页（目录左置），保留左侧文档导航与顶栏**。

## 目标

1. 文章页视觉与博客文章页一致：标题区（居中大标题、通栏细线、规格行）、左置编号目录、900px 正文、卡片式上下篇、居中 mono 页脚。
2. 正文可读性提升：行高 1.8 → 2，字距 0.03em → 0.04em，宽度 820px → 900px；字号保持 0.78rem（文档站 1rem = 20px，与博客 .95rem @16px 像素等价，放大到 0.95rem 会变成 19px）；标题层级按博客换算（h2 1.2rem / h3 0.98rem）。
3. 目录保留 Material 的滚动高亮（toc.follow），并叠加博客式扁平编号与滑动指示条；无 JS 时目录仍可用。
4. 不破坏现有功能：搜索、主题切换、编辑按钮、代码复制、mermaid、宽表横向滚动、移动端抽屉目录。
5. 自动化测试覆盖新结构；`mkdocs build --strict` 通过。

## 非目标

- 不改首页（Hero、能力卡、文档托盘、README CTA）。
- 不改顶栏与左侧导航的结构与行为。
- 不引入外部资源（新字体、CDN、统计脚本）；不加浏览量、页面加载动画、滚动进度条、右上角标记。
- 不做 blueprint 主题；暗色 slate 仅沿用现有 token。
- 不改 YunBot 仓库里的文档内容，不改同步白名单。
- 不重写 Material 的 JS。

## 约束

- `docs_dir: src` 由 `scripts/sync_docs.py` 每次清空重建；front matter 由脚本注入（现有 `doc_group` / `doc_index` / `doc_total`）。
- Jinja2 3.1.6 没有 `search` / `match` / `regex_replace` 过滤器；提取 h1 用已验证可行的 `page.content.find()` 写法（`{% set %}` 变量可被后续 `{% include %}` 的子模板读到）。
- 现有测试断言 `yd-doc-header`、首页 TOC 侧栏带 `hidden`、若干 CSS 选择器，需要同步更新。
- Material 的 JS 依赖 `.md-sidebar__scrollwrap`、`.md-content h1`、`[data-md-component="toc"]`、`[data-md-scrollfix]`、`.md-nav__link--active`；新结构必须保留这些钩子。
- 容器宽 1480px，左侧导航固定 288px。

## 方案对比（Approaches）

**A. 纯 CSS 重排（`display: contents`）**
不改模板，把 `.md-content` / `.md-content__inner` 设为 `display: contents`，让标题区成为 `.md-main__inner` 网格里跨两列的独立项。改动最小，但依赖 `display: contents`（可访问性历史问题、`.md-content__button` 定位与 `:has()` 语义都会变），正文子元素还必须整体包一层才不会逐个变成网格项。结构脆弱、难以用 HTML 断言测试。**否决。**

**B. 覆盖 `main.html` 的 `site_nav` 与 `container` 两个块（选用）**
新增 `theme/overrides/main.html`（`{% extends "base.html" %}`），把 TOC 侧栏移入 `.md-content`，与标题区、正文组成明确的 DOM：`.yd-doc-head`（标题 + 细线 + 规格行）→ `.yd-doc-body`（TOC + `article`）。语义清晰、可断言、不复制整份 `base.html`；代价是要复制 primary / secondary 侧栏那二十来行标记。

**C. 整份覆盖 `base.html`**
控制力最强，但复制 259 行模板，升级 Material 时维护成本高。**否决。**

选 B 的理由：结构改动集中在一个新文件里，DOM 语义明确，测试可以直接断言顺序，同时避开 `display: contents` 的风险。

## 详细设计

### 1. 页面结构（≥1100px）

```
header.md-header                              （不变）
main.md-main > .md-main__inner
  .md-sidebar--primary                        288px，sticky（不变）
  .md-content
    .yd-doc-head                              标题区，跨正文区全宽
      partials/actions.html                   编辑按钮（右上）
      .yd-title-block > h1                    1.92rem 居中
      hr.yd-divider                           1px 通栏
      .yd-spec-block                          两行居中 mono 规格
    .yd-doc-body                              grid: 220px | minmax(0, 900px)
      .md-sidebar--secondary                  左目录，sticky
        .md-sidebar__scrollwrap > .md-sidebar__inner > partials/toc.html
      article.md-content__inner.md-typeset
        正文（不含 h1）
        hr.yd-divider
        .yd-post-nav                          上一篇 / 下一篇卡片
footer.md-footer > .yd-footer-block           居中 mono 页脚
```

- `main.html` 的 `{% block site_nav %}` 只输出 primary 侧栏；`{% block container %}` 输出 `.md-content`，按是否有目录分支：
  - 有目录（文档页）→ 上面的结构。
  - 无目录（首页，front matter 为 `hide: [toc]`）→ 直接 `article`，首页行为不变。
- h1 提取：在 `main.html` 里用 `page.content.find('<h1')` 与 `find('</h1>', start)` 取出首个 h1 存为 `yd_h1`，其余存为 `yd_body`；`content.html` 的文档分支只输出 `{{ yd_body }}` 与上下篇卡片。页面没有 h1 时用 `page.title` 兜底（保留现有行为）。
- 编辑按钮从 `content.html` 移到 `.yd-doc-head`；首页仍由 `content.html` 输出。
- 保留 Material 钩子：`.md-sidebar__scrollwrap`、`.md-content h1`（h1 仍在 `.md-content` 内）、`[data-md-component="toc"]`、`data-md-scrollfix`、`.md-nav__link--active`。
- `.md-content__inner` 的宽度与内边距由 `custom.css` 全量接管（Material 中依赖 `.md-sidebar--secondary ~ .md-content` 的兄弟选择器失效，现状已如此）。

### 2. 标题区

- `.yd-title-block`：居中，`padding: var(--yd-space-8) 0 var(--yd-space-6)`（博客为 5rem / 3rem，文档站有顶栏，略收）；h1 1.92rem / 700，letter-spacing -0.01em；隐藏 h1 内的 `.headerlink`（¶）。
- `.yd-divider`：1px `var(--yd-line)`，通栏（跨 `.yd-doc-head` 全宽）。
- `.yd-spec-block`：居中 mono 0.68rem，行高 1.9，label 加粗：
  - 第一行：`图号 DOC 01 / 16 · 分类 部署与配置 · DEPLOY`
  - 第二行：`更新 2027-01-01 · 阅读时间 8 min · 编辑 GitHub`（“更新”缺失时整项隐藏；“编辑”指向 `page.edit_url`）
  - 去掉博客里的“比例 1:1”与“浏览”（文档没有对应含义）。
- 数据来源：front matter 已有 `doc_index` / `doc_total` / `doc_group`；新增 `doc_group_en`、`doc_updated`、`read_minutes`。

### 3. 左置目录

- 复用 `partials/toc.html` 与 Material 的 `toc-item.html` 结构（嵌套 `nav.md-nav`），不改层级。
- 样式：宽 `10rem`（200px），左侧 1px `var(--yd-line-soft)` 轨道，`padding-left: var(--yd-space-5)`，sticky `top: calc(var(--yd-header-height) + var(--yd-space-5))`；标题「目录 · CONTENTS」mono 0.6rem；链接 mono 0.64rem（h3 0.58rem，缩进）；编号 0.5rem。
- 编号与指示条由 `theme/assets/custom.js` 追加（与博客同款）：
  - 按 DOM 顺序遍历 `.md-nav--secondary a.md-nav__link`，跨 h2 / h3 扁平连续编号 `01`、`02`…，插入 `<span class="yd-toc-number">` 与 `<span class="yd-toc-label">`。
  - 列表后追加 `<div class="yd-toc-progress">`，位置跟随 custom.js 自建的滚动高亮 `.yd-toc-active`（rAF + `transform: translateY()`）；无活动项时隐藏。不改动 Material 的 `.md-nav__link--active`，避免两套高亮互相覆盖。
  - 点击目录项加 `.yd-toc-flash` 高亮。
  - 无 JS 时目录照常可用（只是没有编号与指示条）。
- ≤1099px 隐藏目录侧栏（沿用现状），移动端继续用抽屉里的 `.yd-mobile-toc`。

### 4. 正文排版（`.yd-doc-body article`）

- 宽度 `minmax(0, 45rem)`（900px）；`.md-typeset` 0.78rem / 行高 2 / letter-spacing 0.04em / 颜色 `var(--yd-ink-soft)`（字号按 1rem = 20px 换算，见目标 2）。
- h2 1.2rem / 600，letter-spacing 0.06em，margin `var(--yd-space-6) 0 var(--yd-space-4)`；h3 0.98rem / 600；h4 0.86rem / 600；标题颜色 `var(--yd-ink)`（沿用第 11 章既有字号）。
- 行内 code mono 0.68rem + 1px 边框；`pre` 直角、1px 边框、padding `var(--yd-space-6)`；表格 1px 边框、th mono 0.64rem 大写、底色 `var(--yd-paper-sunken)`，宽表横向滚动；admonition / details 直角化（沿用第 10、11 章既有规则）。
- 上下篇：`.yd-post-nav` 两张 1px 边框卡片（「← 上一篇 · OLDER」/「下一篇 · NEWER →」），hover 墨色投影 `4px 4px 0 var(--yd-ink)`；单侧缺失时另一张靠边；≤767px 纵向堆叠。

### 5. 页脚

- 覆盖 `partials/footer.html`：去掉 Material 的 prev/next 与 copyright / social，改为 `.yd-footer-block` 居中 mono 0.64rem，上方 1px 细线：
  - 链接行：`文档 · DOCS`（首页）/ `搜索 · SEARCH`（触发搜索）/ `源码 · SOURCE`（GitHub）
  - 信息行：`内容源 Xiaji-yu/YunBot` · `构建 MkDocs Material`
- 从 `mkdocs.yml` 的 features 移除 `navigation.footer`（上下篇改由正文末尾输出）。

### 6. 同步脚本

`scripts/sync_docs.py` 的 `_doc_front_matter()` 新增三个字段（签名相应调整，需要源文件路径与正文）：

- `doc_group_en`：分组英文短名（DEPLOY / FEATURES / MEMORY / OPS / DEV）。
- `doc_updated`：源文件在 YunBot 仓库最后一次提交的日期（`git log -1 --format=%cs -- docs/<name>`，短日期）；取不到时省略该字段，同步不失败。
- `read_minutes`：去掉 front matter、围栏代码块、HTML 标签与空白后的可见字符数 / 200，向上取整，最少 1。

### 7. 测试

- `tests/test_site_build.py`：更新 `yd-doc-header` 与首页 TOC 侧栏相关断言；新增：
  - 文档页含 `.yd-doc-head` / `.yd-spec-block` / `.yd-doc-body`，DOM 顺序为 head → body，body 内 TOC 在 article 之前。
  - 规格行含 `DOC 01 / 16` 与分组名。
  - `.yd-post-nav` 存在；页脚为 `.yd-footer-block` 且不含 `md-footer__link`。
  - 首页不含 `.yd-doc-head` 与 TOC 侧栏。
  - 每篇文档 `.yd-doc-head h1` 文本等于导航标题。
  - `custom.css` 含 `.yd-doc-head` / `.yd-spec-block` / `.yd-toc-number` / `.yd-post-nav` / `.yd-footer-block`；`custom.js` 含 `yd-toc-number` 且无外部依赖（沿用现有检查）。
- `tests/test_sync_docs.py`：front matter 含 `doc_group_en` / `read_minutes`；仓库是 git 仓库时含 `doc_updated`；非 git 仓库时省略且同步成功。
- `mkdocs build --strict` 通过；本地截图 1440 / 1280 / 390 三档核对（桌面、平板、手机），并滚动验证目录高亮与指示条。

## 留给实现者的决定

- `.yd-doc-body` 的列宽与间距具体数值（`10rem` / `var(--yd-space-7)` / `45rem` 为起点）。
- 规格行在窄屏的换行方式。
- 页脚各行文案的具体措辞。
- 指示条动画细节（高度、过渡时长）。
- 分组英文短名只在同步脚本里维护，不写进 `mkdocs.yml` 的 `nav_groups`。

## 风险

- Material 的 toc.follow / scrollfix 在目录移入 `.md-content` 后是否仍正常：必须实机滚动验证；若失效，改为在 `custom.js` 里自建滚动高亮（保留 `.md-nav__link--active` 类名）。
- h1 提取基于字符串查找：若某篇文档在真实 h1 之前出现 `<h1` 字面量（例如代码块内），会取错；用“每篇文档 head h1 文本等于导航标题”的测试兜底。
- 900px 正文 + 220px 目录 + 288px 导航在 1280px 屏上正文约 720px，可接受；1100px 以下隐藏目录。
