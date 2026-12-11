
import os
import tempfile
import unittest
from unittest.mock import patch

import app as flask_app


class TestFlaskApp(unittest.TestCase):

    def setUp(self):
        # Create a temporary database for every test
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(
            self.temp_dir.name,
            "test.db"
        )

        self.db_patcher = patch(
            "db.DB_PATH",
            self.db_path
        )
        self.db_patcher.start()

        # Initialize temporary database
        from db import create_table
        create_table()

        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    # 1. Homepage
    def test_homepage(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

    # 2. Valid code analysis
    @patch("app.analyze_with_ai")
    def test_valid_analysis(self, mock_ai):

        mock_ai.return_value = {
            "success": True,
            "review": {
                "summary": "Simple addition function.",
                "strengths": ["Readable code"],
                "additional_issues": [],
                "recommendations": [],
                "best_practices": [],
                "quality": {
                    "readability": 90,
                    "maintainability": 85,
                    "python_practices": 90
                }
            }
        }

        response = self.client.post(
            "/analyze",
            json={
                "code": "def add(a, b):\n    return a + b"
            }
        )

        data = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["ai_status"], "success")
        self.assertIsNotNone(data["analysis_id"])

    # 3. Empty code
    def test_empty_code(self):

        response = self.client.post(
            "/analyze",
            json={"code": ""}
        )

        self.assertEqual(response.status_code, 400)

    # 4. Missing code
    def test_missing_code(self):

        response = self.client.post(
            "/analyze",
            json={}
        )

        self.assertEqual(response.status_code, 400)

    # 5. Reject JSON array
    def test_invalid_json_structure(self):

        response = self.client.post(
            "/analyze",
            json=["hello", "world"]
        )

        data = response.get_json()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(data["status"], "error")

    # 6. Reject JSON string
    def test_json_string_rejected(self):

        response = self.client.post(
            "/analyze",
            json="hello"
        )

        data = response.get_json()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(data["status"], "error")

    # 7. Invalid Python syntax
    def test_invalid_syntax(self):

        response = self.client.post(
            "/analyze",
            json={
                "code": "def add(a, b)\n    return a + b"
            }
        )

        data = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["status"], "error")

    # 8. AI failure fallback
    @patch("app.analyze_with_ai")
    def test_ai_failure(self, mock_ai):

        mock_ai.return_value = {
            "success": False,
            "error": "AI unavailable"
        }

        response = self.client.post(
            "/analyze",
            json={
                "code": "def add(a, b):\n    return a + b"
            }
        )

        data = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["ai_status"], "failed")
        self.assertEqual(data["score_mode"], "static_only")
        self.assertIsNone(data["overall_quality_score"])

    # 9. Recent analyses
    @patch("app.analyze_with_ai")
    def test_recent_analyses(self, mock_ai):

        mock_ai.return_value = {
            "success": False,
            "error": "AI unavailable"
        }

        self.client.post(
            "/analyze",
            json={"code": "x = 10"}
        )

        response = self.client.get("/recent-analyses")
        data = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["status"], "success")
        self.assertGreaterEqual(len(data["analyses"]), 1)

    # 10. History page
    def test_history_page(self):

        response = self.client.get("/history")

        self.assertEqual(response.status_code, 200)

    # 11. Missing history detail
    def test_missing_history_detail(self):

        response = self.client.get("/history/999999")

        self.assertEqual(response.status_code, 404)

    # 12. Delete history
    @patch("app.analyze_with_ai")
    def test_delete_history(self, mock_ai):

        mock_ai.return_value = {
            "success": False,
            "error": "AI unavailable"
        }

        self.client.post(
            "/analyze",
            json={"code": "x = 10"}
        )

        response = self.client.get("/history")
        self.assertEqual(response.status_code, 200)

        from db import get_connection
        conn = get_connection()
        record = conn.execute(
            "SELECT id FROM analysis_history LIMIT 1"
        ).fetchone()
        conn.close()

        record_id = record["id"]

        response = self.client.post(
            f"/delete-history/{record_id}"
        )

        self.assertEqual(response.status_code, 303)

        conn = get_connection()
        remaining = conn.execute(
            "SELECT COUNT(*) FROM analysis_history"
        ).fetchone()[0]
        conn.close()

        self.assertEqual(remaining, 0)

    # 13. Clear history
    @patch("app.analyze_with_ai")
    def test_clear_history(self, mock_ai):

        mock_ai.return_value = {
            "success": False,
            "error": "AI unavailable"
        }

        self.client.post(
            "/analyze",
            json={"code": "x = 10"}
        )

        response = self.client.post("/clear-history")

        self.assertEqual(response.status_code, 303)

        from db import get_connection
        conn = get_connection()
        remaining = conn.execute(
            "SELECT COUNT(*) FROM analysis_history"
        ).fetchone()[0]
        conn.close()

        self.assertEqual(remaining, 0)


if __name__ == "__main__":
    unittest.main()
