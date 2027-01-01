#!/usr/bin/env python3
"""Sync the YunBot documentation into the local MkDocs source tree."""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_URL = "https://github.com/Xiaji-yu/YunBot"

WHITELIST_DOCS: tuple[str, ...] = (
    "deploy-nas.md",
    "configuration.md",
    "feishu.md",
    "features-messaging.md",
    "features-memory-and-kb.md",
    "features-community.md",
    "features-skills.md",
    "features-mcp.md",
    "features-interaction.md",
    "memory-and-persona.md",
    "memory-architecture-table.md",
    "operations.md",
    "restore-drill.md",
    "PITFALLS.md",
    "web-api-contract.md",
    "GENERAL-GUIDELINES.md",
)

EXAMPLE_FILES: tuple[str, ...] = (
    "examples/mcp-servers.json",
    "examples/cron-jobs.example.json",
)

NAV_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "部署与配置",
        ("deploy-nas.md", "configuration.md", "feishu.md"),
    ),
    (
        "功能手册",
        (
            "features-messaging.md",
            "features-memory-and-kb.md",
            "features-community.md",
            "features-skills.md",
            "features-mcp.md",
            "features-interaction.md",
        ),
    ),
    (
        "记忆与人格",
        ("memory-and-persona.md", "memory-architecture-table.md"),
    ),
    (
        "运维与排障",
        ("operations.md", "restore-drill.md", "PITFALLS.md"),
    ),
    (
        "开发参考",
        ("web-api-contract.md", "GENERAL-GUIDELINES.md"),
    ),
)

DOC_META: dict[str, tuple[str, str]] = {
    "deploy-nas.md": (
        "NAS 部署指南",
        "Docker Compose 在绿联 NAS 上的实操部署、反向 WS 切换与验收",
    ),
    "configuration.md": (
        "配置说明",
        "LLM、OneBot、数据库与成本预算等配置项详解",
    ),
    "feishu.md": (
        "飞书接入",
        "飞书应用创建、权限、事件订阅、长连接排障与真机联调",
    ),
    "features-messaging.md": (
        "消息与媒体",
        "消息路由、唤醒词、防抖合并、图片识图与长回复分层投递",
    ),
    "features-memory-and-kb.md": (
        "记忆与知识库",
        "长期记忆、滚动摘要、对话时间线、RAG 与 MediaWiki 直查",
    ),
    "features-community.md": (
        "群组与社区功能",
        "发言榜与词云、原文归档、定时提醒、内容推送与主动联系",
    ),
    "features-skills.md": (
        "工具、沙箱与权限",
        "内置与自定义技能、LLM 沙箱、SSH 只读诊断与权限控制",
    ),
    "features-mcp.md": (
        "MCP 客户端",
        "HTTP/SSE/stdio 接入、动态工具、资源提示与 Web 配置",
    ),
    "features-interaction.md": (
        "人格与交互",
        "人格系统与成长层、点歌与 TTS、Web 总览与本机概览",
    ),
    "memory-and-persona.md": (
        "记忆与人格详解",
        "七路数据来源、system prompt 组装顺序与优先级",
    ),
    "memory-architecture-table.md": (
        "记忆架构速查表",
        "数据到存储与注入位置、表结构索引、每轮时序与衰减",
    ),
    "operations.md": (
        "运维与质量",
        "日志归档、三层耗时排查、备份恢复与性能内存基线",
    ),
    "restore-drill.md": (
        "恢复演练 SOP",
        "非空备份预检、隔离库灌入、判据、证据模板与失败清场",
    ),
    "PITFALLS.md": (
        "踩坑记录",
        "按线上现象查找配置、模型、记忆、定时任务与容器部署问题",
    ),
    "web-api-contract.md": (
        "Web API 契约",
        "React beta 控制台 API 的鉴权、请求响应与页面映射",
    ),
    "GENERAL-GUIDELINES.md": (
        "通用工程规范",
        "从 YunBot 开发纪律提炼的可迁移工程原则",
    ),
}

GROUP_ICONS: dict[str, str] = {
    "部署与配置": "material/server",
    "功能手册": "material/book-open-variant",
    "记忆与人格": "material/memory",
    "运维与排障": "material/lifebuoy",
    "开发参考": "material/code-braces",
}

DOC_ICONS: dict[str, str] = {
    "deploy-nas.md": "material/server-network",
    "configuration.md": "material/tune-variant",
    "feishu.md": "material/send",
    "features-messaging.md": "material/message-text",
    "features-memory-and-kb.md": "material/memory",
    "features-community.md": "material/account-group",
    "features-skills.md": "material/tools",
    "features-mcp.md": "material/puzzle",
    "features-interaction.md": "material/robot-happy",
    "memory-and-persona.md": "material/account-heart",
    "memory-architecture-table.md": "material/table-large",
    "operations.md": "material/lifebuoy",
    "restore-drill.md": "material/backup-restore",
    "PITFALLS.md": "material/shield-key",
    "web-api-contract.md": "material/api",
    "GENERAL-GUIDELINES.md": "material/book-open-variant",
}

_DOC_ORDER: tuple[str, ...] = tuple(
    name for _, names in NAV_GROUPS for name in names
)
_DOC_GROUP: dict[str, str] = {
    name: group for group, names in NAV_GROUPS for name in names
}
_DOC_INDEX: dict[str, int] = {
    name: index for index, name in enumerate(_DOC_ORDER, start=1)
}

_DOC_GROUP_EN: dict[str, str] = {
    "部署与配置": "DEPLOY",
    "功能手册": "FEATURES",
    "记忆与人格": "MEMORY",
    "运维与排障": "OPS",
    "开发参考": "DEV",
}
GROUP_EN: dict[str, str] = dict(_DOC_GROUP_EN)

_REQUIRED_SECTIONS = ("架构总览", "快速开始", "一键部署")
_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(\s+\"[^\"]*\")?\)")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_H1_RE = re.compile(r"^#\s+(.+?)\s*#*\s*$")
_CAPABILITY_RE = re.compile(r"^- \*\*(.+?)\*\*\s*[：:]\s*(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_HTML_CODE_TAG_RE = re.compile(r"</?(pre|code)\b[^>]*>", re.IGNORECASE)
_SECTION_RE = re.compile(r"^## (.+?)\s*$")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")


def _is_fence_close(body: str, fence_char: str, fence_len: int) -> bool:
    match = _FENCE_CLOSE_RE.match(body)
    return bool(
        match
        and match.group(1)[0] == fence_char
        and len(match.group(1)) >= fence_len
    )


class SyncError(Exception):
    """Raised when documentation cannot be synchronized safely."""


def github_slug(heading: str) -> str:
    """Return a GitHub-style anchor slug for a Markdown heading."""
    out: list[str] = []
    pending_space = False
    for ch in heading.strip().lower():
        if ch.isspace():
            pending_space = True
            continue
        if ch.isalnum() or ch in "-_":
            if pending_space and out:
                out.append("-")
            pending_space = False
            out.append(ch)
        else:
            pending_space = False
    return "".join(out)


def _rewrite_target(
    target: str,
    *,
    source: str,
    lineno: int,
    kind: str,
    included_anchors: frozenset[str],
    repo_root: Path | None,
) -> str:
    if target.startswith("#"):
        if kind == "readme":
            anchor = target[1:]
            if anchor in included_anchors:
                return target
            return f"{REPO_URL}/blob/main/README.md#{anchor}"
        return target

    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("//"):
        return target

    path, sep, anchor = target.partition("#")
    suffix = f"#{anchor}" if sep else ""
    if not path:
        return target

    def fail() -> SyncError:
        return SyncError(f"{source}:{lineno}: 无法解析链接 {target}")

    if kind == "doc":
        if path.startswith("/"):
            raise fail()
        if path.startswith("../"):
            rest = path[3:]
            norm_rest = posixpath.normpath(rest)
            if (
                not rest
                or rest.startswith("../")
                or norm_rest in ("", ".", "..")
                or norm_rest.startswith("../")
            ):
                raise fail()
            repo_path = norm_rest
            ref_kind = "tree" if path.endswith("/") else "blob"
            return f"{REPO_URL}/{ref_kind}/main/{repo_path}{suffix}"

        norm_docs = posixpath.normpath(posixpath.join("docs", path))
        if not norm_docs.startswith("docs/"):
            raise fail()
        rel = norm_docs[len("docs/") :]
        if rel in WHITELIST_DOCS or rel in EXAMPLE_FILES:
            return target
        if repo_root is not None and not (repo_root / norm_docs).exists():
            raise fail()
        ref_kind = "tree" if path.endswith("/") else "blob"
        return f"{REPO_URL}/{ref_kind}/main/{norm_docs}{suffix}"

    if kind == "readme":
        if path.startswith("/"):
            raise fail()
        norm = posixpath.normpath(path)
        if norm in ("..", ".") or norm.startswith("../"):
            raise fail()
        if norm.startswith("docs/"):
            rel = norm[len("docs/") :]
            if rel in WHITELIST_DOCS:
                return f"{rel}{suffix}"
            if repo_root is not None and not (repo_root / norm).exists():
                raise fail()
            ref_kind = "tree" if path.endswith("/") else "blob"
            return f"{REPO_URL}/{ref_kind}/main/{norm}{suffix}"
        ref_kind = "tree" if path.endswith("/") else "blob"
        return f"{REPO_URL}/{ref_kind}/main/{norm}{suffix}"

    raise ValueError(f"unknown rewrite kind: {kind}")


def _rewrite_plain_segment(
    segment: str,
    *,
    source: str,
    lineno: int,
    kind: str,
    included_anchors: frozenset[str],
    repo_root: Path | None,
) -> str:
    def replace(match: re.Match[str]) -> str:
        label = match.group(1)
        target = match.group(2)
        title = match.group(3) or ""
        new_target = _rewrite_target(
            target,
            source=source,
            lineno=lineno,
            kind=kind,
            included_anchors=included_anchors,
            repo_root=repo_root,
        )
        return f"[{label}]({new_target}{title})"

    return _LINK_RE.sub(replace, segment)


def _rewrite_line(
    line: str,
    *,
    source: str,
    lineno: int,
    kind: str,
    included_anchors: frozenset[str],
    repo_root: Path | None,
) -> str:
    out: list[str] = []
    i = 0
    length = len(line)
    while i < length:
        if line[i] == "`":
            j = i
            while j < length and line[j] == "`":
                j += 1
            ticks = line[i:j]
            close = re.search(
                r"(?<!`)" + re.escape(ticks) + r"(?!`)", line[j:]
            )
            if close:
                end = j + close.end()
                out.append(line[i:end])
                i = end
                continue
            out.append(ticks)
            i = j
            continue
        next_tick = line.find("`", i)
        if next_tick == -1:
            next_tick = length
        out.append(
            _rewrite_plain_segment(
                line[i:next_tick],
                source=source,
                lineno=lineno,
                kind=kind,
                included_anchors=included_anchors,
                repo_root=repo_root,
            )
        )
        i = next_tick
    return "".join(out)


def _rewrite_line_html_aware(
    line: str,
    *,
    html_stack: list[str],
    source: str,
    lineno: int,
    kind: str,
    included_anchors: frozenset[str],
    repo_root: Path | None,
) -> str:
    out: list[str] = []
    pos = 0
    for match in _HTML_CODE_TAG_RE.finditer(line):
        segment = line[pos : match.start()]
        if html_stack:
            out.append(segment)
        else:
            out.append(
                _rewrite_line(
                    segment,
                    source=source,
                    lineno=lineno,
                    kind=kind,
                    included_anchors=included_anchors,
                    repo_root=repo_root,
                )
            )
        tag_text = match.group(0)
        out.append(tag_text)
        tag = match.group(1).lower()
        if tag_text.startswith("</"):
            if html_stack and html_stack[-1] == tag:
                html_stack.pop()
            elif tag in html_stack:
                while html_stack:
                    if html_stack.pop() == tag:
                        break
        elif not tag_text.rstrip().endswith("/>"):
            html_stack.append(tag)
        pos = match.end()
    tail = line[pos:]
    if html_stack:
        out.append(tail)
    else:
        out.append(
            _rewrite_line(
                tail,
                source=source,
                lineno=lineno,
                kind=kind,
                included_anchors=included_anchors,
                repo_root=repo_root,
            )
        )
    return "".join(out)


def rewrite_markdown(
    text: str,
    *,
    source: str,
    kind: str,
    included_anchors: frozenset[str] = frozenset(),
    repo_root: Path | None = None,
    line_numbers: list[int | None] | None = None,
) -> str:
    """Rewrite relative links in Markdown outside code blocks and code spans."""
    if kind not in ("doc", "readme"):
        raise ValueError(f"unknown rewrite kind: {kind}")

    out: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    html_stack: list[str] = []
    lines = text.splitlines(keepends=True)
    for lineno, line in enumerate(lines, start=1):
        if line.endswith("\r\n"):
            body, ending = line[:-2], "\r\n"
        elif line.endswith("\n"):
            body, ending = line[:-1], "\n"
        else:
            body, ending = line, ""

        fence_match = _FENCE_RE.match(body)
        if fence_char is not None:
            if _is_fence_close(body, fence_char, fence_len):
                fence_char = None
            out.append(line)
            continue
        if fence_match:
            fence_char = fence_match.group(1)[0]
            fence_len = len(fence_match.group(1))
            out.append(line)
            continue
        if not html_stack and (
            body.startswith("    ") or body.startswith("\t")
        ):
            out.append(line)
            continue

        source_lineno = lineno
        if line_numbers is not None and lineno - 1 < len(line_numbers):
            mapped = line_numbers[lineno - 1]
            if mapped is not None:
                source_lineno = mapped
        rewritten = _rewrite_line_html_aware(
            body,
            html_stack=html_stack,
            source=source,
            lineno=source_lineno,
            kind=kind,
            included_anchors=included_anchors,
            repo_root=repo_root,
        )
        out.append(rewritten + ending)
    return "".join(out)


def _split_readme_sections(
    text: str,
) -> tuple[list[tuple[int, str]], dict[str, list[tuple[int, str]]]]:
    preamble: list[tuple[int, str]] = []
    sections: dict[str, list[tuple[int, str]]] = {}
    current_name: str | None = None
    current_lines: list[tuple[int, str]] = preamble
    fence_char: str | None = None
    fence_len = 0

    for lineno, line in enumerate(text.splitlines(), start=1):
        fence_match = _FENCE_RE.match(line)
        if fence_char is not None:
            current_lines.append((lineno, line))
            if _is_fence_close(line, fence_char, fence_len):
                fence_char = None
            continue
        if fence_match:
            fence_char = fence_match.group(1)[0]
            fence_len = len(fence_match.group(1))
            current_lines.append((lineno, line))
            continue

        heading = _SECTION_RE.match(line)
        if heading:
            if current_name is None:
                preamble[:] = current_lines
            else:
                sections[current_name] = current_lines
            current_name = heading.group(1).strip()
            current_lines = [(lineno, line)]
        else:
            current_lines.append((lineno, line))
    if current_name is None:
        preamble[:] = current_lines
    else:
        sections[current_name] = current_lines
    return preamble, sections


def _extract_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    fence_char: str | None = None
    fence_len = 0
    for line in text.splitlines():
        fence_match = _FENCE_RE.match(line)
        if fence_char is not None:
            if _is_fence_close(line, fence_char, fence_len):
                fence_char = None
            continue
        if fence_match:
            fence_char = fence_match.group(1)[0]
            fence_len = len(fence_match.group(1))
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            anchors.add(github_slug(heading.group(1)))
    return anchors


def _front_matter(fields: dict[str, str]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def _doc_updated(yunbot_dir: Path, name: str) -> str:
    """Return the source doc's last commit date, falling back to today."""
    try:
        proc = subprocess.run(
            [
                "git",
                "log",
                "-1",
                "--format=%cd",
                "--date=short",
                "--",
                f"docs/{name}",
            ],
            cwd=str(yunbot_dir),
            text=True,
            capture_output=True,
        )
    except OSError:
        return datetime.date.today().isoformat()
    value = proc.stdout.strip()
    if proc.returncode == 0 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    return datetime.date.today().isoformat()


def _read_minutes(text: str) -> int:
    """Estimate reading time from the non-whitespace character count."""
    chars = len(re.sub(r"\s+", "", text))
    return max(1, math.ceil(chars / 200))


def _doc_front_matter(name: str, updated: str, read_minutes: int) -> str:
    title, description = DOC_META[name]
    return _front_matter(
        {
            "title": title,
            "description": description,
            "icon": DOC_ICONS[name],
            "doc_group": _DOC_GROUP[name],
            "doc_index": f"{_DOC_INDEX[name]:02d}",
            "doc_total": str(len(WHITELIST_DOCS)),
            "doc_group_en": _DOC_GROUP_EN[_DOC_GROUP[name]],
            "doc_updated": updated,
            "read_minutes": str(read_minutes),
        }
    )


def _icon_shortcode(icon: str) -> str:
    return f":{icon.replace('/', '-')}:"


def _render_doc_cards() -> str:
    lines = ["## 文档导航", ""]
    for group_index, (group, names) in enumerate(NAV_GROUPS, start=1):
        icon = _icon_shortcode(GROUP_ICONS[group])
        lines.extend(
            [
                '<div class="yd-doc-group" markdown="1">',
                "",
                f"### {icon} {group} "
                f'<span class="yd-group-index">{group_index:02d}</span>',
                "",
                '<div class="doc-cards" markdown="1">',
            ]
        )
        for name in names:
            title, desc = DOC_META[name]
            lines.extend(
                [
                    "",
                    '<div class="doc-card" markdown="1">',
                    "",
                    f'<span class="yd-card-index">{_DOC_INDEX[name]:02d}</span>',
                    "",
                    f"**[{title}](docs/{name})**",
                    "",
                    desc,
                    "",
                    "</div>",
                ]
            )
        lines.extend(["", "</div>", "", "</div>", ""])
    return "\n".join(lines).rstrip()


def _trim_blank_edges(
    lines: list[tuple[int, str]],
) -> list[tuple[int, str]]:
    start = 0
    end = len(lines)
    while start < end and not lines[start][1].strip():
        start += 1
    while end > start and not lines[end - 1][1].strip():
        end -= 1
    return lines[start:end]


def _parse_homepage_preamble(
    preamble: list[tuple[int, str]],
) -> tuple[list[tuple[int, str]], list[tuple[str, str, int]]]:
    lines = [
        (lineno, line)
        for lineno, line in preamble
        if "img.shields.io" not in line
    ]
    h1_pos: int | None = None
    cap_pos: int | None = None
    for pos, (_, line) in enumerate(lines):
        if h1_pos is None and _H1_RE.match(line):
            h1_pos = pos
            continue
        if line.strip() == "**核心能力**":
            cap_pos = pos
            break
    if h1_pos is None:
        raise SyncError("README.md: 缺少必需标题 #")
    if cap_pos is None:
        raise SyncError("README.md: 缺少必需内容 **核心能力**")

    hero_lines = _trim_blank_edges(lines[h1_pos:cap_pos])
    capabilities: list[tuple[str, str, int]] = []
    for lineno, line in lines[cap_pos + 1 :]:
        stripped = line.strip()
        if not stripped:
            continue
        match = _CAPABILITY_RE.match(stripped)
        if not match:
            raise SyncError(f"README.md:{lineno}: 无法解析核心能力条目")
        name = match.group(1).strip()
        description = match.group(2).strip()
        if not name or not description:
            raise SyncError(f"README.md:{lineno}: 核心能力缺少说明")
        capabilities.append((name, description, lineno))
    if not capabilities:
        raise SyncError("README.md: 缺少必需内容 **核心能力**")
    return hero_lines, capabilities


def _render_capabilities(
    capabilities: list[tuple[str, str, int]],
) -> list[tuple[int | None, str]]:
    lines: list[tuple[int | None, str]] = [
        (None, "## 核心能力"),
        (None, ""),
        (None, '<div class="yd-cap-grid" markdown="1">'),
        (None, ""),
    ]
    for index, (name, description, lineno) in enumerate(capabilities, start=1):
        lines.extend(
            [
                (None, '<div class="yd-cap-card" markdown="1">'),
                (None, ""),
                (None, f'<span class="yd-cap-index">{index:02d}</span>'),
                (None, ""),
                (None, f"**{name}**"),
                (None, ""),
                (lineno, description),
                (None, ""),
                (None, "</div>"),
                (None, ""),
            ]
        )
    lines.append((None, "</div>"))
    return lines


def build_homepage(readme_text: str, repo_root: Path) -> str:
    """Build the MkDocs homepage from the YunBot README."""
    preamble, sections = _split_readme_sections(readme_text)
    for name in _REQUIRED_SECTIONS:
        if name not in sections:
            raise SyncError(f"README.md: 缺少必需小节 ## {name}")
    hero_lines, capabilities = _parse_homepage_preamble(preamble)

    hero_part: list[tuple[int | None, str]] = [
        (None, '<div class="yd-hero" markdown="1">'),
        (None, ""),
        (None, '<p class="yd-eyebrow">YUNBOT / 工程手册 · DOCS</p>'),
        (None, ""),
        *hero_lines,
        (None, ""),
        (
            None,
            "[部署指南](docs/deploy-nas.md){ .yd-button .yd-button--primary } "
            "[快速开始](#快速开始){ .yd-button }",
        ),
        (None, ""),
        (None, "</div>"),
    ]
    parts: list[list[tuple[int | None, str]]] = [
        hero_part,
        _render_capabilities(capabilities),
        [(None, line) for line in _render_doc_cards().splitlines()],
    ]
    for name in _REQUIRED_SECTIONS:
        parts.append(list(_trim_blank_edges(sections[name])))
    parts.append(
        [
            (None, '<div class="yd-readme-cta" markdown="1">'),
            (None, ""),
            (
                None,
                f"[在 GitHub 查看完整 README]({REPO_URL}/blob/main/README.md)",
            ),
            (None, ""),
            (None, "</div>"),
        ]
    )
    home_lines: list[tuple[int | None, str]] = []
    for part in parts:
        if not part:
            continue
        if home_lines:
            home_lines.append((None, ""))
        home_lines.extend(part)
    homepage = "\n".join(line for _, line in home_lines) + "\n"
    anchors = frozenset(_extract_anchors(homepage))
    return rewrite_markdown(
        homepage,
        source="README.md",
        kind="readme",
        included_anchors=anchors,
        repo_root=repo_root,
        line_numbers=[lineno for lineno, _ in home_lines],
    )


def _run_git(args: list[str], cwd: Path | None = None) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd is not None else None,
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        output = (proc.stderr or proc.stdout or "").strip().splitlines()
        summary = "\n".join(output[-5:]) if output else f"exit {proc.returncode}"
        raise SyncError(f"git {' '.join(args)} 失败: {summary}")


def ensure_cached_yunbot(cache_dir: Path, repo_url: str = REPO_URL) -> Path:
    """Ensure a shallow sparse checkout of the YunBot docs and README exists."""
    cache_dir = Path(cache_dir)
    if (cache_dir / ".git").is_dir():
        _run_git(["fetch", "--depth", "1", "origin", "main"], cache_dir)
        _run_git(["reset", "--hard", "FETCH_HEAD"], cache_dir)
    else:
        cache_dir.parent.mkdir(parents=True, exist_ok=True)
        _run_git(
            [
                "clone",
                "--depth",
                "1",
                "--filter=blob:none",
                "--sparse",
                repo_url,
                str(cache_dir),
            ]
        )
    _run_git(
        ["sparse-checkout", "set", "--no-cone", "/docs/", "/README.md"],
        cache_dir,
    )
    if not (cache_dir / "docs").is_dir() or not (
        cache_dir / "README.md"
    ).is_file():
        raise SyncError(f"缓存缺少 docs/ 或 README.md: {cache_dir}")
    return cache_dir


def resolve_yunbot_dir(
    cli_value: str | None, repo_root: Path | None = None
) -> Path:
    """Resolve the YunBot checkout directory by priority."""
    root = (
        Path(repo_root)
        if repo_root is not None
        else Path(__file__).resolve().parents[1]
    )
    if cli_value:
        candidate = Path(cli_value).expanduser()
        if not candidate.is_dir():
            raise SyncError(f"yunbot 目录不存在: {candidate}")
        return candidate.resolve()

    env_value = os.environ.get("YUNBOT_DIR")
    if env_value:
        candidate = Path(env_value).expanduser()
        if not candidate.is_dir():
            raise SyncError(f"YUNBOT_DIR 指向的目录不存在: {candidate}")
        return candidate.resolve()

    sibling = (root / ".." / "yunbot").resolve()
    if sibling.is_dir():
        return sibling

    cache_dir = Path.home() / ".cache" / "yunbot-docs" / "yunbot"
    return ensure_cached_yunbot(cache_dir).resolve()


def _strip_upstream_front_matter(text: str) -> str:
    """Blank a leading YAML front matter block, preserving line numbers."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text
    for index in range(1, len(lines)):
        if lines[index].strip() in {"---", "..."}:
            return "\n" * (index + 1) + "".join(lines[index + 1 :])
    return text


def sync(yunbot_dir: Path, out_dir: Path, assets_dir: Path) -> None:
    """Rebuild the MkDocs source directory from a YunBot checkout."""
    yunbot_dir = Path(yunbot_dir)
    out_dir = Path(out_dir)
    assets_dir = Path(assets_dir)
    if not assets_dir.is_dir():
        raise SyncError(f"资源目录不存在: {assets_dir}")
    readme_path = yunbot_dir / "README.md"
    if not readme_path.is_file():
        raise SyncError(f"缺少 README: {readme_path}")
    docs_dir = yunbot_dir / "docs"
    if not docs_dir.is_dir():
        raise SyncError(f"缺少 docs 目录: {docs_dir}")

    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(assets_dir, out_dir / "assets")

    for name in WHITELIST_DOCS:
        source_path = docs_dir / name
        if not source_path.is_file():
            raise SyncError(f"缺少文档: docs/{name}")
        content = _strip_upstream_front_matter(
            source_path.read_text(encoding="utf-8")
        )
        rewritten = rewrite_markdown(
            content,
            source=f"docs/{name}",
            kind="doc",
            repo_root=yunbot_dir,
        )
        (out_dir / name).write_text(
            _doc_front_matter(
                name,
                updated=_doc_updated(yunbot_dir, name),
                read_minutes=_read_minutes(rewritten),
            )
            + rewritten,
            encoding="utf-8",
        )

    for rel in EXAMPLE_FILES:
        source_path = docs_dir / rel
        if not source_path.is_file():
            raise SyncError(f"缺少示例文件: docs/{rel}")
        destination = out_dir / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination)

    readme_text = readme_path.read_text(encoding="utf-8")
    homepage = build_homepage(readme_text, yunbot_dir)
    (out_dir / "index.md").write_text(
        "---\nhide: [toc]\n---\n\n" + homepage, encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="同步 YunBot 文档到 MkDocs src")
    parser.add_argument("--yunbot-dir", help="YunBot 仓库目录")
    parser.add_argument("--out-dir", help="输出目录（默认仓库 src/）")
    parser.add_argument("--assets-dir", help="额外资源目录（默认 theme/assets/）")
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parents[1]
    try:
        yunbot_dir = resolve_yunbot_dir(args.yunbot_dir, root)
        out_dir = Path(args.out_dir) if args.out_dir else root / "src"
        assets_dir = (
            Path(args.assets_dir) if args.assets_dir else root / "theme" / "assets"
        )
        sync(yunbot_dir, out_dir, assets_dir)
    except SyncError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    print(f"已同步 {len(WHITELIST_DOCS)} 篇文档到 {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
