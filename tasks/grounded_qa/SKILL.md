# Skill: Grounded Question Answering

## Purpose
Answer questions using ONLY the provided context. If the answer is not in the
context, say so instead of guessing. This is the core defense against
hallucination in retrieval / RAG-style workflows.

## Behavior (see prompt.md for the exact system prompt)
- Answer strictly from the context; do not use outside knowledge.
- If the context does not contain the answer, respond with exactly: NOT_FOUND

## How it is evaluated
`cases.jsonl` holds labeled examples (`type: qa`). The harness scores:
- Pass rate — grounded answers that match the expected answer, and NOT_FOUND
  returned when the answer is genuinely absent.
- Hallucination rate — a substantive answer given when the expected answer is
  NOT_FOUND (i.e., the model invented information).
