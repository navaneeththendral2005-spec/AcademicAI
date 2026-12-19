import tempfile
import json
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from fastapi import HTTPException

from app.api.routes import documents


class DocumentRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_extract_route_dispatches_docx_by_stored_extension(self):
        document_id = str(uuid4())
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output_json = root / "extracted.json"
            output_json.write_text(json.dumps({"structured_content": {"sections": []}}), encoding="utf-8")
            expected = {
                "document_id": document_id,
                "status": "processed",
                "statistics": {},
                "output_files": {"json": str(output_json)},
            }

            upload_dir = root / "uploads"
            upload_dir.mkdir()
            (upload_dir / f"{document_id}.docx").touch()
            with patch.object(documents, "UPLOAD_DIR", upload_dir):
                with patch.object(documents, "extract_docx", return_value=expected):
                    with patch.object(documents.db, "get_document", return_value={"id": document_id}):
                        with patch.object(documents, "index_extracted_document", return_value=1):
                            with patch.object(documents.db, "update_document_status"):
                                response = await documents.extract_document(document_id, user={"id": "user-1"})

        self.assertEqual(response["result"], expected)

    async def test_extract_route_rejects_non_uuid_ids(self):
        with self.assertRaises(HTTPException) as raised:
            await documents.extract_document("../../outside", user={"id": "user-1"})

        self.assertEqual(raised.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
