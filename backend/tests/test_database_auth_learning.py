import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from app import db
from app.services import auth_service, learning_service


class DatabaseAuthLearningTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.db_patch = patch.object(db, "DATABASE_PATH", self.database_path)
        self.db_patch.start()
        db.init_db()
        self.user_id = str(uuid4())
        db.create_user(self.user_id, "student@example.edu", auth_service.hash_password("long-safe-password"))
        self.document_id = str(uuid4())
        db.create_document(self.user_id, {
            "document_id": self.document_id,
            "filename": "biology.pdf",
            "file_type": "application/pdf",
            "file_size": 1024,
            "sha256": "a" * 64,
            "uploaded_at": datetime.now(timezone.utc),
        })

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_password_hash_and_login_session(self):
        self.assertTrue(auth_service.verify_password("long-safe-password", db.get_user_by_email("student@example.edu")["password_hash"]))
        self.assertFalse(auth_service.verify_password("wrong-password", db.get_user_by_email("student@example.edu")["password_hash"]))
        user, token = auth_service.login("student@example.edu", "long-safe-password")
        self.assertEqual(user["id"], self.user_id)
        from hashlib import sha256
        session_user = db.get_session_user(sha256(token.encode()).hexdigest())
        self.assertEqual(session_user["email"], "student@example.edu")

    def test_full_text_search_is_scoped_to_the_owner(self):
        chunks = [
            {"ordinal": 0, "section": "definition", "content": "Mitochondria generate cellular energy through respiration.", "page_number": 2},
            {"ordinal": 1, "section": "process", "content": "Photosynthesis converts light into chemical energy in plants.", "page_number": 3},
        ]
        db.replace_document_chunks(self.user_id, self.document_id, chunks)
        hits = db.search_chunks(self.user_id, "mitochondria cellular energy")
        self.assertEqual(hits[0]["page_number"], 2)
        self.assertTrue(all(hit["user_id"] == self.user_id for hit in hits))
        self.assertEqual(db.search_chunks("another-user", "mitochondria"), [])

    def test_tutor_answer_includes_source_citations(self):
        db.replace_document_chunks(self.user_id, self.document_id, [
            {"ordinal": 0, "section": "definition", "content": "Mitochondria generate cellular energy through respiration.", "page_number": 2},
        ])
        answer = learning_service.answer_question(self.user_id, "What do mitochondria do?")
        self.assertTrue(answer["citations"])
        self.assertEqual(answer["citations"][0]["document_id"], self.document_id)

    def test_quiz_attempt_is_graded_and_persisted(self):
        db.replace_document_chunks(self.user_id, self.document_id, [{
            "ordinal": 0,
            "section": "photosynthesis",
            "content": "Photosynthesis converts light energy into chemical energy in plants. Chlorophyll absorbs light during the process.",
            "page_number": 1,
        }])
        quiz = learning_service.create_quiz(self.user_id, self.document_id, count=2)
        self.assertGreaterEqual(len(quiz["questions"]), 1)
        answers = {question["id"]: question["answer"] for question in quiz["questions"]}
        attempt = learning_service.submit_quiz(self.user_id, quiz["id"], answers)
        self.assertEqual(attempt["score"], 100)
        self.assertEqual(db.learning_stats(self.user_id)["quiz_attempts"], 1)


if __name__ == "__main__":
    unittest.main()
