import firebase_admin
from firebase_admin import credentials, auth, firestore, storage
from datetime import datetime
from config.settings import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()


# Initialize Firebase as a singleton
def init_firebase():
    if not firebase_admin._apps:
        cred = credentials.Certificate(settings.firebase_credentials_path)
        firebase_admin.initialize_app(cred, {
            "storageBucket": settings.firebase_storage_bucket
        })
        logger.info("✅ Firebase initialized")

init_firebase()


#  Auth 
def verify_firebase_token(id_token: str) -> dict:
    """
    Verify Firebase ID token sent from Flutter app.
    Returns: { uid, email, display_name }
    """
    try:
        decoded = auth.verify_id_token(id_token)
        return {
            "uid": decoded["uid"],
            "email": decoded.get("email"),
            "display_name": decoded.get("name"),
        }
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        raise ValueError(f"Invalid Firebase token: {str(e)}")


# Firestore
def get_db():
    return firestore.client()


def save_pdf_document(uid: str, doc_data: dict) -> str:
    """
    Save PDF metadata to Firestore.
    Returns: document ID
    """
    db = get_db()
    doc_ref = db.collection("users").document(uid) \
                .collection("pdf_documents").document()

    doc_data["created_at"] = datetime.utcnow()
    doc_data["uid"] = uid
    doc_ref.set(doc_data)

    return doc_ref.id


def get_pdf_document(uid: str, doc_id: str) -> dict | None:
    """Get a single PDF document by ID."""
    db = get_db()
    doc = db.collection("users").document(uid) \
            .collection("pdf_documents").document(doc_id).get()

    if doc.exists:
        data = doc.to_dict()
        data["doc_id"] = doc.id
        return data
    return None


def get_all_pdf_documents(uid: str) -> list[dict]:
    """Get all PDF documents uploaded by a user."""
    db = get_db()
    docs = db.collection("users").document(uid) \
             .collection("pdf_documents") \
             .order_by("created_at", direction=firestore.Query.DESCENDING) \
             .stream()

    result = []
    for doc in docs:
        data = doc.to_dict()
        data["doc_id"] = doc.id
        result.append(data)
    return result


def update_pdf_summary(uid: str, doc_id: str, summary: str, key_points: list[str]):
    """Cache generated summary back into Firestore to avoid re-generating."""
    db = get_db()
    db.collection("users").document(uid) \
      .collection("pdf_documents").document(doc_id) \
      .update({
          "summary": summary,
          "key_points": key_points,
          "has_summary": True,
          "summarized_at": datetime.utcnow()
      })


def save_quiz_result(uid: str, doc_id: str, score: int, total: int, time_taken: int):
    """Save quiz score result to Firestore."""
    db = get_db()
    db.collection("users").document(uid) \
      .collection("quiz_results").add({
          "doc_id": doc_id,
          "score": score,
          "total": total,
          "percentage": round((score / total) * 100),
          "time_taken_seconds": time_taken,
          "taken_at": datetime.utcnow()
      })


def delete_pdf_document(uid: str, doc_id: str):
    """Delete PDF metadata from Firestore."""
    db = get_db()
    db.collection("users").document(uid) \
      .collection("pdf_documents").document(doc_id).delete()


# Firebase Storage 
def upload_pdf_to_storage(uid: str, doc_id: str, pdf_bytes: bytes, filename: str) -> str:
    """
    Upload PDF file to Firebase Storage.
    Returns: public download URL
    """
    bucket = storage.bucket()
    blob_path = f"pdfs/{uid}/{doc_id}/{filename}"
    blob = bucket.blob(blob_path)

    blob.upload_from_string(pdf_bytes, content_type="application/pdf")
    blob.make_public()

    logger.info(f"✅ PDF uploaded to Firebase Storage: {blob_path}")
    return blob.public_url


def delete_pdf_from_storage(uid: str, doc_id: str, filename: str):
    """Delete PDF file from Firebase Storage."""
    bucket = storage.bucket()
    blob_path = f"pdfs/{uid}/{doc_id}/{filename}"
    blob = bucket.blob(blob_path)
    if blob.exists():
        blob.delete()