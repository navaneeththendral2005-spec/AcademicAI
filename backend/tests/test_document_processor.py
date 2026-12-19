import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, UploadFile

from app.services import document_processor


class DocumentProcessorTests(unittest.IsolatedAsyncioTestCase):
    async def test_closes_upload_when_validation_fails(self):
        source = io.BytesIO(b"not a pdf")
        upload = UploadFile(filename="lecture.pdf", file=source)

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(document_processor, "UPLOAD_DIR", Path(temp_dir)):
                with self.assertRaises(HTTPException):
                    await document_processor.save_document(upload)

            self.assertTrue(source.closed)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])

    async def test_saves_pdf_with_uuid_and_sha256(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = b"%PDF-1.7 sample document"
            upload = UploadFile(filename="../../lecture.pdf", file=io.BytesIO(source))

            with patch.object(document_processor, "UPLOAD_DIR", Path(temp_dir)):
                result = await document_processor.save_document(upload)

            self.assertEqual(result["filename"], "lecture.pdf")
            self.assertEqual(result["file_size"], len(source))
            self.assertEqual(result["sha256"], hashlib.sha256(source).hexdigest())
            self.assertTrue((Path(temp_dir) / result["stored_filename"]).is_file())
            self.assertEqual(result["status"], "uploaded")

    async def test_removes_partial_file_when_stream_limit_is_exceeded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            upload = UploadFile(
                filename="lecture.pdf",
                file=io.BytesIO(b"%PDF-1.7 longer than limit"),
            )

            with patch.object(document_processor, "UPLOAD_DIR", Path(temp_dir)):
                with patch.object(document_processor, "MAX_FILE_SIZE", 10):
                    with self.assertRaises(HTTPException) as raised:
                        await document_processor.save_document(upload)

            self.assertEqual(raised.exception.status_code, 413)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
