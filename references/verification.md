# research-pipeline — verification protocol

Verification is what makes this a *research* pipeline and not a summarizer. Spend the effort on the
**load-bearing claims** — the ones the conclusion rests on. A decorative background fact doesn't need a
skeptic; the number your recommendation hinges on does. All verification runs against the **claim ledger**
(see `playbook.md`): `claim | quoted passage | URL | date(s) | independence | status`.

Order of trust, strongest first: **(1) source-grounded** → **(2) adversarial** → **(3) cross-model**.
The first is primary and non-negotiable; the third is a cheap adjunct, not proof.

## Check 1 — Source-grounded (always; this is the real gate)

For each load-bearing claim:

1. **Did you actually fetch the page?** If the passage came from a search-result snippet and you never
   opened the page, that is not a citation — open it or mark the claim `unverified`. This is the single
   most common failure and the reason the ledger stores a *quoted passage*, not a paraphrase.
2. **Does the passage actually support the claim?** Re-read it. "Real URL but irrelevant passage" is a
   citation that lies. The quote in the ledger must contain the fact the claim asserts.
3. **Is the source *metadata* right?** Take the author, venue, and year from the **page itself**, not from
   memory — a correct URL with correct numbers but a wrong author name is a real, common defect (e.g.
   crediting a study to the wrong first author). Confirm the byline on the page.
4. **Is the support independent?** See below.

Set the ledger `status`: `verified` (≥2 independent sources, passages check out), `single-source`,
`contested`, or `unverified`. A claim that can't reach at least `single-source` with a real passage does
not appear as a sourced statement in the report.

These four are the **only** ledger statuses — the skeptic's verdicts (Check 2) map onto them rather than
adding new ones: `holds` keeps the existing status, `weakened` → **`contested`** (the claim stands but
carries a stated caveat), `refuted` → the claim is removed or inverted. If you find yourself wanting a
fifth status, you are recording a *verdict*, not a *status*; put it in the caveat text.

### What "independent" means (not just "two URLs")

Two links are **not** independent if they trace to the same origin — same wire story, same press
release, same underlying paper or dataset, same author, same funder. Modern web content syndicates
heavily, so three blogs repeating one press release is **one** source, not three. Dedupe by **canonical
origin**: trace each claim to where the information was first produced and count origins, not URLs. When
a whole cluster of sources cites one study, treat the study as the source and read *it*. Flag when key
sources share funding or authorship (especially vendor benchmarks — the vendor's own numbers are
evidence about the vendor, not a neutral finding).

### Temporal check — which date?

"Source date" is ambiguous and the ambiguity causes errors. For each source record what's relevant:
**publication date**, the **event/data-period** it describes, and **last-updated**. A 2021 article and a
2025 article can silently "corroborate" a claim about 2026 that neither actually supports. For
fast-moving topics, anchor claims to an explicit **"as of <date>"** and flag stale sources rather than
blending them.

## Check 2 — Adversarial personas (Standard tier and up, on top claims)

*Why personas rather than one generic skeptic:* by this stage you have already read the sources and
built the ledger, so you share a mental model with the findings you are now checking — the **self-review
trap**. A single "be skeptical" prompt inherits that model and returns `holds` on everything. Distinct
personas break it because each has a *different definition of "wrong"*: one hunts contrary facts, one
attacks how the evidence was produced, one attacks who produced it. Adapted from the `adversarial-reviewer`
skill (ekreloff, v2.9.0, MIT — `github.com/alirezarezvani/claude-skills`), with its code-review severity
ladder deliberately **not** ported (see "Mapping persona output" below).

**Tier gate:** Standard → Persona 1 (Refuter) on the top 3–5 load-bearing claims. Deep / high-stakes /
any claim already `contested` → the full three-persona panel. Deep + high stakes may also run several
Refuters on the same claim and take the majority.

Every persona must go *find things*. A persona that only reasons in the abstract is performative — its
output does not touch the ledger.

### Persona 1 — The Refuter ("this claim is false")

```
Try to REFUTE this claim: "<claim>" (currently supported by: <quoted passage + source>).
Search for and FETCH disconfirming evidence: contrary primary sources, more recent data that overturns
it, or context that changes its meaning. Do not argue from reasoning alone — cite what you found (with
URLs and quoted passages).
Return: verdict (holds | weakened | refuted), the strongest counter-evidence (source + passage), and
what would have to be true for the original claim to stand.
```

### Persona 2 — The Methodologist ("the number is real but it doesn't mean what you think")

Attacks how the evidence was *produced*, not whether a contrary source exists. Read the method section,
not the abstract or the press release.

```
Attack the METHOD behind this claim: "<claim>" (support: <quoted passage + source>).
Open the underlying study/report/filing and check: sample size and selection, baseline or control group,
what exactly was measured vs. what the claim asserts, the time window (cherry-picked?), absolute vs.
relative figures, correlation asserted as causation, and whether the population studied matches the
population the claim generalises to. Use the domain's evidence ladder in `evidence-standards.md`.
Return: verdict (holds | weakened | refuted) + the specific methodological defect with a quoted passage.
```

### Persona 3 — The Provenance Auditor ("your two sources are one source")

Attacks *who* produced the evidence and whether the corroboration is real. This persona operates the
independence rules already defined above in **"What 'independent' means"** and the dates in
**"Temporal check"** — it does not restate them, it enforces them.

```
Audit the PROVENANCE of this claim: "<claim>" (support: <sources + passages>).
Trace every cited source to its canonical origin: same wire story, press release, dataset, author, or
funder? Count origins, not URLs. Flag vendor/advocacy self-reporting, undisclosed funding, and any
"corroboration" that is syndication. Check each source's publication date vs. the event/data period the
claim describes.
Return: verdict (holds | weakened | refuted), the true independent-origin count, and the collapse chain
if multiple sources reduce to one.
```

### Mapping persona output onto the ledger

The ledger still has exactly **four** statuses. Persona output is a *verdict*; this is how verdicts map —
do not introduce a parallel severity scale:

| Persona result | Ledger effect |
|---|---|
| All personas `holds` | `status` unchanged |
| One persona `weakened`, **evidence-backed** | → `contested`; state the caveat *on the claim*, record the counter-source next to the supporting one |
| **2+ personas independently flag the same claim** | Re-open the primary source yourself (escalate one tier, once). If it still doesn't resolve → `contested` with the caveat stated inline, or drop the claim |
| Any persona `refuted` with well-sourced counter-evidence | Remove the claim, or invert it |
| Finding with **no fetched source + quoted passage** | Does **not** change `status` — see below |
| **Same persona, worker sweep + lead pass** (`adversarial.by` = `worker` and `lead`) | **One** finding, not two. Does not satisfy the "2+ personas" row above |

**Why that last row exists.** Since stage 3 workers now run the panel on their own rows
(`playbook.md` → "Shared research brief"), the same Refuter prompt fires twice on one claim — once in the
worker, once here. That is a repeated measurement, not corroboration: same persona, same definition of
"wrong", and the worker's run is *not* independent of the findings it chose to report. Count it once. The
"2+ personas" escalation needs **different personas**, or the same persona on genuinely different sources.

### No free pass — but no manufactured findings either

Each persona **must return something**: a finding, or — if the claim genuinely survives — the single
**most fragile assumption** it rests on. "Nothing to report" means the persona didn't look hard enough
and must run again.

That obligation is deliberately **decoupled** from the ledger. Only an **evidence-backed** finding (a
URL you fetched plus the quoted passage that shows the defect) may mutate `status`. A fragile-assumption
note carries no source, so it never downgrades a claim — it flows into the report's **confidence &
caveats** section instead. Conflating the two is how good claims drift to `contested` under a quota.

And do not hedge the findings you *do* have: "this might possibly be slightly outdated" is not a finding.
"The 41% figure is from a 2021 vendor survey (n=180, self-selected); the claim generalises it to 2026
enterprise adoption" is.

## Check 3 — Cross-model (Deep tier, or when the user asks to "revalidate across vendors")

Different vendors' models fail differently, so a non-Claude model can catch a Claude-specific
hallucination. Useful — but **be honest about what it is**: the other model re-reads your *claims
digest*, it does **not** re-scrape the live web. So agreement means "this reads as internally
consistent / not obviously hallucinated to another model", **not** "this is independently confirmed
true". If your Stage-3 digest carried a syndicated error in, cross-model will happily rubber-stamp it.
It is a cheap hallucination-smell check layered on top of real source-grounded verification — never a
substitute for it.

Prefer the `triangulate` skill if available (it wraps this and reconciles via `advisor()`). Otherwise
run the two most reliable CLIs **in parallel**, with a timeout, stdin closed, and graceful fallback:

```bash
# Build a compact numbered claims digest (claim + its source + the quoted passage), then:
# Build a compact numbered claims digest (claim + its source + the quoted passage) into $D, then:
timeout 420 codex exec --skip-git-repo-check --sandbox read-only -o /tmp/rp-codex.md "$D" </dev/null >/dev/null 2>&1
cat /tmp/rp-codex.md

timeout 420 agy --output-format stream-json --print-timeout 6m -p "$D" </dev/null 2>/dev/null \
  | python3 -c 'import sys,json; print("".join(su.get("text_delta","") for l in sys.stdin for su in [(json.loads(l).get("step_update") or {})] if su.get("step_type")=="agent_response") or "!! EMPTY — treat as FAILURE")'
```

**Neither critic needs a permission-skipping flag.** Both run under safe defaults (codex's sandbox
defaults to read-only; agy's to `request-review`). Two traps, both verified 2026-07-28:

- **agy fails silently.** A tool it cannot get approval for is *soft-denied* — the run "continues, exits 0,
  and prints a notice to stderr" (Google's headless docs). With `--output-format json` it returned
  `{"status":"SUCCESS","response":""}` — exit 0 **and** `status: SUCCESS` with an empty body. Neither the
  exit code nor `status` detects it; only an empty response body does. `--output-format stream-json` emits
  the answer as `text_delta` events before the doomed tool call. The root cause is a missing allow-rule for
  whatever interpreter agy's `GEMINI.md` tells it to run each turn — fix that in
  `~/.gemini/antigravity-cli/settings.json` `permissions.allow` (using the *exact* command string, read off
  the denied `run_command`) and it becomes reliable; without it, `stream-json` recovered the answer in only
  4/8 runs. Either way: check for an empty body, retry once, then fall back to codex-only and say so.
  Cross-model is optional anyway — never let it stall the run. See `triangulate` for the full rationale.
- **Do not reach for `--dangerously-skip-permissions`** to "fix" that — it approves all tool calls
  including writes and command execution. `--mode plan`/`--sandbox` are not containment either: Google's
  docs say sandbox "is an OS containment permission setting, not an execution mode", and plan mode does
  not block writes (verified — agy wrote a file and ran a script under those flags).

Prefer the `triangulate` skill, which wraps all of this. Full rationale there.

- **Environment reality:** these CLIs may be missing, unauthenticated, sandboxed-off, or slow. Cross-model
  is **optional** — if a CLI errors or times out, note it and proceed on Checks 1–2; never let it stall
  the run. `gemini` is a nice-to-have third opinion but its free tier has failed with quota errors — do
  not depend on it. Two vendors (codex + agy) is plenty.
- **Privacy:** the digest leaves the session for another provider. Don't send private/sensitive material
  through cross-model without the user's ok.
- **Reconcile:** flagged DUBIOUS/WRONG by **both** vendors → high priority, re-verify against sources or
  drop. Flagged by **one** → low-confidence, sanity-check yourself. If a vendor contradicts your fetched
  primary source, **the source wins** — the model may be running on stale training data. Surface the
  conflict; don't silently flip.

## Output of verification

The ledger, with every load-bearing row's `status` set and cross-model verdicts noted where Check 3 ran.
This tagged ledger — not the raw search hits — is the input to SYNTHESIZE.
