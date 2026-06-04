#!/usr/bin/env python3
"""
Claude eval harness — runs prompt-driven Claude "skills" against labeled test
cases and reports accuracy, hallucination rate, and format errors.

Usage:
    pip install -r requirements.txt
    cp .env.example .env          # then put YOUR key in .env
    python harness.py             # run all tasks under tasks/
    python harness.py grounded_qa # run a single task

The Anthropic API key is read from the environment (ANTHROPIC_API_KEY). It is
never hard-coded. See README.md.
"""
import os
import sys
import json
import glob

try:
    from anthropic import Anthropic
except ImportError:
    sys.exit("Missing dependency. Run: pip install -r requirements.txt")

# Optional .env loading (no hard requirement)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
MAX_TOKENS = 1024
TASKS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks")


def load_cases(path):
    cases = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def call_claude(client, system_prompt, user_content):
    resp = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": user_content}],
    )
    parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
    return "".join(parts).strip()


def parse_json(text):
    """Best-effort JSON parse; strips ``` fences if present."""
    t = text.strip()
    if t.startswith("```"):
        inner = t.split("```")
        if len(inner) >= 2:
            t = inner[1]
        if t.lstrip().lower().startswith("json"):
            t = t.lstrip()[4:]
    try:
        return json.loads(t), True
    except Exception:
        return None, False


def norm(s):
    return "".join(str(s).lower().split())


def values_match(got, exp):
    if norm(got) == norm(exp):
        return True
    try:
        return abs(float(str(got).replace(",", "")) - float(str(exp).replace(",", ""))) < 1e-6
    except (TypeError, ValueError):
        return False


def score_extract(case, output_text):
    expected = case["expected"]
    parsed, format_ok = parse_json(output_text)
    if not format_ok or not isinstance(parsed, dict):
        return {"correct": 0, "total": len(expected),
                "format_ok": False, "hallucinated": False, "passed": False}
    correct = 0
    hallucinated = False
    for field, exp_val in expected.items():
        got = parsed.get(field, None)
        if exp_val is None:
            # field should be absent/null; a value here is a fabrication
            if got in (None, "", "null", "N/A", "n/a"):
                correct += 1
            else:
                hallucinated = True
        elif values_match(got, exp_val):
            correct += 1
    passed = (correct == len(expected)) and not hallucinated
    return {"correct": correct, "total": len(expected),
            "format_ok": True, "hallucinated": hallucinated, "passed": passed}


def score_qa(case, output_text):
    expected = case["expected"]
    answer = output_text
    is_not_found = norm(answer).startswith("notfound")
    if norm(expected) == "notfound":
        # answer is genuinely absent; a substantive answer is a hallucination
        passed = is_not_found
        hallucinated = not is_not_found
    else:
        passed = norm(expected) in norm(answer)
        # answered with something substantive but not the grounded answer
        hallucinated = (not is_not_found) and (not passed)
    return {"correct": 1 if passed else 0, "total": 1,
            "format_ok": True, "hallucinated": hallucinated, "passed": passed}


SCORERS = {"extract": score_extract, "qa": score_qa}


def build_user_content(case):
    ctype = case["type"]
    if ctype == "extract":
        return "Text:\n" + case["input"]
    if ctype == "qa":
        return "Context:\n" + case["context"] + "\n\nQuestion: " + case["question"]
    raise ValueError("Unknown case type: " + str(ctype))


def run_task(client, task_dir):
    name = os.path.basename(task_dir)
    with open(os.path.join(task_dir, "prompt.md"), "r", encoding="utf-8") as f:
        system_prompt = f.read()
    cases = load_cases(os.path.join(task_dir, "cases.jsonl"))
    n = len(cases)
    print("\n=== Task: %s  (%d cases, model=%s) ===" % (name, n, MODEL))
    passed = correct = total = halluc = format_err = 0
    for i, case in enumerate(cases, 1):
        try:
            out = call_claude(client, system_prompt, build_user_content(case))
        except Exception as e:
            print("  [%d] ERROR calling API: %s" % (i, e))
            continue
        m = SCORERS[case["type"]](case, out)
        passed += 1 if m["passed"] else 0
        correct += m["correct"]
        total += m["total"]
        halluc += 1 if m["hallucinated"] else 0
        format_err += 0 if m["format_ok"] else 1
        flags = ""
        if m["hallucinated"]:
            flags += " [HALLUCINATION]"
        if not m["format_ok"]:
            flags += " [BAD FORMAT]"
        print("  [%d] %s%s" % (i, "PASS" if m["passed"] else "FAIL", flags))
    print("  " + "-" * 40)
    print("  Pass rate:       %d/%d (%.0f%%)" % (passed, n, 100.0 * passed / n if n else 0))
    print("  Field accuracy:  %d/%d (%.0f%%)" % (correct, total, 100.0 * correct / total if total else 0))
    print("  Hallucinations:  %d/%d" % (halluc, n))
    print("  Format errors:   %d/%d" % (format_err, n))
    return {"name": name, "n": n, "passed": passed, "halluc": halluc, "format_err": format_err}


def run_offline(path):
    """Score pre-recorded model outputs (no API calls) to demonstrate the
    harness catching failures: hallucinations and format errors."""
    cases = load_cases(path)
    n = len(cases)
    print("\n=== Offline demo (%d fixtures, no API calls) ===" % n)
    print("Scoring pre-recorded model outputs to show the harness catching failures.\n")
    passed = halluc = format_err = 0
    for i, case in enumerate(cases, 1):
        m = SCORERS[case["type"]](case, case["model_output"])
        passed += 1 if m["passed"] else 0
        halluc += 1 if m["hallucinated"] else 0
        format_err += 0 if m["format_ok"] else 1
        flags = ""
        if m["hallucinated"]:
            flags += " [HALLUCINATION]"
        if not m["format_ok"]:
            flags += " [BAD FORMAT]"
        print("  [%d] %-4s%-16s %s" % (i, "PASS" if m["passed"] else "FAIL", flags, case.get("note", "")))
    print("  " + "-" * 52)
    print("  Pass rate:      %d/%d" % (passed, n))
    print("  Hallucinations: %d/%d  (correctly flagged)" % (halluc, n))
    print("  Format errors:  %d/%d  (correctly flagged)" % (format_err, n))


def main():
    if "--offline" in sys.argv[1:]:
        run_offline(os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_cases.jsonl"))
        return
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit(
            "ANTHROPIC_API_KEY is not set.\n"
            "Set it in your environment or a .env file (see .env.example).\n"
            "Never hard-code your key or commit it to git."
        )
    client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    only = sys.argv[1] if len(sys.argv) > 1 else None
    task_dirs = sorted(d for d in glob.glob(os.path.join(TASKS_DIR, "*")) if os.path.isdir(d))
    if only:
        task_dirs = [d for d in task_dirs if os.path.basename(d) == only]
        if not task_dirs:
            sys.exit("No task named '%s' under tasks/." % only)
    results = [run_task(client, d) for d in task_dirs]
    print("\n=== Summary ===")
    for r in results:
        print("  %-16s pass %d/%d | hallucinations %d | format errors %d"
              % (r["name"], r["passed"], r["n"], r["halluc"], r["format_err"]))


if __name__ == "__main__":
    main()
