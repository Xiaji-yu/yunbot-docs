#!/usr/bin/env bash
# YunBot 文档站发布脚本：以 xiaji 用户在服务器 /var/www/yunbot-docs 执行。
set -euo pipefail

log() { echo "[deploy] $*"; }
fail() { echo "[deploy] 错误：$*" >&2; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${APP_DIR:-$(cd "$SCRIPT_DIR/.." && pwd)}"
cd "$APP_DIR"

if [[ "$(id -u)" -eq 0 ]]; then
  fail "请使用 xiaji 用户运行，不要使用 root。"
fi
[[ -d .git ]] || fail "$APP_DIR 不是 git 仓库。"

if [[ -n "$(git status --porcelain)" ]]; then
  fail "工作区不干净，请先提交或清理改动（脚本不会自动 stash/reset）。"
fi

# 1. 更新本仓库
log "拉取文档站仓库…"
git fetch origin main
OLD_COMMIT="$(git rev-parse HEAD)"
git pull --ff-only origin main
NEW_COMMIT="$(git rev-parse HEAD)"
log "提交：${OLD_COMMIT:0:7} -> ${NEW_COMMIT:0:7}"

SERVER_CHANGED=0
if [[ -n "$(git diff --name-only "$OLD_COMMIT" "$NEW_COMMIT" -- server/index.cjs ecosystem.config.cjs)" ]]; then
  SERVER_CHANGED=1
fi
REQS_CHANGED=0
if [[ -n "$(git diff --name-only "$OLD_COMMIT" "$NEW_COMMIT" -- requirements.txt)" ]]; then
  REQS_CHANGED=1
fi

# 2. Python 虚拟环境
if [[ ! -x .venv/bin/python ]]; then
  log "创建 .venv…"
  rm -rf .venv
  if ! python3 -m venv .venv; then
    log "ensurepip 不可用，改用 --without-pip --system-site-packages 创建 .venv…"
    rm -rf .venv
    python3 -m venv --without-pip --system-site-packages .venv
  fi
fi
NEED_INSTALL=0
if [[ ! -x .venv/bin/python || "$REQS_CHANGED" -eq 1 || ! -f .venv/.requirements-installed ]]; then
  NEED_INSTALL=1
elif ! cmp -s requirements.txt .venv/.requirements-installed; then
  NEED_INSTALL=1
fi
if [[ "$NEED_INSTALL" -eq 1 ]]; then
  log "安装 Python 依赖…"
  .venv/bin/python -m pip install -q --timeout 60 --retries 5 -r requirements.txt
  cp requirements.txt .venv/.requirements-installed
fi

# 3. 同步 yunbot 文档
log "同步 yunbot 文档…"
rm -rf "$APP_DIR/src"
.venv/bin/python scripts/sync_docs.py

# 4. 构建到新 release
REL_NAME="$(date -u +%Y%m%dT%H%M%SZ)-$$"
REL_DIR="$APP_DIR/releases/$REL_NAME"
mkdir -p "$APP_DIR/releases"
log "构建 $REL_DIR …"
if ! .venv/bin/mkdocs build --strict --site-dir "$REL_DIR"; then
  rm -rf "$REL_DIR"
  fail "MkDocs 构建失败，旧版本保持不变。"
fi

# 5. 原子切换 current
OLD_TARGET="$(readlink current || true)"
TMP_LINK="$APP_DIR/.current.tmp.$$"
ln -sfn "releases/$REL_NAME" "$TMP_LINK"
mv -Tf "$TMP_LINK" "$APP_DIR/current"
log "current -> releases/$REL_NAME"

restore_current() {
  if [[ -n "$OLD_TARGET" ]]; then
    local tmp="$APP_DIR/.current.tmp.$$.restore"
    ln -sfn "$OLD_TARGET" "$tmp"
    mv -Tf "$tmp" "$APP_DIR/current"
    log "已回滚 current -> $OLD_TARGET"
  else
    rm -f "$APP_DIR/current"
    log "首次发布失败，已移除 current。"
  fi
}

cleanup_releases() {
  local current_target
  current_target="$(readlink current || true)"
  mapfile -t RELEASES < <(find "$APP_DIR/releases" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort)
  local count="${#RELEASES[@]}"
  if [[ "$count" -le 5 ]]; then
    return
  fi
  local -A protected=()
  [[ -n "$OLD_TARGET" ]] && protected["${OLD_TARGET##*/}"]=1
  [[ -n "$current_target" ]] && protected["${current_target##*/}"]=1
  local to_delete=$((count - 5))
  local deleted=0
  local i name
  for ((i = 0; i < count; i++)); do
    if [[ "$deleted" -ge "$to_delete" ]]; then
      break
    fi
    name="${RELEASES[$i]}"
    if [[ -n "${protected[$name]:-}" ]]; then
      continue
    fi
    rm -rf -- "${APP_DIR}/releases/${name}"
    deleted=$((deleted + 1))
  done
}

# 6. PM2 服务
PM2_BIN="$(command -v pm2 || true)"
if [[ -z "$PM2_BIN" && -x "$HOME/.npm-global/bin/pm2" ]]; then
  PM2_BIN="$HOME/.npm-global/bin/pm2"
fi
if [[ -z "$PM2_BIN" ]]; then
  restore_current
  fail "找不到 pm2，请确认 PATH 或 ~/.npm-global/bin/pm2。"
fi
PM2_DIR="$(dirname "$PM2_BIN")"
export PATH="$PM2_DIR:$PATH"

RELOADED="否"
DEFER_RELOAD=0
if ! "$PM2_BIN" describe yunbot-docs >/dev/null 2>&1; then
  log "首次启动 PM2 应用 yunbot-docs…"
  if ! "$PM2_BIN" start ecosystem.config.cjs || ! "$PM2_BIN" save; then
    restore_current
    fail "PM2 启动失败，请查看 pm2 logs yunbot-docs。"
  fi
  RELOADED="首次启动"
elif [[ "$SERVER_CHANGED" -eq 1 ]]; then
  if [[ "${RESTART_SERVER:-}" != "1" ]]; then
    DEFER_RELOAD=1
  else
    log "服务端代码有变化，reload yunbot-docs…"
    if ! "$PM2_BIN" reload ecosystem.config.cjs --update-env || ! "$PM2_BIN" save; then
      restore_current
      fail "PM2 reload 失败，内容已回滚。"
    fi
    RELOADED="是"
  fi
fi

# 7/8. 本地健康检查
LOCAL_PORT="${PORT:-4180}"
log "健康检查 http://127.0.0.1:$LOCAL_PORT …"
if ! HEALTH="$(curl -fsS --max-time 10 "http://127.0.0.1:$LOCAL_PORT/healthz")"; then
  restore_current
  fail "本地 /healthz 请求失败；查看 pm2 logs yunbot-docs --lines 100。"
fi
if [[ "$HEALTH" != "yunbot-docs ok" ]]; then
  restore_current
  fail "本地 /healthz 正文不符（得到：$HEALTH）。"
fi
if ! HOME_HTML="$(curl -fsS --max-time 10 "http://127.0.0.1:$LOCAL_PORT/")"; then
  restore_current
  fail "本地首页请求失败。"
fi
if ! grep -q 'doc-cards' <<<"$HOME_HTML"; then
  restore_current
  fail "本地首页缺少文档站标识（doc-cards）。"
fi

# 9. 公网健康检查（可选）
if [[ "${CHECK_PUBLIC:-}" == "1" ]]; then
  log "公网健康检查 https://xiaji.xin/yunbot/docs/healthz …"
  if ! PUBLIC_HEALTH="$(curl -fsS --max-time 10 "https://xiaji.xin/yunbot/docs/healthz")"; then
    restore_current
    fail "公网 /yunbot/docs/healthz 请求失败；确认 Nginx 片段已加载并 reload。"
  fi
  if [[ "$PUBLIC_HEALTH" != "yunbot-docs ok" ]]; then
    restore_current
    fail "公网 /yunbot/docs/healthz 正文不符（得到：$PUBLIC_HEALTH）；可能命中了 xiaji-home 的 SPA 回退。"
  fi
fi

# 10. 健康检查全部通过后再清理旧 release
cleanup_releases

# 11. 服务端代码变更但未授权自动 reload：内容已确认可用，提示后以 2 退出
if [[ "$DEFER_RELOAD" -eq 1 ]]; then
  log "服务端代码有变化，内容已发布；请手动执行：pm2 reload yunbot-docs"
  log "（或带 RESTART_SERVER=1 重跑本脚本）"
  exit 2
fi

log "发布成功：releases/$REL_NAME"
log "提交：${OLD_COMMIT:0:7} -> ${NEW_COMMIT:0:7}；服务 reload：$RELOADED"
log "可运行 CHECK_PUBLIC=1 bash scripts/deploy.sh 验证公网入口。"
