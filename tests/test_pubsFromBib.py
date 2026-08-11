"""Tests for markdown_generator/pubsFromBib.py

These cover the bibtex -> academicpages markdown generator that was added in
PR #197 ("Ability to generate publications from bibtex files."). The generator
contains non-trivial parsing logic -- HTML/YAML escaping, bibtex month
parsing, URL slug generation, citation building and conditional YAML fields --
that had no tests and is a shared core flow for generating publication pages.

Unit tests (no third-party dependencies) exercise the pure helper functions.
Integration tests exercise the full bibtex -> markdown pipeline through
``generate_for_entry`` and require ``pybtex``; they are skipped when pybtex is
not installed.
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
    "pubsFromBib", os.path.join(MARKDOWN_GEN_DIR, "pubsFromBib.py"))
pubsFromBib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pubsFromBib)

try:
    from pybtex.database.input import bibtex as _bibtex_parser
    PYBTEX_AVAILABLE = True
except ImportError:
    PYBTEX_AVAILABLE = False


class TestHtmlEscape(unittest.TestCase):
    """html_escape is a shared escaping utility used for YAML/HTML safety."""

    def test_escapes_special_chars(self):
        self.assertEqual(pubsFromBib.html_escape("a & b"), "a &amp; b")
        self.assertEqual(pubsFromBib.html_escape('a "b"'), "a &quot;b&quot;")
        self.assertEqual(pubsFromBib.html_escape("a 'b'"), "a &apos;b&apos;")

    def test_leaves_other_chars_untouched(self):
        self.assertEqual(pubsFromBib.html_escape("Hello World 123 < >"), "Hello World 123 < >")

    def test_empty_string(self):
        self.assertEqual(pubsFromBib.html_escape(""), "")

    def test_mixed_string(self):
        text = 'Tom & Jerry\'s "best" paper'
        self.assertEqual(
            pubsFromBib.html_escape(text),
            "Tom &amp; Jerry&apos;s &quot;best&quot; paper")


class TestParseMonth(unittest.TestCase):
    """parse_month converts bibtex month values into zero-padded strings."""

    def test_short_numeric_is_zero_padded(self):
        self.assertEqual(pubsFromBib.parse_month("5"), "05")
        self.assertEqual(pubsFromBib.parse_month("9"), "09")
        self.assertEqual(pubsFromBib.parse_month("0"), "00")

    def test_two_digit_numeric_preserved(self):
        # length < 3, so "12" -> "012"[-2:] -> "12"
        self.assertEqual(pubsFromBib.parse_month("12"), "12")
        self.assertEqual(pubsFromBib.parse_month("01"), "01")
        self.assertEqual(pubsFromBib.parse_month("7"), "07")

    def test_abbreviated_month_name(self):
        self.assertEqual(pubsFromBib.parse_month("jan"), "01")
        self.assertEqual(pubsFromBib.parse_month("Jul"), "07")
        self.assertEqual(pubsFromBib.parse_month("dec"), "12")

    def test_full_month_name_uses_first_three_chars(self):
        # "December"[:3] == "Dec" -> 12
        self.assertEqual(pubsFromBib.parse_month("December"), "12")
        self.assertEqual(pubsFromBib.parse_month("September"), "09")


class TestCleanBibText(unittest.TestCase):
    """clean_bib_text strips bibtex formatting braces and backslashes."""

    def test_removes_braces_and_backslashes(self):
        self.assertEqual(pubsFromBib.clean_bib_text("{Great}"), "Great")
        self.assertEqual(pubsFromBib.clean_bib_text(r"A \B"), "A B")
        self.assertEqual(pubsFromBib.clean_bib_text(r"{A\B} C"), "AB C")

    def test_leaves_plain_text(self):
        self.assertEqual(pubsFromBib.clean_bib_text("Plain Text"), "Plain Text")
        self.assertEqual(pubsFromBib.clean_bib_text(""), "")


class TestMakeUrlSlug(unittest.TestCase):
    """make_url_slug produces URL-safe slugs from bibtex titles."""

    def test_spaces_become_dashes(self):
        self.assertEqual(pubsFromBib.make_url_slug("Hello World"), "Hello-World")

    def test_strips_bibtex_formatting(self):
        self.assertEqual(pubsFromBib.make_url_slug(r"{Foo} \Bar"), "Foo-Bar")

    def test_removes_non_alphanumeric(self):
        # colon and exclamation mark are stripped; space becomes a dash
        self.assertEqual(pubsFromBib.make_url_slug("Foo: Bar!"), "Foo-Bar")

    def test_removes_square_bracket_content(self):
        self.assertEqual(pubsFromBib.make_url_slug("Foo [removed] Bar"), "Foo-Bar")

    def test_collapses_double_dashes(self):
        self.assertEqual(pubsFromBib.make_url_slug("A  B"), "A-B")
        self.assertEqual(pubsFromBib.make_url_slug("A & B"), "A-B")

    def test_preserves_underscores_and_dashes(self):
        self.assertEqual(pubsFromBib.make_url_slug("foo_bar-baz"), "foo_bar-baz")

    def test_empty_title(self):
        self.assertEqual(pubsFromBib.make_url_slug(""), "")


class TestMakeFilenames(unittest.TestCase):
    """make_filenames builds markdown and permalink filenames."""

    def test_basic(self):
        md, html = pubsFromBib.make_filenames("2021-07-15", "My-Slug")
        self.assertEqual(md, "2021-07-15-My-Slug.md")
        self.assertEqual(html, "2021-07-15-My-Slug")

    def test_collapses_double_dashes(self):
        md, html = pubsFromBib.make_filenames("2021-07-15", "")
        self.assertEqual(md, "2021-07-15-.md")
        self.assertEqual(html, "2021-07-15-")


@unittest.skipUnless(PYBTEX_AVAILABLE, "pybtex not installed")
class TestGenerateForEntry(unittest.TestCase):
    """Integration tests for the full bibtex -> markdown pipeline."""

    PUBLIST = pubsFromBib.publist

    @classmethod
    def setUpClass(cls):
        parser = _bibtex_parser.Parser()
        cls.bibdata = parser.parse_file(os.path.join(FIXTURES_DIR, "sample.bib"))

    def _expected(self, name):
        with open(os.path.join(FIXTURES_DIR, "expected", name)) as f:
            return f.read()

    def test_journal_entry_with_url_note_and_special_chars(self):
        md_filename, md = pubsFromBib.generate_for_entry(
            "key1", self.bibdata.entries["key1"], self.PUBLIST["journal"])
        self.assertEqual(md_filename, "2021-07-15-A-Great-Paper-on-AI.md")
        self.assertEqual(md, self._expected("2021-07-15-A-Great-Paper-on-AI.md"))

    def test_proceeding_entry_without_url_uses_scholar_fallback(self):
        md_filename, md = pubsFromBib.generate_for_entry(
            "key2", self.bibdata.entries["key2"], self.PUBLIST["proceeding"])
        self.assertEqual(md_filename, "2020-07-01-Another-Paper.md")
        self.assertEqual(md, self._expected("2020-07-01-Another-Paper.md"))
        # No url -> Google Scholar fallback, not "Access paper here"
        self.assertIn("Google Scholar", md)
        self.assertNotIn("Access paper here", md)

    def test_journal_entry_includes_access_paper_link(self):
        _, md = pubsFromBib.generate_for_entry(
            "key1", self.bibdata.entries["key1"], self.PUBLIST["journal"])
        self.assertIn("[Access paper here](https://example.com/paper.pdf)", md)

    def test_missing_required_field_raises_keyerror(self):
        with self.assertRaises(KeyError):
            pubsFromBib.generate_for_entry(
                "noyear", self.bibdata.entries["noyear"], self.PUBLIST["journal"])


@unittest.skipUnless(PYBTEX_AVAILABLE, "pybtex not installed")
class TestEndToEndScript(unittest.TestCase):
    """Run pubsFromBib.py as a subprocess against fixture .bib files.

    This exercises the ``__main__`` execution loop including the KeyError
    warning path and file writing, proving the refactor is behaviour-identical
    to running the generator for real.
    """

    def test_generates_expected_publication_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen_dir = os.path.join(tmp, "markdown_generator")
            out_dir = os.path.join(tmp, "_publications")
            os.makedirs(gen_dir)
            os.makedirs(out_dir)

            # proceedings.bib -> inproceedings entry ; pubs.bib -> article entry
            shutil.copy(
                os.path.join(MARKDOWN_GEN_DIR, "pubsFromBib.py"),
                os.path.join(gen_dir, "pubsFromBib.py"))
            with open(os.path.join(gen_dir, "proceedings.bib"), "w") as f:
                f.write(
                    '@inproceedings{key2,\n  author = {Alice Lee and Bob Wong},\n'
                    '  title = {Another Paper},\n  booktitle = {Proc. of Conf.},\n'
                    '  year = {2020},\n  month = "7"\n}\n')
            with open(os.path.join(gen_dir, "pubs.bib"), "w") as f:
                f.write(
                    '@article{key1,\n  author = {Jane Doe and John Smith},\n'
                    '  title = {A {Great} Paper on "AI"},\n'
                    '  journal = {Journal of Examples},\n  year = {2021},\n'
                    '  month = "jul",\n  day = {15},\n'
                    '  note = {This is a noteworthy note about the paper.},\n'
                    '  url = {https://example.com/paper.pdf}\n}\n')

            env = os.environ.copy()
            env["PYTHONPATH"] = gen_dir + os.pathsep + env.get("PYTHONPATH", "")
            result = subprocess.run(
                [sys.executable, "pubsFromBib.py"], cwd=gen_dir,
                capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, msg=result.stderr)

            for expected_name in (
                    "2021-07-15-A-Great-Paper-on-AI.md",
                    "2020-07-01-Another-Paper.md"):
                with open(os.path.join(out_dir, expected_name)) as f:
                    actual = f.read()
                with open(os.path.join(FIXTURES_DIR, "expected", expected_name)) as f:
                    expected = f.read()
                self.assertEqual(actual, expected)

            # Both entries are parsed successfully (the noyear entry is not in
            # these bib files; stdout should report two successes).
            self.assertIn("SUCESSFULLY PARSED key1", result.stdout)
            self.assertIn("SUCESSFULLY PARSED key2", result.stdout)

    def test_missing_field_logs_warning_and_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen_dir = os.path.join(tmp, "markdown_generator")
            out_dir = os.path.join(tmp, "_publications")
            os.makedirs(gen_dir)
            os.makedirs(out_dir)
            shutil.copy(
                os.path.join(MARKDOWN_GEN_DIR, "pubsFromBib.py"),
                os.path.join(gen_dir, "pubsFromBib.py"))
            # valid entry plus an entry missing the required "year" field
            with open(os.path.join(gen_dir, "pubs.bib"), "w") as f:
                f.write(
                    '@article{key1,\n  author = {Jane Doe and John Smith},\n'
                    '  title = {A {Great} Paper on "AI"},\n'
                    '  journal = {Journal of Examples},\n  year = {2021},\n'
                    '  month = "jul",\n  day = {15},\n'
                    '  note = {This is a noteworthy note about the paper.},\n'
                    '  url = {https://example.com/paper.pdf}\n}\n'
                    '\n'
                    '@article{noyear,\n  author = {Missing Year},\n'
                    '  title = {Paper Without Year},\n  journal = {J},\n'
                    '  note = {short}\n}\n')
            with open(os.path.join(gen_dir, "proceedings.bib"), "w") as f:
                f.write("")

            env = os.environ.copy()
            result = subprocess.run(
                [sys.executable, "pubsFromBib.py"], cwd=gen_dir,
                capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            # the good entry is still written...
            self.assertTrue(os.path.exists(
                os.path.join(out_dir, "2021-07-15-A-Great-Paper-on-AI.md")))
            # ...and the missing-field entry produces a warning, not a crash
            self.assertIn("WARNING Missing Expected Field 'year' from entry noyear", result.stdout)


if __name__ == "__main__":
    unittest.main()
