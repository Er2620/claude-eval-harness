# Skill: Structured Field Extraction

## Purpose
Extract a fixed set of fields from unstructured text and return them as strict
JSON. Turns documents (invoices, statements, forms) into structured data that
downstream systems can consume.

## Behavior (see prompt.md for the exact system prompt)
- Return only valid JSON with the requested keys — no prose, no markdown fences.
- If a field is not present in the text, set its value to null. Never guess or
  fabricate a value.

## How it is evaluated
`cases.jsonl` holds labeled examples (`type: extract`). The harness scores:
- Field accuracy — fraction of expected fields extracted correctly.
- Format validity — output parses as JSON.
- Hallucination rate — a non-null value returned for a field that should be null
  counts as a hallucination.
