import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from app.main import app


class AuthApiTests(unittest.TestCase):
    def test_register_login_cookie_protected_api_logout_and_frontend(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "academicai.sqlite3"
            with patch.object(db, "DATABASE_PATH", database_path):
                with TestClient(app) as client:
                    frontend = client.get("/")
                    self.assertEqual(frontend.status_code, 200)
                    self.assertIn("AcademicAI", frontend.text)

                    payload = {"email": "reader@example.edu", "password": "a-long-password"}
                    created = client.post("/api/v1/auth/register", json=payload)
                    self.assertEqual(created.status_code, 201)

                    unauthenticated = client.get("/api/v1/documents")
                    self.assertEqual(unauthenticated.status_code, 401)

                    login = client.post("/api/v1/auth/login", json=payload)
                    self.assertEqual(login.status_code, 200)
                    self.assertTrue(login.headers["set-cookie"].lower().find("httponly") >= 0)
                    self.assertEqual(client.get("/api/v1/auth/me").status_code, 200)
                    self.assertEqual(client.get("/api/v1/documents").json(), [])

                    logout = client.post("/api/v1/auth/logout")
                    self.assertEqual(logout.status_code, 204)
                    self.assertEqual(client.get("/api/v1/auth/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
