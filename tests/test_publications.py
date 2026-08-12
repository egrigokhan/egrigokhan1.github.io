"""Tests for markdown_generator/publications.py

These cover the TSV -> academicpages publication markdown generator. The
generator contains non-trivial logic with no tests: HTML/YAML escaping,
conditional YAML fields driven by fragile ``len(str(x)) > 5`` thresholds, and
selective escaping (``title`` and the recommended-citation line are *not*
escaped while ``venue``/``citation``/``excerpt`` are). A regression here
silently corrupts every generated publication page (broken permalinks,
malformed YAML, malformed citations) with no signal until the site renders
wrong.

Unit tests (no third-party dependencies) exercise the pure helper
``html_escape`` and ``generate_publication_md``. Integration tests run the
script end-to-end through pandas and are skipped when pandas is not installed.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
MARKDOWN_GEN_DIR = os.path.join(REPO_ROOT, "markdown_generator")
FIXTURES_DIR = os.path.join(HERE, "fixtures")

sys.path.insert(0, MARKDOWN_GEN_DIR)

spec = importlib.util.spec_from_file_location(
    "publications", os.path.join(MARKDOWN_GEN_DIR, "publications.py"))
publications = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publications)

try:
    import pandas as _pandas  # noqa: F401
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


def _expected(name):
    with open(os.path.join(FIXTURES_DIR, "expected", name)) as f:
        return f.read()


class TestHtmlEscape(unittest.TestCase):
    """html_escape is a shared escaping utility used for YAML/HTML safety."""

    def test_escapes_special_chars(self):
        self.assertEqual(publications.html_escape("a & b"), "a &amp; b")
        self.assertEqual(publications.html_escape('a "b"'), "a &quot;b&quot;")
        self.assertEqual(publications.html_escape("a 'b'"), "a &apos;b&apos;")

    def test_leaves_other_chars_untouched(self):
        self.assertEqual(
            publications.html_escape("Hello World 123 < >"),
            "Hello World 123 < >")

    def test_empty_string(self):
        self.assertEqual(publications.html_escape(""), "")

    def test_mixed_string(self):
        text = 'Tom & Jerry\'s "best" paper'
        self.assertEqual(
            publications.html_escape(text),
            "Tom &amp; Jerry&apos;s &quot;best&quot; paper")


class TestGeneratePublicationMd(unittest.TestCase):
    """generate_publication_md builds the filename + markdown for one row.

    These tests pin the exact (and selective) escaping behaviour and the
    conditional-field thresholds, using golden files produced by the original
    script so any unintended behaviour change is caught.
    """

    def test_minimal_row_omits_excerpt_and_paperurl(self):
        md_filename, md = publications.generate_publication_md(
            "2018-01-15", "minimal-paper", "Minimal Paper", "Plain Venue",
            "Plain citation, no special chars.")
        self.assertEqual(md_filename, "2018-01-15-minimal-paper.md")
        self.assertEqual(md, _expected("2018-01-15-minimal-paper.md"))
        # blank excerpt/paper_url -> no excerpt/paperurl/download link
        self.assertNotIn("excerpt:", md)
        self.assertNotIn("paperurl:", md)
        self.assertNotIn("Download paper here", md)

    def test_special_chars_escaped_in_venue_and_citation_only(self):
        md_filename, md = publications.generate_publication_md(
            "2019-06-20", "special-paper", "Special Paper",
            "Journal of Rock & Roll",
            'Jane & John O\'Brien. (2019). "Title." <i>J</i>.',
            paper_url="https://example.com/special.pdf")
        self.assertEqual(md_filename, "2019-06-20-special-paper.md")
        self.assertEqual(md, _expected("2019-06-20-special-paper.md"))
        # venue & citation are escaped...
        self.assertIn("venue: 'Journal of Rock &amp; Roll'", md)
        self.assertIn("&amp; John O&apos;Brien", md)
        self.assertIn("&quot;Title.&quot;", md)
        # ...but the recommended-citation line is NOT escaped
        self.assertIn(
            'Recommended citation: Jane & John O\'Brien. (2019). "Title."',
            md)
        # title is NOT escaped either
        self.assertIn('title: "Special Paper"', md)

    def test_excerpt_with_special_chars_escaped_in_yaml_and_body(self):
        _, md = publications.generate_publication_md(
            "2020-03-10", "excerpt-paper", "Excerpt Paper", "Venue Two",
            'Cite "x" & \'y\'.',
            excerpt='A & "b" \'c\' excerpt.',
            paper_url="https://example.com/excerpt.pdf")
        self.assertEqual(md, _expected("2020-03-10-excerpt-paper.md"))
        # excerpt escaped in YAML front matter...
        self.assertIn(
            "excerpt: 'A &amp; &quot;b&quot; &apos;c&apos; excerpt.'", md)
        # ...and escaped again in the body
        self.assertIn("A &amp; &quot;b&quot; &apos;c&apos; excerpt.\n", md)

    def test_short_excerpt_below_threshold_is_omitted(self):
        # threshold is len(str(excerpt)) > 5; "short" has length 5 -> omitted
        _, md = publications.generate_publication_md(
            "2021-01-01", "slug", "T", "V", "C", excerpt="short")
        self.assertNotIn("excerpt:", md)

    def test_excerpt_exactly_above_threshold_is_included(self):
        # length 6 -> included
        _, md = publications.generate_publication_md(
            "2021-01-01", "slug", "T", "V", "C", excerpt="abcdef")
        self.assertIn("excerpt: 'abcdef'", md)

    def test_short_paper_url_below_threshold_is_omitted(self):
        # threshold is len(str(paper_url)) > 5; "http" has length 4 -> omitted
        _, md = publications.generate_publication_md(
            "2021-01-01", "slug", "T", "V", "C", paper_url="http")
        self.assertNotIn("paperurl:", md)
        self.assertNotIn("Download paper here", md)

    def test_permalink_uses_date_and_slug(self):
        _, md = publications.generate_publication_md(
            "2022-11-30", "my-great-paper", "T", "V", "C")
        self.assertIn(
            "permalink: /publication/2022-11-30-my-great-paper", md)
        self.assertIn("date: 2022-11-30", md)


@unittest.skipUnless(PANDAS_AVAILABLE, "pandas not installed")
class TestEndToEndScript(unittest.TestCase):
    """Run publications.py as a subprocess against the fixture TSV.

    Proves the refactor is behaviour-identical to running the generator for
    real, including the pandas read + file-writing loop under ``__main__``.
    """

    def test_generates_expected_publication_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen_dir = os.path.join(tmp, "markdown_generator")
            out_dir = os.path.join(tmp, "_publications")
            os.makedirs(gen_dir)
            os.makedirs(out_dir)

            shutil.copy(
                os.path.join(MARKDOWN_GEN_DIR, "publications.py"),
                os.path.join(gen_dir, "publications.py"))
            shutil.copy(
                os.path.join(FIXTURES_DIR, "publications.tsv"),
                os.path.join(gen_dir, "publications.tsv"))

            result = subprocess.run(
                [sys.executable, "publications.py"], cwd=gen_dir,
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, msg=result.stderr)

            for expected_name in (
                    "2018-01-15-minimal-paper.md",
                    "2019-06-20-special-paper.md",
                    "2020-03-10-excerpt-paper.md"):
                self.assertTrue(
                    os.path.exists(os.path.join(out_dir, expected_name)),
                    f"{expected_name} was not generated")
                with open(os.path.join(out_dir, expected_name)) as f:
                    actual = f.read()
                self.assertEqual(
                    actual, _expected(expected_name), expected_name)


if __name__ == "__main__":
    unittest.main()
