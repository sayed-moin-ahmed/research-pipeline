#!/usr/bin/env python3
"""Run: python3 scripts/test_verify_citations.py"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import verify_citations as vc

URL = "https://example.org/a"
PAGE = "<p>Of the <b>192</b> issues, 36 came from a slow\nlist &mdash; it\u2019s common.</p>"
QUOTE = "Of the 192 issues, 36 came from a slow list"


class Check(unittest.TestCase):
    def run_it(self, report="It was 36 of 192 [1].", raw=True, page=PAGE, name="a.html", url=URL, **row):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(f"{d}/raw")
            for path, text in ((f"raw/{name}", page), ("r.md", f"{report}\n\n## Sources\n[1] Page. {url}  \n"),
                               ("l.json", json.dumps([{"id": 1, "url": URL, "passage": QUOTE, **row}]))):
                with open(f"{d}/{path}", "w", encoding="utf-8") as f:
                    f.write(text)
            argv = ["verify_citations.py", "--report", f"{d}/r.md", "--ledger", f"{d}/l.json"]
            argv += ["--raw", f"{d}/raw"] if raw else []
            out = io.StringIO()
            with mock.patch("sys.argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                with self.assertRaises(SystemExit) as end:
                    vc.main()
            return end.exception.code, out.getvalue()

    def test_clean_run_passes(self):
        code, out = self.run_it()
        self.assertEqual(code, 0, out)
        self.assertNotIn("CHECK", out)

    def test_old_checks_still_fail(self):
        self.assertEqual(self.run_it(raw=False, url="https://example.org/other")[0], 2)
        self.assertEqual(self.run_it(raw=False, passage=" ")[0], 2)

    def test_without_raw_says_quotes_unchecked(self):
        code, out = self.run_it(raw=False, passage="Invented 36 of 192")
        self.assertEqual(code, 0)
        self.assertIn("NOT checked", out)

    def test_invented_quotes_fail(self):
        for row in ({"passage": "Nothing like this is on the page at all"}, {"q2": "A second invented sentence"},
                    {"quote2": "Another field name, also invented"},
                    {"extra_quotes": [{"quote": "Another invented sentence"}]},
                    {"passage": "... [cut] ..."},
                    {"passage": "\u5b8c\u5168\u306b\u9055\u3046\u6587\u7ae0\u3067\u3059\u3088\u3053\u308c\u306f\u672c\u5f53"}):
            with self.subTest(row):
                code, out = self.run_it(**row)
                self.assertEqual(code, 2, out)

    def test_small_edit_is_shown_and_changed_number_fails(self):
        code, out = self.run_it(passage="Of the 192 issues, 36 come from a slow list")
        self.assertEqual(code, 0, out)
        self.assertIn("near match only", out)
        self.assertEqual(self.run_it(passage="Of the 192 issues, 35 came from a slow list")[0], 2)

    def test_real_quotes_in_odd_forms_match(self):
        for row in ({"passage": "it's common"}, {"passage": "Of the 192 issues ... it\u2019s common"}):
            with self.subTest(row):
                self.assertNotIn("not found", self.run_it(**row)[1])
        saved = json.dumps({"content": "<p>Of the 192 issues, 36 came from a slow list</p>"}).replace("<", "\\u003c")
        self.assertEqual(self.run_it(page=saved, name="a.json")[0], 0)

    def test_malformed_quote_fields_fail(self):
        for row in ({"passage": ["a list"]}, {"passage": {"x": 1}}, {"q2": 7}, {"quote2": None},
                    {"extra_quotes": "text"}, {"extra_quotes": {"quote": "x"}}, {"extra_quotes": ["text"]},
                    {"extra_quotes": [{"quote": 5}]}, {"extra_quotes": [{"raw": "raw/a.html"}]}):
            for raw in (True, False):
                with self.subTest(row=row, raw=raw):
                    self.assertEqual(self.run_it(raw=raw, **row)[0], 2)

    def test_numbers_keep_their_meaning(self):
        text = "the average change for this group was {} points"
        for page, quote in (("3.5", "35"), ("35", "3.5"), ("-5", "5"), ("5", "-5"), ("192", "92"), ("5%", "5"),
                            ("5", "5%"), ("3 5", "35"), ("3.55", "3.5"), ("1,234", "1.234")):
            with self.subTest(page=page, quote=quote):
                self.assertEqual(self.run_it(page=text.format(page), passage=text.format(quote))[0], 2)
        for page, quote in (("1,234", "1234"), ("5 %", "5%"), ("\u22125", "-5"), ("3.5", "3.5")):
            with self.subTest(page=page, quote=quote):
                self.assertEqual(self.run_it(page=text.format(page), passage=text.format(quote))[0], 0)
        for page, quote in (("a total of 192 issues here", "92 issues here"), ("it rose by exactly 3.55", "it rose by exactly 3.5")):
            with self.subTest(page=page, quote=quote):
                self.assertEqual(self.run_it(page=page, passage=quote)[0], 2)

    def test_short_quote_must_name_its_page(self):
        self.assertIn("too short", self.run_it(q2="36 came")[1])
        named = lambda q, raw: self.run_it(extra_quotes=[{"quote": q, "raw": raw}])[0]
        self.assertEqual(named("36", "raw/a.html"), 0)
        self.assertEqual(named("37", "raw/a.html"), 2)
        self.assertEqual(named("36", "raw/none.html"), 2)

    def test_number_without_a_quote_is_listed(self):
        code, out = self.run_it("It was 36 of 192, or 19% [1].")
        self.assertEqual(code, 0)
        self.assertIn("no stored quote has 19", out)
        self.assertNotIn("no stored quote has", self.run_it("It was 19% [1].", computed="36 of 192 is 19%")[1])
        self.assertNotIn("no stored quote has", self.run_it("In May 2020 [1].", dates={"pub": "2020-05"})[1])


if __name__ == "__main__":
    unittest.main()
