#!/usr/bin/env bash
# curl test cases for the CodeCraftHub API.
#
# Start the server first (python app.py), then in another terminal run:
#   bash test_api.sh
#
# Each test prints the response and PASS/FAIL against the expected HTTP status.
# You can also copy any single curl command below and run it on its own.
#
# Note: this adds and deletes test courses in your real courses.json.

BASE="${BASE_URL:-http://localhost:5000}/api/courses"
JSON="Content-Type: application/json"
PASS=0; FAIL=0

check() {  # check "<description>" <expected status> <curl args...>
  local name="$1" expected="$2"; shift 2
  local out status body
  out=$(curl -s -w '\n%{http_code}' "$@")
  status=$(tail -n1 <<<"$out"); body=$(sed '$d' <<<"$out")
  if [ "$status" = "$expected" ]; then PASS=$((PASS+1)); echo "PASS [$status] $name"
  else FAIL=$((FAIL+1)); echo "FAIL [$status, expected $expected] $name"; fi
  echo "     $body"
}

if ! curl -s -o /dev/null "$BASE"; then
  echo "Cannot reach $BASE. Start the server with: python app.py"; exit 1
fi

echo "=== Successful operations ==="

# 1. Add a course (POST) -> 201
check "POST create course" 201 -X POST "$BASE" -H "$JSON" -d '{
  "name": "Python Basics",
  "description": "Learn Python fundamentals",
  "target_date": "2027-12-31",
  "status": "Not Started"
}'
# Remember the new course's id so the tests work even if courses.json already has data.
ID=$(curl -s "$BASE" | python3 -c 'import sys,json; print(json.load(sys.stdin)["data"][-1]["id"])')

# 2. Get all courses (GET) -> 200
check "GET all courses" 200 "$BASE"

# 3. Get one course (GET) -> 200
check "GET course $ID" 200 "$BASE/$ID"

# 4. Update a course (PUT) -> 200, only status changes
check "PUT update status" 200 -X PUT "$BASE/$ID" -H "$JSON" -d '{"status": "In Progress"}'

# 5. Statistics (GET) -> 200
check "GET stats" 200 "$BASE/stats"

# 6. Search (GET) -> 200
check "GET search=python" 200 "$BASE?search=python"

echo
echo "=== Error scenarios ==="

# 7. Missing required fields -> 400
check "POST missing fields" 400 -X POST "$BASE" -H "$JSON" -d '{"name": "Only a name"}'

# 8. Invalid status value -> 400
check "POST invalid status" 400 -X POST "$BASE" -H "$JSON" -d '{
  "name": "Go", "description": "Learn Go", "target_date": "2027-06-01", "status": "Done"
}'

# 9. Invalid date (Feb 30 does not exist) -> 400
check "POST invalid date" 400 -X POST "$BASE" -H "$JSON" -d '{
  "name": "Go", "description": "Learn Go", "target_date": "2027-02-30", "status": "Not Started"
}'

# 10. Malformed JSON -> 400
check "POST malformed JSON" 400 -X POST "$BASE" -H "$JSON" -d '{bad json'

# 11. Update with an invalid status -> 400
check "PUT invalid status" 400 -X PUT "$BASE/$ID" -H "$JSON" -d '{"status": "Finished"}'

# 12. Invalid id in URL -> 400
check "GET invalid id" 400 "$BASE/abc"

# 13. Delete the course (DELETE) -> 200
check "DELETE course $ID" 200 -X DELETE "$BASE/$ID"

# 14. Course not found -> 404 (it was just deleted)
check "GET deleted course" 404 "$BASE/$ID"
check "PUT deleted course" 404 -X PUT "$BASE/$ID" -H "$JSON" -d '{"status": "Completed"}'
check "DELETE deleted course" 404 -X DELETE "$BASE/$ID"

echo
echo "Result: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
