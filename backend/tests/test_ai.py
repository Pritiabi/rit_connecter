"""
Tests for AI quiz generation (Phase 5).

All Gemini calls are mocked — no network access or real API key is needed
for this suite to run. `gemini_service.generate_structured` is patched for
the "happy path" tests; `gemini_service._call_gemini` is patched (leaving
the real error-translation logic in `generate_structured` under test) for
the rate-limit/timeout/invalid-JSON cases.
"""
import io

import pytest

from app.schemas.ai import GeneratedQuestion, GeneratedQuizPayload
from app.services import document_parser, gemini_service, quiz_generator


def _fake_question(**overrides):
    defaults = dict(
        question="What is the capital of France?",
        option_a="Paris",
        option_b="Berlin",
        option_c="Madrid",
        option_d="Rome",
        correct_option="A",
        explanation="Paris has been the capital since the 12th century.",
        difficulty="easy",
        estimated_answer_time_seconds=20,
        marks=500,
    )
    defaults.update(overrides)
    return GeneratedQuestion(**defaults)


def _fake_payload(count=3, **overrides):
    return GeneratedQuizPayload(questions=[_fake_question(**overrides) for _ in range(count)])


# --------------------------------------------------------------------------
# document_parser — real extraction, no mocking needed
# --------------------------------------------------------------------------


def test_extract_txt_success():
    text, truncated = document_parser.extract_text("notes.txt", b"Photosynthesis converts light into energy.")
    assert "Photosynthesis" in text
    assert truncated is False


def test_extract_txt_empty_rejected():
    with pytest.raises(Exception) as exc_info:
        document_parser.extract_text("notes.txt", b"   \n\t  ")
    assert exc_info.value.status_code == 422


def test_extract_unsupported_extension_rejected():
    with pytest.raises(Exception) as exc_info:
        document_parser.extract_text("notes.exe", b"whatever")
    assert exc_info.value.status_code == 415


def test_extract_pdf_success():
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "The mitochondria is the powerhouse of the cell.")
    pdf_bytes = doc.tobytes()
    doc.close()

    text, truncated = document_parser.extract_text("biology.pdf", pdf_bytes)
    assert "mitochondria" in text.lower()
    assert truncated is False


def test_extract_docx_success():
    import docx

    document = docx.Document()
    document.add_paragraph("Newton's second law: force equals mass times acceleration.")
    buffer = io.BytesIO()
    document.save(buffer)

    text, truncated = document_parser.extract_text("physics.docx", buffer.getvalue())
    assert "Newton" in text
    assert truncated is False


def test_extract_truncates_long_documents():
    long_text = "word " * 5000  # well over MAX_DOCUMENT_CHARS
    text, truncated = document_parser.extract_text("essay.txt", long_text.encode())
    assert truncated is True
    assert len(text) == document_parser.MAX_DOCUMENT_CHARS


# --------------------------------------------------------------------------
# quiz_generator — validation logic, no mocking needed
# --------------------------------------------------------------------------


def test_validate_drops_invalid_keeps_valid():
    questions = [
        _fake_question(question=""),  # empty text
        _fake_question(marks=0),  # non-positive marks
        _fake_question(estimated_answer_time_seconds=0),  # non-positive timer
        _fake_question(correct_option="C", option_c=None),  # dangling correct_option
        _fake_question(),  # valid
    ]
    result = quiz_generator._validate_generated_questions(questions)
    assert len(result) == 1


def test_validate_all_invalid_raises():
    with pytest.raises(Exception) as exc_info:
        quiz_generator._validate_generated_questions([_fake_question(question="")])
    assert exc_info.value.status_code == 502


def test_prompt_mentions_true_false_rules():
    prompt = quiz_generator._build_prompt(
        method="topic", topic="History", document_text=None, count=5,
        difficulty="medium", question_type="true_false",
    )
    assert "True/False" in prompt
    assert "History" in prompt


def test_prompt_includes_avoid_questions():
    prompt = quiz_generator._build_prompt(
        method="topic", topic="History", document_text=None, count=3,
        difficulty="mixed", question_type="mcq", avoid_questions=["Old question?"],
    )
    assert "Old question?" in prompt


# --------------------------------------------------------------------------
# /ai/topic
# --------------------------------------------------------------------------


def test_ai_topic_success(client, auth_headers, monkeypatch):
    monkeypatch.setattr(gemini_service, "generate_structured", lambda prompt, schema: _fake_payload(3))

    response = client.post(
        "/api/v1/ai/topic",
        headers=auth_headers,
        json={"topic": "World Capitals", "question_count": 3, "difficulty": "easy", "question_type": "mcq"},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["questions"]) == 3
    assert body["questions"][0]["temp_id"]
    assert "World Capitals" in body["source_note"]


def test_ai_topic_requires_auth(client):
    response = client.post("/api/v1/ai/topic", json={"topic": "History", "question_count": 3})
    assert response.status_code == 401


def test_ai_topic_rejects_short_topic(client, auth_headers):
    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "X", "question_count": 3}
    )
    assert response.status_code == 422


def test_ai_topic_partial_valid_batch_still_succeeds(client, auth_headers, monkeypatch):
    """2 of 3 generated questions are bad — the endpoint should still return the good one."""
    payload = GeneratedQuizPayload(
        questions=[_fake_question(), _fake_question(question=""), _fake_question(marks=0)]
    )
    monkeypatch.setattr(gemini_service, "generate_structured", lambda prompt, schema: payload)

    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "World Capitals", "question_count": 3}
    )
    assert response.status_code == 200
    assert len(response.json()["questions"]) == 1


# --------------------------------------------------------------------------
# /ai/document
# --------------------------------------------------------------------------


def test_ai_document_success(client, auth_headers, monkeypatch):
    monkeypatch.setattr(gemini_service, "generate_structured", lambda prompt, schema: _fake_payload(2))

    response = client.post(
        "/api/v1/ai/document",
        headers=auth_headers,
        files={"file": ("notes.txt", b"Photosynthesis converts light into chemical energy.", "text/plain")},
        data={"question_count": "2", "difficulty": "medium", "question_type": "mcq"},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["questions"]) == 2
    assert body["document_text"] is not None
    assert "notes.txt" in body["source_note"]


def test_ai_document_empty_file_rejected(client, auth_headers):
    response = client.post(
        "/api/v1/ai/document",
        headers=auth_headers,
        files={"file": ("notes.txt", b"", "text/plain")},
    )
    assert response.status_code == 422


def test_ai_document_unsupported_extension_rejected(client, auth_headers, monkeypatch):
    monkeypatch.setattr(gemini_service, "generate_structured", lambda prompt, schema: _fake_payload(1))
    response = client.post(
        "/api/v1/ai/document",
        headers=auth_headers,
        files={"file": ("notes.exe", b"not a real document", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_ai_document_requires_auth(client):
    response = client.post(
        "/api/v1/ai/document", files={"file": ("notes.txt", b"content", "text/plain")}
    )
    assert response.status_code == 401


# --------------------------------------------------------------------------
# /ai/mixed
# --------------------------------------------------------------------------


def test_ai_mixed_success(client, auth_headers, monkeypatch):
    monkeypatch.setattr(gemini_service, "generate_structured", lambda prompt, schema: _fake_payload(2))

    response = client.post(
        "/api/v1/ai/mixed",
        headers=auth_headers,
        files={"file": ("notes.txt", b"The mitochondria is the powerhouse of the cell.", "text/plain")},
        data={"topic": "Cell Biology", "question_count": "2"},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["questions"]) == 2
    assert "Cell Biology" in body["source_note"]
    assert "notes.txt" in body["source_note"]


def test_ai_mixed_requires_topic(client, auth_headers):
    response = client.post(
        "/api/v1/ai/mixed",
        headers=auth_headers,
        files={"file": ("notes.txt", b"content", "text/plain")},
        data={},  # topic omitted
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------
# /ai/regenerate
# --------------------------------------------------------------------------


def test_ai_regenerate_topic_success(client, auth_headers, monkeypatch):
    monkeypatch.setattr(gemini_service, "generate_structured", lambda prompt, schema: _fake_payload(1))

    response = client.post(
        "/api/v1/ai/regenerate",
        headers=auth_headers,
        json={"method": "topic", "topic": "World Capitals", "question_count": 1, "avoid_questions": ["Old Q?"]},
    )
    assert response.status_code == 200
    assert len(response.json()["questions"]) == 1


def test_ai_regenerate_document_requires_document_text(client, auth_headers):
    response = client.post(
        "/api/v1/ai/regenerate",
        headers=auth_headers,
        json={"method": "document", "question_count": 1},
    )
    assert response.status_code == 422


def test_ai_regenerate_topic_requires_topic(client, auth_headers):
    response = client.post(
        "/api/v1/ai/regenerate",
        headers=auth_headers,
        json={"method": "topic", "question_count": 1},
    )
    assert response.status_code == 422


def test_ai_regenerate_mixed_requires_both(client, auth_headers):
    response = client.post(
        "/api/v1/ai/regenerate",
        headers=auth_headers,
        json={"method": "mixed", "topic": "Cell Biology", "question_count": 1},
    )
    assert response.status_code == 422  # document_text still missing


# --------------------------------------------------------------------------
# gemini_service — error translation (Gemini-side failure handling)
# --------------------------------------------------------------------------


class _FakeReplayResponse:
    """Mimics the SDK's replay-response shape closely enough for
    APIError.__init__'s non-requests.Response branch to parse it."""

    def __init__(self, error_dict):
        self.body_segments = [{"error": error_dict}]


def test_gemini_rate_limit_translated_to_429(client, auth_headers, monkeypatch):
    from google.genai import errors as genai_errors

    def fake_call(prompt, schema):
        raise genai_errors.ClientError(
            429, _FakeReplayResponse({"code": 429, "message": "quota exceeded", "status": "RESOURCE_EXHAUSTED"})
        )

    monkeypatch.setattr(gemini_service, "_call_gemini", fake_call)
    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "World Capitals", "question_count": 1}
    )
    assert response.status_code == 429


def test_gemini_server_error_translated_to_502(client, auth_headers, monkeypatch):
    from google.genai import errors as genai_errors

    def fake_call(prompt, schema):
        raise genai_errors.ServerError(
            500, _FakeReplayResponse({"code": 500, "message": "internal error", "status": "INTERNAL"})
        )

    monkeypatch.setattr(gemini_service, "_call_gemini", fake_call)
    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "World Capitals", "question_count": 1}
    )
    assert response.status_code == 502


def test_gemini_timeout_translated_to_504(client, auth_headers, monkeypatch):
    import time

    def slow_call(prompt, schema):
        time.sleep(1)
        return _fake_payload(1)

    monkeypatch.setattr(gemini_service, "_call_gemini", slow_call)
    monkeypatch.setattr(gemini_service, "_GENERATION_TIMEOUT_SECONDS", 0.05)

    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "World Capitals", "question_count": 1}
    )
    assert response.status_code == 504


def test_gemini_invalid_json_translated_to_502(client, auth_headers, monkeypatch):
    class _FakeResponse:
        parsed = None
        text = "not valid json {"

    monkeypatch.setattr(gemini_service, "_call_gemini", lambda prompt, schema: _FakeResponse())
    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "World Capitals", "question_count": 1}
    )
    assert response.status_code == 502


def test_gemini_missing_api_key_returns_503(client, auth_headers, monkeypatch):
    monkeypatch.setattr(gemini_service, "_client", None)
    from app.core.config import settings

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    response = client.post(
        "/api/v1/ai/topic", headers=auth_headers, json={"topic": "World Capitals", "question_count": 1}
    )
    assert response.status_code == 503
