import zipfile

from pathlib import Path
from fastapi import UploadFile, HTTPException

from app.core.config import (
    ALLOWED_EXTENSIONS,
    ALLOWED_MIME_TYPES,
    MAX_FILE_SIZE,
    MAX_ARCHIVE_ENTRIES,
    MAX_UNCOMPRESSED_SIZE,
    MAX_COMPRESSION_RATIO
)


# Expected file signatures
FILE_SIGNATURES = {
    ".pdf": [b"%PDF-"],

    ".png": [b"\x89PNG\r\n\x1a\n"],

    ".jpg": [b"\xff\xd8\xff"],

    ".jpeg": [b"\xff\xd8\xff"]
}


# Required components inside Office documents
OFFICE_REQUIRED_FILES = {
    ".docx": {
        "[Content_Types].xml",
        "word/document.xml"
    },

    ".pptx": {
        "[Content_Types].xml",
        "ppt/presentation.xml"
    }
}


async def validate_file_extension(file: UploadFile) -> str:

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file format: {extension}"
        )

    return extension


async def validate_file_signature(
    file: UploadFile,
    extension: str
) -> None:

    signature = FILE_SIGNATURES.get(extension)

    if signature:

        header = await file.read(16)

        await file.seek(0)

        if not any(header.startswith(sig) for sig in signature):

            raise HTTPException(
                status_code=415,
                detail="File content does not match its extension."
            )

        return

    if extension in OFFICE_REQUIRED_FILES:

        try:

            with zipfile.ZipFile(file.file, "r") as archive:

                entries = archive.infolist()

                if len(entries) > MAX_ARCHIVE_ENTRIES:

                    raise HTTPException(
                        status_code=413,
                        detail="Office document contains too many archive entries."
                    )

                total_uncompressed = sum(
                    entry.file_size for entry in entries
                )

                if total_uncompressed > MAX_UNCOMPRESSED_SIZE:

                    raise HTTPException(
                        status_code=413,
                        detail="Office document exceeds the allowed expanded size."
                    )

                for entry in entries:

                    if entry.flag_bits & 0x1:

                        raise HTTPException(
                            status_code=415,
                            detail="Encrypted Office documents are not supported."
                        )

                    if entry.file_size > 0:

                        if entry.compress_size == 0:

                            raise HTTPException(
                                status_code=415,
                                detail="Invalid compressed archive."
                            )

                        ratio = entry.file_size / entry.compress_size

                        if ratio > MAX_COMPRESSION_RATIO:

                            raise HTTPException(
                                status_code=413,
                                detail="Office document exceeds the compression ratio limit."
                            )

                archive_names = set(archive.namelist())

                required_files = OFFICE_REQUIRED_FILES[extension]

                if not required_files.issubset(archive_names):

                    raise HTTPException(
                        status_code=415,
                        detail="Invalid Office document structure."
                    )

        except zipfile.BadZipFile:

            raise HTTPException(
                status_code=415,
                detail="Invalid or corrupted Office document."
            )

        finally:

            await file.seek(0)

        return

    raise HTTPException(
        status_code=415,
        detail="Unsupported file signature."
    )


async def validate_file_size(file: UploadFile) -> None:

    # Starlette has already spooled the multipart upload by this point. Check
    # its size before ZIP inspection so oversized archives are rejected early.
    size = file.size
    if size is None:
        file.file.seek(0, 2)
        size = file.file.tell()
        await file.seek(0)

    if size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the maximum allowed size of 100 MB."
        )


async def validate_uploaded_file(
    file: UploadFile
) -> tuple[str, str]:

    extension = await validate_file_extension(file)

    await validate_file_size(file)

    await validate_file_signature(file, extension)

    detected_mime = ALLOWED_MIME_TYPES[extension]

    return extension, detected_mime
