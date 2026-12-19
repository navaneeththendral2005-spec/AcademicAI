import aiofiles
import uuid
import hashlib

from pathlib import Path
from datetime import datetime, timezone

from fastapi import UploadFile, HTTPException

from app.core.config import (
    UPLOAD_DIR,
    MAX_FILE_SIZE,
    CHUNK_SIZE
)

from app.utils.file_validator import validate_uploaded_file


async def save_document(file: UploadFile):

    file_path = None

    try:

        extension, detected_mime = await validate_uploaded_file(file)

        document_id = str(uuid.uuid4())

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        stored_filename = f"{document_id}{extension}"

        file_path = UPLOAD_DIR / stored_filename

        total_size = 0

        sha256_hash = hashlib.sha256()

        async with aiofiles.open(file_path, "wb") as output:

            while True:

                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:

                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds the maximum allowed size of 100 MB."
                    )

                sha256_hash.update(chunk)

                await output.write(chunk)

        if total_size == 0:

            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty."
            )

        return {
            "document_id": document_id,
            "filename": Path(file.filename).name,
            "stored_filename": stored_filename,
            "file_type": detected_mime,
            "file_size": total_size,
            "sha256": sha256_hash.hexdigest(),
            "status": "uploaded",
            "uploaded_at": datetime.now(timezone.utc)
        }

    except Exception:

        if file_path is not None and file_path.exists():
            file_path.unlink()

        raise

    finally:

        await file.close()
