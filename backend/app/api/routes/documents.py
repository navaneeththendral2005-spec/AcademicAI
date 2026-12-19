import logging
import json
from pathlib import Path
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from starlette.concurrency import run_in_threadpool

from app.core.config import UPLOAD_DIR
from app import db
from app.services.auth_service import current_user
from app.services.learning_service import index_extracted_document
from app.services.pdf_processor import extract_pdf
from app.services.docx_processor import extract_docx
from app.services.pptx_processor import extract_pptx
from app.services.ocr_processor import extract_image_document
from app.services.document_processor import save_document
from app.schemas.document import DocumentUploadResponse


router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Document Management"]
)


@router.post(
    "/upload",
    response_model=DocumentUploadResponse
)
async def upload_document(file: UploadFile = File(...), user=Depends(current_user)):

    try:

        document = await save_document(file)
        try:
            db.create_document(user["id"], document)
        except Exception:
            (UPLOAD_DIR / document["stored_filename"]).unlink(missing_ok=True)
            raise

        return {
            "success": True,
            "message": "Document uploaded successfully.",
            "document": document
        }

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while uploading the document."
        ) from error

@router.post("/{document_id}/extract")
async def extract_document(document_id: str, user=Depends(current_user)):

    try:
        document_id = str(UUID(document_id))
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        ) from error

    document_record = db.get_document(user["id"], document_id)
    if document_record is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    stored_path = next(
        (UPLOAD_DIR / f"{document_id}{extension}" for extension in (".pdf", ".docx", ".pptx", ".jpg", ".jpeg", ".png")
         if (UPLOAD_DIR / f"{document_id}{extension}").exists()),
        None,
    )

    if stored_path is None:

        raise HTTPException(status_code=404, detail="Uploaded document was not found.")

    processors = {
        ".pdf": extract_pdf,
        ".docx": extract_docx,
        ".pptx": extract_pptx,
        ".jpg": extract_image_document,
        ".jpeg": extract_image_document,
        ".png": extract_image_document,
    }
    processor = processors.get(stored_path.suffix.lower())
    if processor is None:
        raise HTTPException(
            status_code=415,
            detail="Extraction is currently supported for PDF, DOCX, PPTX, JPG, JPEG and PNG files.",
        )

    try:

        result = await run_in_threadpool(
            processor,
            document_id,
            stored_path,
        )
        completed = result.get("status") == "processed"
        output_json = Path(result["output_files"]["json"])
        extracted = json.loads(output_json.read_text(encoding="utf-8"))
        chunk_count = index_extracted_document(user["id"], document_id, extracted)
        result["indexed_chunks"] = chunk_count
        final_status = result.get("status", "partial")
        db.update_document_status(user["id"], document_id, final_status, result.get("statistics", {}))

        return {

            "success": completed,

            "message": (
                "Document extraction completed successfully."
                if completed
                else "Document extraction completed with partial results."
            ),

            "result": result

        }

    except FileNotFoundError as error:
        db.update_document_status(user["id"], document_id, "failed")

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except HTTPException:
        db.update_document_status(user["id"], document_id, "failed")
        raise

    except Exception as error:

        logger.exception("Document extraction failed for %s", document_id)
        db.update_document_status(user["id"], document_id, "failed")

        raise HTTPException(
            status_code=500,
            detail="Document extraction failed. Check the backend logs."
        ) from error


@router.get("")
def list_user_documents(user=Depends(current_user)):
    documents = []
    for row in db.list_documents(user["id"]):
        item = dict(row)
        item["statistics"] = json.loads(item.pop("statistics_json") or "{}")
        documents.append(item)
    return documents


@router.get("/{document_id}")
def get_user_document(document_id: str, user=Depends(current_user)):
    try:
        document_id = str(UUID(document_id))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid document ID.") from error
    record = db.get_document(user["id"], document_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    item = dict(record)
    item["statistics"] = json.loads(item.pop("statistics_json") or "{}")
    return item


@router.get("/{document_id}/content")
def get_document_content(document_id: str, user=Depends(current_user)):
    try:
        document_id = str(UUID(document_id))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid document ID.") from error
    if db.get_document(user["id"], document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    output_path = UPLOAD_DIR.parent / "processed" / document_id / "extracted_data.json"
    if not output_path.is_file():
        raise HTTPException(status_code=409, detail="Document has not been processed yet.")
    return json.loads(output_path.read_text(encoding="utf-8"))
