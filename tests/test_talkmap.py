"""Tests for talkmap.py

These cover the YAML-front-matter location parser in ``talkmap.py`` — the
script that scrapes ``location: "..."`` from each talk markdown file and
geocodes it for a Leaflet cluster map. The parser had **no tests** and
contains fragile raw-text-search logic with several latent quirks:

* ``str.find('location: "') > 1`` uses ``> 1`` instead of ``>= 0``, so a
  ``location: "`` prefix at character offset 0 or 1 is silently skipped.
* The parser searches the **entire file body**, not just YAML front matter,
  so a ``location: "..."`` pattern in prose would match.
* When the closing quote is missing the slice degenerates to ``[:-1]``.
* When a file lacks a location field the function returns ``None``, so the
  caller retains the previous file's location (stale-location behaviour).

A regression in any of these silently produces wrong map pins or crashes
the geocoder. The tests pin the actual behaviour so future changes are
caught.

All tests are stdlib-only and deterministic (no network or third-party
dependencies).
"""

import importlib.util
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
FIXTURES_DIR = os.path.join(HERE, "fixtures")

spec = importlib.util.spec_from_file_location(
    "talkmap", os.path.join(REPO_ROOT, "talkmap.py"))
talkmap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(talkmap)


def _fixture(name):
    with open(os.path.join(FIXTURES_DIR, "talks", name)) as f:
        return f.read()


class TestParseLocation(unittest.TestCase):
    """parse_location extracts the ``location: "..."`` value from markdown."""

    def test_basic_extraction(self):
        text = _fixture("basic-talk.md")
        self.assertEqual(
            talkmap.parse_location(text), "San Francisco, California")

    def test_location_with_special_chars(self):
        text = _fixture("special-chars-talk.md")
        self.assertEqual(
            talkmap.parse_location(text), "New York, NY & Co.")

    def test_no_location_field_returns_none(self):
        text = _fixture("no-location-talk.md")
        self.assertIsNone(talkmap.parse_location(text))

    def test_empty_location_value(self):
        text = _fixture("empty-location-talk.md")
        self.assertEqual(talkmap.parse_location(text), "")

    def test_location_in_body_text_is_matched(self):
        # The parser does raw text search across the entire file, not just
        # YAML front matter. A ``location: "..."`` pattern in prose matches.
        text = _fixture("location-in-body.md")
        self.assertEqual(
            talkmap.parse_location(text), "Body Location City")

    def test_multiple_location_fields_returns_first(self):
        # str.find returns the first occurrence, so the first location wins.
        text = _fixture("multiple-locations.md")
        self.assertEqual(
            talkmap.parse_location(text), "First City")

    def test_location_at_offset_zero_is_skipped(self):
        # Bug: ``> 1`` instead of ``>= 0`` means a location: " at char 0
        # is not detected. Pin this so a future fix is intentional.
        text = 'location: "Hidden City"\n---\n'
        self.assertIsNone(talkmap.parse_location(text))

    def test_location_at_offset_one_is_skipped(self):
        # Same bug at offset 1.
        text = '\nlocation: "Also Hidden"\n---\n'
        self.assertIsNone(talkmap.parse_location(text))

    def test_location_at_offset_two_is_found(self):
        # Offset 2 is the first position that passes ``> 1``.
        text = '\n\nlocation: "Visible City"\n---\n'
        self.assertEqual(
            talkmap.parse_location(text), "Visible City")

    def test_nested_quotes_truncate_at_first_inner_quote(self):
        # The parser uses the first ``"`` after the prefix as the closing
        # quote, so escaped/nested quotes truncate the value.
        text = '---\nlocation: "Place \\"named\\" location"\n---\n'
        result = talkmap.parse_location(text)
        self.assertEqual(result, "Place \\")

    def test_missing_closing_quote(self):
        # No closing quote -> find returns -1 -> slice [:-1] drops only the
        # last character (the trailing newline), not the last word.
        text = '---\nlocation: "No closing quote here\n---\n'
        result = talkmap.parse_location(text)
        self.assertEqual(result, "No closing quote here\n---")

    def test_empty_text_returns_none(self):
        self.assertIsNone(talkmap.parse_location(""))

    def test_plain_text_without_location_returns_none(self):
        self.assertIsNone(
            talkmap.parse_location("Just some text without location field."))


class TestStaleLocationBehaviour(unittest.TestCase):
    """When parse_location returns None the caller keeps the previous value.

    This pins the stale-location behaviour: files lacking a ``location``
    field silently reuse the location from the preceding file in glob order.
    """

    def test_none_return_allows_caller_to_keep_previous(self):
        file_a = _fixture("basic-talk.md")
        file_b = _fixture("no-location-talk.md")

        loc_a = talkmap.parse_location(file_a)
        loc_b = talkmap.parse_location(file_b)

        self.assertEqual(loc_a, "San Francisco, California")
        self.assertIsNone(loc_b)

        # Simulating the main loop: location persists when parse_location
        # returns None.
        location = loc_a
        parsed = loc_b
        if parsed is not None:
            location = parsed
        self.assertEqual(location, "San Francisco, California")


if __name__ == "__main__":
    unittest.main()
