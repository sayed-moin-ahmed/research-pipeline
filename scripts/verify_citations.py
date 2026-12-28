#!/usr/bin/env python3
"""verify_citations.py — mechanical report <-> claim-ledger consistency check.

WHAT IT HONESTLY DOES (and does not)
    A skill cannot see the WebFetch calls a subagent made, so this does NOT prove a URL was fetched.
    What it CAN do — and what stops most "citation theater" — is check that the finished report is
    internally consistent with the claim ledger the run built:

      1. Every URL cited in the report appears in the ledger.       (no invented sources)
      2. Every ledger row backing a citation has a non-empty passage. (no empty-evidence rows)
      3. Report URLs are well-formed http(s).                        (no obvious junk)
      4. With --raw DIR: every stored quote is in a saved page.      (no invented or edited quotes)
      5. Numbers on a cited line appear in a stored quote.           (listed as CHECK, not a failure)
      6. (Optional, --check-http) each cited URL is reachable now.   (catches typos/dead links;
                                                                       NOT proof it was read)

    Exit 0 = consistent. Exit 2 = problems found (printed). Exit 1 = usage/IO error.
    CHECK lines need a human look: store the missing quote, record the sum, or soften the sentence.
    This is a guardrail, not a guarantee — see references/evidence-standards.md "Known limitations".

LEDGER FORMAT (ledger.json): a JSON list of rows, each with at least {"url": "...", "passage": "..."}.
    More quotes: "q2", "quote2", ... or "extra_quotes": [{"quote": "...", "raw": "raw/page.html"}].
    A number you worked out yourself: "computed": "36 of 192 is 19%".
USAGE
    verify_citations.py --report report.md --ledger ledger.json [--raw raw/] [--check-http] [--timeout 15]
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher

URL_RE = re.compile(r'https?://[^\s)\]<>"]+')
NUMBER_RE = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?')
QUOTE_KEY = re.compile(r"passage|(?:q|quote)\d*")
# Marks that survive squash(), so that 3.5, -5, 5% and "3 5" stay different from 35 and 5.
POINT, MINUS, PERCENT, GAP = "\ue000\ue001\ue002\ue003"
TOKEN_RE = re.compile(f"{MINUS}?\\d+(?:{POINT}\\d+)*{PERCENT}?")
SHORT = 12  # a shorter quote matches by accident, so it must name its page
NEAR = 0.9


def report_urls(text):
    # strip trailing punctuation that markdown commonly appends
    return sorted({u.rstrip('.,;') for u in URL_RE.findall(text)})


def load_ledger(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise ValueError("ledger.json must be a JSON list of rows")
    return data


def http_ok(url, timeout):
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "Mozilla/5.0 (research-pipeline verifier)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 400
    except Exception:
        # some servers reject HEAD; try a light GET
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return 200 <= r.status < 400
        except Exception:
            return False


def quotes(row):
    """[(field, text, page or None)] for every stored quote of a row."""
    found = [(k, row[k], None) for k in row if QUOTE_KEY.fullmatch(k) and isinstance(row[k], str)]
    extras = row.get("extra_quotes")
    for extra in extras if isinstance(extras, list) else []:
        if isinstance(extra, dict) and isinstance(extra.get("quote"), str):
            found.append(("extra_quotes", extra["quote"], extra.get("raw")))
    return found


def bad_shapes(ledger):
    """Quote fields of the wrong type. quotes() cannot read them, so they must fail, not vanish."""
    problems = []
    for row in ledger:
        label = f"row {row.get('id', '?')}"
        problems += [f"{label}: {k} must be text" for k in row
                     if QUOTE_KEY.fullmatch(k) and not isinstance(row[k], str)]
        extras = row.get("extra_quotes", [])
        if not isinstance(extras, list):
            problems.append(f"{label}: extra_quotes must be a list")
        elif not all(isinstance(e, dict) and isinstance(e.get("quote"), str) for e in extras):
            problems.append(f"{label}: every extra_quotes entry needs a text 'quote'")
    return problems


def squash(text):
    """Letters and numbers only, so line breaks, curly quotes and spacing cannot hide a match."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    text = re.sub(r"(?<=\d)\.(?=\d)", POINT, text)
    text = re.sub(r"(?<![\w)\]])(?<!\d )[-\u2212](?=\.?\d)", MINUS, text)
    text = re.sub(r"(?<=\d)\s*%", PERCENT, text)
    text = re.sub(rf"(?<=[\d{PERCENT}])[^\w{POINT}{MINUS}{PERCENT}]+(?=[\d{MINUS}])", GAP, text)
    return re.sub(rf"[^\w{POINT}{MINUS}{PERCENT}{GAP}]|_", "", text)


def contains(piece, text):
    """True if text holds piece without cutting a number in half at either end."""
    at = text.find(piece)
    while at >= 0:
        before, after = text[at - 1:at], text[at + len(piece):at + len(piece) + 1]
        cut_left = piece[0].isdigit() and before and (before.isdigit() or before in POINT + MINUS)
        cut_right = piece[-1].isdigit() and after and (after.isdigit() or after in POINT + PERCENT)
        if not cut_left and not cut_right:
            return True
        at = text.find(piece, at + 1)
    return False


def page_texts(path):
    """A saved page in the few readings a quote may match."""
    if path.lower().endswith(".pdf"):
        texts = []
        for mode in ([], ["-raw"]):
            out = subprocess.run(["pdftotext", *mode, path, "-"], capture_output=True, timeout=60)
            texts.append(out.stdout.decode("utf-8", "ignore"))
        texts += [re.sub(r"(?m)^\s*\d+\s*$", "", t) for t in texts]  # page numbers inside a sentence
    else:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
        text = html.unescape(html.unescape(text.replace("\\n", "\n")))
        texts = [text, re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text))]
    return list({squash(t) for t in texts})


def load_pages(folder):
    paths = [os.path.join(d, f) for d, _, files in os.walk(folder) for f in files
             if not f.lower().endswith((".zip", ".png", ".jpg", ".jpeg", ".gif"))]
    def one(path):
        try:
            return page_texts(path)
        except (OSError, subprocess.SubprocessError) as e:
            return e
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(paths, pool.map(one, paths)))
    unread = [f"{p}: {v}" for p, v in got.items() if isinstance(v, Exception)]
    return {os.path.realpath(p): v for p, v in got.items() if not isinstance(v, Exception)}, unread


def nearness(piece, texts):
    """Best similarity of a piece to a stretch of the pages that holds the same numbers."""
    best, wanted = 0.0, set(TOKEN_RE.findall(piece))
    for start in range(0, max(len(piece) - 11, 1), max(len(piece) // 12, 1)):
        chunk = piece[start:start + 12]
        for text in texts:
            at = text.find(chunk)
            if at >= 0:
                low, high = max(at - start, 0), at - start + len(piece)
                window = text[low:high]
                whole = {m.group() for m in TOKEN_RE.finditer(text, max(low - 20, 0), high + 20)}
                if wanted <= whole:  # a changed number is never a near match
                    best = max(best, SequenceMatcher(None, piece, window, autojunk=False).ratio())
    return best


def check_quotes(ledger, pages, ledger_dir):
    """(number checked, problems, notes)"""
    everything = [t for texts in pages.values() for t in texts]
    total, problems, notes = 0, [], []
    for row in ledger:
        for field, quote, page in quotes(row):
            total += 1
            label = f"row {row.get('id', '?')} {field}: \"{' '.join(quote.split())[:90]}\""
            texts = everything
            if page is not None:
                texts = pages.get(os.path.realpath(os.path.join(ledger_dir, str(page))))
                if texts is None:
                    problems.append(f"named page not among the saved pages ({page}): {label}")
                    continue
            pieces = [p for p in (squash(p) for p in re.split(r"\.\.\.|…|\[[^\]]*\]", quote)) if p]
            if not pieces:
                problems.append(f"quote has no text to check: {label}")
                continue
            if page is None and max(map(len, pieces)) < SHORT:
                notes.append(f"quote too short to check without naming its page: {label}")
                continue
            missing = [p for p in pieces if not any(contains(p, t) for t in texts)]
            if not missing:
                continue
            if all(len(p) >= SHORT and nearness(p, texts) >= NEAR for p in missing):
                notes.append(f"near match only, compare by eye: {label}")
            else:
                problems.append(f"quote not found in the saved pages: {label}")
    return total, problems, notes


def numbers(text):
    return {n.replace(",", "") for n in NUMBER_RE.findall(text)}


def check_numbers(report, by_url):
    """Numbers on a line citing [n] that no stored quote, date or 'computed' note of source n contains."""
    sources = {}
    for m in re.finditer(r"(?m)^\s*\[(\d+)\]:?\s(.*)$", report):
        urls = report_urls(m.group(2))
        if urls:
            sources[m.group(1)] = urls[-1]
    notes = []
    for number, line in enumerate(report.splitlines(), 1):
        if re.match(r"\s*\[\d+\]:?\s", line):
            continue
        cited = [sources[n] for n in re.findall(r"\[(\d+)\]", line) if n in sources]
        cited += [u for u in report_urls(line) if u in by_url]
        if not cited:
            continue
        plain = re.sub(r"^\s*\d+[.)]\s", "", URL_RE.sub(" ", re.sub(r"\[\d+\]|`[^`]*`", " ", line)))
        # one-digit counts are too common to be worth a line; decimals and percentages are kept
        wanted = {n for n in numbers(plain) if len(n) > 1 or re.search(rf"(?<![\w.]){n}\s?%", plain)}
        have = set()
        for row in (r for u in cited for r in by_url.get(u, [])):
            have |= numbers(" ".join(q for _, q, _ in quotes(row)))
            have |= numbers(str(row.get("computed", "")) + " " +
                            re.sub(r"-0?", " ", json.dumps(row.get("dates", ""))))
        lost = sorted(wanted - have, key=float)
        if lost:
            notes.append(f"line {number}: no stored quote has {', '.join(lost)} | {line.strip()[:90]}")
    return notes


def main():
    ap = argparse.ArgumentParser(description="report <-> ledger citation consistency check")
    ap.add_argument("--report", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--raw", help="folder of saved source pages; checks every stored quote against them")
    ap.add_argument("--check-http", action="store_true", help="also check each cited URL is reachable")
    ap.add_argument("--timeout", type=int, default=15)
    a = ap.parse_args()

    try:
        with open(a.report, encoding="utf-8") as f:
            text = f.read()
        ledger = load_ledger(a.ledger)
        if a.raw and not os.path.isdir(a.raw):
            raise ValueError(f"--raw is not a folder: {a.raw}")
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    by_url = {}
    for row in ledger:
        u = str(row.get("url") or "").rstrip('.,;')
        if u:
            by_url.setdefault(u, []).append(row)

    problems, notes = bad_shapes(ledger), []
    rurls = report_urls(text)
    if not rurls:
        problems.append("report contains no cited URLs at all")

    for u in rurls:
        if not re.match(r'https?://\S+\.\S+', u):
            problems.append(f"malformed URL cited: {u}")
        elif u not in by_url:
            problems.append(f"cited URL not in ledger (possible fabrication): {u}")
        elif not any(isinstance(r.get("passage"), str) and r["passage"].strip() for r in by_url[u]):
            problems.append(f"cited URL has empty ledger passage (no real evidence): {u}")

    if a.raw:
        pages, unread = load_pages(a.raw)
        total, bad, near = check_quotes(ledger, pages, os.path.dirname(os.path.abspath(a.ledger)))
        problems += bad
        notes += near + [f"saved page could not be read, {u}" for u in unread]
        quote_line = f"{total} checked against {len(pages)} saved pages"
    else:
        quote_line = "NOT checked (give --raw)"
    notes += check_numbers(text, by_url)

    if a.check_http:
        for u in rurls:
            if re.match(r'https?://\S+\.\S+', u) and not http_ok(u, a.timeout):
                problems.append(f"cited URL not reachable (dead/typo/blocked): {u}")

    print(f"report URLs: {len(rurls)} | ledger URLs: {len(by_url)} | quotes: {quote_line} | "
          f"http-checked: {a.check_http}")
    if notes:
        print(f"\nCHECK — {len(notes)} item(s) need a look:")
        for n in notes:
            print(f"  - {n}")
    if problems:
        print(f"\nFAIL — {len(problems)} problem(s):")
        for p in problems:
            print(f"  - {p}")
        sys.exit(2)
    print("\nPASS — every cited URL maps to a ledger row with a real passage"
          + (", and no stored quote is missing from the saved pages." if a.raw else "."))
    sys.exit(0)


if __name__ == "__main__":
    main()
