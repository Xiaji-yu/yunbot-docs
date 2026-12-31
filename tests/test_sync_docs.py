import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.sync_docs import (
    DOC_META,
    EXAMPLE_FILES,
    NAV_GROUPS,
    REPO_URL,
    WHITELIST_DOCS,
    SyncError,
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
        self.assertIn("**核心能力**", homepage)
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
