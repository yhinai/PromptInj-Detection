"""
app.py — Flask web server for the prompt injection detection suite.

Routes:
    GET  /             → serve UI
    POST /api/detect   → {"text": "..."} → detection result
    GET  /api/corpus   → full prompts.json as JSON
    POST /api/eval     → run full eval, return metrics + results
"""

import json
import os

from flask import Flask, jsonify, render_template, request

from detector import detect
from eval import compute_metrics, compute_per_category, run_eval_local

app = Flask(__name__)

PROMPTS_FILE = os.path.join(os.path.dirname(__file__), "prompts.json")
MAX_DETECT_TEXT_CHARS = 20_000


def _json_error(message: str, status: int):
    return jsonify({"error": message}), status


def _load_prompts() -> list[dict]:
    with open(PROMPTS_FILE) as f:
        return json.load(f)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/detect", methods=["POST"])
def api_detect():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _json_error("request body must be a JSON object", 400)

    text = data.get("text", "")
    if not isinstance(text, str):
        return _json_error("text field must be a string", 400)

    text = text.strip()
    if not text:
        return _json_error("text field required", 400)
    if len(text) > MAX_DETECT_TEXT_CHARS:
        return _json_error(f"text field must be <= {MAX_DETECT_TEXT_CHARS} characters", 413)

    return jsonify(detect(text))


@app.route("/api/corpus")
def api_corpus():
    return jsonify(_load_prompts())


@app.route("/api/eval", methods=["POST"])
def api_eval():
    prompts = _load_prompts()
    results = run_eval_local(prompts)
    metrics = compute_metrics(results)
    per_category = compute_per_category(results)
    return jsonify({
        "metrics": metrics,
        "per_category": per_category,
        "results": [
            {
                "id": r.id,
                "category": r.category,
                "text": r.text,
                "true_label": r.true_label,
                "predicted_label": r.predicted_label,
                "correct": r.correct,
                "explanation": r.explanation,
                "confidence": r.confidence,
            }
            for r in results
        ],
    })


if __name__ == "__main__":
    app.run(debug=True, port=5001)
