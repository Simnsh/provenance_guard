from dotenv import load_dotenv
from groq import Groq
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask import Flask, request, jsonify
from uuid import uuid4
from datetime import datetime, timezone
import json
import os

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

app = Flask(__name__)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)
LOG_FILE = "audit_log.json"


def read_log():
    if not os.path.exists(LOG_FILE):
        return []

    try:
        with open(LOG_FILE, "r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return []


def write_log(entry):
    logs = read_log()
    logs.append(entry)
    with open(LOG_FILE, "w") as f:
        json.dump(logs, f, indent=2)

def run_llm_signal(text):
    prompt = f"""
You are an AI content attribution classifier.

Classify the following text as likely AI-generated, likely human-written, or uncertain.

Return only JSON in this exact format:
{{
  "llm_score": 0.0,
  "reason": "short explanation"
}}

The llm_score should be:
- close to 1.0 if the text seems AI-generated
- close to 0.0 if the text seems human-written
- around 0.5 if uncertain

Text:
{text}
"""

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0
        )

        result_text = completion.choices[0].message.content.strip()

        if result_text.startswith("```"):
            result_text = result_text.replace("```json", "").replace("```", "").strip()

        result = json.loads(result_text)

        llm_score = float(result.get("llm_score", 0.5))
        llm_score = max(0.0, min(1.0, llm_score))

        return llm_score, result.get("reason", "")

    except Exception as e:
        return 0.5, f"LLM signal failed: {str(e)}"
    
@app.route("/appeal", methods=["POST"])
def appeal():
    data = request.get_json()

    content_id = data.get("content_id")
    creator_reasoning = data.get("creator_reasoning")

    if not content_id or not creator_reasoning:
        return jsonify({"error": "content_id and creator_reasoning are required"}), 400

    original_submission = find_latest_submission(content_id)

    if original_submission is None:
        return jsonify({"error": "content_id not found"}), 404

    appeal_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "appeal_submitted",
        "content_id": content_id,
        "creator_id": original_submission.get("creator_id"),
        "original_attribution": original_submission.get("attribution"),
        "original_confidence": original_submission.get("confidence"),
        "original_llm_score": original_submission.get("llm_score"),
        "original_style_score": original_submission.get("style_score"),
        "creator_reasoning": creator_reasoning,
        "status": "under_review"
    }

    write_log(appeal_entry)

    return jsonify({
        "message": "Appeal received.",
        "content_id": content_id,
        "status": "under_review"
    })

@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
def submit():
    data = request.get_json()

    text = data.get("text")
    creator_id = data.get("creator_id")

    if not text or not creator_id:
        return jsonify({"error": "text and creator_id are required"}), 400

    content_id = str(uuid4())

    llm_score, llm_reason = run_llm_signal(text)

    style_score, style_metrics = run_style_signal(text)
    confidence = 0.65 * llm_score + 0.35 * style_score

    if confidence >= 0.75:
        attribution = "likely_ai"
        label = "This submission shows strong signs of being AI-generated. This label is based on automated analysis and is not a final judgment. The creator may appeal if they believe the label is incorrect."
    elif confidence <= 0.35:
        attribution = "likely_human"
        label = "This submission shows strong signs of being human-written. No AI-generated label is applied."
    else:
        attribution = "uncertain"
        label = "The system is uncertain about the origin of this submission. The writing shows mixed signals, so no strong AI-generated or human-written claim is made."
        
    response = {
        "content_id": content_id,
        "creator_id": creator_id,
        "attribution": attribution,
        "confidence": round(confidence, 2),
        "llm_score": round(llm_score, 2),
        "llm_reason": llm_reason,
        "label": label,
        "status": "classified",
        "style_score": round(style_score, 2),
        "style_metrics": style_metrics,
    }

    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "submission_classified",
        **response
    }

    write_log(log_entry)

    return jsonify(response)

def find_latest_submission(content_id):
    logs = read_log()

    for entry in reversed(logs):
        if (
            entry.get("content_id") == content_id
            and entry.get("event") == "submission_classified"
        ):
            return entry

    return None

def run_style_signal(text):
    words = text.split()
    word_count = len(words)

    if word_count == 0:
        return 0.5, {
            "average_sentence_length": 0,
            "sentence_length_variance": 0,
            "vocabulary_diversity": 0,
            "punctuation_density": 0
        }

    sentences = [s.strip() for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]
    sentence_lengths = [len(sentence.split()) for sentence in sentences]

    if sentence_lengths:
        avg_sentence_length = sum(sentence_lengths) / len(sentence_lengths)
        sentence_length_variance = sum((length - avg_sentence_length) ** 2 for length in sentence_lengths) / len(sentence_lengths)
    else:
        avg_sentence_length = word_count
        sentence_length_variance = 0

    unique_words = set(word.lower().strip(".,!?;:\"'()[]") for word in words)
    vocabulary_diversity = len(unique_words) / word_count

    punctuation_count = sum(1 for char in text if char in ".,!?;:")
    punctuation_density = punctuation_count / word_count

    score = 0.0

    if 15 <= avg_sentence_length <= 25:
        score += 0.3

    if sentence_length_variance < 20:
        score += 0.3

    if vocabulary_diversity < 0.65:
        score += 0.2

    if punctuation_density < 0.12:
        score += 0.2

    style_score = max(0.0, min(1.0, score))

    metrics = {
        "average_sentence_length": round(avg_sentence_length, 2),
        "sentence_length_variance": round(sentence_length_variance, 2),
        "vocabulary_diversity": round(vocabulary_diversity, 2),
        "punctuation_density": round(punctuation_density, 2)
    }

    return style_score, metrics

@app.route("/log", methods=["GET"])
def get_log():
    return jsonify({"entries": read_log()})


if __name__ == "__main__":
    app.run(debug=True)