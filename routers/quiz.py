from fastapi import APIRouter, HTTPException, Depends
from models.schemas import QuizRequest, QuizResponse, QuizResultRequest
from services.gemini_service import generate_quiz
from services.firebase_service import get_pdf_document, save_quiz_result
from routers.auth import get_current_user
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/quiz", tags=["Quiz"])


@router.post("/generate", response_model=QuizResponse)
async def generate_quiz_endpoint(
    request: QuizRequest,
    user: dict = Depends(get_current_user),
):
    """
    Generate MCQ quiz questions from PDF notes.
    num_questions: 2 to 15
    """
    uid = user["uid"]

    # Validate question count
    if not 2 <= request.num_questions <= 15:
        raise HTTPException(
            status_code=400,
            detail="num_questions must be between 2 and 15"
        )

    doc = get_pdf_document(uid, request.doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    text = doc.get("extracted_text", "")
    if not text:
        raise HTTPException(status_code=422, detail="No text found. Please re-upload the PDF.")

    # Generate quiz via Gemini
    try:
        questions = generate_quiz(text, request.num_questions)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    return QuizResponse(
        doc_id=request.doc_id,
        questions=questions,
        total=len(questions),
    )


@router.post("/submit-result")
async def submit_quiz_result(
    request: QuizResultRequest,
    user: dict = Depends(get_current_user),
):
    """Save student quiz result to Firestore."""
    uid = user["uid"]

    if request.total <= 0:
        raise HTTPException(status_code=400, detail="Total questions cannot be zero")

    try:
        save_quiz_result(
            uid,
            request.doc_id,
            request.score,
            request.total,
            request.time_taken_seconds,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    percentage = round((request.score / request.total) * 100)
    return {
        "message": "✅ Result saved successfully!",
        "score": request.score,
        "total": request.total,
        "percentage": percentage,
        "grade": get_grade(percentage),
    }


def get_grade(percentage: int) -> str:
    """Return grade label based on percentage score."""
    if percentage >= 90:
        return "A+ 🏆"
    elif percentage >= 75:
        return "A 🎯"
    elif percentage >= 60:
        return "B 👍"
    elif percentage >= 50:
        return "C 📚"
    else:
        return "D — Keep practicing! 💪"