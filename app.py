"""
CodeCraftHub - a personal learning goal tracker REST API.

Built with Python + Flask. Course data is stored in a plain JSON text file
(courses.json), so no database is needed.

Run it:   python app.py
Then try: curl http://localhost:5000/api/courses
"""

import json
import os
import re
import threading
from datetime import datetime, timezone

from flask import Flask, jsonify, request

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# The data file lives next to this script, unless DATA_FILE is set (the tests use that).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA_FILE = os.environ.get("DATA_FILE", os.path.join(BASE_DIR, "courses.json"))

# The only status values a course may have.
VALID_STATUSES = ["Not Started", "In Progress", "Completed"]

# The fields a client is allowed to send. Anything else (like "id") is ignored.
EDITABLE_FIELDS = ["name", "description", "target_date", "status"]

app = Flask(__name__)
app.config["DATA_FILE"] = DEFAULT_DATA_FILE

# Keep keys in the order we write them (id, name, ...) instead of alphabetical.
app.json.sort_keys = False

# Flask's development server handles requests in parallel threads. Two requests
# that read-modify-write the file at the same moment could overwrite each other,
# so every change to the file happens while holding this lock.
file_lock = threading.Lock()


# ---------------------------------------------------------------------------
# CORS: let a dashboard in the browser (another origin, or a file:// page) call
# this API. Done by hand with three headers so requirements.txt stays exactly
# Flask + Werkzeug. This open setting is fine for a local learning project;
# restrict the origin before deploying anywhere shared.
# ---------------------------------------------------------------------------
@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


# ---------------------------------------------------------------------------
# Storage helpers: reading and writing courses.json
# ---------------------------------------------------------------------------
class StorageError(Exception):
    """Raised when courses.json cannot be read or written."""


def data_file():
    return app.config["DATA_FILE"]


def load_courses():
    """Return the list of courses. Creates courses.json with [] if it doesn't exist."""
    path = data_file()
    try:
        if not os.path.exists(path):
            save_courses([])
            return []
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        courses = json.loads(content) if content else []
        if not isinstance(courses, list):
            raise ValueError("courses.json must contain a JSON list")
        return courses
    except StorageError:
        raise
    except (OSError, ValueError) as err:  # json.JSONDecodeError is a ValueError
        app.logger.error("Failed to read %s: %s", path, err)
        raise StorageError(
            "Could not read course data from courses.json. Check that the file contains valid JSON."
        )


def save_courses(courses):
    """Write the list of courses to courses.json."""
    path = data_file()
    tmp_path = path + ".tmp"
    try:
        # Write to a temporary file first, then swap it in. If the program
        # crashes half-way, the real courses.json is left untouched.
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(courses, f, indent=2)
        os.replace(tmp_path, path)
    except OSError as err:
        app.logger.error("Failed to write %s: %s", path, err)
        raise StorageError(
            "Could not save course data to courses.json. Check file permissions and disk space."
        )


def next_id(courses):
    """IDs start at 1 and go up by one: highest existing id + 1."""
    return max((c["id"] for c in courses), default=0) + 1


def now_iso():
    """Current time in UTC, e.g. 2026-12-16T12:00:00.000Z"""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_valid_date(value):
    """True for a real calendar date in YYYY-MM-DD format (2027-02-30 is rejected)."""
    if not isinstance(value, str) or not DATE_PATTERN.match(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def validate_course(data, partial=False):
    """
    Check the incoming JSON and return a list of error messages (empty = valid).
    partial=False (POST): every field is required.
    partial=True  (PUT):  only the fields that were sent are checked.
    """
    if not isinstance(data, dict):
        return ["Request body must be a JSON object"]

    errors = []

    def should_check(field):
        return not partial or field in data

    if should_check("name"):
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append("name is required and must be a non-empty string")
        elif len(name.strip()) > 100:
            errors.append("name must be at most 100 characters")

    if should_check("description"):
        description = data.get("description")
        if not isinstance(description, str) or not description.strip():
            errors.append("description is required and must be a non-empty string")
        elif len(description.strip()) > 500:
            errors.append("description must be at most 500 characters")

    if should_check("target_date") and not is_valid_date(data.get("target_date")):
        errors.append("target_date is required and must be a valid date in YYYY-MM-DD format")

    if should_check("status") and data.get("status") not in VALID_STATUSES:
        errors.append("status is required and must be one of: " + ", ".join(VALID_STATUSES))

    if partial and not any(field in data for field in EDITABLE_FIELDS):
        errors.append("Provide at least one field to update: " + ", ".join(EDITABLE_FIELDS))

    return errors


def clean_fields(data):
    """Keep only the editable fields and trim spaces from text."""
    cleaned = {}
    for field in EDITABLE_FIELDS:
        if field in data:
            value = data[field]
            cleaned[field] = value.strip() if isinstance(value, str) else value
    return cleaned


# ---------------------------------------------------------------------------
# Small response helpers so every response has the same shape
# ---------------------------------------------------------------------------
def success(data=None, message=None, status=200, **extra):
    body = {"success": True}
    if message:
        body["message"] = message
    body.update(extra)
    if data is not None:
        body["data"] = data
    return jsonify(body), status


def error(message, status, details=None):
    body = {"success": False, "error": message}
    if details:
        body["details"] = details
    return jsonify(body), status


def parse_id(raw_id):
    """Turn the id from the URL into a positive int, or None if it isn't one."""
    # isascii() matters: "²".isdigit() is True in Python, but int("²") would crash.
    if raw_id.isascii() and raw_id.isdigit() and int(raw_id) > 0:
        return int(raw_id)
    return None


def read_json_body():
    """Return the parsed JSON body, or None if it is missing or malformed."""
    return request.get_json(silent=True)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/")
def home():
    return success(message="CodeCraftHub API is running", endpoints="/api/courses")


@app.get("/api/courses")
def get_courses():
    """GET /api/courses - list all courses. Optional: ?search=text and ?status=In Progress"""
    courses = load_courses()

    search = request.args.get("search", "").strip().lower()
    if search:
        courses = [
            c for c in courses
            if search in c["name"].lower() or search in c["description"].lower()
        ]

    status = request.args.get("status")
    if status:
        courses = [c for c in courses if c["status"] == status]

    return success(courses, count=len(courses))


@app.get("/api/courses/stats")
def get_stats():
    """GET /api/courses/stats - total number of courses and how many per status."""
    courses = load_courses()
    by_status = {s: sum(1 for c in courses if c["status"] == s) for s in VALID_STATUSES}
    return success({"total": len(courses), "byStatus": by_status})


@app.get("/api/courses/<raw_id>")
def get_course(raw_id):
    """GET /api/courses/<id> - one course."""
    course_id = parse_id(raw_id)
    if course_id is None:
        return error("Course id must be a positive integer", 400)

    course = next((c for c in load_courses() if c["id"] == course_id), None)
    if course is None:
        return error(f"Course with id {course_id} not found", 404)
    return success(course)


@app.post("/api/courses")
def create_course():
    """POST /api/courses - add a new course. All four fields are required."""
    data = read_json_body()
    if data is None:
        return error("Request body must be valid JSON (send Content-Type: application/json)", 400)

    problems = validate_course(data)
    if problems:
        return error("Validation failed", 400, problems)

    with file_lock:
        courses = load_courses()
        course = {"id": next_id(courses), **clean_fields(data), "created_at": now_iso()}
        courses.append(course)
        save_courses(courses)

    return success(course, message="Course created", status=201)


@app.put("/api/courses/<raw_id>")
def update_course(raw_id):
    """PUT /api/courses/<id> - update a course. Send only the fields you want to change."""
    course_id = parse_id(raw_id)
    if course_id is None:
        return error("Course id must be a positive integer", 400)

    data = read_json_body()
    if data is None:
        return error("Request body must be valid JSON (send Content-Type: application/json)", 400)

    problems = validate_course(data, partial=True)
    if problems:
        return error("Validation failed", 400, problems)

    with file_lock:
        courses = load_courses()
        course = next((c for c in courses if c["id"] == course_id), None)
        if course is None:
            return error(f"Course with id {course_id} not found", 404)
        course.update(clean_fields(data))
        course["updated_at"] = now_iso()
        save_courses(courses)

    return success(course, message="Course updated")


@app.delete("/api/courses/<raw_id>")
def delete_course(raw_id):
    """DELETE /api/courses/<id> - remove a course."""
    course_id = parse_id(raw_id)
    if course_id is None:
        return error("Course id must be a positive integer", 400)

    with file_lock:
        courses = load_courses()
        course = next((c for c in courses if c["id"] == course_id), None)
        if course is None:
            return error(f"Course with id {course_id} not found", 404)
        courses.remove(course)
        save_courses(courses)

    return success(course, message="Course deleted")


# ---------------------------------------------------------------------------
# Error handlers: answer with JSON instead of Flask's default HTML pages
# ---------------------------------------------------------------------------
@app.errorhandler(StorageError)
def handle_storage_error(err):
    return error(str(err), 500)


@app.errorhandler(404)
def handle_not_found(_err):
    return error(f"Route {request.method} {request.path} not found", 404)


@app.errorhandler(405)
def handle_method_not_allowed(_err):
    return error(f"Method {request.method} is not allowed on {request.path}", 405)


@app.errorhandler(500)
def handle_server_error(_err):
    return error("Internal server error", 500)


# ---------------------------------------------------------------------------
# Start the server (only when run directly: python app.py)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("CodeCraftHub API is starting...")
    print(f"Data will be stored in: {data_file()}")
    print(f"API will be available at: http://localhost:{port}")
    load_courses()  # creates courses.json now if it is missing
    # Debug mode is off by default: its interactive debugger can run code sent by
    # anyone who can reach the server. Turn it on while developing with FLASK_DEBUG=1.
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
