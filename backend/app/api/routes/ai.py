from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import settings
from app.core.dependencies import get_current_admin
from app.models.admin import Admin
from app.schemas.ai import DifficultyIn, GenerationResponse, QuestionTypeIn, RegenerateRequest, TopicGenerateRequest
from app.services import quiz_generator

router = APIRouter(prefix="/ai", tags=["ai"])


async def _read_upload(file: UploadFile) -> bytes:
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB}MB upload limit.",
        )
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded file is empty.",
        )
    return content


@router.post("/topic", response_model=GenerationResponse)
def generate_topic_quiz(
    payload: TopicGenerateRequest,
    admin: Admin = Depends(get_current_admin),
) -> GenerationResponse:
    return quiz_generator.generate_from_topic(payload)


@router.post("/document", response_model=GenerationResponse)
async def generate_document_quiz(
    file: UploadFile = File(...),
    question_count: int = Form(default=5, ge=1, le=20),
    difficulty: DifficultyIn = Form(default="mixed"),
    question_type: QuestionTypeIn = Form(default="mcq"),
    admin: Admin = Depends(get_current_admin),
) -> GenerationResponse:
    content = await _read_upload(file)
    return quiz_generator.generate_from_document(
        filename=file.filename or "document",
        content=content,
        question_count=question_count,
        difficulty=difficulty,
        question_type=question_type,
    )


@router.post("/mixed", response_model=GenerationResponse)
async def generate_mixed_quiz(
    file: UploadFile = File(...),
    topic: str = Form(..., min_length=2, max_length=200),
    question_count: int = Form(default=5, ge=1, le=20),
    difficulty: DifficultyIn = Form(default="mixed"),
    question_type: QuestionTypeIn = Form(default="mcq"),
    admin: Admin = Depends(get_current_admin),
) -> GenerationResponse:
    content = await _read_upload(file)
    return quiz_generator.generate_mixed(
        filename=file.filename or "document",
        content=content,
        topic=topic,
        question_count=question_count,
        difficulty=difficulty,
        question_type=question_type,
    )


@router.post("/regenerate", response_model=GenerationResponse)
def regenerate_quiz(
    payload: RegenerateRequest,
    admin: Admin = Depends(get_current_admin),
) -> GenerationResponse:
    return quiz_generator.regenerate(payload)
