"""Tests for markdown_generator/talks.py

These cover the TSV -> academicpages talks markdown generator. The generator
contains non-trivial logic with no tests: a type-aware ``html_escape`` (which
returns the string ``"False"`` for non-string input), a ``type`` default of
"Talk", fragile ``len(str(x)) > 3`` conditional-field thresholds, and -- most
importantly -- a latent coupling where the YAML ``date`` field is only emitted
when a ``location`` is present. Selective escaping also matters: ``venue`` and
``location`` are *not* escaped while ``description`` is. A regression in any of
these silently corrupts every generated talk page.

Unit tests (no third-party dependencies) exercise ``html_escape`` and
``generate_talk_md``. Integration tests run the script end-to-end through
pandas and are skipped when pandas is not installed.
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
    "talks", os.path.join(MARKDOWN_GEN_DIR, "talks.py"))
talks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(talks)

try:
    import pandas as _pandas  # noqa: F401
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


def _expected(name):
    with open(os.path.join(FIXTURES_DIR, "expected", name)) as f:
        return f.read()


class TestHtmlEscape(unittest.TestCase):
    """talks.html_escape escapes strings but returns "False" for non-strings."""

    def test_escapes_special_chars(self):
        self.assertEqual(talks.html_escape("a & b"), "a &amp; b")
        self.assertEqual(talks.html_escape('a "b"'), "a &quot;b&quot;")
        self.assertEqual(talks.html_escape("a 'b'"), "a &apos;b&apos;")

    def test_leaves_other_chars_untouched(self):
        self.assertEqual(
            talks.html_escape("Hello World 123 < >"),
            "Hello World 123 < >")

    def test_empty_string(self):
        self.assertEqual(talks.html_escape(""), "")

    def test_non_string_returns_false(self):
        # Defensive quirk: non-string input yields the literal "False".
        self.assertEqual(talks.html_escape(12345), "False")
        self.assertEqual(talks.html_escape(3.14), "False")
        self.assertEqual(talks.html_escape(None), "False")

    def test_mixed_string(self):
        text = 'a & "b" \'c\' desc.'
        self.assertEqual(
            talks.html_escape(text),
            "a &amp; &quot;b&quot; &apos;c&apos; desc.")


class TestGenerateTalkMd(unittest.TestCase):
    """generate_talk_md builds the filename + markdown for one talk row."""

    def test_no_location_omits_date_and_location(self):
        # The key edge case: a blank location drops BOTH date and location
        # from the YAML front matter (the date is gated on location).
        md_filename, md = talks.generate_talk_md(
            "2020-01-01", "no-loc", "Talk With No Location",
            talk_type="Talk", venue="Venue X", location="",
            talk_url="", description="A description here.")
        self.assertEqual(md_filename, "2020-01-01-no-loc.md")
        self.assertEqual(md, _expected("2020-01-01-no-loc.md"))
        self.assertNotIn("date:", md)
        self.assertNotIn("location:", md)
        # venue still present, no talk-url link
        self.assertIn('venue: "Venue X"', md)
        self.assertNotIn("More information here", md)

    def test_blank_type_defaults_to_talk(self):
        md_filename, md = talks.generate_talk_md(
            "2020-02-02", "blank-type", "Talk Blank Type",
            talk_type="", venue="Venue Y", location="Loc Y",
            talk_url="", description="")
        self.assertEqual(md_filename, "2020-02-02-blank-type.md")
        self.assertEqual(md, _expected("2020-02-02-blank-type.md"))
        self.assertIn('type: "Talk"', md)

    def test_explicit_type_is_preserved(self):
        _, md = talks.generate_talk_md(
            "2020-02-02", "blank-type", "Talk Blank Type",
            talk_type="Tutorial", venue="Venue Y", location="Loc Y")
        self.assertIn('type: "Tutorial"', md)

    def test_short_type_below_threshold_defaults_to_talk(self):
        # threshold is len(str(type)) > 3; "Cat" has length 3 -> default
        _, md = talks.generate_talk_md(
            "2021-01-01", "s", "T", talk_type="Cat", venue="V", location="L")
        self.assertIn('type: "Talk"', md)

    def test_special_chars_not_escaped_in_venue_and_location(self):
        # venue & location pass through raw (no html_escape); only description
        # is escaped.
        _, md = talks.generate_talk_md(
            "2020-03-03", "special-talk", "Talk Special Chars",
            talk_type="", venue="Venue & Rock", location="Place O Mine",
            talk_url="", description='a & "b" \'c\' desc.')
        self.assertEqual(md, _expected("2020-03-03-special-talk.md"))
        self.assertIn('venue: "Venue & Rock"', md)
        self.assertIn('location: "Place O Mine"', md)
        # description IS escaped
        self.assertIn(
            "a &amp; &quot;b&quot; &apos;c&apos; desc.\n", md)

    def test_talk_url_link_included_when_present(self):
        _, md = talks.generate_talk_md(
            "2021-05-05", "slug", "T", venue="V", location="L",
            talk_url="http://example.com/info")
        self.assertIn("[More information here](http://example.com/info)", md)

    def test_talk_url_link_omitted_when_short(self):
        # threshold is len(str(talk_url)) > 3; "abc" has length 3 -> omitted
        _, md = talks.generate_talk_md(
            "2021-05-05", "slug", "T", venue="V", location="L",
            talk_url="abc")
        self.assertNotIn("More information here", md)

    def test_description_omitted_when_short(self):
        # threshold is len(str(description)) > 3; "abc" has length 3 -> omitted
        _, md = talks.generate_talk_md(
            "2021-05-05", "slug", "T", venue="V", location="L",
            description="abc")
        # "abc" should not appear as a body line
        self.assertNotIn("\nabc\n", md)

    def test_permalink_uses_date_and_slug(self):
        _, md = talks.generate_talk_md(
            "2022-11-30", "my-great-talk", "T", venue="V", location="L")
        self.assertIn("permalink: /talks/2022-11-30-my-great-talk", md)


@unittest.skipUnless(PANDAS_AVAILABLE, "pandas not installed")
class TestEndToEndScript(unittest.TestCase):
    """Run talks.py as a subprocess against the fixture TSV.

    Proves the refactor is behaviour-identical to running the generator for
    real, including the pandas read + file-writing loop under ``__main__``.
    """

    def test_generates_expected_talk_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen_dir = os.path.join(tmp, "markdown_generator")
            out_dir = os.path.join(tmp, "_talks")
            os.makedirs(gen_dir)
            os.makedirs(out_dir)

            shutil.copy(
                os.path.join(MARKDOWN_GEN_DIR, "talks.py"),
                os.path.join(gen_dir, "talks.py"))
            shutil.copy(
                os.path.join(FIXTURES_DIR, "talks.tsv"),
                os.path.join(gen_dir, "talks.tsv"))

            result = subprocess.run(
                [sys.executable, "talks.py"], cwd=gen_dir,
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, msg=result.stderr)

            for expected_name in (
                    "2020-01-01-no-loc.md",
                    "2020-02-02-blank-type.md",
                    "2020-03-03-special-talk.md"):
                self.assertTrue(
                    os.path.exists(os.path.join(out_dir, expected_name)),
                    f"{expected_name} was not generated")
                with open(os.path.join(out_dir, expected_name)) as f:
                    actual = f.read()
                self.assertEqual(
                    actual, _expected(expected_name), expected_name)


if __name__ == "__main__":
    unittest.main()
