import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.sync_docs import DOC_ICONS

REPO_ROOT = Path(__file__).resolve().parents[1]


def find_yunbot_dir() -> Path:
    env = os.environ.get("YUNBOT_DIR")
    candidate = Path(env) if env else REPO_ROOT.parent / "yunbot"
    if not candidate.is_dir():
        raise unittest.SkipTest(f"YunBot 目录不存在: {candidate}")
    return candidate


class SiteBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yunbot_dir = find_yunbot_dir()
        cls._tmp = tempfile.TemporaryDirectory(prefix="yunbot-docs-site-")
        cls.site = Path(cls._tmp.name) / "site"
        sync = subprocess.run(
            [
                sys.executable,
                "scripts/sync_docs.py",
                "--yunbot-dir",
                str(cls.yunbot_dir),
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
        )
        if sync.returncode != 0:
            raise AssertionError(
                f"sync_docs.py 失败\nSTDOUT:\n{sync.stdout}\nSTDERR:\n{sync.stderr}"
            )
        build = subprocess.run(
            [
                sys.executable,
                "-m",
                "mkdocs",
                "build",
                "--strict",
                "-d",
                str(cls.site),
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
        )
        if build.returncode != 0:
            raise AssertionError(
                f"mkdocs build --strict 失败\nSTDOUT:\n{build.stdout}\nSTDERR:\n{build.stderr}"
            )

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def read_html(self, relative: str) -> str:
        return (self.site / relative).read_text(encoding="utf-8")

    def test_home_cards_and_theme_assets(self):
        html = self.read_html("index.html")
        self.assertIn('class="doc-cards"', html)
        cards = re.findall(
            r'<div class="doc-card"[^>]*>.*?</div>', html, re.DOTALL
        )
        self.assertEqual(len(cards), 16)
        card_html = "\n".join(cards)
        self.assertIn('href="operations/"', card_html)
        self.assertIn('href="feishu/"', card_html)
        for card in cards:
            href = re.search(r'href="([^"]+)"', card)
            self.assertIsNotNone(href, card)
            self.assertFalse(
                href.group(1).startswith(("http://", "https://", "/")),
                f"首页卡片应指向站内页面: {href.group(1)!r}",
            )
            self.assertTrue(href.group(1).endswith("/"), href.group(1))
        self.assertIn('assets/custom.css', html)
        self.assertIn('assets/custom.js', html)
        self.assertNotIn("img.shields.io", html)
        self.assertIn(
            "https://github.com/Xiaji-yu/YunBot/blob/main/README.md", html
        )
        self.assertIn('data-md-color-scheme="default"', html)

    def test_theme_config_tokens_and_local_fonts(self):
        html = self.read_html("index.html")
        tokens_pos = html.find('href="assets/tokens.css"')
        custom_pos = html.find('href="assets/custom.css"')
        self.assertNotEqual(tokens_pos, -1)
        self.assertNotEqual(custom_pos, -1)
        self.assertLess(tokens_pos, custom_pos)
        self.assertNotIn("md-tabs", html)

        fonts = self.site / "assets" / "fonts"
        for name in (
            "jetbrains-mono-latin-400-normal.woff2",
            "jetbrains-mono-latin-700-normal.woff2",
        ):
            font = fonts / name
            self.assertTrue(font.is_file(), name)
            self.assertGreater(font.stat().st_size, 0, name)
        self.assertTrue((fonts / "OFL-JetBrainsMono.txt").is_file())

        tokens = (self.site / "assets" / "tokens.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("@font-face", tokens)
        self.assertIn("font-display: swap", tokens)
        self.assertIn("--yd-paper", tokens)
        self.assertIn("--yd-accent", tokens)
        self.assertIn('[data-md-color-scheme="slate"]', tokens)
        for step in range(1, 9):
            self.assertIn(f"--yd-space-{step}", tokens)

        js = (self.site / "assets" / "custom.js").read_text(encoding="utf-8")
        for forbidden in (".mermaid", "mermaid.run", "mermaid"):
            self.assertNotIn(forbidden, js)
        for token in (
            "aria-label",
            "role",
            "tabindex",
            "keydown",
            "Enter",
            "DOMContentLoaded",
        ):
            self.assertIn(token, js)

    def test_sidebar_groups_icons_and_active_state(self):
        html = self.read_html("index.html")
        groups = re.findall(
            r'<li\b[^>]*class="[^"]*yd-nav__group(?=[\s"])[^"]*"[^>]*>',
            html,
        )
        self.assertEqual(len(groups), 5)
        titles = re.findall(
            r'<div class="yd-nav__group-title">(.*?)</div>',
            html,
            re.DOTALL,
        )
        self.assertEqual(len(titles), 5)
        for number, title_html in zip(
            [f"{i:02d}" for i in range(1, 6)], titles
        ):
            self.assertIn("<svg", title_html)
            self.assertIn(f">{number}<", title_html)
        indices = re.findall(
            r'<span class="yd-nav__index"[^>]*>(\d\d)</span>', html
        )
        self.assertEqual(
            indices, [f"{i:02d}" for i in range(1, 17)]
        )

        deploy = self.read_html("deploy-nas/index.html")
        active_links = re.findall(
            r'<a\b[^>]*class="[^"]*md-nav__link--active[^"]*"[^>]*>.*?</a>',
            deploy,
            re.DOTALL,
        )
        self.assertTrue(
            any(
                "NAS 部署指南" in link and 'aria-current="page"' in link
                for link in active_links
            ),
            active_links,
        )
        for cls in ("md-nav", "md-nav__list", "md-nav__item", "md-nav__link"):
            self.assertIn(cls, deploy)

        home_active = re.findall(
            r'<a\b[^>]*class="[^"]*md-nav__link--active[^"]*"[^>]*>.*?</a>',
            html,
            re.DOTALL,
        )
        self.assertTrue(
            any(
                "首页" in link and 'aria-current="page"' in link
                for link in home_active
            ),
            home_active,
        )

    def test_static_repo_link_and_no_github_api_component(self):
        html = self.read_html("index.html")
        self.assertNotIn('data-md-component="source"', html)
        self.assertNotIn("api.github.com", html)
        source_template = (
            REPO_ROOT / "theme" / "overrides" / "partials" / "source.html"
        ).read_text(encoding="utf-8")
        self.assertNotIn("data-md-component", source_template)
        links = re.findall(
            r'<a\b[^>]*class="[^"]*md-source[^"]*"[^>]*>.*?</a>',
            html,
            re.DOTALL,
        )
        self.assertTrue(links)
        for link in links:
            self.assertIn('href="https://github.com/Xiaji-yu/YunBot"', link)
            self.assertIn("GitHub", link)
        self.assertIn("md-source__repository", links[0])

    def test_home_wrapper_doc_header_and_toc_meta(self):
        home = self.read_html("index.html")
        self.assertEqual(home.count('class="yd-home"'), 1)
        self.assertNotIn("yd-doc-header", home)
        toc_sidebar = re.search(
            r'<div class="md-sidebar md-sidebar--secondary"[^>]*>', home
        )
        if toc_sidebar:
            self.assertIn("hidden", toc_sidebar.group(0))

        deploy = self.read_html("deploy-nas/index.html")
        self.assertIn("yd-doc-header", deploy)
        self.assertIn("DOC 01 / 16", deploy)
        self.assertIn("部署与配置", deploy)
        feishu = self.read_html("feishu/index.html")
        self.assertIn("DOC 03 / 16", feishu)

        for index, name in enumerate(DOC_ICONS, 1):
            slug = name.removesuffix(".md")
            page = self.read_html(f"{slug}/index.html")
            self.assertIn(
                f"DOC {index:02d} / 16", page, f"{slug} 文档眉标编号"
            )

        hero = re.search(
            r'<div class="yd-hero"[^>]*>.*?</div>', home, re.DOTALL
        )
        self.assertIsNotNone(hero)
        self.assertIn('href="deploy-nas/"', hero.group(0))
        self.assertIn('href="#快速开始"', hero.group(0))
        cards = re.findall(
            r'<div class="doc-card"[^>]*>.*?</div>', home, re.DOTALL
        )
        self.assertEqual(len(cards), 16)
        for card in cards:
            href = re.search(r'href="([^"]+)"', card)
            self.assertIsNotNone(href, card)
            self.assertFalse(
                href.group(1).startswith(("http://", "https://", "/")),
                href.group(1),
            )
            self.assertTrue(href.group(1).endswith("/"), href.group(1))

    def test_assets_and_urls_stay_under_subpath(self):
        html = self.read_html("index.html")
        self.assertIn(
            'rel="canonical" href="https://xiaji.xin/yunbot/docs/"', html
        )
        sitemap = (self.site / "sitemap.xml").read_text(encoding="utf-8")
        locs = re.findall(r"<loc>(.*?)</loc>", sitemap)
        self.assertTrue(locs)
        for loc in locs:
            self.assertTrue(
                loc.startswith("https://xiaji.xin/yunbot/docs/"), loc
            )
        self.assertIn("https://xiaji.xin/yunbot/docs/operations/", locs)

        for page in self.site.rglob("*.html"):
            content = page.read_text(encoding="utf-8")
            for attr in ("href", "src"):
                for match in re.finditer(rf'{attr}="([^"]*)"', content):
                    value = match.group(1)
                    if value.startswith("/") and not value.startswith("//"):
                        self.assertTrue(
                            value.startswith("/yunbot/docs/"),
                            f"{page}: 根绝对路径逃出子路径 {attr}={value!r}",
                        )
            for match in re.finditer(r"<(script|link)\b[^>]*>", content):
                tag = match.group(0)
                self.assertNotIn("unpkg.com", tag, str(page))
                self.assertNotIn("cdn.jsdelivr.net", tag, str(page))

    def test_docs_nav_and_exclusions(self):
        names = [
            "deploy-nas",
            "configuration",
            "feishu",
            "features-messaging",
            "features-memory-and-kb",
            "features-community",
            "features-skills",
            "features-mcp",
            "features-interaction",
            "memory-and-persona",
            "memory-architecture-table",
            "operations",
            "restore-drill",
            "PITFALLS",
            "web-api-contract",
            "GENERAL-GUIDELINES",
        ]
        for name in names:
            self.assertTrue(
                (self.site / name / "index.html").is_file(), name
            )
        for excluded in ("plan-tts", "plan-web-refactor", "superpowers"):
            self.assertFalse((self.site / excluded).exists(), excluded)
        all_html = "\n".join(
            page.read_text(encoding="utf-8")
            for page in self.site.rglob("*.html")
        )
        for group in ("部署与配置", "功能手册", "记忆与人格", "运维与排障", "开发参考"):
            self.assertIn(group, all_html)
        operations = self.read_html("operations/index.html")
        self.assertIn('rel="prev"', operations)
        self.assertIn('rel="next"', operations)

    def test_chinese_heading_anchors_match_github_style(self):
        interaction = self.read_html("features-interaction/index.html")
        self.assertIn('id="运行期切换模型多-provider"', interaction)
        messaging = self.read_html("features-messaging/index.html")
        self.assertIn('id="nonebot-消息管理"', messaging)

    def test_mermaid_local_and_markup(self):
        persona = self.read_html("memory-and-persona/index.html")
        self.assertGreaterEqual(persona.count('class="mermaid"'), 3)
        for match in re.finditer(r"<script\b[^>]*>", persona):
            self.assertNotIn("unpkg.com", match.group(0))
        mermaid_js = self.site / "assets" / "mermaid.min.js"
        self.assertTrue(mermaid_js.is_file())
        self.assertGreater(mermaid_js.stat().st_size, 500 * 1024)
        self.assertTrue((self.site / "assets" / "custom.js").is_file())

    def test_mermaid_no_duplicate_render_fallback(self):
        custom_js = (self.site / "assets" / "custom.js").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("mermaid.run", custom_js)
        self.assertNotIn(".mermaid", custom_js)

    def test_edit_link_only_on_docs(self):
        operations = self.read_html("operations/index.html")
        self.assertIn(
            "https://github.com/Xiaji-yu/YunBot/edit/main/docs/operations.md",
            operations,
        )
        home = self.read_html("index.html")
        self.assertNotIn("edit/main/docs/index.md", home)

    def test_zh_search_index(self):
        data = json.loads(
            (self.site / "search" / "search_index.json").read_text(
                encoding="utf-8"
            )
        )
        lang = data["config"]["lang"]
        self.assertIn("zh", lang)
        docs = data["docs"]
        matching = [
            doc
            for doc in docs
            if doc.get("location", "").startswith("features-memory-and-kb/")
        ]
        self.assertTrue(matching)
        self.assertTrue(
            any(
                "长期记忆" in doc["text"].replace("\u200b", "")
                for doc in matching
            )
        )
        self.assertTrue(any("\u200b" in doc["text"] for doc in docs))

    def test_no_external_fonts_or_scripts(self):
        for page in self.site.rglob("*.html"):
            html = page.read_text(encoding="utf-8")
            for marker in ("fonts.googleapis.com", "fonts.gstatic.com"):
                self.assertNotIn(marker, html, str(page))
            for match in re.finditer(r'<script\b[^>]*\bsrc="([^"]*)"', html):
                self.assertFalse(
                    match.group(1).startswith(("http://", "https://", "//")),
                    f"{page}: 外部脚本 {match.group(1)!r}",
                )
            for match in re.finditer(r"<link\b[^>]*>", html):
                tag = match.group(0)
                if 'rel="canonical"' in tag:
                    continue
                href = re.search(r'href="([^"]*)"', tag)
                if href:
                    self.assertFalse(
                        href.group(1).startswith(("http://", "https://", "//")),
                        f"{page}: 外部资源 {tag!r}",
                    )

    def test_strict_build_fails_on_broken_link_and_anchor(self):
        with tempfile.TemporaryDirectory(prefix="yunbot-docs-strict-") as tmp:
            work = Path(tmp)
            shutil.copytree(REPO_ROOT / "src", work / "src")
            shutil.copytree(REPO_ROOT / "theme", work / "theme")
            shutil.copy2(REPO_ROOT / "mkdocs.yml", work / "mkdocs.yml")
            operations = work / "src" / "operations.md"
            original = operations.read_text(encoding="utf-8")

            operations.write_text(
                original + "\n\n[x](configuration.md#不存在的锚点)\n",
                encoding="utf-8",
            )
            anchor_build = subprocess.run(
                [sys.executable, "-m", "mkdocs", "build", "--strict"],
                cwd=work,
                text=True,
                capture_output=True,
            )
            output = anchor_build.stdout + anchor_build.stderr
            self.assertNotEqual(anchor_build.returncode, 0, output)
            self.assertIn("不存在的锚点", output)

            operations.write_text(
                original + "\n\n[x](missing.md)\n", encoding="utf-8"
            )
            link_build = subprocess.run(
                [sys.executable, "-m", "mkdocs", "build", "--strict"],
                cwd=work,
                text=True,
                capture_output=True,
            )
            output = link_build.stdout + link_build.stderr
            self.assertNotEqual(link_build.returncode, 0, output)
            self.assertIn("missing.md", output)


if __name__ == "__main__":
    unittest.main()
