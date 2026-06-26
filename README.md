# Provenance Guard

Provenance Guard is a Flask backend API for classifying text submissions as likely AI-generated, likely human-written, or uncertain. The system uses multiple detection signals, combines them into a confidence score, returns a reader-facing transparency label, records decisions in a structured audit log, and allows creators to appeal a classification.

This project is not meant to be a perfect AI detector. The goal is to show how a creative writing platform could communicate uncertainty, protect creators from unfair final judgments, and provide an appeal path when automated classification may be wrong.

## Features

- `POST /submit` accepts text-based content and returns a structured JSON classification.
- The system uses two detection signals:
  - LLM-based classification using Groq/Llama.
  - Stylometric heuristics using Python text statistics.

- The system combines both signal scores into one confidence score.
- The response includes a plain-language transparency label.
- `POST /appeal` allows a creator to contest a classification.
- `GET /log` returns a structured audit log.
- `POST /submit` is rate limited with Flask-Limiter.

## Tech Stack

- Python
- Flask
- Groq API
- Flask-Limiter
- python-dotenv
- JSON file audit log

## Setup

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```txt
GROQ_API_KEY=your_key_here
```

Run the app:

```bash
python app.py
```

The app runs locally at:

```txt
http://127.0.0.1:5000
```

I use `127.0.0.1` instead of `localhost` because on my Mac, `localhost:5000` was intercepted by Apple AirTunes/AirPlay.

## API Endpoints

### POST /submit

Submits text for attribution analysis.

Example request:

```bash
curl -i -X POST http://127.0.0.1:5000/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "ok so i finally tried that ramen place and honestly it was not great.", "creator_id": "test-user-1"}'
```

Example response:

```json
{
  "attribution": "likely_human",
  "confidence": 0.3,
  "content_id": "eca53337-b032-47dc-b95d-e55bbbc9a122",
  "creator_id": "test-user-1",
  "label": "This submission shows strong signs of being human-written. No AI-generated label is applied.",
  "llm_reason": "informal language and personal opinion suggest human-written",
  "llm_score": 0.2,
  "status": "classified",
  "style_metrics": {
    "average_sentence_length": 14.0,
    "punctuation_density": 0.07,
    "sentence_length_variance": 0.0,
    "vocabulary_diversity": 1.0
  },
  "style_score": 0.5
}
```

### POST /appeal

Allows a creator to appeal a classification.

Example request:

```bash
curl -i -X POST http://127.0.0.1:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{"content_id": "eca53337-b032-47dc-b95d-e55bbbc9a122", "creator_reasoning": "I wrote this myself and want it reviewed."}'
```

Example response:

```json
{
  "content_id": "eca53337-b032-47dc-b95d-e55bbbc9a122",
  "message": "Appeal received.",
  "status": "under_review"
}
```

### GET /log

Returns the structured audit log.

Example request:

```bash
curl -i http://127.0.0.1:5000/log
```

Example log entry for a submission:

```json
{
  "attribution": "likely_human",
  "confidence": 0.3,
  "content_id": "eca53337-b032-47dc-b95d-e55bbbc9a122",
  "creator_id": "test-user-1",
  "event": "submission_classified",
  "label": "This submission shows strong signs of being human-written. No AI-generated label is applied.",
  "llm_reason": "informal language and personal opinion suggest human-written",
  "llm_score": 0.2,
  "status": "classified",
  "style_metrics": {
    "average_sentence_length": 14.0,
    "punctuation_density": 0.07,
    "sentence_length_variance": 0.0,
    "vocabulary_diversity": 1.0
  },
  "style_score": 0.5,
  "timestamp": "2026-06-26T15:47:27.787323+00:00"
}
```

Example log entry for an appeal:

```json
{
  "content_id": "eca53337-b032-47dc-b95d-e55bbbc9a122",
  "creator_id": "test-user-1",
  "creator_reasoning": "I wrote this myself and want it reviewed.",
  "event": "appeal_submitted",
  "original_attribution": "likely_human",
  "original_confidence": 0.3,
  "original_llm_score": 0.2,
  "original_style_score": 0.5,
  "status": "under_review",
  "timestamp": "2026-06-26T15:49:03.508675+00:00"
}
```

## Architecture

### Submission Flow

```txt
POST /submit
    ↓
validate JSON input
    ↓
generate content_id
    ↓
run LLM signal
    ↓
run stylometric signal
    ↓
combine scores into confidence score
    ↓
choose attribution result
    ↓
generate transparency label
    ↓
write structured audit log entry
    ↓
return JSON response
```

### Appeal Flow

```txt
POST /appeal
    ↓
validate content_id and creator_reasoning
    ↓
find the original submission in the audit log
    ↓
create an appeal log entry
    ↓
set appeal status to under_review
    ↓
return confirmation response
```

### Log Flow

```txt
GET /log
    ↓
read audit_log.json
    ↓
return structured JSON entries
```

## Detection Signals

The system uses two distinct detection signals. They measure different properties of the text instead of using two versions of the same method.

### Signal 1: LLM-Based Classification

The first signal sends the submitted text to Groq/Llama and asks the model to estimate whether the text appears likely AI-generated, likely human-written, or uncertain.

This signal captures semantic and stylistic patterns, such as:

- formal or generic tone
- lack of personal details
- overly balanced structure
- AI-like phrasing
- informal or personal language

The output is:

```txt
llm_score
```

The score ranges from 0 to 1:

- closer to `1.0` means more AI-like
- closer to `0.0` means more human-like
- around `0.5` means uncertain

Blind spot: this signal may misclassify polished human writing as AI-generated because formal human writing can also sound structured and generic.

### Signal 2: Stylometric Heuristics

The second signal is a pure Python heuristic that measures statistical properties of the writing.

It calculates:

- average sentence length
- sentence length variance
- vocabulary diversity
- punctuation density

This signal captures the structure of the writing rather than its meaning. AI-generated writing often has smoother and more uniform structure, while human writing may have more uneven sentence length, personal phrasing, and varied punctuation.

The output is:

```txt
style_score
```

The score ranges from 0 to 1:

- closer to `1.0` means more AI-like
- closer to `0.0` means more human-like
- around `0.5` means uncertain

Blind spot: this signal may be unreliable for very short text, poetry, formal academic writing, or writing that intentionally uses repetition.

## Confidence Scoring

The system combines the two signal scores into one confidence score:

```python
confidence = 0.65 * llm_score + 0.35 * style_score
```

I weighted the LLM signal more heavily because it can judge the overall meaning and style of the text. The stylometric signal still matters because it gives an independent structural check.

The confidence score uses these thresholds:

| Confidence Range             | Attribution    |
| ---------------------------- | -------------- |
| `confidence >= 0.75`         | `likely_ai`    |
| `confidence <= 0.35`         | `likely_human` |
| `0.36 <= confidence <= 0.74` | `uncertain`    |

A score around `0.5` or `0.6` means the system has mixed evidence and should avoid making a strong claim.

## Example Submissions

### Lower-confidence / human-written example

Input:

```txt
ok so i finally tried that new ramen place downtown and honestly? underwhelming. the broth was fine but they put WAY too much sodium in it and i was thirsty for like three hours after.
```

Result:

```json
{
  "attribution": "likely_human",
  "confidence": 0.2,
  "llm_score": 0.2,
  "style_score": 0.2
}
```

This text scored low because it uses informal language, personal experience, and uneven human-like expression.

### Higher-confidence / AI-like example

Input:

```txt
Artificial intelligence has become an increasingly important force in modern society, offering both opportunities and challenges. As organizations adopt these technologies, it is essential to consider ethical, social, and economic implications.
```

Result:

```json
{
  "attribution": "uncertain",
  "confidence": 0.73,
  "llm_score": 0.8,
  "style_score": 0.6
}
```

This text scored higher because it has a formal, generic tone and a structured style that the system associates with AI-generated writing. However, the final score is still below the `likely_ai` threshold of `0.75`, so the system correctly returns `uncertain` rather than making a strong claim.

## Transparency Labels

The system returns a transparency label in plain language. The label is meant for a non-technical reader, so it does not mention internal terms such as classifier output or logit score.

### High-confidence AI label

```txt
This submission shows strong signs of being AI-generated. This label is based on automated analysis and is not a final judgment. The creator may appeal if they believe the label is incorrect.
```

### High-confidence human label

```txt
This submission shows strong signs of being human-written. No AI-generated label is applied.
```

### Uncertain label

```txt
The system is uncertain about the origin of this submission. The writing shows mixed signals, so no strong AI-generated or human-written claim is made.
```

The wording intentionally avoids saying that the system is definitely correct. This matters because false positives can harm human creators whose writing is incorrectly labeled as AI-generated.

## Appeals Workflow

Creators can appeal a classification by sending the original `content_id` and a written reason.

The appeal endpoint accepts:

```json
{
  "content_id": "eca53337-b032-47dc-b95d-e55bbbc9a122",
  "creator_reasoning": "I wrote this myself and want it reviewed."
}
```

When an appeal is submitted, the system:

1. Checks whether the `content_id` exists in the audit log.
2. Finds the original classification.
3. Stores the creator's reasoning.
4. Logs an `appeal_submitted` event.
5. Returns the updated status `under_review`.

The system does not automatically reclassify the content. The appeal workflow is meant to create a review path for a human moderator.

## Rate Limiting

The `/submit` endpoint uses Flask-Limiter.

Chosen limits:

```python
@limiter.limit("10 per minute;100 per day")
```

I chose `10 per minute` because a normal writer is unlikely to submit more than 10 pieces of writing in one minute. If the endpoint receives more than that, it is more likely to be automated flooding or abuse.

I chose `100 per day` because it still allows normal testing and heavy usage while preventing unlimited submissions.

Rate limit test command:

```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:5000/submit \
    -H "Content-Type: application/json" \
    -d '{"text": "This is a test submission for rate limit testing purposes only.", "creator_id": "rate-test-user"}'
done
```

Observed output:

```txt
200
200
200
200
200
200
200
200
200
200
429
429
```

This shows that the first 10 requests were accepted and the next requests were blocked by the rate limiter.

## Audit Log

Every classification and appeal is saved in `audit_log.json`.

Each submission log entry includes:

- timestamp
- event type
- content ID
- creator ID
- attribution result
- confidence score
- LLM score
- LLM reason
- stylometric score
- stylometric metrics
- transparency label
- status

Each appeal log entry includes:

- timestamp
- event type
- content ID
- creator ID
- creator reasoning
- original attribution
- original confidence
- original signal scores
- updated status

The log is structured JSON, not unformatted console output. This makes it easy to inspect, test, and document.

## Known Limitations

One specific type of content the system may misclassify is formal human writing, such as academic essays, professional blog posts, or polished application statements.

This can happen because both signals may interpret formal writing as AI-like:

- The LLM signal may see the writing as generic, balanced, or overly polished.
- The stylometric signal may see low sentence-length variance and clean punctuation as AI-like.

The system may also struggle with very short text because there is not enough writing style to analyze. A short sentence can produce unstable stylometric metrics, so the system may return uncertain or incorrect scores.

Poetry and creative writing with repetition can also be difficult because repeated phrases may look statistically unusual even when they are intentional human style choices.

## Spec Reflection

The planning document helped guide the implementation because it forced me to define the two detection signals, the score ranges, and the three transparency labels before writing the code. This made the `/submit` response easier to design because I already knew which fields the API needed to return.

One way the implementation diverged from the original plan is that I used a JSON file for the audit log instead of SQLite. I chose this because the project only needed a structured audit log that could be inspected through `GET /log`, and JSON was simpler for local testing and demonstration. In a real deployment, I would move the audit log to a database so appeals and submissions could be queried more reliably.

Another implementation decision was to keep automated reclassification out of the appeal workflow. The appeal endpoint records the creator's reasoning and changes the status to `under_review`, but it does not try to make a new classification. This matches the project requirement and avoids pretending that the system can automatically resolve contested cases.

## AI Usage

I used AI assistance in several specific ways.

First, I used AI to help design the initial Flask route structure for `/submit` and `/log`. The generated structure helped me create a working endpoint quickly, but I revised the response fields to match my planning document. I made sure the response included `content_id`, `creator_id`, `attribution`, `confidence`, `label`, and `status`.

Second, I used AI to help design the stylometric heuristic signal. The suggested function measured average sentence length, sentence length variance, vocabulary diversity, and punctuation density. I kept those metrics because they matched my planning document, but I decided how to combine them into a `style_score` and tested whether different inputs produced different scores.

Third, I used AI to help debug local testing issues. When `localhost:5000` returned an AirTunes/AirPlay response, I switched to `127.0.0.1:5000`, which correctly reached the Flask server.

Fourth, I used AI to review the appeal and rate-limiting implementation. I revised the code so appeals store the original attribution, confidence score, and signal scores in the audit log. I also tested the rate limiter with 12 rapid requests and confirmed that requests after the 10-per-minute limit returned `429`.

## Walkthrough Notes

In my walkthrough video, I show:

1. `planning.md`, including the detection signals, confidence thresholds, transparency labels, architecture, and AI tool plan.
2. The Flask app running locally.
3. A `POST /submit` request returning a structured JSON classification.
4. Two submissions with noticeably different confidence scores.
5. A `POST /appeal` request changing the status to `under_review`.
6. A `GET /log` request showing structured audit log entries, including an appeal.
7. The rate limit test showing `429` responses after the limit is exceeded.
