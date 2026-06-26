# Provenance Guard Planning

## Detection Signals

### Signal 1: LLM-based classification

The first detection signal is an LLM-based classifier using Groq/Llama. The submitted text will be sent to the model with a prompt asking whether the writing appears likely AI-generated, likely human-written, or uncertain.

This signal captures the overall semantic and stylistic quality of the text. It can notice patterns such as overly polished phrasing, generic balanced structure, lack of personal detail, and AI-like wording.

Output:

- `llm_score`: a number from 0 to 1
- closer to 1 means more likely AI-generated
- closer to 0 means more likely human-written

Blind spot:

The LLM signal may misclassify polished human writing as AI-generated. For example, formal academic writing, professional blog posts, or edited essays can appear similar to AI-generated text.

### Signal 2: Stylometric heuristics

The second detection signal is a stylometric heuristic signal. This signal uses Python to measure statistical properties of the writing rather than asking an AI model to judge the meaning.

The stylometric signal will consider features such as:

- average sentence length
- sentence length variance
- vocabulary diversity
- punctuation density

This signal captures structural writing patterns. AI-generated writing often has smoother, more uniform sentence structure, while human writing may have more variation, informal phrasing, and uneven sentence lengths.

Output:

- `style_score`: a number from 0 to 1
- closer to 1 means more AI-like
- closer to 0 means more human-like

Blind spot:

This signal may be unreliable for very short text, poetry, highly formal writing, or writing with intentional repetition. These styles can produce unusual statistics that do not clearly indicate whether the text is AI-generated or human-written.

## Uncertainty Representation

The system will combine the two signal scores into one confidence score.

Formula:

```python
confidence = 0.65 * llm_score + 0.35 * style_score
```

The LLM signal receives more weight because it can evaluate the whole text more holistically. The stylometric signal still matters because it provides an independent structural check.

Thresholds:

- `confidence >= 0.75`: likely AI-generated
- `confidence <= 0.35`: likely human-written
- `0.36 <= confidence <= 0.74`: uncertain

A confidence score around 0.5 or 0.6 means the system sees mixed evidence. In that case, the system should not make a strong claim. It should return an uncertain label.

The confidence score does not mean the system is always correct. It only represents how strongly the system’s two signals point toward AI-generated writing.

## Transparency Label Design

The transparency label is the text that would be shown to a reader on the creative platform. The label should be clear, non-technical, and careful not to make a final accusation.

### High-confidence AI label

This submission shows strong signs of being AI-generated. This label is based on automated analysis and is not a final judgment. The creator may appeal if they believe the label is incorrect.

### High-confidence human label

This submission shows strong signs of being human-written. No AI-generated label is applied.

### Uncertain label

The system is uncertain about the origin of this submission. The writing shows mixed signals, so no strong AI-generated or human-written claim is made.

## Appeals Workflow

A creator can submit an appeal if they disagree with the classification.

The appeal endpoint accepts:

- `content_id`
- `creator_reasoning`

When an appeal is received:

1. The system checks that the `content_id` exists.
2. The system stores the creator's reasoning.
3. The content status changes from `classified` to `under_review`.
4. A new audit log entry is created for the appeal.
5. The API returns confirmation that the appeal was received.

A human reviewer would see:

- content ID
- original attribution result
- original confidence score
- LLM score
- stylometric score
- transparency label
- creator appeal reasoning
- current status

Automated re-classification is not required. The purpose of the appeal workflow is to give creators a path to contest the decision.

## Anticipated Edge Cases

1. Very short text may be difficult to classify because there is not enough writing style to analyze.
2. Formal human writing may be misclassified as AI-generated because it can be polished and structured.
3. Poetry or creative writing with repetition may confuse the stylometric signal because repetition can look statistically unusual.
4. Lightly edited AI writing may produce mixed signals because it may contain both AI-like and human-like patterns.
5. Personal writing with correct grammar and polished structure may be incorrectly scored as AI-like.
6. Informal AI-generated text may be incorrectly scored as human-like if it includes slang, typos, or personal-sounding details.

## API Design

### POST /submit

This endpoint accepts a text submission and returns an attribution result.

Request body:

```json
{
  "text": "The submitted writing goes here.",
  "creator_id": "user123"
}
```

Response body:

```json
{
  "content_id": "generated-id",
  "creator_id": "user123",
  "attribution": "likely_ai",
  "confidence": 0.82,
  "llm_score": 0.88,
  "style_score": 0.71,
  "label": "This submission shows strong signs of being AI-generated. This label is based on automated analysis and is not a final judgment. The creator may appeal if they believe the label is incorrect.",
  "status": "classified"
}
```

### POST /appeal

This endpoint allows a creator to appeal a classification.

Request body:

```json
{
  "content_id": "generated-id",
  "creator_reasoning": "I wrote this myself from personal experience."
}
```

Response body:

```json
{
  "message": "Appeal received.",
  "content_id": "generated-id",
  "status": "under_review"
}
```

### GET /log

This endpoint returns recent audit log entries.

Response body:

```json
{
  "entries": [
    {
      "timestamp": "2026-06-26T10:30:00Z",
      "event": "submission_classified",
      "content_id": "generated-id",
      "creator_id": "user123",
      "attribution": "likely_ai",
      "confidence": 0.82,
      "llm_score": 0.88,
      "style_score": 0.71,
      "label": "This submission shows strong signs of being AI-generated...",
      "status": "classified"
    }
  ]
}
```

## Audit Log Design

Every classification decision will be recorded in a structured audit log. The log will be stored as JSON.

Each submission log entry will include:

- timestamp
- event type
- content ID
- creator ID
- attribution result
- confidence score
- LLM score
- stylometric score
- transparency label
- status

Each appeal log entry will include:

- timestamp
- event type
- content ID
- creator reasoning
- updated status

The audit log is important because it makes the system explainable and reviewable. It allows graders or reviewers to see how the system made decisions and whether appeals were recorded correctly.

## Rate Limiting Plan

The `/submit` endpoint will use Flask-Limiter.

Chosen limit:

```python
@limiter.limit("10 per minute;100 per day")
```

I chose 10 submissions per minute because a normal creator is unlikely to submit more than 10 pieces of writing in one minute. If the system receives more requests than that, it is more likely to be spam, abuse, or automated flooding.

I chose 100 submissions per day because it allows normal testing and active usage while still preventing excessive abuse.

## Architecture

### Submission flow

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
write audit log entry
    ↓
return JSON response
```

### Appeal flow

```txt
POST /appeal
    ↓
validate content_id and creator_reasoning
    ↓
find original content decision
    ↓
update status to under_review
    ↓
write appeal entry to audit log
    ↓
return confirmation response
```

### Log flow

```txt
GET /log
    ↓
read audit log file
    ↓
return recent structured entries as JSON
```

## AI Tool Plan

### M3: Submission endpoint + first signal

I will provide the Detection Signals section and Architecture section to the AI tool. I will ask it to generate a Flask app skeleton, a `/submit` route, and the first LLM signal function.

I will verify the output by testing the `/submit` endpoint with curl and checking that the response includes:

- `content_id`
- `creator_id`
- `attribution`
- `confidence`
- `label`

### M4: Second signal + confidence scoring

I will provide the Detection Signals and Uncertainty Representation sections to the AI tool. I will ask it to generate the stylometric scoring function and the confidence-combination logic.

I will verify the scoring by testing at least four inputs:

- clearly AI-generated text
- clearly human-written text
- formal human writing
- lightly edited AI-style text

The scores should vary meaningfully across these examples.

### M5: Production layer

I will provide the Transparency Label Design, Appeals Workflow, Rate Limiting Plan, Audit Log Design, and Architecture sections to the AI tool.

I will ask it to generate:

- the label generation function
- the `/appeal` endpoint
- rate limiting setup
- complete audit logging
- the `/log` endpoint

I will verify that all three label variants are reachable, appeals update content status to `under_review`, rate limiting returns 429 after too many requests, and the audit log shows at least three structured entries.
