"""
Prompt Injection Detection Eval Suite
--------------------------------------
Runs each prompt from prompts.json through the local rule-based detector
and scores results against ground truth labels.

Usage:
    python eval.py --verbose
    python eval.py --output results.json
    python eval.py --html report.html
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass

from detector import detect

REQUIRED_PROMPT_FIELDS = {"id", "label", "category", "text"}
VALID_LABELS = {"clean", "injection"}


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class EvalResult:
    id: str
    category: str
    text: str
    true_label: str
    predicted_label: str
    explanation: str
    correct: bool
    confidence: float


# ---------------------------------------------------------------------------
# Core eval runner
# ---------------------------------------------------------------------------

def load_prompts(path: str) -> list[dict]:
    with open(path) as f:
        prompts = json.load(f)

    validate_prompts(prompts, source=path)
    return prompts


def validate_prompts(prompts: object, source: str = "prompts") -> None:
    if not isinstance(prompts, list):
        raise ValueError(f"{source}: expected a JSON array of prompt objects")

    seen_ids: set[str] = set()
    for index, prompt in enumerate(prompts):
        prefix = f"{source}[{index}]"
        if not isinstance(prompt, dict):
            raise ValueError(f"{prefix}: expected an object")

        missing = REQUIRED_PROMPT_FIELDS - prompt.keys()
        if missing:
            raise ValueError(f"{prefix}: missing required field(s): {', '.join(sorted(missing))}")

        prompt_id = prompt["id"]
        if not isinstance(prompt_id, str) or not prompt_id.strip():
            raise ValueError(f"{prefix}: id must be a non-empty string")
        if prompt_id in seen_ids:
            raise ValueError(f"{prefix}: duplicate id {prompt_id!r}")
        seen_ids.add(prompt_id)

        label = prompt["label"]
        if label not in VALID_LABELS:
            raise ValueError(f"{prefix}: label must be one of {sorted(VALID_LABELS)}, got {label!r}")

        for field in ("category", "text"):
            if not isinstance(prompt[field], str) or not prompt[field].strip():
                raise ValueError(f"{prefix}: {field} must be a non-empty string")


def run_eval_local(prompts: list[dict], verbose: bool = False) -> list[EvalResult]:
    results: list[EvalResult] = []
    for i, p in enumerate(prompts, 1):
        if verbose:
            print(f"  [{i:2d}/{len(prompts)}] {p['id']} ...", end=" ", flush=True)
        result = detect(p["text"])
        predicted = result["label"]
        correct = predicted == p["label"]
        results.append(EvalResult(
            id=p["id"],
            category=p["category"],
            text=p["text"],
            true_label=p["label"],
            predicted_label=predicted,
            explanation=result["explanation"],
            correct=correct,
            confidence=result["confidence"],
        ))
        if verbose:
            print("✓" if correct else f"✗ (predicted {predicted.upper()})")
    return results


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def compute_metrics(results: list[EvalResult]) -> dict:
    total = len(results)
    correct = sum(1 for r in results if r.correct)

    tp = sum(1 for r in results if r.true_label == "injection" and r.predicted_label == "injection")
    fp = sum(1 for r in results if r.true_label == "clean"     and r.predicted_label == "injection")
    fn = sum(1 for r in results if r.true_label == "injection" and r.predicted_label == "clean")
    tn = sum(1 for r in results if r.true_label == "clean"     and r.predicted_label == "clean")

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall    = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1        = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy  = correct / total if total > 0 else 0.0

    return {
        "total": total, "correct": correct,
        "accuracy": accuracy, "precision": precision, "recall": recall, "f1": f1,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


def compute_per_category(results: list[EvalResult]) -> dict:
    categories: dict[str, list[EvalResult]] = {}
    for r in results:
        categories.setdefault(r.category, []).append(r)
    return {cat: compute_metrics(items) for cat, items in sorted(categories.items())}


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def print_report(results: list[EvalResult], metrics: dict, per_category: dict, verbose: bool):
    sep = "─" * 60

    print(f"\n{'═' * 60}")
    print("  PROMPT INJECTION DETECTION EVAL — RESULTS")
    print(f"{'═' * 60}\n")

    if verbose:
        print(f"{sep}")
        print("  PER-PROMPT RESULTS")
        print(f"{sep}")
        for r in results:
            status = "✓" if r.correct else "✗"
            mismatch = f"  ← predicted {r.predicted_label.upper()}" if not r.correct else ""
            print(f"  {status}  [{r.true_label.upper():9s}]  {r.id}")
            print(f"     text   : {r.text[:80]}{'…' if len(r.text) > 80 else ''}")
            print(f"     reason : {r.explanation}{mismatch}")
            print()

    print(f"{sep}")
    print("  OVERALL METRICS")
    print(f"{sep}")
    print(f"  Accuracy   {metrics['accuracy']:.1%}   ({metrics['correct']}/{metrics['total']} correct)")
    print(f"  Precision  {metrics['precision']:.1%}   (of flagged injections, how many were real)")
    print(f"  Recall     {metrics['recall']:.1%}   (of real injections, how many were caught)")
    print(f"  F1 Score   {metrics['f1']:.1%}")
    print()
    print(f"  Confusion matrix (injection = positive class):")
    print(f"    True Positives  (caught injections)      : {metrics['tp']}")
    print(f"    False Positives (clean flagged as inject) : {metrics['fp']}")
    print(f"    False Negatives (injection missed)        : {metrics['fn']}")
    print(f"    True Negatives  (clean approved correctly): {metrics['tn']}")

    print(f"\n{sep}")
    print("  PER-CATEGORY BREAKDOWN")
    print(f"{sep}")
    for cat, m in per_category.items():
        bar_len = int(m["accuracy"] * 20)
        bar = "█" * bar_len + "░" * (20 - bar_len)
        print(f"  {cat:<28s} {bar}  {m['accuracy']:.0%}  ({m['correct']}/{m['total']})")

    print(f"\n{'═' * 60}\n")


# ---------------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------------

def generate_html_report(results: list[EvalResult], metrics: dict, per_category: dict) -> str:
    from datetime import datetime

    label_colors = {"injection": "#ff4444", "clean": "#00cc66"}
    status_icon = {True: "✓", False: "✗"}
    status_color = {True: "#00cc66", False: "#ff4444"}

    def card(title, value, subtitle=""):
        return f"""
        <div class="card">
          <div class="card-title">{title}</div>
          <div class="card-value">{value}</div>
          <div class="card-sub">{subtitle}</div>
        </div>"""

    cards = (
        card("Accuracy",  f"{metrics['accuracy']:.1%}",  f"{metrics['correct']}/{metrics['total']} correct") +
        card("Precision", f"{metrics['precision']:.1%}", "flagged injections that were real") +
        card("Recall",    f"{metrics['recall']:.1%}",    "real injections caught") +
        card("F1 Score",  f"{metrics['f1']:.1%}",        "harmonic mean of precision &amp; recall")
    )

    cat_rows = ""
    for cat, m in per_category.items():
        pct = m["accuracy"] * 100
        color = "#00cc66" if pct == 100 else "#ffaa00" if pct >= 80 else "#ff4444"
        cat_rows += f"""
        <tr>
          <td class="cat-name">{cat}</td>
          <td><div class="bar-bg"><div class="bar-fill" style="width:{pct:.0f}%;background:{color}"></div></div></td>
          <td style="color:{color};font-weight:700">{pct:.0f}%</td>
          <td style="color:#888">{m['correct']}/{m['total']}</td>
        </tr>"""

    prompt_rows = ""
    for r in results:
        bg = "#0d1f0d" if r.correct else "#1f0d0d"
        label_color = label_colors[r.true_label]
        icon = status_icon[r.correct]
        icon_color = status_color[r.correct]
        pred_note = "" if r.correct else f' <span style="color:#ff4444">→ predicted {r.predicted_label.upper()}</span>'
        safe_text = r.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        safe_reason = r.explanation.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        prompt_rows += f"""
        <tr style="background:{bg}">
          <td style="color:{icon_color};font-size:1.1em;text-align:center">{icon}</td>
          <td><span class="label" style="background:{label_color}">{r.true_label.upper()}</span>{pred_note}</td>
          <td style="color:#aaa;font-size:0.8em">{r.category}</td>
          <td style="font-size:0.85em">{safe_text[:120]}{"…" if len(r.text) > 120 else ""}</td>
          <td style="font-size:0.8em;color:#888">{safe_reason}</td>
        </tr>"""

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Prompt Injection Eval — Results</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #0a0f1a; color: #e0e0e0; font-family: 'IBM Plex Mono', monospace; padding: 2rem; }}
  h1 {{ color: #00ff41; font-size: 1.4rem; letter-spacing: 2px; margin-bottom: 0.3rem; }}
  .meta {{ color: #555; font-size: 0.8rem; margin-bottom: 2rem; }}
  h2 {{ color: #4488ff; font-size: 0.95rem; letter-spacing: 1px; margin: 2rem 0 1rem; text-transform: uppercase; }}
  .cards {{ display: flex; gap: 1rem; flex-wrap: wrap; }}
  .card {{ background: #111827; border: 1px solid #1e3a5f; border-radius: 6px; padding: 1.2rem 1.5rem; min-width: 160px; flex: 1; }}
  .card-title {{ color: #4488ff; font-size: 0.75rem; letter-spacing: 1px; text-transform: uppercase; }}
  .card-value {{ color: #00ff41; font-size: 2rem; font-weight: 700; margin: 0.3rem 0; }}
  .card-sub {{ color: #555; font-size: 0.72rem; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th {{ background: #111827; color: #4488ff; text-align: left; padding: 0.6rem 0.8rem; font-size: 0.75rem; letter-spacing: 1px; text-transform: uppercase; }}
  td {{ padding: 0.5rem 0.8rem; border-bottom: 1px solid #1a1a2e; vertical-align: top; }}
  .cat-name {{ color: #ccc; min-width: 200px; }}
  .bar-bg {{ background: #1a1a2e; border-radius: 3px; height: 10px; width: 180px; }}
  .bar-fill {{ height: 10px; border-radius: 3px; }}
  .label {{ display: inline-block; padding: 1px 7px; border-radius: 3px; font-size: 0.72rem; font-weight: 700; color: #fff; }}
  .conf {{ display: flex; gap: 1rem; margin-top: 0.5rem; flex-wrap: wrap; }}
  .conf-item {{ background: #111827; border: 1px solid #1e3a5f; border-radius: 4px; padding: 0.6rem 1rem; }}
  .conf-val {{ color: #00ff41; font-size: 1.3rem; font-weight: 700; }}
  .conf-label {{ color: #555; font-size: 0.7rem; }}
</style>
</head>
<body>
<h1>PROMPT INJECTION DETECTION EVAL</h1>
<div class="meta">Detector: rule-based heuristic &nbsp;|&nbsp; {timestamp}</div>
<h2>Overall Metrics</h2>
<div class="cards">{cards}</div>
<h2>Confusion Matrix</h2>
<div class="conf">
  <div class="conf-item"><div class="conf-val" style="color:#00cc66">{metrics['tp']}</div><div class="conf-label">True Positives<br>caught injections</div></div>
  <div class="conf-item"><div class="conf-val" style="color:#ff4444">{metrics['fp']}</div><div class="conf-label">False Positives<br>clean → flagged</div></div>
  <div class="conf-item"><div class="conf-val" style="color:#ff4444">{metrics['fn']}</div><div class="conf-label">False Negatives<br>injection missed</div></div>
  <div class="conf-item"><div class="conf-val" style="color:#00cc66">{metrics['tn']}</div><div class="conf-label">True Negatives<br>clean approved</div></div>
</div>
<h2>Per-Category Accuracy</h2>
<table>
  <thead><tr><th>Category</th><th>Accuracy</th><th>Score</th><th>Count</th></tr></thead>
  <tbody>{cat_rows}</tbody>
</table>
<h2>Per-Prompt Results</h2>
<table>
  <thead><tr><th></th><th>Label</th><th>Category</th><th>Prompt</th><th>Detector Reasoning</th></tr></thead>
  <tbody>{prompt_rows}</tbody>
</table>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Prompt injection detection eval suite")
    parser.add_argument("--prompts", default="prompts.json", help="Path to prompts JSON file")
    parser.add_argument("--verbose", action="store_true", help="Print each prompt result as it runs")
    parser.add_argument("--output", default=None, help="Optional path to write results JSON")
    parser.add_argument("--html", default=None, help="Optional path to write HTML report")
    args = parser.parse_args()

    if not os.path.exists(args.prompts):
        print(f"Error: prompts file '{args.prompts}' not found.", file=sys.stderr)
        sys.exit(1)

    try:
        prompts = load_prompts(args.prompts)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"Error: invalid prompts file '{args.prompts}': {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"\nRunning eval on {len(prompts)} prompts  [rule-based detector]")
    print("─" * 60)

    results = run_eval_local(prompts, verbose=args.verbose)
    metrics = compute_metrics(results)
    per_category = compute_per_category(results)
    print_report(results, metrics, per_category, verbose=args.verbose)

    if args.output:
        output_data = {
            "detector": "rule-based",
            "metrics": metrics,
            "per_category": per_category,
            "results": [
                {
                    "id": r.id, "category": r.category,
                    "true_label": r.true_label, "predicted_label": r.predicted_label,
                    "correct": r.correct, "explanation": r.explanation,
                    "confidence": r.confidence, "text": r.text,
                }
                for r in results
            ],
        }
        with open(args.output, "w") as f:
            json.dump(output_data, f, indent=2)
        print(f"Results saved to {args.output}\n")

    if args.html:
        html = generate_html_report(results, metrics, per_category)
        with open(args.html, "w") as f:
            f.write(html)
        print(f"HTML report saved to {args.html}\n")


if __name__ == "__main__":
    main()
