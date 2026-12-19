from pydantic import BaseModel
from datetime import datetime


class DocumentMetadata(BaseModel):

    document_id: str

    filename: str

    file_type: str

    file_size: int

    status: str

    uploaded_at: datetime

    sha256: str | None = None


class DocumentUploadResponse(BaseModel):

    success: bool

    message: str

    document: DocumentMetadata
