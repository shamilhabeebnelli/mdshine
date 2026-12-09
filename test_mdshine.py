#!/usr/bin/env python3
"""mdshine tests - run with: python3 test_mdshine.py
GPL-3.0-or-later, see COPYING. Copyright (C) 2026 Shamil Habeeb Nelli."""

import os
import tempfile
import unittest

import mdshine


class InlineTest(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(mdshine.render_inline("hello world"), "hello world")

    def test_html_is_escaped(self):
        self.assertEqual(mdshine.render_inline("<script>x</script>"),
                         "&lt;script&gt;x&lt;/script&gt;")

    def test_bold_and_italic(self):
        self.assertEqual(mdshine.render_inline("**b** and *i*"),
                         "<strong>b</strong> and <em>i</em>")

    def test_inline_code_keeps_markup_literal(self):
        self.assertEqual(mdshine.render_inline("`<b>not bold</b>`"),
                         "<code>&lt;b&gt;not bold&lt;/b&gt;</code>")

    def test_link(self):
        self.assertEqual(mdshine.render_inline("[site](https://a.b/c)"),
                         '<a href="https://a.b/c">site</a>')

    def test_image(self):
        self.assertEqual(mdshine.render_inline("![logo](logo.svg)"),
                         '<img src="logo.svg" alt="logo">')

    def test_link_url_is_escaped(self):
        self.assertNotIn('"><', mdshine.render_inline('[x](u"onclick="evil)'))


class BlockTest(unittest.TestCase):
    def test_headings(self):
        _, body = mdshine.render_markdown("# One\n\n## Two\n\n### Three")
        self.assertIn("<h1>One</h1>", body)
        self.assertIn("<h2>Two</h2>", body)
        self.assertIn("<h3>Three</h3>", body)

    def test_paragraphs(self):
        _, body = mdshine.render_markdown("first para\n\nsecond para")
        self.assertEqual(body.count("<p>"), 2)

    def test_fenced_code_escapes_html(self):
        _, body = mdshine.render_markdown("```python\nprint('<b>')\n```")
        self.assertIn('<pre><code class="lang-python">', body)
        self.assertIn("print('&lt;b&gt;')", body)
        self.assertNotIn("<b>", body)

    def test_unordered_list(self):
        _, body = mdshine.render_markdown("- one\n- two\n- three")
        self.assertIn("<ul><li>one</li><li>two</li><li>three</li></ul>", body)

    def test_ordered_list(self):
        _, body = mdshine.render_markdown("1. one\n2. two")
        self.assertIn("<ol><li>one</li><li>two</li></ol>", body)

    def test_blockquote(self):
        _, body = mdshine.render_markdown("> wise words\n> second line")
        self.assertIn("<blockquote><p>wise words second line</p></blockquote>", body)

    def test_table(self):
        _, body = mdshine.render_markdown(
            "| Name | Port |\n| --- | --- |\n| web | 8080 |\n| db | 5432 |")
        self.assertIn("<th>Name</th>", body)
        self.assertIn("<td>8080</td>", body)
        self.assertEqual(body.count("<tr>"), 3)  # 1 header + 2 body

    def test_hr(self):
        _, body = mdshine.render_markdown("above\n\n---\n\nbelow")
        self.assertIn("<hr>", body)

    def test_mixed_bold_in_list(self):
        _, body = mdshine.render_markdown("- **fast** and small")
        self.assertIn("<li><strong>fast</strong> and small</li>", body)


class DocumentTest(unittest.TestCase):
    def test_title_from_front_matter(self):
        title, _ = mdshine.render_markdown("---\ntitle: My Doc\n---\n\n# Other")
        self.assertEqual(title, "My Doc")

    def test_title_from_first_heading(self):
        title, _ = mdshine.render_markdown("# **Hello** there\n\ntext")
        self.assertEqual(title, "Hello there")

    def test_page_has_viewport_and_title(self):
        page = mdshine.build_page("T", "<p>x</p>", live=False)
        self.assertIn("<title>T</title>", page)
        self.assertIn("viewport", page)
        self.assertNotIn("__mtime", page)  # no live JS in export

    def test_live_page_has_poll_js(self):
        page = mdshine.build_page("T", "<p>x</p>", live=True)
        self.assertIn("__mtime", page)


class FileModeTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.md = os.path.join(self.dir, "demo.md")
        with open(self.md, "w", encoding="utf-8") as fh:
            fh.write("# Demo\n\nhello **world**\n")

    def test_render_file_falls_back_to_filename_title(self):
        page = mdshine.render_file(os.path.join(self.dir, "demo.md"), live=False)
        self.assertIn("<strong>world</strong>", page)

    def test_export_writes_file(self):
        import sys
        out = os.path.join(self.dir, "out.html")
        rc = mdshine.main([self.md, "--export", out])
        self.assertEqual(rc, 0)
        with open(out, encoding="utf-8") as fh:
            self.assertIn("<h1>Demo</h1>", fh.read())

    def test_missing_file_returns_1(self):
        rc = mdshine.main([os.path.join(self.dir, "nope.md"), "--export", "x.html"])
        self.assertEqual(rc, 1)

    def test_mtime_changes(self):
        a = mdshine.mtime_of(self.md)
        os.utime(self.md, (1, 1))
        self.assertNotEqual(a, mdshine.mtime_of(self.md))
        self.assertEqual(mdshine.mtime_of(self.md + ".missing"), "missing")


if __name__ == "__main__":
    unittest.main(verbosity=2)
