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

    def test_doc_toc_script_numbers_links_and_tracks_progress(self):
        js = (self.site / "assets" / "custom.js").read_text(encoding="utf-8")
        for token in (
            ".yd-doc .md-nav--secondary",
            "yd-toc-number",
            "yd-toc-label",
            "yd-toc-progress",
            "yd-toc-active",
            "yd-toc-flash",
            "is-visible",
            "translateY",
            "requestAnimationFrame",
        ):
            self.assertIn(token, js)
        for forbidden in ("http://", "https://", "mermaid"):
            self.assertNotIn(forbidden, js)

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
            r'<span class="yd-nav__index"[^>]*>(\d\d-\d)</span>', html
        )
        self.assertEqual(
            indices,
            [
                "01-1",
                "01-2",
                "01-3",
                "02-1",
                "02-2",
                "02-3",
                "02-4",
                "02-5",
                "02-6",
                "03-1",
                "03-2",
                "04-1",
                "04-2",
                "04-3",
                "05-1",
                "05-2",
            ],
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

    def test_doc_head_spec_and_left_toc_layout(self):
        from scripts.sync_docs import DOC_META

        home = self.read_html("index.html")
        self.assertEqual(home.count('class="yd-home"'), 1)
        self.assertNotIn("yd-doc-head", home)
        self.assertNotIn("md-sidebar--secondary", home)

        deploy = self.read_html("deploy-nas/index.html")
        self.assertIn('class="md-content yd-doc"', deploy)
        self.assertLess(deploy.index("yd-doc-head"), deploy.index("yd-doc-body"))
        self.assertLess(
            deploy.index("md-sidebar--secondary"),
            deploy.index("md-content__inner"),
        )
        self.assertEqual(deploy.count("<h1"), 1)
        title = re.search(
            r'<div class="yd-title-block">(.*?)</div>', deploy, re.DOTALL
        )
        self.assertIsNotNone(title)
        self.assertIn(DOC_META["deploy-nas.md"][0], title.group(1))
        spec = "\n".join(
            re.findall(r'<p class="yd-spec-block">(.*?)</p>', deploy, re.DOTALL)
        )
        self.assertEqual(deploy.count('class="yd-spec-block"'), 2)
        self.assertIn("DOC 01 / 16", spec)
        self.assertIn("部署与配置", spec)
        self.assertIn("DEPLOY", spec)
        self.assertIn("阅读时间", spec)
        self.assertIn("更新", spec)
        self.assertRegex(spec, r"\d{4}-\d{2}-\d{2}")
        self.assertNotIn("yd-doc-header", deploy)

        for index, name in enumerate(DOC_ICONS, 1):
            slug = name.removesuffix(".md")
            page = self.read_html(f"{slug}/index.html")
            self.assertIn(f"DOC {index:02d} / 16", page, f"{slug} 规格行编号")
            self.assertEqual(page.count("<h1"), 1, f"{slug} 只能有一个 h1")
            self.assertIn("md-sidebar--secondary", page, f"{slug} 应有左目录侧栏")
            self.assertTrue(
                'data-md-component="toc"' in page or "yd-toc-empty" in page,
                f"{slug} 目录应为列表或空态",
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
            for attr in ("href", "src", "srcset"):
                for match in re.finditer(rf'{attr}="([^"]*)"', content):
                    value = match.group(1)
                    for candidate in value.split(",") if attr == "srcset" else [value]:
                        candidate = candidate.strip().split(" ")[0]
                        if candidate.startswith("/") and not candidate.startswith("//"):
                            self.assertTrue(
                                candidate.startswith("/yunbot/docs/"),
                                f"{page}: 根绝对路径逃出子路径 {attr}={candidate!r}",
                            )
                        if attr == "srcset" and candidate:
                            self.assertFalse(
                                candidate.startswith(("http://", "https://", "//")),
                                f"{page}: srcset 外链 {candidate!r}",
                            )
            for match in re.finditer(r"<(script|link)\b[^>]*>", content):
                tag = match.group(0)
                self.assertNotIn("unpkg.com", tag, str(page))
                self.assertNotIn("cdn.jsdelivr.net", tag, str(page))

    def test_design_tokens_complete(self):
        tokens = (REPO_ROOT / "theme" / "assets" / "tokens.css").read_text(
            encoding="utf-8"
        )
        light = re.search(r":root\s*\{(.*?)\}", tokens, re.DOTALL)
        dark = re.search(
            r'\[data-md-color-scheme="slate"\]\s*\{(.*?)\}',
            tokens,
            re.DOTALL,
        )
        self.assertIsNotNone(light)
        self.assertIsNotNone(dark)
        light_block = light.group(1)
        dark_block = dark.group(1)
        for name, value in {
            "--yd-paper": "#f5f4f1",
            "--yd-paper-raised": "#ffffff",
            "--yd-paper-sunken": "#efeeea",
            "--yd-ink": "#111111",
            "--yd-ink-soft": "#3a3a3a",
            "--yd-muted": "#6f6c66",
            "--yd-accent": "#111111",
            "--yd-line-soft": "#cbc9c3",
        }.items():
            self.assertIn(f"{name}: {value}", light_block)
        for name, value in {
            "--yd-paper": "#121211",
            "--yd-paper-raised": "#1a1a19",
            "--yd-ink": "#f2f0ea",
            "--yd-accent": "#f2f0ea",
            "--yd-line-soft": "#3a3934",
        }.items():
            self.assertIn(f"{name}: {value}", dark_block)
        for step, value in enumerate((4, 8, 12, 16, 24, 32, 48, 64), 1):
            self.assertIn(f"--yd-space-{step}: {value}px", light_block)
        self.assertIn("--yd-radius-md: 4px", light_block)
        self.assertIn("--yd-radius-lg: 12px", light_block)
        self.assertIn("--yd-motion-fast: 160ms", light_block)
        self.assertIn("--yd-motion-normal: 240ms", light_block)

    def test_blog_paper_typography_tokens_and_font(self):
        tokens = (REPO_ROOT / "theme" / "assets" / "tokens.css").read_text(
            encoding="utf-8"
        )
        self.assertIn('font-family: "屏显臻宋";', tokens)
        self.assertIn('url("fonts/pingxian-song.woff2")', tokens)
        self.assertIn('"屏显臻宋", "Inter"', tokens)
        font = REPO_ROOT / "theme" / "assets" / "fonts" / "pingxian-song.woff2"
        self.assertTrue(font.is_file())
        self.assertGreater(font.stat().st_size, 500 * 1024)
        self.assertTrue(
            (self.site / "assets" / "fonts" / "pingxian-song.woff2").is_file()
        )
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        for marker in (
            "11. 博客纸面排版",
            "body::before",
            "radial-gradient(rgba(17, 17, 17, 0.09) 0.8px, transparent 0.9px)",
            "background-size: 24px 24px",
            "box-shadow: 4px 4px 0 var(--yd-ink)",
            "letter-spacing: 0.03em",
            "text-align: center",
        ):
            self.assertIn(marker, css)

    def test_custom_css_layout_and_components_contract(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        for selector in (
            '[data-md-color-scheme="default"]',
            '[data-md-color-scheme="slate"]',
            ".md-header",
            ".md-search__form",
            ".md-sidebar--primary",
            ".yd-nav__group",
            ".yd-nav__link",
            ".md-typeset",
            ".yd-hero",
            ".yd-cap-grid",
            ".yd-cap-card",
            ".yd-doc-group",
            ".doc-cards",
            ".doc-card",
            ".yd-readme-cta",
            ".yd-doc-head",
            ".yd-doc-body",
            ".yd-spec-block",
            ".yd-post-nav",
            ".yd-footer-block",
            ".yd-toc-number",
            ".yd-toc-progress",
            ".md-typeset table",
            ".md-typeset pre",
            ".md-typeset blockquote",
            ".admonition",
            ".md-nav--secondary",
            ".md-footer",
            ":focus-visible",
            "overflow-x: auto",
            "prefers-reduced-motion: reduce",
        ):
            self.assertIn(selector, css)
        self.assertNotIn(".yd-doc-header", css)
        self.assertIn("@media (max-width: 1099px)", css)
        self.assertIn("@media (max-width: 767px)", css)
        self.assertIn("linear-gradient", css)
        self.assertTrue(
            "radial-gradient" in css or "linear-gradient" in css
        )
        for forbidden in ("http://", "https://", "url(/", "url('/", 'url("/'):
            self.assertNotIn(forbidden, css)

    def test_article_layout_css_matches_blog_metrics(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("12. 文章页照搬博客版式", css)
        self.assertRegex(
            css, r"\.md-content\.yd-doc\s*\{[^}]*display:\s*block"
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.yd-doc-body\s*\{[^}]*"
            r"grid-template-columns:\s*10rem minmax\(0, 45rem\)",
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.md-sidebar--secondary\s*\{[^}]*"
            r"position:\s*sticky[^}]*align-self:\s*start",
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.md-typeset\s*\{[^}]*font-size:\s*0\.78rem"
            r"[^}]*line-height:\s*2[^}]*letter-spacing:\s*0\.04em",
        )
        self.assertRegex(
            css, r"\.yd-doc \.yd-doc-head h1\s*\{[^}]*font-size:\s*1\.92rem"
        )
        self.assertRegex(
            css, r"\.yd-doc \.yd-spec-block\s*\{[^}]*font-size:\s*0\.68rem"
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.md-nav--secondary \.md-nav__link\s*\{[^}]*"
            r"font-size:\s*0\.64rem",
        )
        self.assertRegex(css, r"\.yd-toc-number\s*\{[^}]*font-size:\s*0\.5rem")
        self.assertRegex(
            css,
            r"\.yd-toc-progress\s*\{[^}]*width:\s*2px[^}]*height:\s*0\.88rem",
        )
        self.assertRegex(
            css,
            r"\.yd-post-nav__card:hover\s*\{[^}]*"
            r"box-shadow:\s*4px 4px 0 var\(--yd-ink\)",
        )
        self.assertRegex(
            css, r"\.yd-footer-block\s*\{[^}]*text-align:\s*center"
        )
        self.assertRegex(
            css,
            r"@media \(max-width: 1099px\)\s*\{[^@]*\.yd-doc \.yd-doc-body",
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.md-sidebar--secondary\s*\{[^}]*"
            r"top:\s*calc\(var\(--yd-header-height\) \+ var\(--yd-space-5\)\)"
            r"\s*!important",
        )
        self.assertRegex(css, r"body\s*\{[^}]*overflow-x:\s*clip")
        self.assertNotRegex(css, r"body\s*\{[^}]*overflow-x:\s*hidden")
        self.assertRegex(
            css,
            r"\.yd-doc \.md-nav--secondary \.md-nav__link--active\s*\{[^}]*"
            r"border-left-color:\s*transparent[^}]*background:\s*transparent",
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.md-nav--secondary \.md-nav__link--active,\s*"
            r"\.yd-doc \.md-nav--secondary \.md-nav__link--passed\s*\{[^}]*"
            r"color:\s*var\(--yd-muted\)",
            "Material 的 --active/--passed 不应再加深字色，高亮只留给 .yd-toc-active",
        )
        self.assertRegex(
            css,
            r"\.yd-doc \.md-nav--secondary \.md-nav__title\s*\{[^}]*"
            r"position:\s*static[^}]*background:\s*transparent[^}]*"
            r"box-shadow:\s*none",
        )

    def test_search_breakpoint_is_consistent_for_tablets(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("@media (min-width: 960px)", css)
        self.assertIn("@media (max-width: 959px)", css)
        self.assertNotIn("@media (min-width: 1100px)", css)
        self.assertRegex(
            css,
            r'@media \(min-width: 960px\)\s*\{[^@]*?\.md-header__button\[for="__search"\]',
            "960px 起应隐藏折叠态搜索触发按钮",
        )
        self.assertRegex(
            css,
            r"@media \(max-width: 959px\)\s*\{[^@]*?\.md-search\s*\{",
            "960px 以下才应把搜索折叠为触发按钮",
        )

    def test_table_and_copy_button_selectors_match_material_dom(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(".md-typeset table:not([class])", css)
        self.assertIn(".md-typeset table:not([class]) td", css)
        self.assertIn(".md-typeset table:not([class]) th", css)
        self.assertIn(".md-code__nav", css)
        self.assertIn(".md-code__button", css)
        self.assertIn("--md-code-bg-color--light", css)
        self.assertIn("width: 28px", css)
        self.assertIn(".md-typeset__table", css)
        self.assertNotIn(".md-clipboard", css)

    def test_table_wrapper_scroll_and_reduced_font_sizes(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("10. 表格可读性与字号微调", css)
        self.assertRegex(
            css,
            r"\.md-typeset__table\s*\{[^}]*overflow-x:\s*auto;",
        )
        self.assertIn("font-size: 0.78rem;", css)
        self.assertIn("font-size: 0.76rem;", css)
        self.assertIn("font-size: 0.72rem;", css)
        self.assertIn("font-size: 0.68rem;", css)
        self.assertIn("min-width: 560px;", css)

    def test_mobile_drawer_controls_align_with_nav_rows(self):
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("width: 244px", css)
        self.assertRegex(
            css,
            r"\.md-sidebar--primary\s*\{[^}]*width:\s*min\(var\(--yd-sidebar-width\), 86vw\);",
        )
        self.assertRegex(
            css,
            r"\.md-nav--primary > \.md-nav__source\s*\{\s*display: block;\s*padding: var\(--yd-space-3\) 0 0;\s*\}",
        )
        self.assertRegex(
            css,
            r"\.md-nav--primary > \.md-nav__source \.md-source\s*\{[^}]*width: 100%;[^}]*min-height: 44px;[^}]*justify-content: flex-start;[^}]*\}",
        )
        self.assertRegex(
            css,
            r"\.yd-drawer-search\s*\{[^}]*width: 100%;[^}]*min-height: 44px;[^}]*margin: var\(--yd-space-2\) 0 0;[^}]*padding: 0 var\(--yd-space-3\) 0 10px;[^}]*\}",
        )
        self.assertRegex(
            css,
            r"\.yd-drawer-search svg\s*\{[^}]*width: 20px;[^}]*height: 20px;[^}]*\}",
        )

    def test_mobile_toc_rendered_in_drawer(self):
        operations = self.read_html("operations/index.html")
        self.assertIn("yd-mobile-toc", operations)
        self.assertIn("本页目录", operations)
        home = self.read_html("index.html")
        self.assertNotIn("yd-mobile-toc", home)
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(".yd-mobile-toc", css)

    def test_layout_breathing_room_tokens(self):
        tokens = (REPO_ROOT / "theme" / "assets" / "tokens.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("--yd-sidebar-width: 288px", tokens)
        self.assertIn("--yd-toc-width: 232px", tokens)
        css = (REPO_ROOT / "theme" / "assets" / "custom.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("9. 留白与可读性调整", css)
        self.assertRegex(
            css,
            r"\.md-content__inner\s*\{[^}]*padding:\s*var\(--yd-space-7\) var\(--yd-space-7\) var\(--yd-space-8\);",
        )
        self.assertRegex(
            css,
            r"\.md-typeset p\s*\{[^}]*margin:\s*0 0 var\(--yd-space-5\);",
        )
        self.assertRegex(
            css,
            r"\.yd-hero\s*\{[^}]*padding:\s*var\(--yd-space-7\);",
        )

    def test_stylesheet_urls_and_search_index_stay_under_subpath(self):
        for name in ("tokens.css", "custom.css"):
            css_path = self.site / "assets" / name
            css = css_path.read_text(encoding="utf-8")
            for raw in re.findall(r"url\(\s*['\"]?([^'\"\)]+)['\"]?\s*\)", css):
                if raw.startswith("data:"):
                    continue
                self.assertFalse(
                    raw.startswith(("/", "//", "http://", "https://")),
                    f"{name}: url 逃出子路径或外链 {raw!r}",
                )
                self.assertNotIn("..", raw, f"{name}: url 含 .. {raw!r}")
                target = (css_path.parent / raw).resolve()
                self.assertTrue(
                    target.is_file(),
                    f"{name}: url 目标不存在 {raw!r} -> {target}",
                )

        data = json.loads(
            (self.site / "search" / "search_index.json").read_text(
                encoding="utf-8"
            )
        )
        locations = [doc.get("location", "") for doc in data["docs"]]
        self.assertTrue(locations)
        self.assertEqual(locations[0], "")
        for location in locations:
            self.assertFalse(
                location.startswith(("/", "//", "http://", "https://")),
                location,
            )
            self.assertNotIn("..", location)
        bare = {location.split("#")[0] for location in locations}
        self.assertIn("", bare)
        for name in (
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
        ):
            self.assertIn(f"{name}/", bare)

    def test_footer_block_and_post_nav(self):
        operations = self.read_html("operations/index.html")
        self.assertIn("yd-footer-block", operations)
        self.assertIn("内容源", operations)
        self.assertIn("yd-post-nav__card--prev", operations)
        self.assertIn("yd-post-nav__card--next", operations)
        self.assertIn('rel="prev"', operations)
        self.assertIn('rel="next"', operations)
        self.assertNotIn("md-footer__inner", operations)
        self.assertNotIn("md-footer__link", operations)
        self.assertNotIn("Made with", operations)
        self.assertIn("目录", operations)

        first = self.read_html("deploy-nas/index.html")
        self.assertNotIn("yd-post-nav__card--prev", first)
        self.assertIn("yd-post-nav__card--next", first)
        last = self.read_html("GENERAL-GUIDELINES/index.html")
        self.assertIn("yd-post-nav__card--prev", last)
        self.assertNotIn("yd-post-nav__card--next", last)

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
