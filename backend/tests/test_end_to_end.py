import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.services import document_processor, docx_processor
from app.api.routes import documents as document_routes


class EndToEndWorkflowTests(unittest.TestCase):
    def test_account_upload_extraction_search_study_and_progress(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            uploads = root / "uploads"
            outputs = root / "processed"
            database_path = root / "academicai.sqlite3"

            word = Document()
            word.add_heading("Photosynthesis", level=1)
            word.add_paragraph(
                "Photosynthesis converts light energy into chemical energy in plants. "
                "Chlorophyll absorbs sunlight and supports the reactions that produce glucose."
            )
            word.add_paragraph(
                "The process uses carbon dioxide and water to create glucose and oxygen. "
                "These products support growth and energy storage throughout the plant."
            )
            payload = io.BytesIO()
            word.save(payload)

            with patch.object(db, "DATABASE_PATH", database_path):
                with patch.object(document_processor, "UPLOAD_DIR", uploads):
                    with patch.object(document_routes, "UPLOAD_DIR", uploads):
                        with patch.object(docx_processor, "PROCESSED_DIR", outputs):
                            with TestClient(app) as client:
                                account = {"email": "learner@example.edu", "password": "safe-learning-pass"}
                                self.assertEqual(client.post("/api/v1/auth/register", json=account).status_code, 201)
                                self.assertEqual(client.post("/api/v1/auth/login", json=account).status_code, 200)

                                upload = client.post(
                                    "/api/v1/documents/upload",
                                    files={"file": ("plant-biology.docx", payload.getvalue(), "application/octet-stream")},
                                )
                                self.assertEqual(upload.status_code, 200, upload.text)
                                document_id = upload.json()["document"]["document_id"]

                                extraction = client.post(f"/api/v1/documents/{document_id}/extract")
                                self.assertEqual(extraction.status_code, 200, extraction.text)
                                self.assertGreater(extraction.json()["result"]["indexed_chunks"], 0)

                                documents = client.get("/api/v1/documents").json()
                                self.assertEqual(documents[0]["status"], "processed")

                                tutor = client.post(
                                    "/api/v1/tutor/ask",
                                    json={"question": "What does chlorophyll do?", "document_ids": [document_id]},
                                )
                                self.assertEqual(tutor.status_code, 200, tutor.text)
                                self.assertTrue(tutor.json()["citations"])
                                self.assertIn("Chlorophyll", tutor.json()["answer"])

                                summary = client.post(f"/api/v1/learning/documents/{document_id}/summary")
                                self.assertEqual(summary.status_code, 200, summary.text)
                                self.assertTrue(summary.json()["summary"])

                                quiz = client.post(
                                    f"/api/v1/learning/documents/{document_id}/quiz",
                                    json={"count": 2},
                                )
                                self.assertEqual(quiz.status_code, 200, quiz.text)
                                self.assertTrue(quiz.json()["questions"])
                                overview = client.get("/api/v1/learning/overview").json()
                                self.assertEqual(overview["stats"]["processed_documents"], 1)
                                self.assertEqual(overview["stats"]["study_guides"], 2)


if __name__ == "__main__":
    unittest.main()
