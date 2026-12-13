import logging
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, UploadFile, File, HTTPException
from starlette.concurrency import run_in_threadpool

from app.core.config import UPLOAD_DIR
from app.services.pdf_processor import extract_pdf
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
async def upload_document(file: UploadFile = File(...)):

    try:

        document = await save_document(file)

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
async def extract_document(document_id: str):

    try:
        document_id = str(UUID(document_id))
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        ) from error

    pdf_path = UPLOAD_DIR / f"{document_id}.pdf"

    if not pdf_path.exists():

        raise HTTPException(
            status_code=404,
            detail="PDF document not found."
        )

    try:

        result = await run_in_threadpool(
            extract_pdf,
            document_id,
            pdf_path
        )

        return {

            "success": True,

            "message": "PDF extraction completed successfully.",

            "result": result

        }

    except FileNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except Exception as error:

        logger.exception(
            "PDF extraction failed for %s",
            document_id
        )

        raise HTTPException(
            status_code=500,
            detail="PDF extraction failed. Check the backend logs."
        ) from error
