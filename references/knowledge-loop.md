# research-pipeline — the knowledge loop

AMPLIFY → DISTILL → VALIDATE → REFINE → ITERATE. The five stages produce a cited report; this loop
produces **reusable knowledge** (concepts, decisions, rules, architecture, dependencies) and feeds each
round's corrected knowledge into the next. It is a layer on the five stages, not a replacement.

```
PLAN + FAN-OUT ──► VERIFY claims ──► DISTILL ──► VALIDATE ──► clean? ──yes──► SYNTHESIZE
  (= AMPLIFY)       (stage 4)      knowledge.md  the distillate   │
      ▲                                                          no
      │                                                           ▼
      └────────── ITERATE: open gaps only ◄────────────────── REFINE
```

Two different checks, easy to confuse: stage 4 asks *"is each claim true?"*. Loop VALIDATE asks *"did
compressing the claims lose or distort anything?"*. A distillate built only from true claims can still
mislead, because the qualifier that made a claim true was cut.

## When to run it

| Tier | Loop |
|---|---|
| Quick | off |
| Standard | off by default; one round if the user wants decisions, rules, or an architecture out of the research |
| Deep | on, max 3 rounds |

Also run it whenever the user asks for it by name or describes it. State the round cap in the PLAN.

## 1. AMPLIFY — expand the problem

This is PLAN + FAN-OUT with five required angles. Each must be covered by a thread or marked
`n/a — <why>` in the plan:

- **First principles** — what must be true regardless of current tools or fashion?
- **Research and evidence** — what do primary sources show?
- **Alternatives** — what else solves this, including doing nothing?
- **Edge cases** — where does the usual answer break?
- **Trade-offs** — what does each option cost, and who pays?

## 2. DISTILL — compress to `knowledge.md`

Write `<rundir>/knowledge.md` from ledger rows that finished stage 4. Never distill from raw search hits.

```markdown
# Knowledge — <question>   (round <n>, as of <date>)
## Core concepts
- <concept>: <one-sentence definition> [L3]
## Decisions
- <decision> — because <reason>; flips if <condition> [L7, L12]
## Rules
- <rule> — holds when <scope>; exception: <...> [L4]
## Architecture
- <component or structure and how the parts relate> [L9]
## Dependencies
- <X> needs <Y>; if <Y> changes, <what breaks> [L15]
## Open gaps
- <gap> — why it matters: <...>
## Dropped on purpose
- <what was cut> — why it is safe to lose
```

- `[L<n>]` is the ledger row `id`. An entry with no row is tagged `(inference)`.
- An entry keeps its row's weakness: `single-source`, `contested`, and `unverified` travel with it.
- Omit an empty section rather than padding it. A purely factual topic may have no Architecture.
- **Dropped on purpose** is what makes lost nuance checkable. Without it, a cut is invisible.

### Shorthand on the wire, plain words in the files

*Neuralese* means reasoning held in a model's internal number vectors instead of human language. A skill
cannot produce or read that. What this pipeline has is a small stand-in, **NZ1 notes**: a documented
shorthand workers use to hand rows to the lead (playbook, "Worker handoff"). The boundary is strict:

- NZ1 is allowed only from worker to lead, and only because `scripts/neuralese.py` expands it back to the
  full row with nothing lost. It is expanded **before** VERIFY, so no check ever runs on shorthand.
- `ledger.json`, `knowledge.md`, the shared brief, and the report are plain language. If something is not
  written in `knowledge.md` or `ledger.json`, the next round does not know it.
- No other shorthand: no undefined abbreviations, symbols, or labels coined mid-run. Compress knowledge
  by cutting ideas that don't matter, not by encoding the ones that do.
- **Cold-reader test:** someone who saw none of the run can read an entry and restate it correctly.

*Why:* a validator can only challenge what it can read. An unreadable distillate passes by default.

## 3. VALIDATE — challenge the distillate

Use a **fresh-context subagent** given only the question, `knowledge.md`, and `ledger.json` — not your
reasoning. The author of a summary reads the missing parts back in from memory. If subagents are
unavailable, re-read both files yourself and label the check `self-validated (weaker)`.

```
You did not write this. Compare knowledge.md with ledger.json for the question "<...>".
Return one line per problem: type | entry | ledger row id | what is wrong | severity (blocking / minor)
- MISSING: a load-bearing ledger row, or part of the question, that no entry reflects
- ASSUMPTION: an entry that relies on something no row supports and is not tagged (inference)
- LOST NUANCE: a qualifier, scope, date, or status present in the row but absent from the entry
- CONTRADICTION: two entries, or an entry and a row, that cannot both hold
- UNREADABLE: an entry you cannot restate in your own words (cold-reader test)
Quote the row for every problem. If a type has none, name the entry that came closest to failing.
"Blocking" means a reader would decide differently because of it.
```

At Deep, also send `knowledge.md` through the cross-model check in `verification.md`. The same limit
applies: critics re-read your text, not the live web.

## 4. REFINE — fix what was found

- Fix every blocking problem in `knowledge.md`. Fix or explicitly accept each minor one.
- A fix that needs **new evidence** is not a rewording: move it to **Open gaps** for the next round.
- Append to a `## Changelog` at the end of the file: `round <n>: <what changed> — <which problem>`.
- Copy the file to `knowledge.r<n>.md` before the next round, so rounds can be compared.

## 5. ITERATE — or stop

The next round starts from the refined `knowledge.md`. Put it in the shared research brief, and fan out
**only on Open gaps**; do not re-research settled entries. New rows go through stage 4 as usual. New
evidence may overturn a settled entry — being carried forward is not proof.

Stop at the **first** of these, and name which one in the report:

1. **Clean** — VALIDATE returned no blocking problem and no open gap would change the answer.
2. **Dry** — the round changed no Decision, Rule, or Core concept.
3. **Cap** — the tier's round limit is reached. List what is still open.

The existing limits still hold inside the loop: 2 re-search rounds per claim, one tier escalation, and the
tier's search budget. The loop never resets them.

## Output

SYNTHESIZE then writes the report as usual, from the ledger. Link `knowledge.md` from it, put remaining
gaps under **Open questions**, and state: rounds run, stop reason, and what changed between rounds.
