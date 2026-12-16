"""
Automated tests for the CodeCraftHub API.

Run:  python -m unittest -v

Uses only Python's built-in unittest and Flask's test client, so no extra
packages are needed. Each test gets its own temporary courses.json, so your
real data is never touched.
"""

import json
import os
import shutil
import tempfile
import unittest

from app import app

VALID = {
    "name": "Python Basics",
    "description": "Learn Python fundamentals",
    "target_date": "2027-12-31",
    "status": "Not Started",
}


class CodeCraftHubTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.data_file = os.path.join(self.tmp_dir, "courses.json")
        app.config["DATA_FILE"] = self.data_file
        app.config["TESTING"] = True
        self.client = app.test_client()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    # Helper: create a course and return its JSON
    def create(self, **overrides):
        res = self.client.post("/api/courses", json={**VALID, **overrides})
        self.assertEqual(res.status_code, 201, res.get_json())
        return res.get_json()["data"]

    # ---------- happy paths ----------
    def test_create_course(self):
        course = self.create()
        self.assertEqual(course["id"], 1)
        self.assertEqual(course["name"], "Python Basics")
        self.assertIn("created_at", course)

    def test_ids_start_at_1_and_increase(self):
        self.assertEqual(self.create()["id"], 1)
        self.assertEqual(self.create()["id"], 2)

    def test_get_all_courses(self):
        self.create()
        self.create(name="Flask APIs")
        body = self.client.get("/api/courses").get_json()
        self.assertEqual(body["count"], 2)
        self.assertEqual(len(body["data"]), 2)

    def test_get_one_course(self):
        self.create()
        res = self.client.get("/api/courses/1")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["data"]["name"], "Python Basics")

    def test_update_only_changes_sent_fields(self):
        self.create()
        res = self.client.put("/api/courses/1", json={"status": "In Progress"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["status"], "In Progress")
        self.assertEqual(data["name"], "Python Basics")
        self.assertIn("updated_at", data)

    def test_update_ignores_id_in_body(self):
        self.create()
        res = self.client.put("/api/courses/1", json={"id": 99, "status": "Completed"})
        self.assertEqual(res.get_json()["data"]["id"], 1)

    def test_delete_course(self):
        self.create()
        res = self.client.delete("/api/courses/1")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.client.get("/api/courses/1").status_code, 404)

    def test_data_persists_in_file(self):
        self.create()
        with open(self.data_file, encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved[0]["name"], "Python Basics")

    def test_courses_json_created_if_missing(self):
        self.assertFalse(os.path.exists(self.data_file))
        self.client.get("/api/courses")
        self.assertTrue(os.path.exists(self.data_file))

    def test_stats(self):
        self.create()
        self.create(status="In Progress")
        self.create(status="Completed")
        self.create(status="Completed")
        body = self.client.get("/api/courses/stats").get_json()
        self.assertEqual(
            body["data"],
            {"total": 4, "byStatus": {"Not Started": 1, "In Progress": 1, "Completed": 2}},
        )

    def test_search_and_filter(self):
        self.create()
        self.create(name="Flask APIs", description="REST with Flask", status="Completed")
        self.assertEqual(self.client.get("/api/courses?search=flask").get_json()["count"], 1)
        self.assertEqual(self.client.get("/api/courses?status=Completed").get_json()["count"], 1)

    # ---------- error cases ----------
    def test_missing_required_fields(self):
        res = self.client.post("/api/courses", json={"name": "Only a name"})
        self.assertEqual(res.status_code, 400)
        body = res.get_json()
        self.assertFalse(body["success"])
        self.assertEqual(len(body["details"]), 3)  # description, target_date, status

    def test_invalid_status(self):
        res = self.client.post("/api/courses", json={**VALID, "status": "Done"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("status", res.get_json()["details"][0])

    def test_invalid_dates(self):
        for bad in ["2027-02-30", "31-12-2027", "2027-1-5", "tomorrow", 20271231]:
            res = self.client.post("/api/courses", json={**VALID, "target_date": bad})
            self.assertEqual(res.status_code, 400, bad)

    def test_blank_name_rejected(self):
        res = self.client.post("/api/courses", json={**VALID, "name": "   "})
        self.assertEqual(res.status_code, 400)

    def test_empty_update_rejected(self):
        self.create()
        self.assertEqual(self.client.put("/api/courses/1", json={}).status_code, 400)

    def test_malformed_json(self):
        res = self.client.post(
            "/api/courses", data="{bad json", content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)

    def test_course_not_found(self):
        self.assertEqual(self.client.get("/api/courses/999").status_code, 404)
        self.assertEqual(self.client.put("/api/courses/999", json={"status": "Completed"}).status_code, 404)
        self.assertEqual(self.client.delete("/api/courses/999").status_code, 404)

    def test_invalid_id(self):
        for bad in ["abc", "0", "-1", "²"]:
            self.assertEqual(self.client.get(f"/api/courses/{bad}").status_code, 400, bad)

    def test_unknown_route_returns_json_404(self):
        res = self.client.get("/nope")
        self.assertEqual(res.status_code, 404)
        self.assertFalse(res.get_json()["success"])

    def test_corrupted_file_returns_clear_500(self):
        with open(self.data_file, "w", encoding="utf-8") as f:
            f.write("{ not valid json")
        res = self.client.get("/api/courses")
        self.assertEqual(res.status_code, 500)
        self.assertIn("Could not read course data", res.get_json()["error"])

    # ---------- CORS ----------
    def test_cors_headers(self):
        res = self.client.get("/api/courses")
        self.assertEqual(res.headers["Access-Control-Allow-Origin"], "*")
        preflight = self.client.options("/api/courses")
        self.assertIn("PUT", preflight.headers["Access-Control-Allow-Methods"])


if __name__ == "__main__":
    unittest.main()
