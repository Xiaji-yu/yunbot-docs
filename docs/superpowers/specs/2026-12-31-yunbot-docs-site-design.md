# yunbot-docs 独立文档站设计

日期：2026-12-31
状态：待评审

## 1. 背景与意图

YunBot（`Xiaji-yu/YunBot`，公开仓库）的说明文档目前是平铺在 `docs/` 下的 16 篇 Markdown，约 6800 行，只能靠 GitHub 原生渲染和 439 行的 README 索引查找。缺导航、缺站内搜索、缺阅读顺序，部署者与使用者很难判断从哪读起。

目标：在 `https://xiaji.xin/yunbot/docs/` 提供一个独立文档站，面向部署者、使用者和贡献者，改进阅读与检索体验。**Markdown 内容仍以 `yunbot/docs/` 为唯一事实来源**，不搬进文档站仓库。

已确认的决策（来自前序会话与本次提问）：

- 站点工程独立成项目：`/home/xiaji/code/yunbot-docs`，GitHub `Xiaji-yu/yunbot-docs`，与 `yunbot` 平级；`yunbot` 主仓库不改代码、不改内容。
- 收录全部 16 篇说明文档，排除 5 篇过程文档：`plan-tts.md`、`plan-web-refactor.md`、`superpowers/plans/` 2 篇、`superpowers/specs/` 1 篇。
- 首页为 README 改编版。
- 部署时从 GitHub 拉取 `YunBot` 获取文档，不在本仓库提交 Markdown 副本。
- 视觉为墨绿纸色，贴合 YunBot Web 的配色风格。
- 独立 PM2 静态服务进程 + Nginx 子路由转发，与 `xiaji-home` 解耦。

## 2. 目标、非目标、反目标

**目标**

- `/yunbot/docs/` 能读到全部 16 篇文档，带侧边导航、目录、上一页/下一页、站内中文搜索。
- 首页让第一次来的部署者快速明白 YunBot 是什么、怎么装、文档在哪里。
- 外链、跨文档链接、Mermaid 图全部在站内可用；坏链让构建失败。
- 更新一条命令完成，失败不污染线上；与 `xiaji-home` 互不影响。

**非目标**

- 不重写、不精简、不合并现有文档内容；内容去重与 Learn/Guides/Reference 重组是后续独立工作。
- 不做版本化文档（只展示 `yunbot` main 的最新文档）。
- 不做评论、统计、账号、服务端搜索。
- 不把过程文档（计划/评审/实施记录）搬上站点。
- 不改 `yunbot` 主仓库的文档、README 与 CI。

**反目标**

- 把 Markdown 复制进 `yunbot-docs` 形成两份事实来源。
- 把文档站塞进 `xiaji-home` 或 `yunbot` 的进程/构建流程。
- 站点运行时依赖外网 CDN（Mermaid、字体、脚本都不走外网）。
- 用 SPA 回退掩盖 404。

## 3. 约束与现状

- 目标域名与子路径固定为 `https://xiaji.xin/yunbot/docs/`，挂在现有 Nginx `xiaji.xin` 主站配置（`main.conf`）下。
- `xiaji.xin` 主站配置由 root 拥有，本机到服务器是普通用户 `xiaji`，`sudo` 需要交互认证；Nginx 改动与 `/var/www` 下建目录需要用户执行一次性 sudo 命令。
- 线上服务器（ssh 别名 `xiaji.xin`）现状：`xiaji-home` 在 `/var/www/xiaji-home`（属主 `xiaji`），PM2 进程 `xiaji-home` 监听 `127.0.0.1:6001`；Nginx 把 `/` 反代到 6001。服务器有 Node v22.24.0、Python 3.14.4（pip 25、venv 可用），可直连 GitHub 与 PyPI。端口 4180 空闲。
- 文档内容现状：
  - `memory-and-persona.md` 有 3 张 Mermaid 图。
  - `features-interaction.md` 链接了不在站点内的 `plan-tts.md`、`plan-web-refactor.md`。
  - 约 20 处链接指向 `docs/` 之外：`../README.md`、`../BACKLOG.md`、`../CHANGELOG.md`、`review/*`、`../tests/conftest.py`。
  - `features-mcp.md` 引用 `examples/mcp-servers.json`；`examples/cron-jobs.example.json` 当前无文档引用。
  - 部分文档有宽表格、长配置代码块、中文标题锚点链接（如 `features-interaction.md#运行期切换模型`）。

## 4. 方案与取舍

| 方向 | 选择 | 放弃的方案与理由 |
|---|---|---|
| 生成器 | MkDocs Material | VitePress / Docusaurus：会引入第二套前端依赖，且本仓库无 Node 构建需求；MkDocs 直接吃现有 `docs/`，Python 工具链与 YunBot 团队熟悉度一致。 |
| 部署形态 | 独立 PM2 静态服务 + Nginx 子路由 | 塞进 `xiaji-home`：耦合构建与进程；GitHub Pages：无法挂到已有域名的子路径，失去自托管一致性。 |
| 内容流 | 部署时同步 `yunbot` 仓库 | 把 Markdown 拷进本站：双份事实来源、易漂移；CI 构建产物提交：仓库变脏且发布依赖 CI 可达性。 |
| 首页 | README 改编 | 纯文档索引：缺项目介绍；README 全文：439 行过长且含过程文档索引。 |
| 主题 | Material + 墨绿纸色自定义变量 | 默认主题：与 YunBot 产品风格割裂；重写整套主题：维护成本过高。 |

## 5. 详细设计

### 5.1 仓库结构

```
yunbot-docs/
├─ mkdocs.yml
├─ requirements.txt             # mkdocs-material、pymdown-extensions、jieba（中文分词）等，版本锁定
├─ scripts/
│  ├─ sync_docs.py              # 取内容 → 改写链接 → 生成首页 → 输出到 src/
│  └─ deploy.sh                 # 线上：更新 → 同步 → 构建 → 原子切换 → 健康检查
├─ theme/
│  ├─ overrides/                # Material 模板局部覆盖（首页/页脚/编辑链接等）
│  └─ assets/                   # custom.css、custom.js、vendored mermaid.min.js
├─ src/                         # sync_docs.py 生成，gitignore
├─ docs/superpowers/            # 设计文档与计划，不进站点
├─ server/index.cjs             # 零依赖 Node 静态服务器
├─ ecosystem.config.cjs         # PM2 进程定义
├─ nginx/yunbot-docs.conf       # Nginx 子路由配置片段（留档）
├─ tests/test_sync_docs.py      # 链接改写/首页提取的纯函数单测
├─ .github/workflows/ci.yml
├─ .gitignore
└─ README.md                    # 本地开发、部署、回滚、排查说明
```

`mkdocs.yml` 的 `docs_dir` 指向 `src`，`theme.custom_dir` 指向 `theme/overrides`；`sync_docs.py` 把 `theme/assets/` 一并拷到 `src/assets/`。

### 5.2 内容同步 `scripts/sync_docs.py`

输入来源优先级：`--yunbot-dir` 参数 → 环境变量 `YUNBOT_DIR` → 存在 `../yunbot` 时用它 → 否则浅克隆/更新 `~/.cache/yunbot-docs/yunbot`（`https://github.com/Xiaji-yu/YunBot.git`，`--depth 1 --filter=blob:none --sparse`，只取 `docs/` 与 `README.md`）。每次同步前清空重建 `src/`。

白名单：

- 16 篇文档：`configuration.md`、`deploy-nas.md`、`feishu.md`、`features-community.md`、`features-interaction.md`、`features-mcp.md`、`features-memory-and-kb.md`、`features-messaging.md`、`features-skills.md`、`memory-and-persona.md`、`memory-architecture-table.md`、`operations.md`、`PITFALLS.md`、`restore-drill.md`、`web-api-contract.md`、`GENERAL-GUIDELINES.md`。
- 附件：`examples/mcp-servers.json`、`examples/cron-jobs.example.json` 原样复制到 `src/examples/`。
- `README.md` 只用于生成首页，不进 `src/`。

**链接改写**（对白名单文档与生成的首页统一处理）：

- 外链（`http://`、`https://`、`mailto:`）与纯锚点（`#...`）保持原样。
- 指向 16 篇文档或 `examples/*` 的相对链接保持站内相对路径，锚点保留。
- 指向站点外仓库路径的链接（`../README.md`、`../BACKLOG.md`、`../CHANGELOG.md`、`review/*`、`../tests/conftest.py` 等）及被排除的 `plan-tts.md`、`plan-web-refactor.md` 改写为 `https://github.com/Xiaji-yu/YunBot/blob/main/<仓库相对路径>`（文件用 `blob`，目录用 `tree`），锚点保留。
- 首页来自 README 摘录：指向首页中**未收录**小节的页内锚点（如 `#平台支持与移植边界`），改写为 `https://github.com/Xiaji-yu/YunBot/blob/main/README.md#<原锚点>`，避免指向不存在的首页标题。
- 改写后仍无法解析的相对链接直接让同步失败并列出文件与行号，不静默放过。

**首页生成 `src/index.md`**：

- 从 `README.md` 抽取并拼接：标题与项目简介、`核心能力`、`架构总览`、`快速开始`、`一键部署`。
- 不搬运 README 的 `文档` 索引表（含过程文档），改为按导航分组生成 16 张文档卡片（标题 + 一句话说明，说明文案在 `sync_docs.py` 中维护），并留一个「在 GitHub 查看完整 README」链接。
- 去掉 shields.io 徽章图片，避免外网图片请求。
- README 内部的 `docs/*.md` 链接改为站内路径，其余仓库外链接走上面的改写规则；所需小节缺失时同步失败，提示 README 结构变化。

### 5.3 导航与页面能力

导航分组（`mkdocs.yml` 中静态维护）：

- 首页：`index.md`
- 部署与配置：`deploy-nas.md`、`configuration.md`、`feishu.md`
- 功能手册：`features-messaging.md`、`features-memory-and-kb.md`、`features-community.md`、`features-skills.md`、`features-mcp.md`、`features-interaction.md`
- 记忆与人格：`memory-and-persona.md`、`memory-architecture-table.md`
- 运维与排障：`operations.md`、`restore-drill.md`、`PITFALLS.md`
- 开发参考：`web-api-contract.md`、`GENERAL-GUIDELINES.md`

页面能力：

- Material 主题，界面语言 `zh`；开启顶部导航、代码复制、搜索高亮与建议、TOC 跟随、返回顶部。
- 站内搜索：Material 内置搜索 + 中文分词（`zh` + jieba 依赖），客户端索引，无外部服务。
- 中文标题锚点：沿用 MkDocs 默认 slug 规则，开启 MkDocs `validation.links`（含 anchors）并配合 `--strict`，任何断链/断锚点让构建失败。
- Mermaid：`pymdownx.superfences` 自定义 fence + 自托管 `mermaid.min.js`，浏览器本地渲染，不请求 unpkg/jsdelivr；验证 `memory-and-persona.md` 的 3 张图在断网环境仍能出图。
- 仓库链接：页眉图标指向 `https://github.com/Xiaji-yu/YunBot`；每页「编辑此页」指向 `https://github.com/Xiaji-yu/YunBot/edit/main/docs/<文件名>`，首页不显示。
- `site_url: https://xiaji.xin/yunbot/docs/`，`use_directory_urls: true`，生成相对子路径正确的静态资源与 404 页面。
- 宽表格在移动端可横向滚动，长代码块横向滚动不撑破布局。

### 5.4 视觉：墨绿纸色

取色自 YunBot Web 现有主题：墨绿 `#103e36`、纸色底 `#fbfaf5`、次级纸面 `#f4f2eb`、绿色强调 `#2f6a45`、浅绿边框 `#a5cdc2`；暗色模式用深墨底、浅纸字。通过 Material `palette` 自定义主色 + `theme/assets/custom.css` 覆盖 `--md-*` 变量实现：

- 亮色为主（纸色背景、墨绿标题栏/链接），暗色跟随系统并可手动切换。
- 首页 hero 与文档卡片网格样式写在 `custom.css`，卡片用生成 HTML 内联在 `index.md`。
- 不引入外部字体；中文用系统字体栈，代码用 Material 默认等宽字体栈。

### 5.5 静态服务器 `server/index.cjs`

零依赖，只用 Node 内置模块（`http`/`fs`/`path`/`zlib`/`crypto`），对齐 `xiaji-home` 的实现风格但去掉 SPA 回退：

- 环境变量：`PORT`（默认 `4180`）、`HOST`（默认 `127.0.0.1`）、`DOC_ROOT`（默认 `<仓库>/current`）。每次请求按 `current` 符号链接解析真实文件，切换发布无需 reload。
- 只允许 `GET`/`HEAD`，其余 405；`/healthz` 返回 200 和固定标识文本 `yunbot-docs ok`（不与其他站点的 SPA 回退混淆）。
- 目录路径 → `index.html`；未知路径返回 404（如存在 `404.html` 则返回其内容并带 404 状态），无 SPA 回退。
- 路径安全：解码后拒绝 `..`、NUL 和逃出根目录的真实路径；只响应仓库发布目录内的文件。
- 压缩：`Accept-Encoding` 优先 brotli，其次 gzip；压缩结果内存缓存；带 `Vary: Accept-Encoding`。
- 缓存：HTML `Cache-Control: no-cache`；带内容哈希的资源（`*.min.<hash>.*` 等）`public, max-age=31536000, immutable`；其余资源 `public, max-age=3600`；支持 ETag/If-None-Match 返回 304。
- 重定向不暴露内部地址（需要跳转时只用相对 `Location`）。
- 处理 `SIGTERM` 优雅退出；异常只打错误日志。

### 5.6 PM2 与 Nginx

`ecosystem.config.cjs`：应用名 `yunbot-docs`，fork 单实例，`script: 'server/index.cjs'`，`cwd: __dirname`，`HOST=127.0.0.1`、`PORT=4180`，`max_memory_restart: '200M'`，`max_restarts: 10`，`min_uptime: '20s'`，日志在 `logs/`，`watch: false`，`kill_timeout: 8000`。

`nginx/yunbot-docs.conf`（贴入 `xiaji.xin` 的 443 server 块，放在 `location /` 之前）：

```nginx
# YunBot 文档站：补齐尾斜杠
location = /yunbot/docs {
    return 301 /yunbot/docs/;
}

location ^~ /yunbot/docs/ {
    proxy_pass http://127.0.0.1:4180/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Accept-Encoding $http_accept_encoding;
    proxy_read_timeout 60s;
}
```

`proxy_pass` 末尾的 `/` 剥掉 `/yunbot/docs/` 前缀；站点 `site_url` 与 `use_directory_urls` 保证页面内链接都带 `/yunbot/docs/` 前缀，不会串到 `xiaji-home`。该改动由用户执行 `nginx -t && systemctl reload nginx`。

### 5.7 构建、发布与回滚

- 依赖：`requirements.txt` 锁定 `mkdocs-material`（含 `mkdocs`、`pymdown-extensions`）以及中文分词所需包，使用 Python venv 安装；安装后在服务器 Python 3.14 上实测通过并记录可用版本。
- 本地开发：`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`，`YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py`，`.venv/bin/mkdocs serve`。
- 线上目录：`/var/www/yunbot-docs`（与 `xiaji-home`、`fts-blog` 同处 `/var/www`，由 `xiaji` 拥有；需一次性 `sudo mkdir /var/www/yunbot-docs && sudo chown xiaji:xiaji /var/www/yunbot-docs`）。
- `scripts/deploy.sh` 在服务器上以 `xiaji` 运行（拒绝 root）：
  1. `git pull --ff-only` 更新文档站仓库；工作区不干净则提示并退出。记录更新前后提交，检测 `server/index.cjs`、`ecosystem.config.cjs` 是否变化。
  2. 首次或 `requirements.txt` 变化时创建/更新 `.venv`。
  3. 更新 `~/.cache/yunbot-docs/yunbot` 浅克隆到 `origin/main`。
  4. 运行 `sync_docs.py`（失败即停）。
  5. `mkdocs build --strict` 输出到 `releases/<UTC 时间戳>/` 新目录（失败即停，旧版本不动）。
  6. 原子切换：创建临时符号链接指向新 release，`mv -Tf` 替换 `current`；保留最近 5 个 release。纯内容发布到此即可，运行中的 Node 进程每次请求跟随 `current`，无需 reload。
  7. 服务端代码/ecosystem 有变化时：默认打印明确提示要求手动 `pm2 reload yunbot-docs`（或 `pm2 start ecosystem.config.cjs`）并退出非零，不假装已完成代码上线；设置 `RESTART_SERVER=1` 时脚本自动执行 `pm2 reload`/`start` 与 `pm2 save`。若 PM2 中尚无 `yunbot-docs`，首次直接 `pm2 start ecosystem.config.cjs && pm2 save`。
  8. 本地健康检查（必过）：`http://127.0.0.1:4180/healthz` 响应体必须是 `yunbot-docs ok`，且本地首页包含文档站标识；失败时把 `current` 指回上一个 release 并退出非零。
  9. 公网检查（可选）：`CHECK_PUBLIC=1` 时额外请求 `https://xiaji.xin/yunbot/docs/healthz`，响应体必须是 `yunbot-docs ok`，避免把 `xiaji-home` 的 200 SPA 回退误判为文档站健康。首次上线在 Nginx 未配置前不开启；配置好后再单独执行验证。
- 回滚边界：`deploy.sh` 的自动回滚只覆盖文档内容（`current` 符号链接切回旧 release）。服务端代码与 PM2 配置回滚走 `git revert <提交>` + `pm2 reload yunbot-docs`。
- 首次上线顺序写进 README：建 GitHub 仓库并推送 → 服务器建目录、克隆仓库、`deploy.sh`（本地可达后 `pm2 save`）→ 用户贴 Nginx 片段并 `nginx -t && systemctl reload nginx` → `CHECK_PUBLIC=1 bash scripts/deploy.sh` 验证公网；Nginx 路由先加或后加都不影响 `xiaji-home`，未配置前文档站只在 127.0.0.1:4180 可见。

### 5.8 CI

`.github/workflows/ci.yml`：push/PR 时在 ubuntu-latest 上装 Python 与 `requirements.txt`，浅克隆 `Xiaji-yu/YunBot` main，运行 `sync_docs.py`、`python -m unittest discover tests`、`mkdocs build --strict`。CI 不负责部署（线上由 `deploy.sh` 主动拉取）。

## 6. 验收标准

1. `https://xiaji.xin/yunbot/docs/` 返回 200，首页显示墨绿纸色主题、项目简介、核心能力、快速开始与 16 张文档卡片；亮/暗切换可用。
2. `/yunbot/docs` 301 到 `/yunbot/docs/`；任意文档深链直接访问返回 200；未知路径返回 404 且不显示首页内容。
3. 16 篇文档全部可读，导航分组正确，上一篇/下一篇可用；`features-interaction.md` 中指向计划文档的链接跳到 GitHub 对应文件；`../README.md`、`review/*` 等外链跳到 GitHub 正确路径。
4. 中文搜索能命中「长期记忆」「反向 WS」「NAS 部署」这类词；结果高亮可跳转到对应小节。
5. `memory-and-persona.md` 的 3 张 Mermaid 图在断网环境仍能渲染；页面无外网 CDN 请求。
6. `tests/test_sync_docs.py` 全绿；`mkdocs build --strict` 对断链/断锚点报错失败。
7. 服务器执行 `bash scripts/deploy.sh` 一次成功；脚本可重复执行；构建失败时 `current` 与线上页面不变；`curl http://127.0.0.1:4180/healthz` 返回 200 且正文为 `yunbot-docs ok`；`CHECK_PUBLIC=1` 时公网健康检查同样校验该正文。
8. 文档站进程为 PM2 的 `yunbot-docs`，只监听 `127.0.0.1:4180`；`https://xiaji.xin/` 与 `xiaji-home` 功能不受影响；服务器重启后 PM2 能拉起服务（`pm2 save` 验证）。
9. 文档更新流程可复现：在 `yunbot` 改一篇文档并推送后，线上重新执行 `deploy.sh` 即可看到更新，无需改 `yunbot-docs` 仓库。

## 7. 我做出的取舍（可纠正）

- GitHub 仓库定名 `Xiaji-yu/yunbot-docs`，公开（内容本来就来自公开仓库，CI 免费）。
- 线上目录用 `/var/www/yunbot-docs`（与 `xiaji-home` 一致），PM2 名 `yunbot-docs`，端口 `4180`。
- 首页去掉 shields.io 徽章，保留一个「在 GitHub 查看完整 README」链接；README 的 `运维速查`、`目录结构`、`阶段里程碑`、`开发` 等章节不上首页。
- `examples/` 两个 JSON 都同步为附件（`cron-jobs.example.json` 暂时无引用也一并带上）。
- 设计文档与实施计划放在本仓库 `docs/superpowers/`，不进站点。

## 8. 留给实施阶段

- 具体依赖版本锁定，以及在服务器 Python 3.14 上验证 `mkdocs-material` 与 jieba 的兼容性；不兼容时改用可用的 Python 版本（如 uv 管理的 3.12）并在 README 记录。
- 自托管 Mermaid 与 Material 主题的集成方式（custom fence + 本地脚本加载，确保 instant loading 下也能初始化）。
- `sync_docs.py` 中首页卡片的一句话说明文案、自定义 CSS 细节与模板覆盖细节。
- 首次上线的一次性服务器操作（建目录、贴 Nginx 片段）由用户执行，README 给出可直接复制的命令。
