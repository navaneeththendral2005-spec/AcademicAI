import io
import unittest
import zipfile
from unittest.mock import patch

from fastapi import HTTPException, UploadFile

from app.utils import file_validator


def upload(filename: str, content: bytes) -> UploadFile:
    return UploadFile(filename=filename, file=io.BytesIO(content))


class FileValidatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_accepts_pdf_signature_and_returns_pdf_mime(self):
        extension, mime = await file_validator.validate_uploaded_file(
            upload("notes.PDF", b"%PDF-1.7 sample")
        )

        self.assertEqual(extension, ".pdf")
        self.assertEqual(mime, "application/pdf")

    async def test_rejects_mismatched_pdf_signature(self):
        with self.assertRaises(HTTPException) as raised:
            await file_validator.validate_uploaded_file(
                upload("notes.pdf", b"not a pdf")
            )

        self.assertEqual(raised.exception.status_code, 415)

    async def test_checks_size_before_office_zip_structure(self):
        file = upload("large.docx", b"not a zip")
        file.size = 101

        with patch.object(file_validator, "MAX_FILE_SIZE", 100):
            with self.assertRaises(HTTPException) as raised:
                await file_validator.validate_uploaded_file(file)

        self.assertEqual(raised.exception.status_code, 413)

    async def test_accepts_valid_docx_package(self):
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("word/document.xml", "<document/>")

        extension, mime = await file_validator.validate_uploaded_file(
            upload("notes.docx", content.getvalue())
        )

        self.assertEqual(extension, ".docx")
        self.assertEqual(
            mime,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    async def test_rejects_invalid_office_archive(self):
        with self.assertRaises(HTTPException) as raised:
            await file_validator.validate_uploaded_file(
                upload("notes.docx", b"not a zip")
            )

        self.assertEqual(raised.exception.status_code, 415)


if __name__ == "__main__":
    unittest.main()
