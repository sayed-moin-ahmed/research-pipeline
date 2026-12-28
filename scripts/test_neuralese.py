#!/usr/bin/env python3
"""Run: python3 scripts/test_neuralese.py"""
import unittest

import neuralese as nz

ROW = {"id": 7, "claim": "A claim.", "passage": "A quote.", "url": "https://example.org/a",
       "dates": {"pub": "2026-01", "retrieved": "2026-12-28"}, "independence": "vendor",
       "confidence": "medium", "status": "single-source", "fetch_path": "webfetch",
       "adversarial": {"refuter": "UNSUPPORTED", "by": "worker"}}


def note(*fields, status="~1"):
    return "\n".join(["NZ1", "S1 https://example.org/a", "C1 S1", "t A claim.", "q A quote.",
                      f"s {status}", *fields])


class RoundTrip(unittest.TestCase):
    def same(self, *rows):
        self.assertEqual(nz.decode(nz.encode(list(rows))), list(rows))

    def test_normal_and_shared_source(self):
        second = dict(ROW, id=8, claim="Other.", confidence="high - because of X")
        self.same(ROW, second)
        self.assertEqual(nz.encode([ROW, second]).count("https://example.org/a"), 1)

    def test_awkward_text(self):
        for text in ("two\nlines", "\\n literal", "C:\\new\\~x", "~h", "\\~h", "", "  padded  ",
                     "C1 S1", "\r\n", "tab\there", "\u2028 sep", "\\"):
            self.same(dict(ROW, passage=text, confidence=text))

    def test_unknown_and_odd_fields(self):
        self.same(dict(ROW, thread="x", urls=["a", "b"], note=None, dates={"other": 1}, adversarial={}))
        self.same({"claim": "no url or id"}, dict(ROW, id="L3", url=""), dict(ROW, url=None, id=True))

    def test_legend_example_decodes(self):
        example = nz.LEGEND.split("Example:\n")[1]
        merged, added, _ = nz.merge([], [("legend", example)])
        self.assertEqual((added, merged[0]["fetch_path"]), (1, "webfetch"))


class Merge(unittest.TestCase):
    def test_ids_continue_and_duplicates_skip(self):
        fresh = note().replace("A claim.", "New claim.")
        merged, added, skipped = nz.merge([ROW], [("a", note()), ("b", fresh)])
        self.assertEqual((added, skipped, [r["id"] for r in merged]), (1, 1, [7, 8]))

    def test_origin_is_stamped(self):
        self.assertEqual(nz.merge([], [("w", note())])[0][0]["adversarial"], {"by": "worker"})

    def test_harmless_slips_are_read(self):
        row = nz.merge([], [("w", note('c ~h on price, ~m on "fit"', "+q2 The course uses Python.",
                                       "+edition 2nd edition", "+year 2020"))])[0][0]
        self.assertEqual(row["confidence"], 'high on price, medium on "fit"')
        self.assertEqual((row["q2"], row["edition"], row["year"]),
                         ("The course uses Python.", "2nd edition", 2020))

    def test_bad_notes_are_rejected(self):
        bad = {"worker verified": note(status="~v"), "case dodge": note(status="Verified"),
               "space dodge": note(status="verified "), "json dodge": note('+status ["verified"]'),
               "override dodge": note('+status "verified"'), "unquoted dodge": note("+status verified"),
               "unquoted lead": note("+adversarial lead"), "unknown value + reason": note("c ~q because"),
               "status + reason": note(status="~1 mostly"), "half-open quote": note('+k "half'), "posing as lead": note("xb ~l"),
               "sweep not a dict": note('+adversarial "lead"'), "list as url": note('+url ["x"]'),
               "unknown code": note("zz hi"),
               "unknown value": note("c ~q"), "repeated field": note("t again"),
               "bad json": note("+k {"), "no header": note()[4:],
               "undefined source": note().replace("C1 S1", "C1 S9"),
               "no passage": note().replace("q A quote.\n", "")}
        for label, text in bad.items():
            with self.subTest(label), self.assertRaises(nz.NoteError):
                nz.merge([], [("w", text)])


if __name__ == "__main__":
    unittest.main()
