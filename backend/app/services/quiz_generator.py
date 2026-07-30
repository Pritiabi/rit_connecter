"""Orchestrates AI quiz generation: builds the Gemini prompt for each of the
three methods (topic / document / mixed) plus regeneration, calls
gemini_service, and sanity-checks the result before handing it back to the
API layer. Nothing here writes to the database."""
from fastapi import HTTPException, status

from app.schemas.ai import (
    DifficultyIn,
    GeneratedQuestion,
    GeneratedQuestionOut,
    GeneratedQuizPayload,
    GenerationResponse,
    QuestionTypeIn,
    RegenerateRequest,
    TopicGenerateRequest,
)
from app.services import document_parser, gemini_service


def _build_prompt(
    *,
    method: str,
    topic: str | None,
    document_text: str | None,
    count: int,
    difficulty: DifficultyIn,
    question_type: QuestionTypeIn,
    avoid_questions: list[str] | None = None,
) -> str:
    lines = [
        "You are an expert quiz question writer for a college event quiz platform.",
        f"Generate exactly {count} quiz question(s).",
    ]

    if question_type == "true_false":
        lines.append(
            'Question type: True/False. For every question, option_a must be "True", '
            "option_b must be \"False\", and option_c/option_d must be null."
        )
    else:
        lines.append(
            "Question type: multiple choice. Every question needs exactly four "
            "distinct, plausible options in option_a, option_b, option_c, option_d."
        )

    if difficulty == "mixed":
        lines.append("Vary the difficulty across easy, medium, and hard.")
    else:
        lines.append(f"Target difficulty: {difficulty}.")

    if method == "topic":
        lines.append(f'Topic: "{topic}".')
    elif method == "document":
        lines.append(
            "Base every question ONLY on the SOURCE DOCUMENT below. Do not use "
            "outside knowledge — if the document doesn't support a question, "
            "generate fewer questions instead."
        )
        lines.append(f'SOURCE DOCUMENT:\n"""\n{document_text}\n"""')
    else:  # mixed
        lines.append(
            f"Generate primarily from the SOURCE DOCUMENT below. Only if it does not "
            f'contain enough material for {count} good questions, fill the remaining '
            f'gaps using your general knowledge of the topic: "{topic}".'
        )
        lines.append(f'SOURCE DOCUMENT:\n"""\n{document_text}\n"""')

    if avoid_questions:
        joined = "; ".join(avoid_questions[:20])
        lines.append(f"Do not repeat or closely resemble these existing questions: {joined}")

    lines.append(
        "Every question needs: question, option_a, option_b, option_c, option_d, "
        "correct_option (A, B, C, or D), explanation (1-2 sentences), difficulty "
        "(easy, medium, or hard), estimated_answer_time_seconds (10-90), and marks "
        "(100-1000, harder questions worth more)."
    )
    lines.append("Return ONLY the structured JSON output — no markdown, no commentary, no code fences.")
    return "\n".join(lines)


def _validate_generated_questions(questions: list[GeneratedQuestion]) -> list[GeneratedQuestion]:
    """Drops any question Gemini returned that fails basic sanity checks
    (empty text, dangling correct_option, non-positive marks/timer) rather
    than failing the whole batch over one bad item. Raises only if nothing
    usable came back at all — the "invalid JSON" / malformed-output case."""
    valid: list[GeneratedQuestion] = []
    for q in questions:
        options = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}
        correct_text = options.get(q.correct_option.value)
        if not q.question or not q.question.strip():
            continue
        if not (q.option_a and q.option_a.strip()) or not (q.option_b and q.option_b.strip()):
            continue
        if not correct_text or not correct_text.strip():
            continue
        if q.marks <= 0 or q.estimated_answer_time_seconds <= 0:
            continue
        valid.append(q)

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini did not return any usable questions. Please try again.",
        )
    return valid


def _to_response(questions: list[GeneratedQuestion], *, source_note: str, document_text: str | None = None,
                  truncated: bool = False) -> GenerationResponse:
    return GenerationResponse(
        questions=[GeneratedQuestionOut(**q.model_dump()) for q in questions],
        source_note=source_note,
        document_text=document_text,
        truncated=truncated,
    )


def generate_from_topic(payload: TopicGenerateRequest) -> GenerationResponse:
    prompt = _build_prompt(
        method="topic",
        topic=payload.topic,
        document_text=None,
        count=payload.question_count,
        difficulty=payload.difficulty,
        question_type=payload.question_type,
    )
    result = gemini_service.generate_structured(prompt, GeneratedQuizPayload)
    questions = _validate_generated_questions(result.questions)
    return _to_response(questions, source_note=f'Generated from topic "{payload.topic}".')


def generate_from_document(
    *, filename: str, content: bytes, question_count: int, difficulty: DifficultyIn, question_type: QuestionTypeIn
) -> GenerationResponse:
    document_text, truncated = document_parser.extract_text(filename, content)
    prompt = _build_prompt(
        method="document",
        topic=None,
        document_text=document_text,
        count=question_count,
        difficulty=difficulty,
        question_type=question_type,
    )
    result = gemini_service.generate_structured(prompt, GeneratedQuizPayload)
    questions = _validate_generated_questions(result.questions)
    return _to_response(
        questions,
        source_note=f'Generated from document "{filename}".',
        document_text=document_text,
        truncated=truncated,
    )


def generate_mixed(
    *,
    filename: str,
    content: bytes,
    topic: str,
    question_count: int,
    difficulty: DifficultyIn,
    question_type: QuestionTypeIn,
) -> GenerationResponse:
    document_text, truncated = document_parser.extract_text(filename, content)
    prompt = _build_prompt(
        method="mixed",
        topic=topic,
        document_text=document_text,
        count=question_count,
        difficulty=difficulty,
        question_type=question_type,
    )
    result = gemini_service.generate_structured(prompt, GeneratedQuizPayload)
    questions = _validate_generated_questions(result.questions)
    return _to_response(
        questions,
        source_note=f'Generated from document "{filename}" + topic "{topic}".',
        document_text=document_text,
        truncated=truncated,
    )


def regenerate(payload: RegenerateRequest) -> GenerationResponse:
    if payload.method in ("document", "mixed") and not payload.document_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="document_text is required to regenerate for the document/mixed method.",
        )
    if payload.method in ("topic", "mixed") and not payload.topic:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="topic is required to regenerate for the topic/mixed method.",
        )

    prompt = _build_prompt(
        method=payload.method,
        topic=payload.topic,
        document_text=payload.document_text,
        count=payload.question_count,
        difficulty=payload.difficulty,
        question_type=payload.question_type,
        avoid_questions=payload.avoid_questions,
    )
    result = gemini_service.generate_structured(prompt, GeneratedQuizPayload)
    questions = _validate_generated_questions(result.questions)

    labels = {
        "topic": f'topic "{payload.topic}"',
        "document": "the uploaded document",
        "mixed": f'the uploaded document + topic "{payload.topic}"',
    }
    return _to_response(
        questions,
        source_note=f"Regenerated from {labels[payload.method]}.",
        document_text=payload.document_text,
    )
