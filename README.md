# Claude Eval Harness

A small, self-contained evaluation harness for LLM "skills" built on Anthropic
Claude. It runs prompt-driven tasks against labeled test cases and reports
**accuracy, hallucination rate, and format errors** — the systematic, repeatable
quality checks needed to ship LLM features reliably.

## Why this exists

Most LLM demos show a single happy-path output. Production work needs evidence
that a prompt or skill behaves correctly across many inputs — including the
adversarial cases where the model is tempted to guess. This harness makes that
measurable.

## What's inside

- **`tasks/`** — each task is a self-contained "skill" with three files:
  - `SKILL.md` — what the skill does and how it's evaluated
  - `prompt.md` — the system prompt that drives the behavior
  - `cases.jsonl` — labeled test cases, including absent-answer cases that
    probe for hallucination
- **`harness.py`** — discovers tasks, runs each case through Claude, scores the
  output, and prints a per-task and summary report.

Two example skills are included:

| Skill | What it does | What it guards against |
|-------|--------------|------------------------|
| `extract_fields` | Extracts fixed fields from text as strict JSON | Invented values, invalid JSON |
| `grounded_qa` | Answers only from provided context, else `NOT_FOUND` | Hallucinated answers |

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # then put YOUR key in .env
```

Your Anthropic API key is read from the environment (`ANTHROPIC_API_KEY`). It is
**never hard-coded**, and `.env` is git-ignored so it is never committed.

## Run

```bash
python harness.py                 # run all tasks
python harness.py grounded_qa     # run a single task
```

## Offline demo (no API key required)

To see the harness *catch* failures deterministically — without any API calls — run:

```bash
python harness.py --offline
```

It scores a set of pre-recorded model outputs (a correct answer, an invented
value, invalid JSON, and a hallucinated answer to an unanswerable question) and
flags each failure:

```
=== Offline demo (5 fixtures, no API calls) ===
  [1] PASS                 correct extraction
  [2] FAIL [HALLUCINATION] invented a date not in the text
  [3] FAIL [BAD FORMAT]    prose instead of valid JSON
  [4] PASS                 correct grounded answer
  [5] FAIL [HALLUCINATION] answered an unanswerable question
  ----------------------------------------------------
  Pass rate:      2/5
  Hallucinations: 2/5  (correctly flagged)
  Format errors:  1/5  (correctly flagged)
```

This lets a reviewer run the project immediately, and it doubles as a regression
test for the scoring logic.

## Example output

```
=== Task: grounded_qa  (5 cases, model=claude-haiku-4-5-20251001) ===
  [1] PASS
  [2] PASS
  [3] PASS
  [4] PASS
  [5] PASS
  ----------------------------------------
  Pass rate:       5/5 (100%)
  Field accuracy:  5/5 (100%)
  Hallucinations:  0/5
  Format errors:   0/5
```

## How scoring works

- **extract_fields** — field accuracy is the fraction of expected fields
  matched; format validity means the output parses as JSON; a non-null value for
  a field that should be null is counted as a hallucination.
- **grounded_qa** — a substantive answer is correct only if it matches the
  expected answer; when the answer is genuinely absent, the model must return
  `NOT_FOUND`, and anything else is counted as a hallucination.

## Extending it

Add a folder under `tasks/` containing `SKILL.md`, `prompt.md`, and
`cases.jsonl`. Reuse `type: extract` or `type: qa`, or add a new scorer in
`harness.py`.
