from fastapi import APIRouter, HTTPException, Depends
from models.schemas import SummaryRequest, SummaryResponse
from services.gemini_service import summarize_text
from services.firebase_service import get_pdf_document, update_pdf_summary
from routers.auth import get_current_user
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/summary", tags=["Summary"])


@router.post("/generate", response_model=SummaryResponse)
async def generate_summary(
    request: SummaryRequest,
    user: dict = Depends(get_current_user),
):
    """
    Generate AI summary for a PDF document.
    Returns cached summary if already generated to avoid unnecessary Gemini API calls.
    """
    uid = user["uid"]
    doc = get_pdf_document(uid, request.doc_id)

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Return cached summary if already generated
    if doc.get("has_summary") and doc.get("summary"):
        logger.info(f"Returning cached summary for {request.doc_id}")
        return SummaryResponse(
            doc_id=request.doc_id,
            summary=doc["summary"],
            key_points=doc.get("key_points", []),
        )

    # Get extracted text
    text = doc.get("extracted_text", "")
    if not text:
        raise HTTPException(status_code=422, detail="No text found. Please re-upload the PDF.")

    # Generate summary via Gemini
    try:
        summary, key_points = summarize_text(text)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    # Cache summary to Firestore
    try:
        update_pdf_summary(uid, request.doc_id, summary, key_points)
    except Exception as e:
        logger.warning(f"Failed to cache summary (non-critical): {e}")

    return SummaryResponse(
        doc_id=request.doc_id,
        summary=summary,
        key_points=key_points,
    )