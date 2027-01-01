import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.sync_docs import (
    DOC_ICONS,
    DOC_META,
    EXAMPLE_FILES,
    GROUP_EN,
    GROUP_ICONS,
    NAV_GROUPS,
    REPO_URL,
    WHITELIST_DOCS,
    SyncError,
    _doc_updated,
    _read_minutes,
    build_homepage,
    github_slug,
    resolve_yunbot_dir,
    rewrite_markdown,
    sync,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

README = """# YunBot

![Python](https://img.shields.io/badge/python-3.11-blue)

**YunBot 是一款智能体**，围绕聊天、长期记忆与服务器运维构建。

**核心能力**

- **聊天与交互**：私聊直答
- **记忆与知识**：长期记忆
- **服务器运维**：查看主机状态
- **智能家居**：查询设备状态
- **群组与自动化**：定时提醒
- **安全与可运维**：命令白名单沙箱

## 文档

| 文档 | 内容 |
|---|---|
| [docs/operations.md](docs/operations.md) | 运维手册 |

## 架构总览

架构说明。

## 快速开始

参见 [快速开始](#快速开始) 与 [平台支持与移植边界](#平台支持与移植边界)。
阅读 [运维文档](docs/operations.md)。

## 一键部署

执行部署，详见 [配置说明](docs/configuration.md)。
"""


def make_repo(root: Path) -> Path:
    docs = root / "docs"
    docs.mkdir(parents=True)
    for name in WHITELIST_DOCS:
        (docs / name).write_text(f"# {name}\n\n占位正文。\n", encoding="utf-8")
    (docs / "configuration.md").write_text(
        "# 配置说明\n\n占位正文。\n", encoding="utf-8"
    )
    (docs / "features-interaction.md").write_text(
        "# 人格、语音与总览面\n\n参见 [TTS 计划](plan-tts.md)。\n",
        encoding="utf-8",
    )
    (docs / "plan-tts.md").write_text("# TTS 计划\n", encoding="utf-8")
    (docs / "examples").mkdir()
    (docs / "examples" / "mcp-servers.json").write_text("{}\n", encoding="utf-8")
    (docs / "examples" / "cron-jobs.example.json").write_text("[]\n", encoding="utf-8")
    (root / "review").mkdir()
    (root / "review" / "REVIEW-WORKFLOW.md").write_text("# 评审\n", encoding="utf-8")
    (root / "README.md").write_text(README, encoding="utf-8")
    return root


def make_assets(root: Path) -> Path:
    assets = root / "assets"
    assets.mkdir(parents=True)
    (assets / "custom.css").write_text(":root {}\n", encoding="utf-8")
    return assets


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Parse the simple quoted YAML front matter written by sync_docs."""
    assert text.startswith("---\n"), text[:40]
    end = text.index("\n---\n", 4)
    meta: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if line == "hide: [toc]":
            meta["hide"] = "[toc]"
            continue
        key, _, value = line.partition(": ")
        meta[key] = json.loads(value)
    return meta, text[end + len("\n---\n") :].lstrip("\n")


class SyncDocsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = make_repo(self.tmp / "repo")
        self.assets = make_assets(self.tmp / "theme-assets")

    def tearDown(self):
        self._tmp.cleanup()

    def test_rewrites_doc_links(self):
        text = "\n".join(
            [
                "[a](operations.md#运行)",
                "[b](../README.md)",
                "[c](../review/REVIEW-WORKFLOW.md#a)",
                "[d](plan-tts.md)",
                "[e](examples/mcp-servers.json)",
                "[f](https://example.com/x)",
                "[g](mailto:test@example.com)",
            ]
        )
        out = rewrite_markdown(
            text, source="example.md", kind="doc", repo_root=self.repo
        )
        self.assertIn("[a](operations.md#运行)", out)
        self.assertIn(f"[b]({REPO_URL}/blob/main/README.md)", out)
        self.assertIn(
            f"[c]({REPO_URL}/blob/main/review/REVIEW-WORKFLOW.md#a)", out
        )
        self.assertIn(f"[d]({REPO_URL}/blob/main/docs/plan-tts.md)", out)
        self.assertIn("[e](examples/mcp-servers.json)", out)
        self.assertIn("[f](https://example.com/x)", out)
        self.assertIn("[g](mailto:test@example.com)", out)

    def test_unresolved_relative_doc_link_fails_with_line(self):
        text = "\n".join(
            [
                "line1",
                "line2",
                "line3",
                "line4",
                "line5",
                "line6",
                "[x](missing.md)",
            ]
        )
        with self.assertRaisesRegex(SyncError, r"example\.md:7"):
            rewrite_markdown(
                text, source="example.md", kind="doc", repo_root=self.repo
            )

    def test_leaves_code_blocks_and_inline_code_untouched(self):
        text = "\n".join(
            [
                "```markdown",
                "[x](../README.md)",
                "```",
                "inside `[x](../README.md)` stays",
                "[real](../README.md)",
            ]
        )
        out = rewrite_markdown(
            text, source="example.md", kind="doc", repo_root=self.repo
        )
        self.assertIn("```markdown\n[x](../README.md)\n```", out)
        self.assertIn("inside `[x](../README.md)` stays", out)
        self.assertIn(f"[real]({REPO_URL}/blob/main/README.md)", out)

    def test_leaves_indented_html_and_fence_edge_cases_untouched(self):
        text = "\n".join(
            [
                "    [indent](../README.md)",
                "\t[tab](../README.md)",
                '<pre class="x">',
                "[pre](../README.md)",
                "</pre>",
                "<code>[html-inline](../README.md)</code>",
                "<code>",
                "[html-multiline](../README.md)",
                "</code>",
                "```markdown",
                "```python",
                "[nested](../README.md)",
                "```",
                "[after](../README.md)",
            ]
        )
        out = rewrite_markdown(
            text, source="example.md", kind="doc", repo_root=self.repo
        )
        self.assertIn("    [indent](../README.md)", out)
        self.assertIn("\t[tab](../README.md)", out)
        self.assertIn('<pre class="x">\n[pre](../README.md)\n</pre>', out)
        self.assertIn("<code>[html-inline](../README.md)</code>", out)
        self.assertIn("<code>\n[html-multiline](../README.md)\n</code>", out)
        self.assertIn(
            "```markdown\n```python\n[nested](../README.md)\n```", out
        )
        self.assertIn(f"[after]({REPO_URL}/blob/main/README.md)", out)

    def test_homepage_extracts_sections_cards_and_rewrites(self):
        homepage = build_homepage(README, self.repo)
        self.assertNotIn("img.shields.io", homepage)
        self.assertNotIn("| 文档 | 内容 |", homepage)
        self.assertNotIn("## 文档\n", homepage)
        self.assertEqual(homepage.count('<div class="doc-card"'), 16)
        self.assertIn("](operations.md)", homepage)
        self.assertIn("](configuration.md)", homepage)
        self.assertIn(
            f"({REPO_URL}/blob/main/README.md#平台支持与移植边界)", homepage
        )
        self.assertIn(
            f"[在 GitHub 查看完整 README]({REPO_URL}/blob/main/README.md)",
            homepage,
        )
        self.assertIn("## 核心能力", homepage)
        self.assertNotIn("**核心能力**", homepage)
        self.assertIn("## 架构总览", homepage)
        self.assertIn("## 快速开始", homepage)
        self.assertIn("## 一键部署", homepage)
        self.assertEqual(
            set(DOC_META), set(WHITELIST_DOCS)
        )
        for name in WHITELIST_DOCS:
            title, _ = DOC_META[name]
            self.assertIn(f"**[{title}]({name})**", homepage)
            self.assertNotIn(f"blob/main/{name}", homepage)
        grouped = [name for _, names in NAV_GROUPS for name in names]
        self.assertEqual(len(grouped), 16)
        self.assertEqual(len(set(grouped)), 16)
        self.assertEqual(set(grouped), set(WHITELIST_DOCS))

    def test_sync_writes_doc_front_matter_and_homepage_toc_meta(self):
        out = self.tmp / "src"
        sync(self.repo, out, self.assets)
        index = (out / "index.md").read_text(encoding="utf-8")
        self.assertTrue(index.startswith("---\nhide: [toc]\n---\n\n"))
        self.assertNotIn("hide:", build_homepage(README, self.repo))

        ordered = [name for _, names in NAV_GROUPS for name in names]
        self.assertEqual(len(ordered), 16)
        for position, name in enumerate(ordered, start=1):
            meta, body = parse_front_matter(
                (out / name).read_text(encoding="utf-8")
            )
            title, description = DOC_META[name]
            group = next(g for g, names in NAV_GROUPS if name in names)
            self.assertEqual(meta["title"], title)
            self.assertEqual(meta["description"], description)
            self.assertEqual(meta["icon"], DOC_ICONS[name])
            self.assertEqual(meta["doc_group"], group)
            self.assertEqual(meta["doc_index"], f"{position:02d}")
            self.assertEqual(meta["doc_total"], "16")
            self.assertEqual(meta["doc_group_en"], GROUP_EN[group])
            self.assertRegex(meta["doc_updated"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertGreaterEqual(int(meta["read_minutes"]), 1)
            self.assertTrue(body.startswith("# "), name)

    def test_read_minutes_counts_non_whitespace_chars(self):
        self.assertEqual(_read_minutes("字" * 200), 1)
        self.assertEqual(_read_minutes("字" * 201), 2)
        self.assertEqual(_read_minutes("   \n\t"), 1)

    def test_doc_updated_falls_back_to_today_without_git(self):
        value = _doc_updated(self.repo, "operations.md")
        self.assertRegex(value, r"^\d{4}-\d{2}-\d{2}$")

    def test_group_en_covers_every_nav_group(self):
        self.assertEqual(
            set(GROUP_EN), {group for group, _ in NAV_GROUPS}
        )
        for value in GROUP_EN.values():
            self.assertRegex(value, r"^[A-Z]+$")

    def test_homepage_has_hero_capabilities_trays_and_buttons(self):
        homepage = build_homepage(README, self.repo)
        self.assertIn('<div class="yd-hero" markdown="1">', homepage)
        self.assertIn(
            '<p class="yd-eyebrow">YUNBOT / 工程手册 · DOCS</p>', homepage
        )
        self.assertIn("[部署指南](deploy-nas.md)", homepage)
        self.assertIn("[快速开始](#快速开始)", homepage)
        self.assertIn("yd-button--primary", homepage)
        self.assertIn("## 核心能力", homepage)
        self.assertNotIn("**核心能力**", homepage)

        self.assertEqual(homepage.count('class="yd-cap-card"'), 6)
        for index in range(1, 7):
            self.assertIn(
                f'<span class="yd-cap-index">{index:02d}</span>', homepage
            )
        for name in (
            "聊天与交互",
            "记忆与知识",
            "服务器运维",
            "智能家居",
            "群组与自动化",
            "安全与可运维",
        ):
            self.assertIn(f"**{name}**", homepage)

        self.assertEqual(homepage.count('class="yd-doc-group"'), 5)
        self.assertEqual(homepage.count('class="yd-group-index"'), 5)
        for index in range(1, 6):
            self.assertIn(
                f'<span class="yd-group-index">{index:02d}</span>', homepage
            )
        for icon in GROUP_ICONS.values():
            self.assertIn(f":{icon.replace('/', '-')}:", homepage)
        self.assertEqual(homepage.count('class="doc-card"'), 16)
        for index in range(1, 17):
            self.assertIn(
                f'<span class="yd-card-index">{index:02d}</span>', homepage
            )
        for name in WHITELIST_DOCS:
            self.assertIn(f"]({name})", homepage)
        self.assertIn("yd-readme-cta", homepage)
        self.assertIn(
            f"[在 GitHub 查看完整 README]({REPO_URL}/blob/main/README.md)",
            homepage,
        )

    def test_homepage_requires_capability_list(self):
        without_heading = README.replace("**核心能力**", "**能力**")
        with self.assertRaises(SyncError):
            build_homepage(without_heading, self.repo)

        lines = README.splitlines()
        start = lines.index("**核心能力**") + 1
        while start < len(lines) and not lines[start].strip():
            start += 1
        end = start
        while end < len(lines) and lines[end].startswith("- "):
            end += 1
        without_items = "\n".join(lines[:start] + lines[end:]) + "\n"
        with self.assertRaises(SyncError):
            build_homepage(without_items, self.repo)

        missing_desc = README.replace(
            "- **聊天与交互**：私聊直答", "- **聊天与交互**："
        )
        with self.assertRaises(SyncError):
            build_homepage(missing_desc, self.repo)

    def test_sync_strips_upstream_front_matter(self):
        upstream = (
            "---\n"
            "title: 上游标题\n"
            "tags:\n"
            "  - 架构\n"
            "---\n"
            "\n"
            "# 正文标题\n"
            "\n"
            "正文。\n"
        )
        doc = self.repo / "docs" / "memory-and-persona.md"
        doc.write_text(upstream, encoding="utf-8")
        out = self.tmp / "out"
        sync(self.repo, out, self.assets)
        meta, body = parse_front_matter(
            (out / "memory-and-persona.md").read_text(encoding="utf-8")
        )
        self.assertEqual(meta["title"], DOC_META["memory-and-persona.md"][0])
        self.assertTrue(body.startswith("# 正文标题"), body)
        self.assertNotIn("tags:", body)
        self.assertNotIn("上游标题", body)

        doc.write_text(
            upstream.replace("正文。", "[坏链](missing.md)"), encoding="utf-8"
        )
        with self.assertRaisesRegex(
            SyncError, r"docs/memory-and-persona\.md:9:"
        ):
            sync(self.repo, out, self.assets)

    def test_homepage_readme_link_errors_keep_original_lineno(self):
        intro_line = next(
            index
            for index, line in enumerate(README.splitlines(), start=1)
            if line.startswith("**YunBot 是一款智能体**")
        )
        bad_intro = README.replace(
            "**YunBot 是一款智能体**，围绕聊天、长期记忆与服务器运维构建。",
            "**YunBot 是一款智能体**，详见 [坏链](docs/missing.md)。",
        )
        with self.assertRaisesRegex(SyncError, rf"README\.md:{intro_line}:"):
            build_homepage(bad_intro, self.repo)

        section_line = next(
            index
            for index, line in enumerate(README.splitlines(), start=1)
            if line.startswith("架构说明")
        )
        bad_section = README.replace(
            "架构说明。", "架构说明，详见 [坏链](docs/missing.md)。"
        )
        with self.assertRaisesRegex(SyncError, rf"README\.md:{section_line}:"):
            build_homepage(bad_section, self.repo)

        cap_line = next(
            index
            for index, line in enumerate(README.splitlines(), start=1)
            if line.startswith("- **聊天与交互**")
        )
        bad_cap = README.replace(
            "- **聊天与交互**：私聊直答",
            "- **聊天与交互**：私聊直答，详见 [坏链](docs/missing.md)",
        )
        with self.assertRaisesRegex(SyncError, rf"README\.md:{cap_line}:"):
            build_homepage(bad_cap, self.repo)

    def test_missing_section_and_unresolved_link_fail_loudly(self):
        without_deploy = README.replace("## 一键部署", "## 其它")
        with self.assertRaises(SyncError):
            build_homepage(without_deploy, self.repo)

        bad_lineno = next(
            index
            for index, line in enumerate(README.splitlines(), start=1)
            if line.startswith("执行部署")
        )
        bad = README.replace(
            "执行部署，详见 [配置说明](docs/configuration.md)。",
            "执行部署，详见 [坏链](docs/nope.md)。",
        )
        with self.assertRaisesRegex(SyncError, rf"README\.md:{bad_lineno}:"):
            build_homepage(bad, self.repo)

    def test_github_slug(self):
        self.assertEqual(
            github_slug("运行期切换模型（多 provider）"),
            "运行期切换模型多-provider",
        )

    def test_sync_rebuilds_out_dir(self):
        out = self.tmp / "src"
        out.mkdir()
        (out / "stale.md").write_text("stale", encoding="utf-8")
        sync(self.repo, out, self.assets)
        self.assertFalse((out / "stale.md").exists())
        self.assertTrue((out / "index.md").is_file())
        self.assertFalse((out / "plan-tts.md").exists())
        self.assertFalse((out / "plan-web-refactor.md").exists())
        for name in WHITELIST_DOCS:
            self.assertTrue((out / name).is_file(), name)
        for rel in EXAMPLE_FILES:
            self.assertTrue((out / rel).is_file(), rel)
        self.assertTrue((out / "assets" / "custom.css").is_file())
        interaction = (out / "features-interaction.md").read_text(encoding="utf-8")
        self.assertIn(
            f"({REPO_URL}/blob/main/docs/plan-tts.md)", interaction
        )
        index = (out / "index.md").read_text(encoding="utf-8")
        self.assertNotIn("img.shields.io", index)

    def test_resolve_yunbot_dir_priority(self):
        cli_dir = self.tmp / "cli"
        env_dir = self.tmp / "env"
        cli_dir.mkdir()
        env_dir.mkdir()
        with mock.patch.dict(os.environ, {"YUNBOT_DIR": str(env_dir)}):
            self.assertEqual(
                resolve_yunbot_dir(str(cli_dir), self.tmp), cli_dir.resolve()
            )
            self.assertEqual(resolve_yunbot_dir(None, self.tmp), env_dir.resolve())
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("YUNBOT_DIR", None)
            with self.assertRaises(SyncError):
                resolve_yunbot_dir(str(self.tmp / "missing"), self.tmp)


if __name__ == "__main__":
    unittest.main()
