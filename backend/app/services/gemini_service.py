"""
Thin wrapper around the Google Gemini Flash API (`google-genai` SDK).

Isolates every Gemini-specific concern (client construction, structured
JSON output, timeout enforcement, error translation) behind one function —
`generate_structured` — so `quiz_generator.py` never touches the SDK
directly and swapping models/providers later only means changing this file.
"""
import concurrent.futures
import json

from fastapi import HTTPException, status
from pydantic import BaseModel, ValidationError

from app.core.config import settings

_GENERATION_TIMEOUT_SECONDS = 45.0
_executor = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="gemini")

_client = None

# Hand-built, fully-inlined Gemini schema (Gemini's OpenAPI-subset schema
# format has no $ref/$defs support) for the one shape this app ever
# generates: {"questions": [GeneratedQuestion, ...]}. Passing a Pydantic
# *type* here instead — letting the SDK derive the schema via
# `model_json_schema()` — fails at request time: nested models produce
# $ref/$defs that `google.genai.types.Schema` rejects outright. This was
# only caught by an actual live call, not by any mocked test. The Pydantic
# class is still used below to validate/parse the response text.
_GENERATED_QUESTION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "question": {"type": "STRING"},
        "option_a": {"type": "STRING"},
        "option_b": {"type": "STRING"},
        "option_c": {"type": "STRING", "nullable": True},
        "option_d": {"type": "STRING", "nullable": True},
        "correct_option": {"type": "STRING", "enum": ["A", "B", "C", "D"]},
        "explanation": {"type": "STRING"},
        "difficulty": {"type": "STRING", "enum": ["easy", "medium", "hard"]},
        "estimated_answer_time_seconds": {"type": "INTEGER"},
        "marks": {"type": "INTEGER"},
    },
    "required": [
        "question",
        "option_a",
        "option_b",
        "correct_option",
        "explanation",
        "difficulty",
        "estimated_answer_time_seconds",
        "marks",
    ],
}

_GENERATED_QUIZ_SCHEMA = {
    "type": "OBJECT",
    "properties": {"questions": {"type": "ARRAY", "items": _GENERATED_QUESTION_SCHEMA}},
    "required": ["questions"],
}


def _get_client():
    global _client
    if _client is not None:
        return _client

    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY.startswith("replace-with"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini API key is not configured on the server.",
        )

    from google import genai

    _client = genai.Client(
        api_key=settings.GEMINI_API_KEY,
        http_options={"timeout": int(_GENERATION_TIMEOUT_SECONDS * 1000)},  # ms
    )
    return _client


def _call_gemini(prompt: str, response_schema: type[BaseModel]):
    """`response_schema` (a Pydantic type) is accepted for signature/testing
    symmetry with `generate_structured`, but the actual wire-format schema
    sent to Gemini is always the hand-built `_GENERATED_QUIZ_SCHEMA` dict —
    see the module docstring note above for why."""
    from google.genai import types

    client = _get_client()
    return client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_GENERATED_QUIZ_SCHEMA,
            temperature=0.4,
        ),
    )


def generate_structured(prompt: str, response_schema: type[BaseModel]) -> BaseModel:
    """Calls Gemini with structured-JSON-output enforced by `response_schema`,
    and enforces an app-level timeout independent of the SDK's own (so
    behavior is identical and testable regardless of SDK version)."""
    from google.genai import errors as genai_errors

    future = _executor.submit(_call_gemini, prompt, response_schema)
    try:
        response = future.result(timeout=_GENERATION_TIMEOUT_SECONDS)
    except concurrent.futures.TimeoutError:
        future.cancel()
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The AI request timed out. Please try again.",
        )
    except genai_errors.ClientError as exc:
        if exc.code == 429:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Gemini API rate limit reached. Please wait a moment and try again.",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini API rejected the request: {exc.message or exc}",
        )
    except genai_errors.ServerError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini API is temporarily unavailable: {exc.message or exc}",
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 — last-resort guard around a third-party SDK
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini API call failed: {exc}",
        )

    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, response_schema):
        return parsed

    # Fall back to manual parsing if structured-output parsing didn't
    # populate `.parsed` (e.g. the model's raw text didn't perfectly match
    # the schema) — this is the "invalid JSON" failure mode made explicit.
    raw_text = getattr(response, "text", None)
    if not raw_text:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini returned an empty response.",
        )
    try:
        data = json.loads(raw_text)
        return response_schema.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini returned data that could not be parsed as valid JSON: {exc}",
        )
