# YunBot 文档站 UI 与排版重构设计

**日期：** 2026-12-31
**状态：** 待用户确认
**范围：** `yunbot-docs` 站点视觉、排版、首页与文档页结构；不修改 YunBot 上游文档内容

## 1. 意图与背景

文档站已经具备完整的内容同步、子路径部署、离线 Mermaid、中文搜索和严格构建链路，但视觉上仍是 MkDocs Material 默认外形：整块墨绿顶栏、顶部 Tab、默认侧栏、纯文本式首页与默认文章排版。它更像“换色的 Material 站”，而不是 YunBot 项目自己的工程手册。

YunBot 项目知识里的《UI 设计规范：四条规则、四个组件、页面拼接与检查》给出了可直接落地的方向：

1. **统一间距刻度**：内边距、卡片间距、区块留白全部来自同一组刻度。
2. **两种字体各司其职**：正文用无衬线，数字、代码、编号用等宽。
3. **灰阶为主，一色强调**：用纸色/墨色灰阶区分层次，只保留墨绿作为强调色。
4. **共用对齐边**：图标成列，文字共用起始边，顶栏控件、侧栏、正文和卡片在同一条左边线上。

同时 YunBot Web 的工程图纸主题已经有一套成熟 token：纸面三层、墨色文字、细线边框、小圆角、等宽数字和蓝图网格。本次重构把这些原则移植到文档站，目标是让 `https://xiaji.xin/yunbot/docs/` 一眼看出是 YunBot 的工程手册，而不是通用 Material 模板。

## 2. 目标与非目标

### 目标

- 建立一套文档站专属的「工程图纸 · 墨绿纸色」视觉系统，严格遵循四条规则。
- 去掉 Material 默认的深色整块顶栏与顶部 Tab，改为纸色顶栏 + 常驻分组侧栏 + 文章目录三栏布局。
- 重排首页：图纸网格 Hero、核心能力卡片、按分组托盘承载的 16 篇文档卡片、统一排版的架构/快速开始/部署章节。
- 重排文档页：文档眉标（分组 + 等宽编号）、更舒适的中文正文排版、统一的标题/表格/代码块/提示块/目录/上一页下一页样式。
- 保留现有全部能力：16 篇白名单、链接改写、GitHub 锚点、中文搜索分词、离线 Mermaid、暗色模式、移动端可用、零外部字体/脚本/CDN。
- 去除 Material `source` 组件每页对 `api.github.com` 的动态请求；仓库入口改为纯静态外链按钮。
- 补齐上次审查遗留的静态测试缺口：扫描生成的 CSS `url()` 与 `search_index.json`，确保资源不逃出 `/yunbot/docs/` 子路径。

### 非目标

- 不修改 `Xiaji-yu/YunBot` 的 `docs/` 正文、标题、锚点或 README 内容；内容源不变。
- 不改动 URL 结构、目录式 URL、站点路径、`server/index.cjs`、PM2、Nginx、部署脚本与 Nginx 子路径。
- 不引入前端框架、构建器或运行时依赖；不把搜索改成外部服务。
- 不做版本化文档、评论、统计、登录、亮暗主题以外的换肤。
- 不新增文档页面，不把 `docs/superpowers/` 放进站点。
- 不把 Mermaid 改成按页按需加载（维持全站本地脚本，确保任意页面新增 Mermaid 都能离线渲染）。

### 反目标

- 为了造型牺牲可读性：正文仍是第一优先级，装饰元素不能干扰阅读或抢占对比度。
- 过度密集的控制台风：不复刻 YunBot Web 的仪表盘密度到长文阅读场景。
- 任何外部网络请求（字体、图标、脚本、样式、统计、GitHub API）。
- 破坏已有测试保护的行为（链接改写、严格构建、中文锚点、搜索、Mermaid、404/子路径）。

## 3. 方案对比

| 方案 | 做法 | 取舍 | 结论 |
|------|------|------|------|
| **A. 工程图纸 · 文档手册** | 应用 YunBot 的 token 与四条规则：纸色顶栏、分组侧栏、重排首页与文章页、统一排版和组件、局部模板覆盖 | 改动集中在主题 CSS、少量模板覆盖和首页生成结构；辨识度与可读性平衡最好；维护量中等 | **采用** |
| B. Material 精修 | 保留默认顶栏/Tab/侧栏结构，仅重写配色与基础样式 | 风险最低，但看起来仍是 Material 默认站，无法体现侧栏图标、Hero、文档托盘等结构 | 不采用 |
| C. 控制台风格 | 直接向 YunBot Web AppShell 靠拢，增加密集仪表盘和大量等宽标签 | 辨识度强，但文档页会偏密、模板覆盖和维护成本高 | 不采用 |

用户已在方案选择中确认采用 **A. 工程图纸**。

## 4. 设计系统

### 4.1 颜色 token

在 `theme/assets/tokens.css` 定义亮/暗两套语义变量，`custom.css` 通过 Material 变量与自定义变量消费。

**亮色（默认）**

| 语义变量 | 值 | 用途 |
|----------|----|------|
| `--yd-paper` | `#f4f2eb` | 页面底、侧栏、托盘背景 |
| `--yd-paper-raised` | `#fbfaf5` | 卡片、正文纸面、顶栏、抽屉 |
| `--yd-paper-sunken` | `#ebe9e1` | 搜索框、代码块、表头、托盘、次级按钮 |
| `--yd-ink` | `#18201d` | 标题、正文主色 |
| `--yd-ink-soft` | `#3d4742` | 次级正文、未激活导航 |
| `--yd-muted` | `#626b65` | 眉标、说明、辅助信息 |
| `--yd-line` | `#9fa69f` | 强边框（顶栏底线、品牌标记） |
| `--yd-line-soft` | `#d1d3ca` | 卡片、表格、分隔线 |
| `--yd-accent` | `#275d4d` | 唯一强调色：链接、激活条、按钮、聚焦标记 |
| `--yd-accent-soft` | `#dce8e1` | 强调浅底、hover、标签 |
| `--yd-focus` | `#1e64d6` | 键盘焦点环 |
| `--yd-warning` / `--yd-warning-soft` | `#866315` / `#f3e9cb` | 警告提示 |
| `--yd-success` / `--yd-success-soft` | `#2f6a45` / `#dfece2` | 成功提示 |
| `--yd-danger` / `--yd-danger-soft` | `#a33a2b` / `#f4dfda` | 危险提示 |
| `--yd-info` / `--yd-info-soft` | `#315f7a` / `#deebf1` | 信息提示 |

**暗色（slate）**

| 语义变量 | 值 |
|----------|----|
| `--yd-paper` | `#0b1f1a` |
| `--yd-paper-raised` | `#122d26` |
| `--yd-paper-sunken` | `#081713` |
| `--yd-ink` | `#e9e5d8` |
| `--yd-ink-soft` | `#c3c9bd` |
| `--yd-muted` | `#8c9b92` |
| `--yd-line` | `#48685c` |
| `--yd-line-soft` | `#1e3a32` |
| `--yd-accent` | `#8cc7b5` |
| `--yd-accent-soft` | `#163a31` |
| `--yd-focus` | `#7ab7ff` |
| `--yd-warning` / `--yd-warning-soft` | `#d6b45c` / `#3b321c` |
| `--yd-success` / `--yd-success-soft` | `#7cc09a` / `#183a2a` |
| `--yd-danger` / `--yd-danger-soft` | `#e18b7d` / `#43201b` |
| `--yd-info` / `--yd-info-soft` | `#7fb5d1` / `#17303b` |

Material 的 `--md-default-bg-color` 映射到 `--yd-paper-raised`（正文纸面），`--md-primary-fg-color` 等映射到纸色顶栏；所有默认的蓝/绿 Material 强调色都必须被覆盖。正文、链接、激活项与按钮在亮/暗两套下都要保持可读对比度。

### 4.2 字体

- 正文：`"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", system-ui, -apple-system, sans-serif`，不加载外部字体。
- 等宽：`"JetBrains Mono", "PingFang SC", "Noto Sans CJK SC", ui-monospace, SFMono-Regular, Menlo, monospace`。
- 自托管 JetBrains Mono：从 YunBot 仓库 `web/src/assets/fonts/` 复制 `jetbrains-mono-latin-400-normal.woff2`、`jetbrains-mono-latin-700-normal.woff2` 与 `OFL-JetBrainsMono.txt` 到 `theme/assets/fonts/`。在 `tokens.css` 用 `@font-face` 声明 400/700、`font-display: swap`。
- 不复制 757KB 的屏显臻宋；正文按项目知识使用无衬线。
- 字号（`md-typeset` 基于 16px 正文）：
  - 正文 `0.82rem` ≈ 16.4px，行高 `1.8`，段距 `16px`。
  - 文章 H1 `1.9rem`、行高 `1.25`、字重 700；H2 `1.35rem` 上边距 `48px`；H3 `1.08rem`；H4 `0.95rem`。
  - 首页 Hero H1 桌面 `2.8rem`，移动 `2rem`。
  - 眉标、编号、标签使用 `0.68rem`–`0.75rem` 等宽、大写字距 `0.08em`–`0.12em`。
  - 表格正文 `0.78rem`，代码块 `0.76rem`。
- 数字默认 `font-variant-numeric: tabular-nums`；编号、代码、命令、版本号使用等宽字体。

### 4.3 间距、圆角、动效

- 间距刻度（全站只使用这组值）：`--yd-space-1: 4px`、`2: 8px`、`3: 12px`、`4: 16px`、`5: 24px`、`6: 32px`；大区块用 `48px`、`64px`（由 8px 栅格扩展，写在变量 `--yd-space-7: 48px`、`--yd-space-8: 64px`）。
- 卡片间距：桌面 `24px`，移动 `16px`。区块间距：桌面 `48px`，移动 `32px`。
- 圆角：小元素 `2px`；卡片/按钮/输入框 `4px`；托盘外层 `12px`，内卡片 `4px`，托盘内边距 `8px`，满足「外圆角 = 内圆角 + 内边距」。
- 动效：hover/focus 使用 `160ms cubic-bezier(.2,.7,.2,1)`，较大变化 `240ms`；只动 `transform`、`opacity`、`border-color`、`background-color`、颜色。`prefers-reduced-motion: reduce` 时全部关闭。
- 无大幅位移动画、无滚动动画、无第三方动效库。

### 4.4 布局尺寸与对齐

- 顶栏高度 `56px`；顶栏内所有可交互控件统一 `40px` 高，图标 `20px`，与品牌标记共用垂直中心线。
- 容器最大宽度 `1480px`，左右内边距桌面 `32px`、平板 `24px`、手机 `16px`；顶栏、三栏主体、页脚共用同一组左右边线。
- 桌面三栏：左侧栏 `264px`；正文列可读宽度上限 `820px`（外层纸面可伸展）；右侧目录 `220px`；列间距 `32px`。
- 左栏分组之间间距 `24px`；分组内条目间距 `4px`；条目高度 `38px`。
- 首页隐藏右侧目录（首页 front matter `hide: [toc]`），正文区域放宽到 `1120px` 以承载两到三列卡片。
- 响应式：
  - `≥ 1100px`：三栏。
  - `768px–1099px`：左栏 + 正文，两栏；隐藏右侧目录。
  - `< 768px`：Material 抽屉导航，单列；顶栏保留品牌、菜单、搜索、主题切换，仓库入口放进抽屉。
- 表格、代码块、Mermaid 图在窄屏横向滚动，页面本身不允许出现横向滚动条。

## 5. 组件与页面设计

### 5.1 顶栏与品牌

- 纸色 `--yd-paper-raised` 顶栏，底部 `1px --yd-line`，sticky 吸顶；不使用深绿色大色块。
- 品牌：内联 SVG 标记（墨色方块 + 右下角小强调色方块，参考 YunBot AppShell），后接「YunBot 文档」；在 `theme/overrides/partials/logo.html` 内联实现，不引入图片文件。
- 去掉 `navigation.tabs`，不再显示 Material 默认顶部 Tab 行。
- 顶栏布局从左到右：品牌、当前页标题（桌面仅滚动后显示或弱化为等宽面包屑）、弹性留白、搜索框、仓库按钮、主题切换。所有控件 `40px` 高。
- 搜索：不重写 Material 搜索弹层。桌面（Material 展开搜索框的宽度）直接显示 `partials/search.html` 里的真实 `<input class="md-search__input">`，用 CSS 把 `.md-search` / `.md-search__form` 做成 `40px` 高、最大宽 `420px` 的 `--yd-paper-sunken` 搜索框，聚焦时边框变 `--yd-accent` 并显示 `--yd-focus` 焦点环；输入框本身天然可键盘聚焦。移动端/折叠态保留 Material 顶栏的放大镜触发按钮，打开同一全屏搜索弹层。为了让该触发的 `<label for="__search">` 可键盘操作，`theme/assets/custom.js` 只增加一小段增强：给顶栏搜索触发元素补 `role="button"`、`tabindex="0"` 与 `aria-label="搜索"`，在 Enter/Space 时调用其 `.click()`，并保留原有 Material 搜索逻辑。搜索弹层/结果列表使用纸面卡片、等宽路径与强调色 hover。
- 仓库按钮：覆盖 `theme/overrides/partials/source.html`，输出静态外链 `<a class="md-source" href="https://github.com/Xiaji-yu/YunBot">`（图标 + `GitHub` 文本，桌面可显示 `Xiaji-yu/YunBot`），**不保留** `data-md-component="source"`，不再请求 `api.github.com`。样式为 `40px` 高纸面描边按钮。
- 主题切换保持 Material 现有亮/暗逻辑与本地存储，只改为 `40px` 方形按钮。

### 5.2 左侧栏

- 覆盖 `theme/overrides/partials/nav-item.html`，按本站两层导航结构（首页 + 5 个分组 + 16 篇文档）渲染稳定的自定义标记，不再输出顶部 Tab 所需的复杂折叠结构；仍保留 Material 需要的类名（`md-nav`、`md-nav__list`、`md-nav__item`、`md-nav__link`、激活类），供抽屉与滚动逻辑正常使用。
- 侧栏纸色 `--yd-paper` 背景，右侧 `1px --yd-line-soft` 分隔；顶部留白 `24px`，底部 `32px`。
- 首页条目：`40px` 高，20px 房子图标 + 12px 间距 + 「首页」，激活时同下方条目样式。
- 每个分组：
  - 分组头：20px 图标（来自分组配置）+ `12px` 间距 + 分组名（`0.7rem` 粗体、字距 `0.08em`、`--yd-muted`）+ 右侧等宽两位组编号（01–05）。
  - 条目列表：每个文档条目 `38px` 高，网格列 `20px 1fr auto`，列距 `12px`：左列为该文档的 20px 图标（由前置元数据 `icon` 提供），中间为标题，右列为等宽两位编号（01–16，按导航顺序全局连续）。
  - 默认：图标与辅助数字 `--yd-muted`，文字 `--yd-ink-soft`；hover 背景 `--yd-paper-sunken`、文字 `--yd-ink`；激活项为 `--yd-paper-raised` 纸面卡片 + `1px --yd-line-soft` 边框 + 左侧 `3px --yd-accent` 内阴影，文字 `--yd-ink`、图标和编号 `--yd-accent`。焦点环 `2px --yd-focus`。
- 抽屉模式复用同一导航标记；顶部显示品牌与关闭按钮，触摸目标高度不小于 `44px`。

### 5.3 首页

首页仍由 `scripts/sync_docs.py` 从 YunBot README 生成，保持「内容唯一来源是 README」；但生成结构化标记以配合新排版。保留 README 的标题、简介、核心能力列表、架构总览、快速开始、一键部署原文与既有链接改写逻辑。

首页结构从上到下：

1. **Hero（`<div class="yd-hero" markdown="1">`）**
   - 背景：细蓝图网格（用 CSS `linear-gradient` 画 32px 细网格与 128px 主网格，颜色为极低透明度线色），底部渐隐；不引入图片、不抢文字对比度。
   - 顶部眉标：`YUNBOT / 工程手册 · DOCS`（等宽、强调色、前面带小方块标记）。
   - H1 `YunBot`（保留 README H1），后接 README 简介段落（样式为 `--yd-ink-soft` 的大号导语）。
   - 操作区：两个 `40px` 按钮——主按钮链接到站内 `deploy-nas/`「部署指南」，次按钮锚点 `#快速开始`「快速开始」；均为站内相对/锚点链接，不改写为外链。
2. **核心能力**
   - 生成 `## 核心能力` 标题（替代 README 中的 `**核心能力**` 粗体行，内容仍是 README 的 6 条能力）。
   - 解析 README 列表项 `**能力名**：说明`，渲染为 `yd-cap-grid` 内的 6 张 `yd-cap-card`：小等宽编号（01–06）、能力名、说明文字。卡片为 `--yd-paper-raised`、`1px --yd-line-soft`、`4px` 圆角、内边距 `16px`；hover 上浮不改布局（仅边框变强调色）。桌面 3 列、平板 2 列、手机 1 列，间距 `24px`/`16px`。
3. **文档导航**
   - 保留 `## 文档导航`。
   - 每个分组渲染为 `yd-doc-group` 托盘：`--yd-paper-sunken` 底、`1px --yd-line-soft` 边框、内边距 `8px`、外层圆角 `12px`；顶部托盘头（分组图标、分组名 `###` 标题、右侧等宽组编号），下面保留 `.doc-cards` 网格和 16 个 `.doc-card`。
   - `.doc-card`：`--yd-paper-raised`、`1px --yd-line-soft`、`4px` 圆角、内边距 `16px`；内容为等宽编号（01–16）+ 标题链接（`**[标题](docs/x.md)` 保持现有链接改写路径，最终生成站内目录 URL）+ 描述 + 右下角箭头。hover 边框 `--yd-accent`、箭头右移 `2px`、颜色强调；不改变卡片尺寸。桌面 3 列、平板 2 列、手机 1 列。
4. **架构总览 / 快速开始 / 一键部署**
   - 保留 README 的 H2 和小节内容。统一用文章样式：H2 带左侧 `3px` 强调短线或下边框；架构 ASCII 图放在纸面凹槽代码块中，不折行、可横向滚动；快速开始/一键部署的代码块、引用块、步骤说明按第 5.4 节统一美化。
5. **README 尾部入口**
   - 保留 `[在 GitHub 查看完整 README]` 外链，包成 `yd-readme-cta` 纸面卡片，旁边显示等宽说明 "内容源：Xiaji-yu/YunBot · docs/"。

首页前置元数据：`hide: [toc]`，模板用 `page.is_homepage` 切换布局类名。

### 5.4 文档页

- 覆盖 `theme/overrides/partials/content.html`：首页保持 `{{ page.content }}` 外包 `.yd-home`；文档页在正文前输出 `yd-doc-header`：
  - 眉标行：等宽 `DOC 03 / 16` + 分组名（如「部署与配置」）+ 可选标签点；右侧保留编辑按钮（`actions.html` 的编辑链接移到页头右侧或继续在正文上角，但样式统一为 32px 图标按钮）。
  - H1 仍来自文档自身内容；样式由 `.yd-doc-header + h1` 或通用 `.md-typeset h1` 控制。
- 文章内容样式：
  - H1：底部 `1px --yd-line`（或强分隔）和 `16px` 下内边距，下边距 `24px`。
  - H2：上边距 `48px`、下边距 `16px`、`1.35rem`，底部 `1px --yd-line-soft` 和 `8px` 下内边距；H3 上边距 `32px`；标题带 `scroll-margin-top: 72px` 避免锚点被顶栏遮挡。
  - 段落、列表间距用 `16px`/`8px` 刻度；正文最大宽度约 `72ch`；中文行高 `1.8`。
  - 链接：强调色、下划线 `1px`、偏移 `3px`；hover 变 `--yd-ink` 或加深强调色；外链保持默认箭头/图标行为（无则纯链接）。
  - 行内代码：`--yd-paper-sunken` 底、`1px --yd-line-soft` 边框、`2px` 圆角、等宽 `0.86em`。
  - 代码块：`--yd-paper-sunken` 底、`1px --yd-line-soft` 边框、左侧 `3px --yd-accent` 强调条、`4px` 圆角、内边距 `16px`；行高 `1.65`；右上角复制按钮 `28px` 纸面小按钮；横向滚动条样式统一。Mermaid 图容器居中、可横向滚动、纸面边框。
  - 表格：外框 `1px --yd-line-soft`、`4px` 圆角、横向滚动包装；表头 `--yd-paper-sunken`、正文 `0.78rem`、`--yd-muted`、粗体；行分隔 `--yd-line-soft`；行 hover `--yd-accent-soft`；数字/等宽列右对齐或等宽；去掉 Material 默认亮色边框。
  - 引用块：左 `3px --yd-accent`、`--yd-accent-soft` 淡底、内边距 `12px 16px`、`4px` 圆角、文字 `--yd-ink-soft`。
  - Admonition / details：纸面卡片 + `1px --yd-line-soft` + 左侧 `3px` 语义色边（info/warning/danger/success），标题带对应色与图标；保持可折叠交互。
  - 图片：最大宽度 100%，`1px --yd-line-soft` 边框、`4px` 圆角、纸面底。
  - 任务列表、tabbed 区块沿用纸面/强调色系统。
- 右侧目录：
  - 标题改为等宽小字「本页目录」，不是普通正文。
  - 目录容器左侧 `1px --yd-line-soft`；条目无项目符号，内边距 `6px 12px`；激活项 `2px --yd-accent` 左边框 + `--yd-ink`，其余 `--yd-muted`；二级缩进 `12px`；`toc.follow` 保持。
- 页脚：
  - 浅色纸面/凹槽背景，顶部 `1px --yd-line-soft`，不再是 Material 深色块。
  - 上一页/下一页为并排纸面卡片，等宽方向标签（上一篇/下一篇）+ 标题，hover 强调色边框。
  - 最底部版权行使用等宽小字，显示「YunBot 文档 · 内容源 Xiaji-yu/YunBot · 由 MkDocs Material 构建」及现有版权信息；链接仍指向仓库。

### 5.5 移动端

- 顶栏：品牌标记 + 「YunBot 文档」+ 40px 菜单/搜索/主题按钮；隐藏桌面仓库按钮，仓库链接在抽屉顶部。
- 抽屉：纸面背景，顶部品牌区 + 搜索入口；导航条目高度 `44px`，字号略大，激活态同样有左侧强调条。
- 首页：Hero 上下内边距 `32px`/`48px`，H1 `2rem`，按钮纵向或换行排列且仍为 `40px` 高；能力与文档卡片单列；托盘内边距仍 `8px`，外层 `12px` 圆角。
- 文章：正文内边距 `16px`，H1 `1.75rem`；表格/代码块横向滚动；目录通过 Material 移动端导航底部的「本页目录」获得。
- 禁止页面级横向滚动：长单词、链接、表格由容器 `overflow-x: auto` 或 `overflow-wrap` 处理。

## 6. 内容生成与元数据

`scripts/sync_docs.py` 的同步与链接改写职责不变，仅扩展输出结构：

- 新增 `DOC_ICONS: dict[str, str]`（16 篇文档各一个 Material 图标名，如 `material/server`、`material/tune-variant`、`material/send`、`material/message-text`、`material/memory`、`material/account-group`、`material/tools`、`material/puzzle`、`material/robot-happy` 等；以 Material 9.8.3 实际内置图标为准）与 `GROUP_ICONS`（5 个分组图标，如 `material/rocket-launch`、`material/auto-stories`、`material/brain`、`material/lifebuoy`、`material/terminal`）。
- 写入每篇文档时，前置 YAML front matter（由 `sync()` 负责，内容仍是上游原文改写后的结果）：
  - `title`: `DOC_META[name]` 的短标题（让导航、浏览器标签、上下页统一使用短标题；正文 H1 不变）
  - `description`: `DOC_META[name]` 描述（用于 meta description）
  - `icon`: 文档图标名
  - `doc_group`: 所属分组名
  - `doc_index`: 全局两位编号（`"01"`–`"16"`，按 `NAV_GROUPS` 顺序）
  - `doc_total`: `"16"`
- 首页 `src/index.md` 由 `build_homepage` 生成扩展标记：
  - 前置 `hide: [toc]`。
  - 解析 preamble 中的 H1、简介段落与 `**核心能力**` 列表；保留原文，把能力列表渲染为 `.yd-cap-grid` 卡片。
  - Hero 内的「部署指南」「快速开始」按钮由 `build_homepage` 插入，目标为站内 `deploy-nas/` 与 `#快速开始`，不经过 README 链接改写（或改写后仍为站内相对/锚点）。
  - `_render_doc_cards()` 输出带分组托盘、分组编号/图标、文档编号/标题/描述/箭头的 `.yd-doc-group` / `.doc-cards` / `.doc-card` 结构；卡片标题仍是 `**[标题](docs/name)`，由现有 `rewrite_markdown` 转成站内相对链接（`name/`），测试继续断言所有卡片 href 为站内目录 URL。
  - 首页托盘、能力卡等由同步脚本生成的图标位置使用 Material 图标短代码（如 `:material-rocket-launch:`）；`mkdocs.yml` 的 `markdown_extensions` 启用 `pymdownx.emoji`，使用 Material 自带的 `material.extensions.emoji.twemoji` 索引与 `material.extensions.emoji.to_svg` 生成器，把短代码渲染为内联 `<svg>`。不新增依赖，不复制图标文件，不产生外部请求；同步脚本本身不导入 Material 包。
  - 保留所有现有 README 链接错误行号映射与断链失败行为；新增标记行号为 `None`，不参与原始 README 行号映射。
- 新增生成页面的测试断言：每篇文档含对应 front matter；首页含 Hero、能力卡 6 张、5 个分组托盘、16 张带编号卡片；编号连续 01–16；`hide: [toc]` 仅首页；所有 front matter 值可被 MkDocs 正常解析（构建通过即证明）。

## 7. 模板与文件职责

| 文件 | 职责 |
|------|------|
| `mkdocs.yml` | 移除 `navigation.tabs`，保留 `navigation.sections/top/tracking`、搜索建议、代码复制、编辑、toc.follow；`extra_css` 增加 `assets/tokens.css`（在 `assets/custom.css` 前）；`markdown_extensions` 增加 `pymdownx.emoji`（Material 自带索引与生成器，渲染内联 SVG 图标）；引入 `extra` 中的分组图标映射（若模板需要）；保持 `theme.font: false` 与现有 nav 白名单。 |
| `theme/assets/tokens.css` | 新建。`@font-face` JetBrains Mono、亮/暗 `--yd-*` token、间距/圆角/动效变量。 |
| `theme/assets/custom.css` | 重写。Material 变量映射、顶栏、搜索、侧栏、文章、首页、卡片/托盘、代码/表格/提示块、目录、页脚、响应式、暗色、无障碍焦点与 reduced-motion。 |
| `theme/assets/fonts/` | 新建。JetBrains Mono 400/700 woff2 与 `OFL-JetBrainsMono.txt`（从 YunBot 仓库复制）。 |
| `theme/assets/custom.js` | 保留文件与引入，不含 Mermaid 重复渲染；只增加一小段增强：让顶栏折叠态的搜索触发 `<label for="__search">` 可键盘聚焦并用 Enter/Space 打开搜索弹层（其余 Material 交互不碰）。 |
| `theme/overrides/partials/logo.html` | 新建。内联 SVG 品牌标记。 |
| `theme/overrides/partials/source.html` | 新建。静态仓库按钮，移除 `data-md-component="source"`，避免 `api.github.com` 请求。 |
| `theme/overrides/partials/nav-item.html` | 新建。两层自定义导航渲染：分组头图标/编号、文档图标/编号、激活与 hover 结构、抽屉兼容。 |
| `theme/overrides/partials/content.html` | 新建。首页 `.yd-home` 包装，文档页 `yd-doc-header` 眉标（分组、编号、编辑按钮位置），保留 h1 兜底、source-file、feedback、comments 等原 partial 内容。 |
| `theme/overrides/partials/actions.html` | 调整：文档页编辑按钮继续隐藏首页，位置/样式配合页头；保持可访问性标签。 |
| `theme/overrides/partials/footer.html` | 可选：若 CSS 无法得到期望的上下页结构/版权行，则覆盖为纸面页脚；优先用 CSS 完成。 |
| `scripts/sync_docs.py` | 首页/文档 front matter 与新首页标记生成；链接改写、错误行号、白名单与同步逻辑不变。 |
| `tests/test_sync_docs.py`、`tests/test_site_build.py` | 更新/新增断言：front matter、Hero、能力卡、托盘、编号、无 `data-md-component="source"`、本地字体、CSS `url()` 与 search index 子路径约束、暗色 token/样式输出、无外部资源。保留全部既有行为测试。 |
| `README.md` | 更新「视觉与排版」与本地验证说明（如 CSS/字体来源、主题文件、如何检查暗色/移动端）；部署章节不变。 |

不修改 `server/index.cjs`、`ecosystem.config.cjs`、`nginx/`、`scripts/deploy.sh`、`.github/workflows/ci.yml`（除非新增了必须的依赖；本设计不新增 Python/Node 依赖）。

## 8. 可访问性与交互

- 所有交互元素可用键盘访问；`:focus-visible` 统一 `2px --yd-focus` 外环 + `2px` 偏移，不能只靠颜色区分激活/错误状态。
- 图标按钮（编辑、主题、搜索、菜单、复制）保留 `aria-label`/`title`；装饰性图标 `aria-hidden="true"`。
- 侧栏激活项带 `aria-current="page"`（Material 模板已有则保留）；导航分组使用语义化标题与列表。
- 颜色对比：正文/纸面、次级文字/纸面、强调色/纸面、暗色对应组合达到 WCAG AA；提示块标题与图标不能仅靠颜色区分。
- 尊重 `prefers-reduced-motion`；不添加自动播放或滚动劫持。
- 搜索弹层支持 Esc 关闭与键盘上下选择（沿用 Material 行为，不破坏）。

## 9. 性能与离线

- 无任何外部字体、脚本、样式、图片、图标或统计请求；仓库按钮不请求 GitHub API。
- 字体仅 2 个 woff2（约 41KB）+ license 文本；图标全部内联 SVG（Material 图标集随模板打包）。
- 不增加 JavaScript 运行时依赖；`mermaid.min.js` 仍本地加载。
- 所有站内资源继续位于 `/yunbot/docs/` 相对或带子路径前缀；新增 CSS 中 `url(...)` 仅使用相对路径（如 `fonts/...`）。
- 不修改服务器与压缩逻辑；构建产物结构不变。

## 10. 验证与验收

### 自动化测试

- `tests/test_sync_docs.py`：现有改写/链接/行号/核心能力等测试按新标记更新，并新增 front matter、Hero、6 张能力卡、5 个托盘、16 张编号卡片与编号顺序断言。
- `tests/test_site_build.py`：
  - 保留首页 16 个 `.doc-card`、站内目录 URL、无 shields、README 外链、无外部脚本/字体、中文锚点、Mermaid、编辑链接、搜索索引、strict 失败等断言。
  - 新增：首页含 `yd-hero`、`yd-cap-card` 6 个、`yd-doc-group` 5 个、编号 01–16；文档页含 `yd-doc-header` 与 front matter 对应编号；首页含隐藏目录 meta/布局类；`assets/custom.js` 仍不含 `.mermaid`/`mermaid.run`；`assets/fonts/jetbrains-mono-latin-400-normal.woff2` 与 700 存在；`assets/tokens.css` 被引用；HTML 不含 `data-md-component="source"`（或确认无 GitHub API 组件）；无 `api.github.com` 静态引用。
  - 新增子路径扫描：`search/search_index.json` 所有 `location` 不带根绝对路径（相对即可）；生成 CSS 中所有 `url(...)`（排除 `data:`）不以 `/` 开头（或只允许 `/yunbot/docs/`）；HTML `srcset` 等也检查。
- 全量回归：`YUNBOT_DIR=../yunbot .venv/bin/python -m unittest discover tests -v`、`node --test server/test/index.test.cjs`、`YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py`、`.venv/bin/mkdocs build --strict`。

### 人工/浏览器验收

使用本地 `YUNBOT_DIR=../yunbot .venv/bin/mkdocs serve`（或构建后用 `server/index.cjs` 以 `DOC_ROOT=site` 启动）在 Chromium 检查：

- 桌面（1440px）、平板（900px）、手机（390px）截图，覆盖首页与至少一篇长文档（`operations/`、`memory-and-persona/`）和一篇含表格/代码的文档（`configuration/`）。
- 亮色与暗色切换正确、无低对比/不可读元素、无页面级横向滚动；长表格与代码块在窄屏可横向滚动。
- 侧栏各分组图标、文档图标、编号对齐；激活态、hover、键盘焦点可见；搜索弹层与结果可用；仓库按钮可点击且浏览器网络面板无 `api.github.com` 请求；字体只从本地 `assets/fonts/` 加载。
- `memory-and-persona/` 的 3 张 Mermaid 图在断网/无外部请求下渲染为 SVG，控制台无 `pageerror`、无重复渲染错误。
- 移动端抽屉打开/关闭正常，触摸目标高度足够。

### 上线验收

- 通过本地与 CI 后提交并推送 `main`，在服务器执行 `cd /var/www/yunbot-docs && CHECK_PUBLIC=1 bash scripts/deploy.sh`（不改变部署方式；如仅内容变更无需 `RESTART_SERVER`）。
- 公网校验 `/yunbot/docs/` 200、`/yunbot/docs/healthz` 为 `yunbot-docs ok`、`/yunbot/docs` 301、深链 `operations/`/`memory-and-persona/` 200、未知路径 404、`https://xiaji.xin/` 与 xiaji-home 不受影响。
- 公网扫描无外部脚本/字体请求、无 `api.github.com` 请求；静态资源与新字体 200 且带正确缓存头；抽查页面 HTML 为新主题。

## 11. 实施边界与留给实现者的决定

实现者可以自行决定：

- 具体 Material 图标名（以 9.8.3 内置图标可用为准，需构建通过并主题一致）。
- CSS 内部辅助类命名与拆分细节（保持 token/组件变量语义清晰即可）。
- 页脚是否用 CSS 还是覆盖 `footer.html` 实现（以 DOM 简洁、不影响 Material JS 为准）。
- 首页能力列表的解析实现方式（在满足缺失必需内容时抛出 `SyncError`、保留原始行号/链接语义的前提下）。
- 响应式断点的具体 CSS 写法（遵循本文件规定的断点与布局结果）。

不可变约束：

- 不引入新依赖、不修改上游文档内容、不破坏子路径、离线与严格构建。
- 所有颜色、间距、圆角、字体行为遵循第 4 节 token 与四条规则。
- 现有部署、服务器、Nginx 与 CI 配置保持不动（除测试/文档更新涉及的文件外）。
