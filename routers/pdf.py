from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, status
from models.schemas import PDFUploadResponse, PDFDocument
from services.pdf_service import extract_text_from_pdf, validate_pdf_size
from services.firebase_service import (
    upload_pdf_to_storage,
    save_pdf_document,
    get_all_pdf_documents,
    get_pdf_document,
    delete_pdf_document,
    delete_pdf_from_storage,
)
from routers.auth import get_current_user
import logging
import uuid

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pdf", tags=["PDF"])


@router.post("/upload", response_model=PDFUploadResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    """
    Upload a PDF file.
    Flutter: send as multipart/form-data.
    """
    # Validate file type
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed"
        )

    # Read file bytes
    pdf_bytes = await file.read()

    # Check file size
    try:
        validate_pdf_size(pdf_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Extract text from PDF
    try:
        extracted_text, page_count = extract_text_from_pdf(pdf_bytes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    if not extracted_text.strip():
        raise HTTPException(
            status_code=422,
            detail="No text found in PDF. Scanned image PDFs are not supported."
        )

    # Generate unique document ID
    doc_id = str(uuid.uuid4())
    uid = user["uid"]

    # Upload to Firebase Storage
    try:
        file_url = upload_pdf_to_storage(uid, doc_id, pdf_bytes, file.filename)
    except Exception as e:
        logger.error(f"Storage upload failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to upload file")

    # Save metadata to Firestore
    doc_data = {
        "title": file.filename.replace(".pdf", ""),
        "filename": file.filename,
        "file_url": file_url,
        "page_count": page_count,
        "extracted_text": extracted_text,
        "has_summary": False,
        "summary": None,
        "key_points": [],
    }

    try:
        saved_doc_id = save_pdf_document(uid, doc_data)
    except Exception as e:
        logger.error(f"Firestore save failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to save to database")

    return PDFUploadResponse(
        doc_id=saved_doc_id,
        title=doc_data["title"],
        page_count=page_count,
        file_url=file_url,
        message=f"✅ '{file.filename}' uploaded successfully! {page_count} pages extracted."
    )


@router.get("/list", response_model=list[PDFDocument])
async def list_pdfs(user: dict = Depends(get_current_user)):
    """Get all PDFs uploaded by the current user."""
    try:
        docs = get_all_pdf_documents(user["uid"])
        return [
            PDFDocument(
                doc_id=d["doc_id"],
                title=d["title"],
                file_url=d["file_url"],
                page_count=d["page_count"],
                created_at=d["created_at"],
                has_summary=d.get("has_summary", False),
            )
            for d in docs
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{doc_id}")
async def delete_pdf(doc_id: str, user: dict = Depends(get_current_user)):
    """Delete a PDF document and its file from storage."""
    uid = user["uid"]
    doc = get_pdf_document(uid, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    delete_pdf_from_storage(uid, doc_id, doc["filename"])
    delete_pdf_document(uid, doc_id)

    return {"message": "✅ PDF deleted successfully"}