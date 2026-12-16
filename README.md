# CodeCraftHub (Python + Flask)

CodeCraftHub is a personal learning goal tracker for developers. You keep a list of the courses you want to take, give each one a target date, and move it from **Not Started** to **In Progress** to **Completed**.

This project is the **backend**: a REST API built with Python and Flask. It stores everything in a plain JSON text file (`courses.json`), so there is no database to install. A ready-made browser dashboard (`dashboard.html`) is included so you can use the API without curl.

If you are new to REST APIs, here is the short version: the API is a program that waits for HTTP requests. Each URL plus method (GET, POST, PUT, DELETE) is one action, and every answer comes back as JSON.

## Features

- Add, list, view, update and delete courses (full CRUD)
- Data is saved in `courses.json`, which is created automatically on first run
- Input checks with clear error messages: required fields, a real `YYYY-MM-DD` date, and an allowed status
- The same JSON response shape every time, plus the right HTTP status codes
- Extras: a statistics endpoint (`/api/courses/stats`), search (`?search=`) and a status filter (`?status=`)
- CORS is enabled, so a web page in your browser can call the API
- 22 automated unit tests and 16 curl test cases

## Installation (step by step)

You need **Python 3.8 or later** (`python3 --version`), plus `git` and `curl`.

```bash
# 1. Go into the project folder
cd codecrafthub-python

# 2. Create a virtual environment: a private folder of packages for this project only
python3 -m venv venv

# 3. Activate it (your prompt will show "(venv)")
source venv/bin/activate          # macOS / Linux
# venv\Scripts\activate           # Windows

# 4. Install Flask and Werkzeug
pip install -r requirements.txt
```

## Running the application

```bash
python app.py
```

You should see:

```
CodeCraftHub API is starting...
Data will be stored in: /path/to/codecrafthub-python/courses.json
API will be available at: http://localhost:5000
```

Leave this terminal open; the server runs until you press `Ctrl+C`. To use another port, run `PORT=5001 python app.py`.

To use the dashboard, open `dashboard.html` in your browser while the server is running.

## API endpoints

Base URL: `http://localhost:5000/api/courses`

| Method | URL                   | What it does                                                    | Success |
|--------|-----------------------|-----------------------------------------------------------------|---------|
| GET    | `/api/courses`        | List all courses. Optional `?search=text` and `?status=In Progress` | 200 |
| GET    | `/api/courses/stats`  | Total number of courses and the count for each status          | 200     |
| GET    | `/api/courses/<id>`   | Get one course                                                  | 200     |
| POST   | `/api/courses`        | Add a course (all 4 fields required)                            | 201     |
| PUT    | `/api/courses/<id>`   | Update a course (send only the fields you want to change)       | 200     |
| DELETE | `/api/courses/<id>`   | Delete a course                                                 | 200     |

### A course

| Field         | Who sets it | Rules                                               |
|---------------|-------------|-----------------------------------------------------|
| `id`          | server      | Starts at 1 and goes up by one                      |
| `name`        | you         | Required, up to 100 characters                      |
| `description` | you         | Required, up to 500 characters                      |
| `target_date` | you         | Required, a real date in `YYYY-MM-DD` format        |
| `status`      | you         | `Not Started`, `In Progress` or `Completed`         |
| `created_at`  | server      | When the course was added (UTC)                     |
| `updated_at`  | server      | When it was last changed (UTC)                      |

### Examples

**Add a course**
```bash
curl -X POST http://localhost:5000/api/courses \
  -H "Content-Type: application/json" \
  -d '{"name": "Python Basics", "description": "Learn Python fundamentals", "target_date": "2027-12-31", "status": "Not Started"}'
```
Response (`201 Created`):
```json
{
  "success": true,
  "message": "Course created",
  "data": {
    "id": 1,
    "name": "Python Basics",
    "description": "Learn Python fundamentals",
    "target_date": "2027-12-31",
    "status": "Not Started",
    "created_at": "2026-12-16T12:00:00.000Z"
  }
}
```

**Get all courses:** `curl http://localhost:5000/api/courses`
```json
{ "success": true, "count": 1, "data": [ { "id": 1, "name": "Python Basics", ... } ] }
```

**Get one course:** `curl http://localhost:5000/api/courses/1`

**Update a course** (only the status changes; the other fields stay the same)
```bash
curl -X PUT http://localhost:5000/api/courses/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "In Progress"}'
```

**Delete a course:** `curl -X DELETE http://localhost:5000/api/courses/1`

**Statistics:** `curl http://localhost:5000/api/courses/stats`
```json
{ "success": true, "data": { "total": 3, "byStatus": { "Not Started": 1, "In Progress": 1, "Completed": 1 } } }
```

### Errors

Every error has the same shape:
```json
{ "success": false, "error": "Validation failed", "details": ["status is required and must be one of: Not Started, In Progress, Completed"] }
```

| Status | When |
|--------|------|
| 400 Bad Request | A required field is missing, the date or status is invalid, the JSON is malformed, or the id is not a positive number |
| 404 Not Found | No course has that id, or the URL doesn't exist |
| 405 Method Not Allowed | For example, `DELETE /api/courses` with no id |
| 500 Internal Server Error | `courses.json` can't be read (for example, it contains broken JSON) or can't be saved |

## Testing

**1. Automated unit tests.** These don't need the server running, and they use a temporary data file, so your real courses are untouched:
```bash
python -m unittest -v
```

**2. curl test cases.** These run against the live server. Start `python app.py` first, then in a second terminal:
```bash
bash test_api.sh
```
Each case prints PASS or FAIL against the expected status code: 6 successful operations and 10 error scenarios. Every curl command in the script can also be copied and run on its own.

## Project structure

```
codecrafthub-python/
├── app.py            The whole API: config, storage helpers, validation, routes, error handlers
├── courses.json      Your data (created automatically; delete it to start fresh)
├── requirements.txt  Python packages to install: Flask and Werkzeug
├── test_app.py       Automated unit tests (python -m unittest)
├── test_api.sh       curl test cases against the running server
├── dashboard.html    Browser dashboard that uses this API
├── BOLT_PROMPT.md    The prompt for generating the dashboard in Bolt.new or Bolt.diy
└── README.md         This file
```

Inside `app.py`, reading from top to bottom:

1. **Configuration:** where the data file lives and which status values are allowed.
2. **CORS:** three response headers that let browser pages call the API.
3. **Storage helpers:** `load_courses()` and `save_courses()`. These are the only code that touches the file.
4. **Validation:** `validate_course()` returns a list of what's wrong with the input.
5. **Routes:** one function per endpoint.
6. **Error handlers:** turn errors into JSON instead of HTML pages.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` / `Port 5000 is in use` | Something else is using port 5000. On macOS this is often the **AirPlay Receiver**: turn it off in System Settings > General > AirDrop & Handoff, or run `PORT=5001 python app.py`. If you change the port, also update `API_BASE_URL` in `dashboard.html`. |
| `ModuleNotFoundError: No module named 'flask'` | The virtual environment isn't active. Run `source venv/bin/activate`, then `pip install -r requirements.txt`. |
| `curl: (7) Failed to connect` | The server isn't running. Start it with `python app.py` in another terminal. |
| `Request body must be valid JSON` | Add `-H "Content-Type: application/json"`, and wrap the JSON in single quotes with double quotes inside it. |
| `Could not read course data from courses.json` | The file was edited by hand and is no longer valid JSON. Fix it, or replace its contents with `[]` to start empty. |
| The dashboard says "Cannot reach the API" | Start the server, and check that `API_BASE_URL` at the top of `dashboard.html` matches the port. |
| Changes to `app.py` don't show up | Stop the server with `Ctrl+C` and start it again, or run `FLASK_DEBUG=1 python app.py` while developing so it reloads automatically. |

## Notes on design choices

- **Why a JSON file instead of a database?** The lab is about REST basics. A file you can open and read makes it easy to see exactly what the API saved. It suits one person; for many users at once you would switch to a database.
- **Why a lock around file writes?** Flask's development server handles requests in parallel threads. Without the lock, two requests saving at the same moment could overwrite each other's changes.
- **Why write to a temporary file first?** If the program stops half-way through a save, the real `courses.json` is left untouched instead of half-written.
- **Why is debug mode off by default?** Flask's debugger lets anyone who can reach the server run Python code on your machine. Turn it on only while developing, with `FLASK_DEBUG=1`.
- **Why CORS without the `flask-cors` package?** Three headers are all it takes here, so `requirements.txt` stays exactly what the lab specifies. The open `*` setting is fine on your own machine; limit it to your site's address before deploying anywhere shared.
