#!/usr/bin/env python3
"""neuralese.py — compact worker -> lead handoff for claim-ledger rows ("NZ1" notes).

WHAT IT IS (and is not)
    Real neuralese is reasoning held in a model's internal vectors. A skill cannot produce or read that.
    This is a small, documented shorthand that borrows the idea: agents hand over dense notes, and a
    deterministic decoder turns them back into plain ledger.json. No field is ever dropped or paraphrased.

FORMAT — one "<code> <value>" per line; run `neuralese.py legend` for the text a worker is given.
    S1 <url>       a source. Field lines under it are shared by every claim that points at it.
    C1 S1          a claim from source S1. Field lines under it belong to that claim and win over S1's.
    +key <json>    any field that has no short code.
    Values are verbatim. Only backslash and newline are escaped (\\\\ and \\n). ~x is a coded value.

USAGE
    neuralese.py legend                               # paste into a worker prompt
    neuralese.py decode a.nz b.nz --into ledger.json  # workers' notes -> new rows, fresh ids
    neuralese.py encode ledger.json                   # ledger -> notes (stdout)
    neuralese.py check  ledger.json                   # prove lossless round trip + show size
    Exit 0 = ok. Exit 2 = bad notes or lossy round trip. Exit 1 = usage/IO error.
"""
import argparse
import json
import os
import re
import sys

HEADER = "NZ1"
FIELDS = {  # code -> path inside a ledger row
    "t": ("claim",), "q": ("passage",), "i": ("independence",), "c": ("confidence",),
    "s": ("status",), "f": ("fetch_path",),
    "dp": ("dates", "pub"), "dd": ("dates", "period"), "dr": ("dates", "retrieved"),
    "xr": ("adversarial", "refuter"), "xm": ("adversarial", "method"),
    "xp": ("adversarial", "provenance"), "xb": ("adversarial", "by"),
}
CODES = {path: code for code, path in FIELDS.items()}
VALUES = {  # code -> {short: full}; used only on an exact match
    "c": {"h": "high", "m": "medium", "l": "low"},
    "s": {"v": "verified", "1": "single-source", "x": "contested", "u": "unverified"},
    "f": {"w": "webfetch", "fs": "firecrawl-scrape", "fp": "firecrawl-parse",
          "rp": "read-paper", "a": "abstract-only"},
    "xb": {"w": "worker", "l": "lead"},
}
for _code in ("xr", "xm", "xp"):
    VALUES[_code] = {"u": "UNSUPPORTED"}
REQUIRED = ("claim", "passage", "url")
WORKER_STATUS = (None, "single-source", "contested", "unverified")  # allowlist: promotion is the lead's

LEGEND = """\
Return your rows as NZ1 notes, not prose. First line: NZ1. Then one "<code> <value>" per line.
S1 <url>    a source; put fields shared by all its claims under it (dp dd dr i f)
C1 S1       a claim from source S1; put its own fields under it
t claim, one sentence | q exact quote from the page | i who produced it (vendor/funded/syndicated?)
dp published | dd data period | dr retrieved | c confidence: ~h ~m ~l; a reason may follow (c ~m small sample)
s status: ~1 single-source ~x contested ~u unverified (only the lead may set verified)
f fetched by: ~w webfetch ~fs firecrawl-scrape ~fp firecrawl-parse ~rp read-paper ~a abstract-only,
  or the tool's name in words (curl)
xr refuter | xm methodologist | xp provenance auditor: your own sweep of this claim. Write the finding, or
  what you checked if nothing contradicts it. ~u here means UNSUPPORTED: a doubt with no evidence
Undated living docs: leave dp out, add +version "<version>". Two versions of one page are one source.
+name <json>  any other field. Put text in double quotes: +version "2nd edition"
Compress the labels, never the content: t, q, i and x* stay full plain sentences. Keep q verbatim, on one
line; write a line break as \\n and a backslash as \\\\. Invent no new codes.
Example:
NZ1
S1 https://example.org/report
dp 2026-03
i vendor benchmark
f ~w
C1 S1
t Index rebuilds took 4 hours at 2 TB.
q A full rebuild of the 2 TB index completed in 4 hours.
c ~m
s ~1
xr Searched for faster rebuild figures at this size; found none."""


class NoteError(ValueError):
    pass


def esc(text):
    text = text.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
    return "\\" + text if text.startswith("~") else text


def unesc(text):
    if text.startswith("\\~"):
        text = text[1:]
    return re.sub(r"\\([\\nr])", lambda m: {"\\": "\\", "n": "\n", "r": "\r"}[m.group(1)], text)


def flatten(row):
    """Row -> {line code: line value}. Anything without a short code becomes a +key JSON line."""
    out = {}
    for key, value in row.items():
        subs = {(key, k): v for k, v in value.items()} if isinstance(value, dict) and value else {(key,): value}
        if all(path in CODES and isinstance(v, str) for path, v in subs.items()):
            for path, v in subs.items():
                code = CODES[path]
                short = {full: s for s, full in VALUES.get(code, {}).items()}.get(v)
                out[code] = "~" + short if short else esc(v)
        else:
            out["+" + key] = json.dumps(value, ensure_ascii=False)
    return out


def encode(rows):
    flat = []
    for row in rows:
        rest = dict(row)
        url = rest.pop("url", None)
        if not isinstance(url, str) or not url or re.search(r"\s", url):
            if "url" in row:
                rest["url"] = url  # odd url: keep it as a +url line
            url = None
        row_id = rest.pop("id", None)
        if type(row_id) is not int or row_id < 0:
            if "id" in row:
                rest["id"] = row_id
            row_id = None
        flat.append((url, row_id, flatten(rest)))

    by_url = {}
    for url, _, fields in flat:
        if url:
            by_url.setdefault(url, []).append(fields)
    shared = {url: {k: v for k, v in group[0].items() if all(f.get(k) == v for f in group)}
              if len(group) > 1 else {} for url, group in by_url.items()}

    lines, source_no = [HEADER], {}
    for url, row_id, fields in flat:
        if url and url not in source_no:
            source_no[url] = len(source_no) + 1
            lines.append(f"S{source_no[url]} {url}")
            lines += [f"{k} {v}" for k, v in shared[url].items()]
        lines.append(f"C{'' if row_id is None else row_id} {'S%d' % source_no[url] if url else '-'}")
        lines += [f"{k} {v}" for k, v in fields.items() if not (url and k in shared[url])]
    return "\n".join(lines) + "\n"


def put(row, code, value, where):
    if code.startswith("+"):
        try:
            row[code[1:]] = json.loads(value)
        except ValueError as e:
            # Forgotten quote marks around plain text are harmless: keep the text as it is. Anything that
            # starts like JSON ({ [ " -) is broken JSON, and guessing at it could change its meaning.
            if not value[:1].isalnum():
                raise NoteError(f"{where}: {code} needs a JSON value ({e})")
            row[code[1:]] = value
        return
    if code not in FIELDS:
        raise NoteError(f"{where}: unknown code '{code}'")
    if code == "c" and re.match(r"~[hml]\s+\S", value):  # "~h on price, ~m on fit": a rating plus its reason
        value = re.sub(r"~([hml])\b", lambda m: VALUES["c"][m.group(1)], value)
    elif value.startswith("~"):
        full = VALUES.get(code, {}).get(value[1:])
        if full is None:
            raise NoteError(f"{where}: '{value}' is not a known value for '{code}'")
        value = full
    else:
        value = unesc(value)
    path = FIELDS[code]
    if len(path) == 1:
        row[path[0]] = value
    else:
        row.setdefault(path[0], {})[path[1]] = value


def decode(text, name="notes"):
    lines = text.split("\n")
    if lines[0].strip() != HEADER:
        raise NoteError(f"{name}:1: first line must be {HEADER}")
    sources, claims, current = {}, [], None
    for number, line in enumerate(lines[1:], 2):
        where = f"{name}:{number}"
        if not line.strip():
            continue
        code, _, value = line.partition(" ")
        if re.fullmatch(r"S\d+", code):
            if code in sources:
                raise NoteError(f"{where}: {code} is defined twice")
            if not value.strip():
                raise NoteError(f"{where}: {code} has no url")
            current = []
            sources[code] = (value.strip(), current)
        elif re.fullmatch(r"C\d*", code):
            ref = value.strip()
            if ref != "-" and ref not in sources:
                raise NoteError(f"{where}: {code} points at undefined source '{ref}'")
            current = []
            claims.append((code[1:], ref, current))
        elif current is None:
            raise NoteError(f"{where}: field line before any S or C line")
        else:
            if any(code == seen for seen, _, _ in current):
                raise NoteError(f"{where}: '{code}' appears twice in one record")
            current.append((code, value, where))

    rows = []
    for row_id, ref, own in claims:
        row = {}
        if row_id:
            row["id"] = int(row_id)
        inherited = []
        if ref != "-":
            row["url"], inherited = sources[ref]
        for item in inherited + own:
            put(row, *item)
        rows.append(row)
    return rows


def merge(existing, files):
    """Add workers' rows to a ledger with fresh ids, so ids already cited never move."""
    merged = list(existing)
    seen = {(r.get("url"), r.get("claim")) for r in existing}
    next_id = max([r["id"] for r in existing if type(r.get("id")) is int], default=0) + 1
    added = skipped = 0
    for name, text in files:
        for index, row in enumerate(decode(text, name), 1):
            missing = [k for k in REQUIRED if not isinstance(row.get(k), str) or not row[k].strip()]
            if missing:
                raise NoteError(f"{name}: claim {index} has no text for {', '.join(missing)}")
            if row.get("status") not in WORKER_STATUS:
                raise NoteError(f"{name}: claim {index} has status {row['status']!r}; a worker may only use "
                                "single-source, contested or unverified")
            sweep = row.setdefault("adversarial", {})
            if not isinstance(sweep, dict) or sweep.get("by", "worker") != "worker":
                raise NoteError(f"{name}: claim {index} claims its sweep was not run by the worker")
            sweep["by"] = "worker"  # known from where the notes came from, not from what they say
            if (row["url"], row["claim"]) in seen:
                skipped += 1
                continue
            seen.add((row["url"], row["claim"]))
            row["id"] = next_id
            next_id += 1
            added += 1
            merged.append(row)
    return merged, added, skipped


def plain(rows):
    """The same rows in the long 'label: value' form, as the fair size baseline."""
    blocks = []
    for row in rows:
        blocks.append("\n".join(
            f"{k}: " + ("; ".join(f"{a}={b}" for a, b in v.items()) if isinstance(v, dict) else str(v))
            for k, v in row.items()))
    return "\n\n".join(blocks)


def counter():
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return (lambda s: len(enc.encode(s, disallowed_special=()))), "cl100k tokens, not Claude's tokenizer"
    except Exception:
        return (lambda s: len(s) // 4), "rough estimate, characters / 4"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def load(path):
    data = json.loads(read(path))
    if not isinstance(data, list):
        raise OSError(f"{path} must hold a JSON list of rows")
    return data


def main():
    ap = argparse.ArgumentParser(description="compact worker -> lead handoff notes")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("legend")
    for cmd in ("encode", "check"):
        sub.add_parser(cmd).add_argument("ledger")
    dec = sub.add_parser("decode")
    dec.add_argument("notes", nargs="+")
    dec.add_argument("--into", help="ledger.json to create or extend; without it rows go to stdout")
    a = ap.parse_args()
    try:
        if a.cmd == "legend":
            print(LEGEND)
        elif a.cmd == "encode":
            sys.stdout.write(encode(load(a.ledger)))
        elif a.cmd == "check":
            rows = load(a.ledger)
            notes = encode(rows)
            if decode(notes) != rows:
                raise NoteError(f"LOSSY round trip: {a.ledger}")
            count, unit = counter()
            before, after = count(plain(rows)), count(notes)
            print(f"LOSSLESS {len(rows)} rows | plain {before} -> notes {after} "
                  f"({100 * (after - before) / max(before, 1):+.1f}%) | legend {count(LEGEND)} per worker | {unit}")
        else:
            existing = load(a.into) if a.into and os.path.exists(a.into) else []
            merged, added, skipped = merge(existing, [(p, read(p)) for p in a.notes])
            text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
            if a.into:
                with open(a.into + ".tmp", "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(a.into + ".tmp", a.into)
                print(f"added {added}, skipped {skipped} duplicate(s), ledger now {len(merged)} rows")
            else:
                sys.stdout.write(text)
    except NoteError as e:
        print(f"FAIL {e}", file=sys.stderr)
        sys.exit(2)
    except (OSError, ValueError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
