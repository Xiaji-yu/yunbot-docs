# yunbot-docs

YunBot 独立文档站，线上地址：<https://xiaji.xin/yunbot/docs/>。

文档内容的唯一来源是 [`Xiaji-yu/YunBot`](https://github.com/Xiaji-yu/YunBot) 仓库的 `docs/` 与 `README.md`。本仓库只保存构建配置、数据同步/链接改写脚本、主题、零依赖静态服务器和部署资产，不提交任何文档副本；`src/` 每次同步时清空重建，已被 gitignore。

## 目录结构

```text
mkdocs.yml                 MkDocs Material 配置（中文、搜索、Mermaid、导航）
requirements.txt           锁定的 Python 依赖
scripts/sync_docs.py       从 yunbot 同步白名单文档、改写链接并生成首页
scripts/deploy.sh          服务器端发布脚本（拉取、构建、原子切换、健康检查）
server/index.cjs           零依赖 Node 静态服务器（跟随 current 符号链接）
server/test/index.test.cjs 服务器测试（node:test）
ecosystem.config.cjs       PM2 应用 yunbot-docs
nginx/yunbot-docs.conf     xiaji.xin 子路由片段
theme/                     Material 覆盖模板、tokens.css / custom.css / custom.js、本地字体与 mermaid.min.js
tests/                     同步与站点构建测试
```

站点排除 `plan-tts.md`、`plan-web-refactor.md`、`superpowers/**` 等过程文档；过程文档里的链接改写为 GitHub 地址。

## 本地开发

要求：Python 3.11+、Node 22+（本机开发用 Node 24 验证），本地有 `../yunbot` 仓库时可自动作为内容源，否则脚本会浅克隆到 `~/.cache/yunbot-docs/yunbot`。

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 生成 src/（默认优先使用 ../yunbot，也可显式指定）
YUNBOT_DIR=../yunbot .venv/bin/python scripts/sync_docs.py

# 本地预览
.venv/bin/mkdocs serve

# 测试
.venv/bin/python -m unittest discover tests -v
node --test server/test/index.test.cjs
YUNBOT_DIR=../yunbot .venv/bin/mkdocs build --strict
```

`mkdocs build --strict` 会在站内链接/锚点断裂时失败，CI 与线上发布都启用严格模式。

## 视觉与排版

站点采用参考夏祭博客的「博客纸面」视觉系统：暖纸色点阵底、纯墨文字、居中文章标题、白底黑框卡片、直角代码块与表格。视觉 token 集中在 `theme/assets/tokens.css`，布局与组件样式在 `theme/assets/custom.css`；模板覆盖位于 `theme/overrides/partials/`（`logo.html`、`source.html`、`nav-item.html`、`nav.html`、`content.html`、`actions.html`、`toc.html`）。`source.html` 是纯静态仓库链接，不会请求 `api.github.com`；页面不加载任何外部字体、脚本或样式。

- 字体：正文与标题使用自托管的屏显臻宋（`theme/assets/fonts/pingxian-song.woff2`，来源 `yunbot/web/src/assets/fonts/`）；代码、编号与数字使用自托管的 JetBrains Mono（`theme/assets/fonts/`，400/700 woff2，许可文件 `OFL-JetBrainsMono.txt`）。
- 检查明暗主题与响应式：执行 `YUNBOT_DIR=../yunbot .venv/bin/mkdocs serve -a 127.0.0.1:8000`，在浏览器分别查看 1440px（三栏）、900px（隐藏右侧目录）、390px（抽屉单列）以及浅色/暗色切换；首页、`deploy-nas/`、`operations/` 与 `memory-and-persona/`（Mermaid）应无横向滚动、无控制台报错；点阵背景、居中标题、直角代码块与表格、移动抽屉层级应正常。
- 自动测试会扫描生成 HTML/CSS/搜索索引，确保资源保持在 `/yunbot/docs/` 子路径内且不存在外部依赖。

## 首次上线

服务器上的目录为 `/var/www/yunbot-docs`，Node 服务只监听 `127.0.0.1:4180`，由 PM2 应用 `yunbot-docs` 托管，Nginx 暴露 `https://xiaji.xin/yunbot/docs/`。上线顺序如下：

1. 服务器一次性准备目录（需要你本人执行 sudo）：

   ```bash
   sudo mkdir -p /var/www/yunbot-docs
   sudo chown xiaji:xiaji /var/www/yunbot-docs
   ```

2. 以 `xiaji` 用户克隆并按第一次发布流程部署：

   ```bash
   git clone https://github.com/Xiaji-yu/yunbot-docs.git /var/www/yunbot-docs
   cd /var/www/yunbot-docs
   bash scripts/deploy.sh
   ```

   脚本会创建 `.venv`、安装依赖、浅克隆/更新 `~/.cache/yunbot-docs/yunbot`、同步并严格构建到 `releases/<UTC 时间戳>-<pid>/`、原子切换 `current` 符号链接、首次 `pm2 start ecosystem.config.cjs && pm2 save`，并验证 `http://127.0.0.1:4180/healthz` 正文为 `yunbot-docs ok` 且本地首页包含 `doc-cards`。

3. 把 `nginx/yunbot-docs.conf` 的内容贴到 `/etc/nginx/sites-available/main.conf` 中 `xiaji.xin` 的 443 server 块里，放在 `location / {` 之前（需 `sudo` 编辑），然后：

   ```bash
   sudo nginx -t && sudo systemctl reload nginx
   ```

   Nginx 片段：`/yunbot/docs` 301 到 `/yunbot/docs/`；`location ^~ /yunbot/docs/` 反向代理到 `http://127.0.0.1:4180/`（`proxy_pass` 末尾的 `/` 会剥掉前缀）。

4. 验证公网入口（会校验 `/yunbot/docs/healthz` 的正文，避免被 `xiaji-home` 的 SPA 200 回退误判）：

   ```bash
   cd /var/www/yunbot-docs
   CHECK_PUBLIC=1 bash scripts/deploy.sh
   ```

## 日常更新

修改 YunBot 的文档并推送到 `main` 后，在服务器执行：

```bash
cd /var/www/yunbot-docs
bash scripts/deploy.sh
```

- 纯文档更新：脚本拉取、同步、构建并原子切换 `current`，运行中的 Node 进程每个请求都会重新跟随 `current`，无需 reload。
- 若 `server/index.cjs` 或 `ecosystem.config.cjs` 有变化：脚本发布内容后会提示手动 `pm2 reload yunbot-docs` 并以状态 2 退出（不会假装服务端代码已生效）；也可以直接用：

  ```bash
  RESTART_SERVER=1 bash scripts/deploy.sh
  ```

  脚本会执行 `pm2 reload ecosystem.config.cjs --update-env && pm2 save`。
- 可选开关：`CHECK_PUBLIC=1` 额外校验公网健康检查；`PORT` 可覆盖本地健康检查端口（默认 4180）。

`deploy.sh` 拒绝 root 运行，要求工作区干净，不会自动 `git reset` 或 stash。

## 回滚

- 文档内容回滚：把 `current` 指回旧 release（`releases/` 保留最近 5 个），Node 立即生效：

  ```bash
  cd /var/www/yunbot-docs
  ln -sfn releases/<旧目录名> .current.tmp && mv -Tf .current.tmp current
  ```

- 服务端代码回滚：

  ```bash
  cd /var/www/yunbot-docs
  git revert <commit>
  pm2 reload yunbot-docs
  ```

- `deploy.sh` 的自动回滚只覆盖文档内容：同步或构建失败不会切换 `current`；健康检查失败会把 `current` 指回上一个 release（首次发布失败则移除 `current`）。

## 排查

```bash
pm2 status yunbot-docs
pm2 logs yunbot-docs --lines 100
curl -s http://127.0.0.1:4180/healthz          # 期望输出：yunbot-docs ok
curl -sI https://xiaji.xin/yunbot/docs/         # 期望 200，且响应不是 xiaji-home
```

- 完整日志：`/var/www/yunbot-docs/logs/out.log`、`logs/error.log`。
- Nginx 配置：`/etc/nginx/sites-available/main.conf`（修改后 `sudo nginx -t && sudo systemctl reload nginx`）。
- 页面里的 Mermaid 使用自托管的 `theme/assets/mermaid.min.js`（Mermaid 11.17.2，来源于 npm `mermaid@11.17.2`，文件头保留版本说明），不访问外部 CDN；升级时替换该文件并重跑测试。

## CI

`.github/workflows/ci.yml` 在 push / PR 时执行同步、Python 单元测试、Node 服务器测试与 `mkdocs build --strict`，不负责部署。线上由服务器上的 `deploy.sh` 主动拉取。
